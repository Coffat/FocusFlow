import logging
from datetime import datetime
from email.message import EmailMessage

import aiosmtplib

from src.account.infrastructure.email.template_renderer import (
    RenderedEmail,
    email_template_renderer,
)
from src.shared_kernel.config import get_settings

logger = logging.getLogger("focusflow.email")

_DEV_CONSOLE_ENVIRONMENTS = frozenset({"development", "dev", "local", "test"})


def mask_email(email: str) -> str:
    """Mask recipient email address for safe logging (e.g., u***@domain.com)."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if not local or not domain:
        return "***"
    return f"{local[0]}***@{domain}"


class EmailService:
    """Asynchronous Email Delivery Service supporting SMTP (Mailpit / Gmail) and Console fallback."""

    @staticmethod
    async def _dispatch_rendered_email(
        *,
        to_email: str,
        rendered: RenderedEmail,
        email_kind: str,
        is_sensitive: bool = False,
        raise_on_error: bool = True,
    ) -> None:
        settings = get_settings()

        if settings.email_backend.lower() == "console":
            if settings.environment.lower() in _DEV_CONSOLE_ENVIRONMENTS:
                print("\n" + "=" * 60)
                print(f" [MOCK EMAIL DISPATCH] ({email_kind}) To: {to_email}")
                print(f" Subject: {rendered.subject}")
                print(rendered.text_body)
                print("=" * 60 + "\n")
            elif is_sensitive:
                logger.warning(
                    "Console email backend configured in non-development environment (%s); "
                    "suppressing sensitive %s output for %s",
                    settings.environment,
                    email_kind,
                    mask_email(to_email),
                )
            else:
                logger.info(
                    "Console email backend suppressed non-dev %s email for %s",
                    email_kind,
                    mask_email(to_email),
                )
            return

        msg = EmailMessage()
        msg["From"] = settings.email_from
        msg["To"] = to_email
        msg["Subject"] = rendered.subject
        msg.set_content(rendered.text_body)
        msg.add_alternative(rendered.html_body, subtype="html")

        # Determine start_tls based on port and credentials (Mailpit 1025 has no TLS)
        is_mailpit = settings.email_port in (1025, 25) or settings.email_host in (
            "localhost",
            "127.0.0.1",
            "mailpit",
        )
        use_start_tls = not is_mailpit and bool(settings.email_user)

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.email_host,
                port=settings.email_port,
                username=settings.email_user or None,
                password=settings.email_pass or None,
                start_tls=use_start_tls,
                timeout=12.0,
            )
            logger.info("%s email successfully dispatched to %s", email_kind, mask_email(to_email))
        except Exception as exc:
            logger.error(
                "Failed to send %s email via SMTP to %s: %s",
                email_kind,
                mask_email(to_email),
                str(exc),
            )
            if raise_on_error:
                raise

    @staticmethod
    async def send_otp_email(to_email: str, otp_code: str, purpose: str) -> None:
        """Send verification OTP email via configured backend."""
        settings = get_settings()
        ttl_minutes = max(1, int(getattr(settings, "otp_ttl_seconds", 300)) // 60)
        max_attempts = max(1, int(getattr(settings, "otp_max_attempts", 3)))
        frontend_url = getattr(settings, "frontend_url", None)

        if purpose == "register":
            rendered = email_template_renderer.render_otp_register(
                otp_code=otp_code,
                ttl_minutes=ttl_minutes,
                max_attempts=max_attempts,
                frontend_url=frontend_url,
            )
        else:
            rendered = email_template_renderer.render_otp_reset_password(
                otp_code=otp_code,
                ttl_minutes=ttl_minutes,
                max_attempts=max_attempts,
                frontend_url=frontend_url,
            )

        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="OTP",
            is_sensitive=True,
            raise_on_error=True,
        )

    @staticmethod
    async def send_welcome_email(
        to_email: str,
        full_name: str,
        raise_on_error: bool = False,
    ) -> None:
        """Send welcome email after successful learner registration."""
        settings = get_settings()
        rendered = email_template_renderer.render_welcome(
            full_name=full_name,
            frontend_url=getattr(settings, "frontend_url", None),
        )
        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="Welcome",
            raise_on_error=raise_on_error,
        )

    @staticmethod
    async def send_password_changed_email(
        to_email: str,
        full_name: str | None = None,
        changed_at: datetime | None = None,
        raise_on_error: bool = False,
    ) -> None:
        """Send security confirmation email after password reset/change (FR-AUTH-004)."""
        settings = get_settings()
        rendered = email_template_renderer.render_password_changed(
            email=to_email,
            changed_at=changed_at,
            full_name=full_name,
            frontend_url=getattr(settings, "frontend_url", None),
        )
        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="PasswordChanged",
            raise_on_error=raise_on_error,
        )

    @staticmethod
    async def send_overdue_alert_email(
        to_email: str,
        overdue_task_titles: list[str],
        remaining_reschedule_budget: int,
        raise_on_error: bool = False,
        alert_date: str | None = None,
        full_name: str | None = None,
    ) -> None:
        """Send overdue tasks warning email via configured backend (UC-25, BUSR-23)."""
        settings = get_settings()
        rendered = email_template_renderer.render_overdue_task_alert(
            overdue_task_titles=overdue_task_titles,
            remaining_reschedule_budget=remaining_reschedule_budget,
            alert_date=alert_date,
            full_name=full_name,
            frontend_url=getattr(settings, "frontend_url", None),
        )
        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="OverdueAlert",
            raise_on_error=raise_on_error,
        )

    @staticmethod
    async def send_dormant_roadmap_reminder_email(
        to_email: str,
        roadmap_id: str,
        roadmap_title: str,
        progress_percent: int,
        days_inactive: int,
        full_name: str | None = None,
        raise_on_error: bool = False,
    ) -> None:
        """Send dormant roadmap reminder email (UC-25)."""
        settings = get_settings()
        rendered = email_template_renderer.render_dormant_roadmap_reminder(
            roadmap_id=roadmap_id,
            roadmap_title=roadmap_title,
            progress_percent=progress_percent,
            days_inactive=days_inactive,
            full_name=full_name,
            frontend_url=getattr(settings, "frontend_url", None),
        )
        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="DormantRoadmapReminder",
            raise_on_error=raise_on_error,
        )

    @staticmethod
    async def send_premium_upgraded_email(
        to_email: str,
        plan_code: str,
        amount_vnd: int | None = None,
        transaction_ref: str | None = None,
        premium_expires_at: datetime | str | None = None,
        full_name: str | None = None,
        raise_on_error: bool = False,
    ) -> None:
        """Send Premium upgrade confirmation & receipt email (UC-04)."""
        settings = get_settings()
        rendered = email_template_renderer.render_premium_upgraded(
            plan_code=plan_code,
            amount_vnd=amount_vnd,
            transaction_ref=transaction_ref,
            premium_expires_at=premium_expires_at,
            full_name=full_name,
            frontend_url=getattr(settings, "frontend_url", None),
        )
        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="PremiumUpgraded",
            raise_on_error=raise_on_error,
        )

    @staticmethod
    async def send_premium_downgraded_email(
        to_email: str,
        expired_at: datetime | str | None = None,
        max_active_roadmaps: int = 3,
        full_name: str | None = None,
        raise_on_error: bool = False,
    ) -> None:
        """Send Premium expiry / downgrade to Free notification email (UC-05)."""
        settings = get_settings()
        rendered = email_template_renderer.render_premium_downgraded(
            expired_at=expired_at,
            max_active_roadmaps=max_active_roadmaps,
            full_name=full_name,
            frontend_url=getattr(settings, "frontend_url", None),
        )
        await EmailService._dispatch_rendered_email(
            to_email=to_email,
            rendered=rendered,
            email_kind="PremiumDowngraded",
            raise_on_error=raise_on_error,
        )
