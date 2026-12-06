from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from sqlalchemy import and_, or_
from sqlalchemy.exc import SQLAlchemyError
from wtforms import TextAreaField
from wtforms.validators import DataRequired, Length

from app.extensions import db
from app.models import Item, Message, Notification, User

messages_bp = Blueprint("messages", __name__, url_prefix="/messages")


@messages_bp.errorhandler(SQLAlchemyError)
def database_error(_error):
    db.session.rollback()
    return "Messages are temporarily unavailable. Please try again later.", 503


class MessageForm(FlaskForm):
    text = TextAreaField("Message", filters=[lambda value: (value or "").strip()],
                         validators=[DataRequired(), Length(max=2000)])


def _save_message(recipient_id, item_id, text):
    message = Message(sender_id=current_user.id, recipient_id=recipient_id,
                      item_id=item_id, text=text)
    db.session.add(message)
    # Both records commit together, including when this send is a reply.
    db.session.add(Notification(user_id=recipient_id, type="message", message=message))
    db.session.commit()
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

    form = MessageForm()
    if form.validate_on_submit():
        return _save_message(recipient.id, item.id if item else None, form.text.data)
    return render_template("messages/compose.html", recipient=recipient, item=item, form=form)


def _other_user(message, user_id):
    return message.recipient if message.sender_id == user_id else message.sender


def _conversation_key(message):
    # Two people talking about one post (or with no post) are one conversation.
    return (
        min(message.sender_id, message.recipient_id),
        max(message.sender_id, message.recipient_id),
        message.item_id,
    )


def _conversations_for(user_id):
    messages = db.session.scalars(
        db.select(Message).where(or_(Message.sender_id == user_id, Message.recipient_id == user_id))
        .order_by(Message.sent_at.desc(), Message.id.desc())
    ).all()
    conversations = []
    seen = set()
    for message in messages:
        key = _conversation_key(message)
        if key in seen:
            continue
        seen.add(key)
        conversations.append({"latest": message, "other": _other_user(message, user_id)})
    return conversations


def _thread(message):
    same_pair = or_(
        and_(Message.sender_id == message.sender_id, Message.recipient_id == message.recipient_id),
        and_(Message.sender_id == message.recipient_id, Message.recipient_id == message.sender_id),
    )
    same_item = Message.item_id.is_(None) if message.item_id is None else Message.item_id == message.item_id
    return db.session.scalars(
        db.select(Message).where(same_pair, same_item).order_by(Message.sent_at.asc(), Message.id.asc())
    ).all()


@messages_bp.get("/")
@login_required
def inbox():
    return render_template("messages/inbox.html", conversations=_conversations_for(current_user.id))


@messages_bp.route("/<int:message_id>", methods=["GET", "POST"])
@login_required
def detail(message_id):
    message = db.get_or_404(Message, message_id)
    if current_user.id not in (message.sender_id, message.recipient_id):
        abort(404)

    other_id = message.recipient_id if current_user.id == message.sender_id else message.sender_id
    form = MessageForm()
    if form.validate_on_submit():
        return _save_message(other_id, message.item_id, form.text.data)
    return render_template(
        "messages/detail.html",
        message=message,
        thread=_thread(message),
        other=_other_user(message, current_user.id),
        form=form,
    )
