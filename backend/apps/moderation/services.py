"""Abuse report creation and trade-category resolution."""
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User, UserRole
from apps.categories.models import Category
from apps.companies.models import CompanyProfile
from apps.jobs.models import Job
from apps.messaging.models import Message
from apps.profiles.models import CraftsmanProfile
from apps.reviews.models import Review

from .models import AbuseReport, ReportTargetType


def _resolve_target_and_trade(target_type: str, target_id) -> Category | None:
    if target_type == ReportTargetType.CRAFTSMAN:
        obj = CraftsmanProfile.objects.filter(id=target_id).select_related("category").first()
        if not obj:
            raise ValidationError({"target_id": "Reported craftsman profile does not exist."})
        return obj.category
    if target_type == ReportTargetType.JOB:
        obj = Job.objects.filter(id=target_id).select_related("category").first()
        if not obj:
            raise ValidationError({"target_id": "Reported job does not exist."})
        return obj.category
    if target_type == ReportTargetType.REVIEW:
        obj = Review.objects.filter(id=target_id).select_related("craftsman__category").first()
        if not obj:
            raise ValidationError({"target_id": "Reported review does not exist."})
        return obj.craftsman.category
    if target_type == ReportTargetType.COMPANY:
        if not CompanyProfile.objects.filter(id=target_id).exists():
            raise ValidationError({"target_id": "Reported company profile does not exist."})
        return None
    if target_type == ReportTargetType.USER:
        u = User.objects.filter(id=target_id).first()
        if not u:
            raise ValidationError({"target_id": "Reported user does not exist."})
        if u.role == UserRole.CRAFTSMAN and hasattr(u, "craftsman_profile"):
            return u.craftsman_profile.category
        return None
    if target_type == ReportTargetType.MESSAGE:
        msg = Message.objects.filter(id=target_id).select_related("conversation__job__category").first()
        if not msg:
            raise ValidationError({"target_id": "Reported message does not exist."})
        if msg.conversation.job:
            return msg.conversation.job.category
        return None
    raise ValidationError({"target_type": "Invalid target type."})


def create_abuse_report(*, reporter: User, data: dict) -> AbuseReport:
    trade_category = _resolve_target_and_trade(data["target_type"], data["target_id"])
    return AbuseReport.objects.create(
        reporter=reporter,
        target_type=data["target_type"],
        target_id=data["target_id"],
        trade_category=trade_category,
        reason=data["reason"].strip(),
        description=(data.get("description") or "").strip(),
        evidence=data.get("evidence"),
    )
