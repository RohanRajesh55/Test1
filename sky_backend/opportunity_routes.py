from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from sky_backend.models import Opportunity, db


opportunities_bp = Blueprint("opportunities", __name__)
ALLOWED_CATEGORIES = {"technology", "business", "design", "marketing", "data", "other"}


def _required_text(payload: dict, key: str) -> str:
    return str(payload.get(key, "")).strip()


def _validate_payload(payload: dict) -> tuple[dict, str | None]:
    name = _required_text(payload, "name")
    duration = _required_text(payload, "duration")
    start_date = _required_text(payload, "start_date")
    description = _required_text(payload, "description")
    skills = payload.get("skills", [])
    category = _required_text(payload, "category").lower()
    future_opportunities = _required_text(payload, "future_opportunities")
    max_applicants_raw = payload.get("max_applicants", None)

    if not all([name, duration, start_date, description, future_opportunities, category]):
        return {}, "Please fill all required fields"
    if category not in ALLOWED_CATEGORIES:
        return {}, "Please select a valid category"

    if isinstance(skills, list):
        clean_skills = [str(s).strip() for s in skills if str(s).strip()]
    else:
        clean_skills = [s.strip() for s in str(skills).split(",") if s.strip()]

    if not clean_skills:
        return {}, "Skills to gain is required"

    max_applicants = None
    if max_applicants_raw not in (None, ""):
        try:
            max_applicants = int(max_applicants_raw)
            if max_applicants <= 0:
                return {}, "Maximum applicants must be greater than 0"
        except (TypeError, ValueError):
            return {}, "Maximum applicants must be a valid number"

    validated = {
        "name": name,
        "duration": duration,
        "start_date": start_date,
        "description": description,
        "skills": ", ".join(clean_skills),
        "category": category,
        "future_opportunities": future_opportunities,
        "max_applicants": max_applicants,
    }
    return validated, None


@opportunities_bp.get("")
@login_required
def list_opportunities():
    opportunities = (
        Opportunity.query.filter_by(admin_id=current_user.id)
        .order_by(Opportunity.created_at.desc())
        .all()
    )
    return jsonify({"items": [item.to_dict() for item in opportunities]}), 200


@opportunities_bp.post("")
@login_required
def create_opportunity():
    payload = request.get_json(silent=True) or {}
    validated, error = _validate_payload(payload)
    if error:
        return jsonify({"message": error}), 400

    opportunity = Opportunity(admin_id=current_user.id, **validated)
    db.session.add(opportunity)
    db.session.commit()

    return (
        jsonify({"message": "Opportunity created successfully", "item": opportunity.to_dict()}),
        201,
    )


@opportunities_bp.put("/<int:opportunity_id>")
@login_required
def update_opportunity(opportunity_id: int):
    opportunity = Opportunity.query.filter_by(
        id=opportunity_id, admin_id=current_user.id
    ).first()
    if not opportunity:
        return jsonify({"message": "Opportunity not found"}), 404

    payload = request.get_json(silent=True) or {}
    validated, error = _validate_payload(payload)
    if error:
        return jsonify({"message": error}), 400

    for key, value in validated.items():
        setattr(opportunity, key, value)

    db.session.commit()
    return jsonify({"message": "Opportunity updated successfully", "item": opportunity.to_dict()}), 200


@opportunities_bp.delete("/<int:opportunity_id>")
@login_required
def delete_opportunity(opportunity_id: int):
    opportunity = Opportunity.query.filter_by(
        id=opportunity_id, admin_id=current_user.id
    ).first()
    if not opportunity:
        return jsonify({"message": "Opportunity not found"}), 404

    db.session.delete(opportunity)
    db.session.commit()
    return jsonify({"message": "Opportunity deleted successfully"}), 200
