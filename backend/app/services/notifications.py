from __future__ import annotations

import smtplib
from email.message import EmailMessage

from sqlmodel import Session, select

from ..core.config import settings
from ..models import CaseNotificationSubscription, NotificationDelivery


def _smtp_send(to_email: str, subject: str, message: str) -> tuple[bool, str | None]:
    email = EmailMessage()
    email["From"] = settings.email_from_address
    email["To"] = to_email
    email["Subject"] = subject
    email.set_content(message)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username and settings.smtp_password:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(email)
        return True, None
    except Exception as exc:
        return False, str(exc)


send_email_dispatch = _smtp_send


def notify_case_subscribers(
    session: Session,
    *,
    case_ref: str,
    event_type: str,
    subject: str,
    message: str,
    request_id: str | None = None,
) -> int:
    subscriptions = session.exec(
        select(CaseNotificationSubscription)
        .where(CaseNotificationSubscription.case_ref == case_ref)
        .where(CaseNotificationSubscription.is_active == True)
    ).all()
    if not subscriptions:
        return 0

    sent_count = 0
    for sub in subscriptions:
        delivery_status = "skipped"
        error_detail = None
        if settings.email_notifications_enabled:
            ok, error_detail = send_email_dispatch(sub.email, subject, message)
            delivery_status = "sent" if ok else "failed"
            if ok:
                sent_count += 1

        session.add(
            NotificationDelivery(
                case_ref=case_ref,
                subscription_email=sub.email,
                event_type=event_type,
                subject=subject,
                message=message,
                status=delivery_status,
                error_detail=error_detail,
                request_id=request_id,
            )
        )

    session.flush()
    return sent_count
