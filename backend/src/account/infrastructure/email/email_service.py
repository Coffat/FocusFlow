import logging
from email.message import EmailMessage
from typing import Any

import aiosmtplib

from src.account.infrastructure.email.email_templates import (
    DEFAULT_FRONTEND_URL,
    RenderedEmail,
    render_otp_email,
    render_overdue_alert_email,
    render_password_changed_email,
    render_payment_failed_email,
    render_payment_success_email,
    render_subscription_downgraded_email,
    render_welcome_email,
)
from src.shared_kernel.config import get_settings

logger = logging.getLogger("focusflow.email")


def mask_email(email: str) -> str:
    """Mask recipient email address for safe logging (e.g., u***@domain.com)."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if not local or not domain:
        return "***"
    return f"{local[0]}***@{domain}"


def _resolve_frontend_url(settings: Any) -> str:
    raw = getattr(settings, "frontend_url", DEFAULT_FRONTEND_URL)
    return str(raw) if raw else DEFAULT_FRONTEND_URL


class EmailService:
    """Asynchronous Email Delivery Service via SMTP (Mailpit / Gmail / production SMTP)."""

    @staticmethod
    async def _send_rendered_email(
        to_email: str,
        rendered: RenderedEmail,
        *,
        log_label: str,
        raise_on_error: bool,
        settings: Any | None = None,
    ) -> None:
        cfg = settings if settings is not None else get_settings()

        msg = EmailMessage()
        msg["From"] = cfg.email_from
        msg["To"] = to_email
        msg["Subject"] = rendered.subject
        msg.set_content(rendered.plain_text)
        msg.add_alternative(rendered.html, subtype="html")

        # Determine start_tls based on port and credentials (Mailpit 1025 has no TLS)
        is_mailpit = cfg.email_port in (1025, 25) or cfg.email_host in (
            "localhost",
            "127.0.0.1",
            "mailpit",
        )
        use_start_tls = not is_mailpit and bool(cfg.email_user)

        try:
            await aiosmtplib.send(
                msg,
                hostname=cfg.email_host,
                port=cfg.email_port,
                username=cfg.email_user or None,
                password=cfg.email_pass or None,
                start_tls=use_start_tls,
                timeout=12.0,
            )
            logger.info("%s successfully dispatched to %s", log_label, mask_email(to_email))
        except Exception as exc:
            logger.error(
                "Failed to send %s via SMTP to %s: %s",
                log_label,
                mask_email(to_email),
                str(exc),
            )
            if raise_on_error:
                raise

    @staticmethod
    async def send_otp_email(to_email: str, otp_code: str, purpose: str) -> None:
        """Send verification OTP email via SMTP."""
        settings = get_settings()
        rendered = render_otp_email(
            otp_code=otp_code,
            purpose=purpose,
            ttl_minutes=max(1, settings.otp_ttl_seconds // 60),
            max_attempts=settings.otp_max_attempts,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="OTP email",
            raise_on_error=True,
            settings=settings,
        )

    @staticmethod
    async def send_overdue_alert_email(
        to_email: str,
        overdue_task_titles: list[str],
        remaining_reschedule_budget: int,
        raise_on_error: bool = False,
    ) -> None:
        """Send overdue tasks warning email via SMTP (UC-25, BUSR-23)."""
        settings = get_settings()
        rendered = render_overdue_alert_email(
            overdue_task_titles=overdue_task_titles,
            remaining_reschedule_budget=remaining_reschedule_budget,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="Overdue alert email",
            raise_on_error=raise_on_error,
            settings=settings,
        )

    @staticmethod
    async def send_welcome_email(
        to_email: str,
        full_name: str,
        raise_on_error: bool = False,
    ) -> None:
        """Send branded welcome email to a newly registered learner."""
        settings = get_settings()
        rendered = render_welcome_email(
            full_name=full_name,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="Welcome email",
            raise_on_error=raise_on_error,
            settings=settings,
        )

    @staticmethod
    async def send_password_changed_email(
        to_email: str,
        full_name: str,
        changed_at_display: str,
        raise_on_error: bool = False,
    ) -> None:
        """Send security confirmation email after password change or reset."""
        settings = get_settings()
        rendered = render_password_changed_email(
            full_name=full_name,
            changed_at_display=changed_at_display,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="Password changed email",
            raise_on_error=raise_on_error,
            settings=settings,
        )

    @staticmethod
    async def send_payment_success_email(
        to_email: str,
        full_name: str,
        plan_label: str,
        amount_vnd: int,
        transaction_ref: str,
        expires_at_display: str,
        raise_on_error: bool = False,
    ) -> None:
        """Send Premium payment receipt and activation email."""
        settings = get_settings()
        rendered = render_payment_success_email(
            full_name=full_name,
            plan_label=plan_label,
            amount_vnd=amount_vnd,
            transaction_ref=transaction_ref,
            expires_at_display=expires_at_display,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="Payment success email",
            raise_on_error=raise_on_error,
            settings=settings,
        )

    @staticmethod
    async def send_payment_failed_email(
        to_email: str,
        full_name: str,
        plan_label: str,
        amount_vnd: int,
        transaction_ref: str,
        failure_reason: str | None,
        status_label: str,
        raise_on_error: bool = False,
    ) -> None:
        """Send notification email for failed, cancelled, or expired payment transactions."""
        settings = get_settings()
        rendered = render_payment_failed_email(
            full_name=full_name,
            plan_label=plan_label,
            amount_vnd=amount_vnd,
            transaction_ref=transaction_ref,
            failure_reason=failure_reason,
            status_label=status_label,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="Payment failed email",
            raise_on_error=raise_on_error,
            settings=settings,
        )

    @staticmethod
    async def send_subscription_downgraded_email(
        to_email: str,
        full_name: str,
        expired_at_display: str,
        max_active_roadmaps: int = 3,
        raise_on_error: bool = False,
    ) -> None:
        """Send notification email when an expired Premium subscription reverts to Free."""
        settings = get_settings()
        rendered = render_subscription_downgraded_email(
            full_name=full_name,
            expired_at_display=expired_at_display,
            max_active_roadmaps=max_active_roadmaps,
            frontend_url=_resolve_frontend_url(settings),
        )
        await EmailService._send_rendered_email(
            to_email,
            rendered,
            log_label="Subscription downgraded email",
            raise_on_error=raise_on_error,
            settings=settings,
        )
