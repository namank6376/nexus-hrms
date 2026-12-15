import uuid
from typing import List

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.account_access import AccountAccessRequest
from app.models.auth import User
from app.models.mixins import utc_now
from app.models.organization import Organization
from app.schemas.account_access import (
    AccountAccessProvision,
    AccountAccessRequestCreate,
    AccountAccessRequestOut,
)
from app.schemas.user import UserCreate, UserOut
from app.services import user_service
from app.services.audit_service import record_audit_log


def submit_account_access_request(
    db: Session, *, payload: AccountAccessRequestCreate
) -> AccountAccessRequest:
    organization_code = payload.organization_code.strip().upper()
    organization = db.scalar(
        select(Organization).where(
            Organization.code == organization_code,
            Organization.is_deleted.is_(False),
        )
    )
    if not organization:
        raise ValidationAppError("Organization code was not recognized.")
    if organization.status != "active":
        raise ValidationAppError("Account requests are not currently accepted for this organization.")

    email = payload.email.strip().lower()
    existing_user = db.scalar(select(User.id).where(User.email == email))
    existing_request = db.scalar(
        select(AccountAccessRequest.id).where(
            AccountAccessRequest.organization_id == organization.id,
            AccountAccessRequest.email == email,
            AccountAccessRequest.status == "pending",
        )
    )
    if existing_user or existing_request:
        raise ConflictError("An account access request cannot be created for this email address.")

    account_request = AccountAccessRequest(
        organization_id=organization.id,
        email=email,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        phone_number=payload.phone_number.strip() if payload.phone_number else None,
        message=payload.message.strip() if payload.message else None,
    )
    db.add(account_request)
    db.commit()
    db.refresh(account_request)
    return account_request


def list_account_access_requests(
    db: Session, *, organization_id: uuid.UUID, status: str = "pending"
) -> List[AccountAccessRequestOut]:
    requests = db.scalars(
        select(AccountAccessRequest)
        .where(
            AccountAccessRequest.organization_id == organization_id,
            AccountAccessRequest.status == status,
        )
        .order_by(desc(AccountAccessRequest.created_at))
    ).all()
    return [AccountAccessRequestOut.model_validate(item) for item in requests]


def provision_account_access_request(
    db: Session,
    *,
    organization_id: uuid.UUID,
    request_id: uuid.UUID,
    payload: AccountAccessProvision,
    actor: User,
    audit_request_id: str | None = None,
    ip_address: str | None = None,
) -> UserOut:
    account_request = _get_pending_request(
        db, organization_id=organization_id, request_id=request_id
    )
    user_payload = UserCreate(
        email=account_request.email,
        employee_code=payload.employee_code,
        phone_number=account_request.phone_number,
        first_name=account_request.first_name,
        last_name=account_request.last_name,
        password=payload.initial_password,
        must_change_password=True,
    )
    created_user = user_service.create_user(
        db,
        organization_id=organization_id,
        payload=user_payload,
        actor=actor,
        request_id=audit_request_id,
        ip_address=ip_address,
        commit=False,
    )

    account_request.status = "approved"
    account_request.reviewed_by_user_id = actor.id
    account_request.reviewed_at = utc_now()
    account_request.review_note = None
    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=audit_request_id,
        event_type="ACCOUNT_ACCESS_REQUEST_APPROVED",
        module="settings",
        resource_type="account_access_request",
        resource_id=str(account_request.id),
        action="approve",
        ip_address=ip_address,
        after_state={"email": account_request.email, "user_id": str(created_user.id)},
    )
    db.commit()
    return created_user


def reject_account_access_request(
    db: Session,
    *,
    organization_id: uuid.UUID,
    request_id: uuid.UUID,
    review_note: str | None,
    actor: User,
    audit_request_id: str | None = None,
    ip_address: str | None = None,
) -> AccountAccessRequestOut:
    account_request = _get_pending_request(
        db, organization_id=organization_id, request_id=request_id
    )
    account_request.status = "rejected"
    account_request.reviewed_by_user_id = actor.id
    account_request.reviewed_at = utc_now()
    account_request.review_note = review_note.strip() if review_note else None
    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=audit_request_id,
        event_type="ACCOUNT_ACCESS_REQUEST_REJECTED",
        module="settings",
        resource_type="account_access_request",
        resource_id=str(account_request.id),
        action="reject",
        ip_address=ip_address,
        after_state={"email": account_request.email, "review_note": account_request.review_note},
    )
    db.commit()
    db.refresh(account_request)
    return AccountAccessRequestOut.model_validate(account_request)


def _get_pending_request(
    db: Session, *, organization_id: uuid.UUID, request_id: uuid.UUID
) -> AccountAccessRequest:
    account_request = db.scalar(
        select(AccountAccessRequest).where(
            AccountAccessRequest.id == request_id,
            AccountAccessRequest.organization_id == organization_id,
        )
    )
    if not account_request:
        raise NotFoundError("Account access request not found.")
    if account_request.status != "pending":
        raise ConflictError("This account access request has already been reviewed.")
    return account_request
