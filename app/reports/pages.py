from flask import Blueprint, abort, current_app, flash, redirect, render_template, url_for
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import Report, User, utc_now
from app.posts.photos import remove_stored_photo
from app.admin.decorators import admin_required
from app.moderation.service import ban_account, CannotBanAdmin

admin_reports_bp = Blueprint("admin_reports", __name__, url_prefix="/admin/reports")

POST_REPORT_REASON_LABELS = {
    "inappropriate": "Inappropriate content",
    "spam": "Spam",
    "duplicate": "Duplicate listing",
    "invalid": "Fake or invalid listing",
    "other": "Other"
}
USER_REPORT_REASON_LABELS = {
    "harassment": "Harassment or abusive behavior",
    "inappropriate_messages": "Inappropriate messages",
    "spam": "Spam",
    "impersonation": "Impersonation",
    "other": "Other"
}

def _open_report(report_id):
    report = db.session.get(Report, report_id)
    if report is None:
        abort(404)
    if report.status != "open":
        abort(409, description="This report has already been reviewed.")

    return report

@admin_reports_bp.get("/")
@admin_required
def index():
    """Display an admin page listing all the reports under review."""

    reports = db.session.execute(db.select(Report)
                                 .where(Report.status == "open")
                                 .order_by(Report.created_at.desc(), Report.id.desc())
                                 ).scalars().all()

    banned_users = db.session.execute(db.select(User)
                                      .where(User.is_banned.is_(True))
                                      .order_by(User.username)
                                      ).scalars().all()

    reason_labels = {**POST_REPORT_REASON_LABELS, **USER_REPORT_REASON_LABELS}

    return render_template("admin/reports.html", reports=reports, banned_users=banned_users, reason_labels=reason_labels)

@admin_reports_bp.post("/<int:report_id>/dismiss")
@admin_required
def dismiss(report_id):
    report = _open_report(report_id)
    report.status = "dismissed"
    report.reviewer_id = current_user.id
    report.reviewed_at = utc_now()

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not dismiss report.")
        abort(500)

    flash("Report dismissed.", "success")
    return redirect(url_for("admin_reports.index"))

@admin_reports_bp.post("/<int:report_id>/delete-post")
@admin_required
def delete_post(report_id):
    report = _open_report(report_id)

    item = report.target_item
    if item is None:
        abort(409, description="The reported post no longer exists.")
    photo_key = item.photo_key
    now = utc_now()

    # Close all open reports related to the post.
    related_reports = db.session.execute(db.select(Report).where(
        Report.target_item_id == item.id, Report.status == "open"
    )).scalars().all()

    for related in related_reports:
        related.status = "actioned"
        related.reviewer_id = current_user.id
        related.reviewed_at = now

    db.session.delete(item)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not delete reported post.")
        abort(500)

    # Remove the photo upon successful post deletion.
    if photo_key:
        try:
            remove_stored_photo(photo_key)
        except Exception:
            current_app.logger.exception("Could not delete photo for actioned post.")

    flash("Post deleted and associated reports closed.", "success")
    return redirect(url_for("admin_reports.index"))

@admin_reports_bp.post("/<int:report_id>/ban-user")
@admin_required
def ban_reported_user(report_id):
    report = _open_report(report_id)

    user = report.target_user
    if user is None:
        abort(409, description="The reported user no longer exists.")

    try:
        ban_account(user)
    except CannotBanAdmin:
        abort(403, description="Admin accounts cannot be banned.")

    report.status = "actioned"
    report.reviewer_id = current_user.id
    report.reviewed_at = utc_now()

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not ban reported user.")
        abort(500)

    flash("User banned and report closed.", "success")
    return redirect(url_for("admin_reports.index"))