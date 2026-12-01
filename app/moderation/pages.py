from flask import Blueprint, abort, current_app, flash, redirect, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import User
from app.admin.decorators import admin_required
from app.moderation.service import ban_account, CannotBanAdmin

moderation_bp = Blueprint("moderation", __name__, url_prefix="/admin")

@moderation_bp.post("/users/<int:user_id>/ban")
@admin_required
def ban_user(user_id):
    """Permanently ban a user."""

    user = db.session.get(User, user_id)
    if user is None:
        abort(404)

    try:
        newly_banned = ban_account(user)
        db.session.commit()
    except CannotBanAdmin:
        db.session.rollback()
        abort(403, description="Admin accounts cannot be banned.")
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not ban user.")
        abort(500)

    if newly_banned:
        flash("User banned successfully.", "success")
    else:
        flash("This user is already banned.", "info")

    return redirect(url_for("admin_reports.index"))

@moderation_bp.post("/users/<int:user_id>/unban")
@admin_required
def unban_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)

    if not user.is_banned:
        flash("This user is not currently banned.", "info")
        return redirect(url_for("admin_reports.index"))
    user.is_banned = False

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not unban user.")
        abort(500)

    flash("User unbanned successfully", "success")
    return redirect(url_for("admin_reports.index"))