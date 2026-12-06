"""Automatically close posts that have been open too long (Req 46).

An open post is closed POST_AUTO_CLOSE_DAYS (60) after it was created. Closing it:
- marks it resolved and auto_closed, so it leaves the open listings but is not
  counted as a returned item in resolved history or profile stats;
- denies any pending claims on it, since a claim can only be approved while the
  post is open, and notifies each claimant the same way a manual denial does,
  including the not-a-match message in their conversation (Req 49).
"""

import time
from datetime import timedelta

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.messages.service import add_claim_decision_message
from app.models import Claim, Item, Notification, utc_now

CHECK_INTERVAL_SECONDS = 60 * 60


def close_expired_posts(days=None, now=None):
    """Close open posts created more than `days` ago; return how many were closed.

    Uses created_at (set by the server) rather than date_reported, which the poster
    chooses and could backdate to close a post early.
    """
    days = current_app.config["POST_AUTO_CLOSE_DAYS"] if days is None else days
    cutoff = (now or utc_now()) - timedelta(days=days)

    expired_ids = db.session.execute(
        db.select(Item.id).where(Item.resolved.is_(False), Item.created_at < cutoff)
    ).scalars().all()
    if not expired_ids:
        return 0

    db.session.execute(
        db.update(Item).where(Item.id.in_(expired_ids))
        .values(resolved=True, auto_closed=True)
    )
    pending_claims = db.session.execute(
        db.select(Claim).where(Claim.item_id.in_(expired_ids), Claim.status == "pending")
    ).scalars().all()
    for claim in pending_claims:
        claim.status = "denied"
        db.session.add(Notification(user_id=claim.claimant_id, type="claim_denied", claim=claim))
        add_claim_decision_message(claim, "denied")  # Req 49

    # One transaction: posts, claims, and notifications change together or not at all.
    db.session.commit()
    return len(expired_ids)


def maybe_close_expired_posts(app):
    """Run close_expired_posts at most once per CHECK_INTERVAL_SECONDS per process."""
    state = app.extensions.setdefault("post_expiry", {"last_run": None})
    now = time.monotonic()
    if state["last_run"] is not None and now - state["last_run"] < CHECK_INTERVAL_SECONDS:
        return
    state["last_run"] = now
    try:
        closed = close_expired_posts()
    except SQLAlchemyError:
        # Never fail the visitor's request because of housekeeping.
        db.session.rollback()
        app.logger.exception("Could not auto-close expired posts.")
        return
    if closed:
        app.logger.info("Auto-closed %s post(s) older than %s days.",
                        closed, app.config["POST_AUTO_CLOSE_DAYS"])
