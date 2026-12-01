from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, limiter
from app.models import Item, Report, User

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")

POST_REPORT_REASONS = {"inappropriate", "spam", "duplicate", "invalid", "other"}
USER_REPORT_REASONS = {"harassment", "inappropriate_messages", "spam", "impersonation", "other"}

def _validate_report_data(data, allowed_reasons):
    """Validate the report's reasoning and optional details."""

    if not isinstance(data, dict):
        return {}, {"body": "Request must be a JSON object."}

    errors = {}
    cleaned = {}

    unexpected = set(data) - {"reason", "details"}
    if unexpected:
        errors["body"] = (f"Unexpected fields: {','.join(sorted(unexpected))}")

    reason = data.get("reason")
    if not isinstance(reason, str) or reason not in allowed_reasons:
        errors["reason"] = "Choose a valid report reason."
    else:
        cleaned["reason"] = reason

    details = data.get("details", "")
    if details is None:
        details = ""
    if not isinstance(details, str):
        errors["details"] = "Details must be a string."
    else:
        details = details.strip()
        if len(details) > 500:
            errors["details"] = "Details cannot exceed 500 characters."
        else:
            cleaned["details"] = details or None

    return cleaned, errors

@reports_bp.post("/posts/<int:item_id>")
@login_required
@limiter.limit("5 per hour")
def report_post(item_id):
    item = db.session.get(Item, item_id)
    if item is None:
        return jsonify(error="Post not found."), 404

    if item.user_id == current_user.id:
        return jsonify(error="You cannot report your own post."), 400

    if not request.is_json:
        return jsonify(error="Use application/json."), 400

    data = request.get_json(silent=True)
    cleaned, errors = _validate_report_data(data, POST_REPORT_REASONS)

    if errors:
        return jsonify(errors=errors), 400

    # Prevent users from reporting the same post multiple times
    existing = db.session.scalar(db.select(Report.id).where(
        Report.reporter_id == current_user.id,
        Report.target_item_id == item_id,
        Report.status == "open"
    ))
    if existing is not None:
        return jsonify(error="You have already reported this post"), 409

    report = Report(
        reporter_id = current_user.id,
        target_item_id = item.id,
        reason = cleaned["reason"],
        details = cleaned["details"]
    )
    db.session.add(report)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not submit post report.")
        return jsonify(error="Could not submit report."), 500

    return jsonify(message="Report submitted successfully.", report_id=report.id), 201

@reports_bp.post("/users/<int:user_id>")
@login_required
@limiter.limit("5 per hour")
def report_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify(error="User not found."), 404

    if user.id == current_user.id:
        return jsonify(error="You cannot report yourself."), 400

    if not request.is_json:
        return jsonify(error="Use application/json."), 400

    data = request.get_json(silent=True)
    cleaned, errors = _validate_report_data(data, USER_REPORT_REASONS)

    if errors:
        return jsonify(errors=errors), 400

    # Prevent duplicate reports on the same user
    existing = db.session.scalar(db.select(Report.id).where(
        Report.reporter_id == current_user.id,
        Report.target_user_id == user_id,
        Report.status == "open"
    ))
    if existing is not None:
        return jsonify(error="You have already reported this user."), 409

    report = Report(
        reporter_id = current_user.id,
        target_user_id = user.id,
        reason = cleaned["reason"],
        details = cleaned["details"]
    )
    db.session.add(report)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not submit user report.")
        return jsonify(error="Could not submit report."), 500

    return jsonify(message="Report submitted successfully.", report_id=report.id), 201