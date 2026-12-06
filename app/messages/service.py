from sqlalchemy import and_, or_

from app.claims.default_questions import questions_for
from app.extensions import db
from app.models import Message, Notification

# Req 49: what the claimant reads when the poster decides, or the post auto-closes.
CLAIM_DECISION_TEXT = {
    "approved": "Your claim was approved.",
    "denied": "The finder marked this claim as not a match.",
}


def add_message(sender_id, recipient_id, item_id, text, automated=False, notify=True):
    message = Message(sender_id=sender_id, recipient_id=recipient_id, item_id=item_id, text=text,
                      is_automated=automated)
    db.session.add(message)
    if notify:
        db.session.add(Notification(user_id=recipient_id, type="message", message=message))
    return message


def add_claim_decision_message(claim, status):
    """Req 49: tell the claimant about a decision in their conversation with the poster."""
    return add_message(claim.item.user_id, claim.claimant_id, claim.item_id,
                       CLAIM_DECISION_TEXT[status], automated=True)


def conversation_messages(user_id, other_id, item_id):
    return db.select(Message).where(
        Message.item_id == item_id,
        or_(and_(Message.sender_id == user_id, Message.recipient_id == other_id),
            and_(Message.sender_id == other_id, Message.recipient_id == user_id)),
    )


def has_conversation(user_id, other_id, item_id):
    statement = conversation_messages(user_id, other_id, item_id).with_only_columns(Message.id).limit(1)
    return db.session.scalar(statement) is not None


def first_contact_prompt(item, user_id):
    """Req 48: the automated message that opens a new conversation about a post.

    Returns None when there is no post, the user made it, or the two already talked about it.
    """
    if item is None or item.user_id == user_id or has_conversation(user_id, item.user_id, item.id):
        return None
    if item.listing_type == "lost":
        return (f"You're contacting the owner of \"{item.title}\". Tell them where and when "
                "you found it, and how you'd like to return it.")
    # Req 51: the category's questions are always asked; the poster's own come after.
    numbered = "\n".join(f"{number}. {question}" for number, question in enumerate(questions_for(item), 1))
    return f"To confirm \"{item.title}\" is yours, please answer:\n{numbered}"


def unread_message_count(user_id):
    return db.session.scalar(db.select(db.func.count(Notification.id)).where(
        Notification.user_id == user_id, Notification.type == "message", Notification.read.is_(False),
    ))
