# ============================================================================
# Prologue
# Name:          app/claims/service.py
# Description:   Req 48: starts a pending claim when someone first messages
#                the poster of an open found post. Kept out of
#                claims/routes.py so the messages blueprint can call it
#                without importing the claims blueprint.
# Inputs:        start_claim_from_message(item, claimant_id): the Item being
#                messaged about and the id of the user sending the first
#                message.
# Outputs:       The new pending Claim, or None when the post is lost,
#                resolved, the user's own, already approved, or the user
#                already has a pending claim.
# Errors/notes:  Adds a Claim and a 'claim_submitted' Notification to the
#                session; the caller commits. The database's partial indexes
#                still block duplicates from two requests at once.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-06
# Revised:       None
# ============================================================================
"""Claims that start from a conversation (Req 48). Kept apart from routes.py so the
messages blueprint can use it without importing the claims blueprint."""

from app.extensions import db
from app.models import Claim, Notification


def start_claim_from_message(item, claimant_id):
    """Open a pending claim when someone first messages the poster of an open found post.

    Uses the same rules as the claim form (Reqs 32 and 33): found posts only, not your
    own post, nothing once the item is resolved or approved for someone, and one
    pending claim per user. The answers live in the conversation, so none are stored
    here. The database's partial indexes still guard against two requests at once.
    Returns the new claim, or None when no claim should be made.
    """
    if item.listing_type != "found" or item.resolved or item.user_id == claimant_id:
        return None
    # Two simple lookups rather than one OR: SQLite's planner rejects an OR across
    # the partial indexes on claims.
    for condition in ((Claim.status == "approved"),
                      (Claim.claimant_id == claimant_id) & (Claim.status == "pending")):
        if db.session.scalar(db.select(Claim.id).where(Claim.item_id == item.id, condition).limit(1)):
            return None
    claim = Claim(item_id=item.id, claimant_id=claimant_id, ownership_answers=[])
    db.session.add(claim)
    db.session.add(Notification(user_id=item.user_id, type="claim_submitted", claim=claim))
    return claim
