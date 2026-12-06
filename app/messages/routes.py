from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from wtforms import TextAreaField
from wtforms.validators import DataRequired, Length

from app.extensions import db
from app.claims.service import start_claim_from_message
from app.messages.service import (add_message, conversation_messages, first_contact_prompt,
                                  unread_message_count)
from app.models import Claim, Item, Message, Notification, User

messages_bp = Blueprint("messages", __name__, url_prefix="/messages")


@messages_bp.errorhandler(SQLAlchemyError)
def database_error(_error):
    db.session.rollback()
    return "Messages are temporarily unavailable. Please try again later.", 503


class MessageForm(FlaskForm):
    text = TextAreaField("Message", filters=[lambda value: (value or "").strip()],
                         validators=[DataRequired(), Length(max=2000)])


def _save_message(recipient_id, item_id, text, item=None, prompt=None):
    if prompt:
        # Req 48: the opening prompt is saved first, from the poster's side, so the thread
        # reads prompt then answer. The sender just read it, so it raises no notification.
        add_message(item.user_id, current_user.id, item.id, prompt, automated=True, notify=False)
    message = add_message(current_user.id, recipient_id, item_id, text)
    if prompt:
        start_claim_from_message(item, current_user.id)
    db.session.commit()
    claim = _latest_claim_between(current_user.id, recipient_id, item_id)
    if claim:
        return redirect(url_for("claims.detail", claim_id=claim.id))
    return redirect(url_for("messages.detail", message_id=message.id))


@messages_bp.route("/new", methods=["GET", "POST"])
@login_required
def compose():
    item = None
    if "item_id" in request.args:
        item_id = request.args.get("item_id", type=int)
        if item_id is None:
            abort(404)
        item = db.get_or_404(Item, item_id)
        recipient = item.user
    else:
        recipient_id = request.args.get("to", type=int)
        if recipient_id is None:
            abort(404)
        recipient = db.get_or_404(User, recipient_id)
    if recipient.id == current_user.id:
        abort(403)

    if item and request.method == "GET":
        claim = _latest_claim_between(current_user.id, recipient.id, item.id)
        if claim:
            return redirect(url_for("claims.detail", claim_id=claim.id))
    prompt = first_contact_prompt(item, current_user.id)
    form = MessageForm()
    if form.validate_on_submit():
        return _save_message(recipient.id, item.id if item else None, form.text.data,
                             item=item, prompt=prompt)
    return render_template("messages/compose.html", recipient=recipient, item=item, form=form,
                           prompt=prompt)


def _other_user(message, user_id):
    return message.recipient if message.sender_id == user_id else message.sender


def _claims_for(user_id):
    return (db.select(Claim).join(Claim.item)
            .where(or_(Claim.claimant_id == user_id, Item.user_id == user_id))
            .order_by(Claim.created_at.desc(), Claim.id.desc()))


def _latest_claim_between(user_id, other_id, item_id):
    if item_id is None:
        return None
    return db.session.scalar(_claims_for(user_id).where(
        Claim.item_id == item_id, or_(Claim.claimant_id == other_id, Item.user_id == other_id),
    ).limit(1))


def _conversations_for(user_id):
    messages = db.session.scalars(
        db.select(Message).where(or_(Message.sender_id == user_id, Message.recipient_id == user_id))
        .order_by(Message.sent_at.desc(), Message.id.desc())
    ).all()
    conversations = {}
    for message in messages:
        other = _other_user(message, user_id)
        conversations.setdefault((other.id, message.item_id), {
            "latest": message, "other": other, "item": message.item, "activity": message.sent_at,
        })

    new_claim_ids = set(db.session.scalars(db.select(Notification.claim_id).where(
        Notification.user_id == user_id, Notification.type == "claim_submitted", Notification.read.is_(False),
    )))
    for claim in db.session.scalars(_claims_for(user_id)):
        other = claim.item.user if claim.claimant_id == user_id else claim.claimant
        conversation = conversations.setdefault((other.id, claim.item_id), {
            "latest": None, "other": other, "item": claim.item, "activity": claim.created_at,
        })
        if "claim" not in conversation:
            conversation.update(claim=claim, new_claim=claim.id in new_claim_ids,
                                activity=max(conversation["activity"], claim.created_at))
    return sorted(conversations.values(), key=lambda conversation: conversation["activity"], reverse=True)


def _participant_message(message_id):
    message = db.get_or_404(Message, message_id)
    if current_user.id not in (message.sender_id, message.recipient_id):
        abort(404)
    return message


@messages_bp.get("/")
@login_required
def inbox():
    return render_template("messages/inbox.html", conversations=_conversations_for(current_user.id))


@messages_bp.route("/<int:message_id>", methods=["GET", "POST"])
@login_required
def detail(message_id):
    message = _participant_message(message_id)
    other = _other_user(message, current_user.id)
    if request.method == "GET":
        claim = _latest_claim_between(current_user.id, other.id, message.item_id)
        if claim:
            return redirect(url_for("claims.detail", claim_id=claim.id))
    return render_conversation(other, message.item,
                               url_for("messages.updates", message_id=message_id))


@messages_bp.get("/<int:message_id>/updates")
@login_required
def updates(message_id):
    message = _participant_message(message_id)
    return conversation_updates(_other_user(message, current_user.id).id, message.item_id)


@messages_bp.app_context_processor
def inbox_badge():
    return {"unread_message_count": unread_message_count}


@messages_bp.get("/unread-count")
@login_required
def unread_count():
    response = jsonify(unread=unread_message_count(current_user.id))
    response.cache_control.no_store = True
    return response


def _load_conversation(other_id, item_id, after_id, claim=None):
    statement = conversation_messages(current_user.id, other_id, item_id).where(Message.id > after_id)
    thread = db.session.scalars(statement.order_by(Message.sent_at, Message.id)).all()
    cursor = max((entry.id for entry in thread), default=after_id)

    targets = []
    if thread:
        shown = statement.with_only_columns(Message.id).where(Message.id <= cursor)
        targets.append(Notification.message_id.in_(shown))
    if claim is not None:
        targets.append((Notification.claim_id == claim.id) & (Notification.type == "claim_submitted"))
    if targets:
        db.session.execute(db.update(Notification).where(
            Notification.user_id == current_user.id, Notification.read.is_(False), or_(*targets),
        ).values(read=True))
        db.session.commit()
    return thread, str(cursor)


def render_conversation(other, item, updates_url, claim=None, review_form=None, can_approve=False):
    item_id = item.id if item else None
    form = MessageForm()
    if form.validate_on_submit():
        return _save_message(other.id, item_id, form.text.data)
    thread, cursor = _load_conversation(other.id, item_id, 0, claim)
    return render_template("messages/detail.html", other=other, item=item, thread=thread, cursor=cursor,
                           updates_url=updates_url, form=form, claim=claim, review_form=review_form,
                           can_approve=can_approve)


def _claim_status_label(claim):
    return "Not a match" if claim.status == "denied" else claim.status.capitalize()


def conversation_updates(other_id, item_id, claim=None):
    after_id = request.args.get("after", type=int)
    if after_id is None or not 0 <= after_id <= 2**63 - 1:
        abort(400)

    thread, cursor = _load_conversation(other_id, item_id, after_id)
    response = jsonify(
        html=render_template("messages/_bubbles.html", thread=thread) if thread else "",
        cursor=cursor, unread=unread_message_count(current_user.id),
        claim_status=_claim_status_label(claim) if claim else None,
    )
    response.cache_control.no_store = True
    return response
