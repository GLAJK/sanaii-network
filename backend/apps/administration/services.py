"""Administration services: dashboards, application/company approvals, moderation, categories, sub-admins, audit."""
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.models import AdminProfile, SubAdminScope, User, UserRole
from apps.bookings.models import Booking, BookingStatus
from apps.categories.models import Category, Subcategory
from apps.common.exceptions import InvalidStateTransitionError
from apps.common.permissions import get_sub_admin_category_id
from apps.common.validators import normalize_egyptian_phone
from apps.companies.models import CompanyProfile
from apps.jobs.models import Job, JobStatus
from apps.moderation.models import AbuseReport, ReportStatus
from apps.notifications.models import NotificationEventType
from apps.notifications.services import create_notification
from apps.profiles.models import CraftsmanProfile
from apps.reviews.models import Review, ReviewModerationStatus
from apps.reviews.services import recalculate_craftsman_rating
from apps.verification.models import ApplicationStatus, CompanyVerification, CraftsmanApplication

from .models import AuditLog


def record_audit_log(
    *,
    actor: User | None,
    action: str,
    target_type: str,
    target_id,
    trade_category: Category | None = None,
    metadata: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        trade_category=trade_category,
        metadata=metadata or {},
        ip_address=ip_address,
    )


def get_client_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def get_dashboard_stats(user: User) -> dict:
    if user.role == UserRole.MAIN_ADMIN:
        return {
            "scope": "platform",
            "users": {
                "total": User.objects.count(),
                "customers": User.objects.filter(role=UserRole.CUSTOMER).count(),
                "craftsmen": User.objects.filter(role=UserRole.CRAFTSMAN).count(),
                "companies": User.objects.filter(role=UserRole.COMPANY).count(),
                "sub_admins": User.objects.filter(role=UserRole.SUB_ADMIN).count(),
                "suspended": User.objects.filter(is_suspended=True).count(),
            },
            "verification": {
                "verified_craftsmen": CraftsmanProfile.objects.filter(is_verified=True).count(),
                "verified_companies": CompanyProfile.objects.filter(is_verified=True).count(),
                "pending_craftsman_applications": CraftsmanApplication.objects.filter(
                    status__in=[
                        ApplicationStatus.SUBMITTED,
                        ApplicationStatus.UNDER_REVIEW,
                        ApplicationStatus.NEEDS_MORE_DOCUMENTS,
                    ]
                ).count(),
                "pending_company_verifications": CompanyVerification.objects.filter(
                    status__in=[
                        ApplicationStatus.SUBMITTED,
                        ApplicationStatus.UNDER_REVIEW,
                        ApplicationStatus.NEEDS_MORE_DOCUMENTS,
                    ]
                ).count(),
            },
            "marketplace": {
                "active_jobs": Job.objects.filter(
                    status__in=[JobStatus.OPEN, JobStatus.MATCHING, JobStatus.IN_PROGRESS]
                ).count(),
                "completed_bookings": Booking.objects.filter(status=BookingStatus.COMPLETED).count(),
            },
            "moderation": {
                "published_reviews": Review.objects.filter(moderation_status=ReviewModerationStatus.PUBLISHED).count(),
                "pending_reviews": Review.objects.filter(
                    moderation_status__in=[ReviewModerationStatus.PENDING_MODERATION, ReviewModerationStatus.HIDDEN]
                ).count(),
                "open_reports": AbuseReport.objects.filter(
                    status__in=[ReportStatus.OPEN, ReportStatus.UNDER_REVIEW]
                ).count(),
            },
        }

    # Sub-Admin: strictly trade-scoped
    cat_id = get_sub_admin_category_id(user)
    if not cat_id:
        raise PermissionDenied("Sub-Admin has no assigned trade category.")
    cat = user.sub_admin_scope.category
    return {
        "scope": "trade",
        "trade_category": {"id": str(cat.id), "slug": cat.slug, "name_ar": cat.name_ar},
        "craftsmen": {
            "total": CraftsmanProfile.objects.filter(category_id=cat_id).count(),
            "verified": CraftsmanProfile.objects.filter(category_id=cat_id, is_verified=True).count(),
        },
        "verification": {
            "pending_applications": CraftsmanApplication.objects.filter(
                category_id=cat_id,
                status__in=[
                    ApplicationStatus.SUBMITTED,
                    ApplicationStatus.UNDER_REVIEW,
                    ApplicationStatus.NEEDS_MORE_DOCUMENTS,
                ],
            ).count(),
            "approved_applications": CraftsmanApplication.objects.filter(
                category_id=cat_id, status=ApplicationStatus.APPROVED
            ).count(),
            "rejected_applications": CraftsmanApplication.objects.filter(
                category_id=cat_id, status=ApplicationStatus.REJECTED
            ).count(),
        },
        "marketplace": {
            "active_jobs": Job.objects.filter(
                category_id=cat_id,
                status__in=[JobStatus.OPEN, JobStatus.MATCHING, JobStatus.IN_PROGRESS],
            ).count(),
            "completed_bookings": Booking.objects.filter(
                job__category_id=cat_id, status=BookingStatus.COMPLETED
            ).count(),
        },
        "moderation": {
            "pending_reviews": Review.objects.filter(
                craftsman__category_id=cat_id,
                moderation_status__in=[ReviewModerationStatus.PENDING_MODERATION, ReviewModerationStatus.HIDDEN],
            ).count(),
            "open_reports": AbuseReport.objects.filter(
                trade_category_id=cat_id,
                status__in=[ReportStatus.OPEN, ReportStatus.UNDER_REVIEW],
            ).count(),
        },
    }


def _assert_application_admin_scope(actor: User, app: CraftsmanApplication) -> None:
    if actor.role == UserRole.MAIN_ADMIN:
        return
    if actor.role == UserRole.SUB_ADMIN:
        if app.category_id != get_sub_admin_category_id(actor):
            raise PermissionDenied("Sub-Admins can only manage applications for their assigned trade.")
        return
    raise PermissionDenied("Administrative privileges required.")


@transaction.atomic
def decide_craftsman_application(
    *,
    application: CraftsmanApplication,
    actor: User,
    decision: str,
    notes: str = "",
    ip_address: str | None = None,
) -> CraftsmanApplication:
    application = CraftsmanApplication.objects.select_for_update().select_related("craftsman", "craftsman__user", "category").get(
        pk=application.pk
    )
    _assert_application_admin_scope(actor, application)

    if application.status in (ApplicationStatus.APPROVED, ApplicationStatus.REJECTED):
        raise InvalidStateTransitionError(f"Application is already '{application.status}'.")

    now = timezone.now()
    application.reviewed_by = actor
    application.admin_notes = notes
    application.decision_at = now

    if decision == "approve":
        application.status = ApplicationStatus.APPROVED
        craftsman = application.craftsman
        craftsman.is_verified = True
        craftsman.verified_at = now
        craftsman.category = application.category
        if application.subcategory_id:
            craftsman.subcategory = application.subcategory
        craftsman.save(update_fields=["is_verified", "verified_at", "category", "subcategory", "updated_at"])
        msg_body = "Congratulations! Your craftsman verification application has been approved."
    elif decision == "reject":
        application.status = ApplicationStatus.REJECTED
        msg_body = f"Your verification application was rejected. {notes}".strip()
    elif decision == "request_documents":
        application.status = ApplicationStatus.NEEDS_MORE_DOCUMENTS
        msg_body = f"Additional documents are required for your application. {notes}".strip()
    else:
        raise ValidationError({"decision": "Invalid decision."})

    application.save()

    record_audit_log(
        actor=actor,
        action=f"craftsman_application_{decision}",
        target_type="craftsman_application",
        target_id=application.id,
        trade_category=application.category,
        metadata={"status": application.status, "ai_trust_score": application.ai_trust_score},
        ip_address=ip_address,
    )
    create_notification(
        recipient=application.craftsman.user,
        event_type=NotificationEventType.APPLICATION_STATUS,
        title="Verification application updated",
        body=msg_body,
        payload={"application_id": str(application.id), "status": application.status},
    )
    return application


@transaction.atomic
def decide_company_verification(
    *,
    verification: CompanyVerification,
    actor: User,
    decision: str,
    notes: str = "",
    ip_address: str | None = None,
) -> CompanyVerification:
    if actor.role != UserRole.MAIN_ADMIN:
        raise PermissionDenied("Only the Main Admin can decide company verification requests.")
    verification = CompanyVerification.objects.select_for_update().select_related("company", "company__user").get(
        pk=verification.pk
    )
    if verification.status in (ApplicationStatus.APPROVED, ApplicationStatus.REJECTED):
        raise InvalidStateTransitionError(f"Company verification is already '{verification.status}'.")

    now = timezone.now()
    verification.reviewed_by = actor
    verification.admin_notes = notes
    verification.decision_at = now

    if decision == "approve":
        verification.status = ApplicationStatus.APPROVED
        company = verification.company
        company.is_verified = True
        company.verified_at = now
        company.save(update_fields=["is_verified", "verified_at", "updated_at"])
        msg_body = "Your company verification has been approved."
    elif decision == "reject":
        verification.status = ApplicationStatus.REJECTED
        msg_body = f"Your company verification was rejected. {notes}".strip()
    elif decision == "request_documents":
        verification.status = ApplicationStatus.NEEDS_MORE_DOCUMENTS
        msg_body = f"Additional business documents are required. {notes}".strip()
    else:
        raise ValidationError({"decision": "Invalid decision."})

    verification.save()

    record_audit_log(
        actor=actor,
        action=f"company_verification_{decision}",
        target_type="company_verification",
        target_id=verification.id,
        metadata={"status": verification.status, "company_id": str(verification.company_id)},
        ip_address=ip_address,
    )
    create_notification(
        recipient=verification.company.user,
        event_type=NotificationEventType.APPLICATION_STATUS,
        title="Company verification updated",
        body=msg_body,
        payload={"verification_id": str(verification.id), "status": verification.status},
    )
    return verification


@transaction.atomic
def resolve_abuse_report(
    *,
    report: AbuseReport,
    actor: User,
    status_choice: str,
    resolution_note: str = "",
    ip_address: str | None = None,
) -> AbuseReport:
    if actor.role == UserRole.SUB_ADMIN:
        if report.trade_category_id != get_sub_admin_category_id(actor):
            raise PermissionDenied("Sub-Admins can only resolve reports in their assigned trade.")
    elif actor.role != UserRole.MAIN_ADMIN:
        raise PermissionDenied("Administrative privileges required.")

    if status_choice not in (ReportStatus.RESOLVED, ReportStatus.DISMISSED, ReportStatus.UNDER_REVIEW):
        raise ValidationError({"status": "Invalid report resolution status."})

    report.status = status_choice
    report.resolution_note = resolution_note
    if status_choice in (ReportStatus.RESOLVED, ReportStatus.DISMISSED):
        report.resolved_by = actor
        report.resolved_at = timezone.now()
    report.save()

    record_audit_log(
        actor=actor,
        action=f"abuse_report_{status_choice}",
        target_type="abuse_report",
        target_id=report.id,
        trade_category=report.trade_category,
        metadata={"target_type": report.target_type, "target_id": str(report.target_id)},
        ip_address=ip_address,
    )
    return report


@transaction.atomic
def moderate_review(
    *,
    review: Review,
    actor: User,
    action: str,
    note: str = "",
    ip_address: str | None = None,
) -> Review:
    if actor.role == UserRole.SUB_ADMIN:
        if review.craftsman.category_id != get_sub_admin_category_id(actor):
            raise PermissionDenied("Sub-Admins can only moderate reviews in their assigned trade.")
    elif actor.role != UserRole.MAIN_ADMIN:
        raise PermissionDenied("Administrative privileges required.")

    mapping = {
        "publish": ReviewModerationStatus.PUBLISHED,
        "hide": ReviewModerationStatus.HIDDEN,
        "reject": ReviewModerationStatus.REJECTED,
    }
    if action not in mapping:
        raise ValidationError({"action": "Action must be one of: publish, hide, reject."})

    review.moderation_status = mapping[action]
    review.moderated_by = actor
    review.moderated_at = timezone.now()
    review.moderation_note = note
    review.save()

    recalculate_craftsman_rating(review.craftsman)

    record_audit_log(
        actor=actor,
        action=f"review_moderate_{action}",
        target_type="review",
        target_id=review.id,
        trade_category=review.craftsman.category,
        metadata={"moderation_status": review.moderation_status},
        ip_address=ip_address,
    )
    return review


@transaction.atomic
def create_sub_admin(
    *,
    actor: User,
    email: str,
    password: str,
    full_name: str,
    category_slug: str,
    phone: str | None = None,
    ip_address: str | None = None,
) -> User:
    if actor.role != UserRole.MAIN_ADMIN:
        raise PermissionDenied("Only the Main Admin can create Sub-Admin accounts.")
    category = Category.objects.filter(slug=category_slug).first()
    if not category:
        raise ValidationError({"category_slug": f"Unknown category '{category_slug}'."})

    email_norm = email.strip().lower()
    if User.objects.filter(email__iexact=email_norm).exists():
        raise ValidationError({"email": "An account with this email already exists."})
    phone_norm = normalize_egyptian_phone(phone) if phone else None
    validate_password(password)

    user = User.objects.create_user(
        email=email_norm,
        password=password,
        role=UserRole.SUB_ADMIN,
        phone=phone_norm,
    )
    AdminProfile.objects.create(user=user, full_name=full_name.strip())
    SubAdminScope.objects.create(user=user, category=category, assigned_by=actor)

    record_audit_log(
        actor=actor,
        action="sub_admin_created",
        target_type="user",
        target_id=user.id,
        trade_category=category,
        metadata={"email": email_norm, "category": category.slug},
        ip_address=ip_address,
    )
    return user


@transaction.atomic
def set_user_suspension(
    *,
    actor: User,
    target_user: User,
    suspend: bool,
    reason: str = "",
    ip_address: str | None = None,
) -> User:
    if actor.role != UserRole.MAIN_ADMIN:
        raise PermissionDenied("Only the Main Admin can activate or suspend user accounts.")
    if target_user.id == actor.id and suspend:
        raise ValidationError({"user": "You cannot suspend your own account."})

    target_user.is_suspended = suspend
    target_user.suspension_reason = reason if suspend else ""
    target_user.suspended_at = timezone.now() if suspend else None
    target_user.is_active = not suspend if not suspend else target_user.is_active
    target_user.save(update_fields=["is_suspended", "suspension_reason", "suspended_at", "is_active", "updated_at"])

    if suspend:
        # Immediately revoke all outstanding refresh tokens for the suspended user
        for tok in OutstandingToken.objects.filter(user=target_user):
            BlacklistedToken.objects.get_or_create(token=tok)

    record_audit_log(
        actor=actor,
        action="user_suspended" if suspend else "user_activated",
        target_type="user",
        target_id=target_user.id,
        metadata={"reason": reason},
        ip_address=ip_address,
    )
    return target_user
