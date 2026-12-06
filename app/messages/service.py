from sqlalchemy import and_, or_

from app.extensions import db
from app.models import Message, Notification


def add_message(sender_id, recipient_id, item_id, text):
    message = Message(sender_id=sender_id, recipient_id=recipient_id, item_id=item_id, text=text)
    db.session.add(message)
    db.session.add(Notification(user_id=recipient_id, type="message", message=message))
    return message


def conversation_messages(user_id, other_id, item_id):
    return db.select(Message).where(
        Message.item_id == item_id,
        or_(and_(Message.sender_id == user_id, Message.recipient_id == other_id),
            and_(Message.sender_id == other_id, Message.recipient_id == user_id)),
    )


def unread_message_count(user_id):
    return db.session.scalar(db.select(db.func.count(Notification.id)).where(
        Notification.user_id == user_id, Notification.type == "message", Notification.read.is_(False),
    ))
