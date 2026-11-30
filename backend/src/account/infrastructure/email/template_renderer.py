from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.shared_kernel.config import get_settings

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
_ICT_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_DEFAULT_FRONTEND_URL = "http://localhost:3000"


@dataclass(frozen=True, slots=True)
class RenderedEmail:
    """Rendered transactional email payload containing subject, HTML, and plain-text bodies."""

    subject: str
    html_body: str
    text_body: str


def format_otp_code(otp_code: str) -> str:
    """Format a 6-digit OTP as 'XXX XXX' for calm scannability while preserving other lengths."""
    cleaned = "".join(ch for ch in (otp_code or "").strip() if not ch.isspace())
    if len(cleaned) == 6:
        return f"{cleaned[:3]} {cleaned[3:]}"
    return cleaned


def format_vnd(amount_vnd: int | None) -> str:
    """Format an integer VND amount with dot thousands separators (e.g. '99.000 ₫')."""
    if amount_vnd is None:
        return "—"
    return f"{int(amount_vnd):,}".replace(",", ".") + " ₫"


def format_ict_datetime(dt: datetime | None) -> str:
    """Format a datetime in Vietnam time (Asia/Ho_Chi_Minh, ICT)."""
    effective = dt or datetime.now(UTC)
    if effective.tzinfo is None:
        effective = effective.replace(tzinfo=UTC)
    local_dt = effective.astimezone(_ICT_TZ)
    return local_dt.strftime("%H:%M · %d/%m/%Y (ICT)")


def format_date_vn(value: date | datetime | str | None) -> str:
    """Format a date/datetime/ISO string as DD/MM/YYYY."""
    if value is None:
        return "—"
    if isinstance(value, datetime):
        effective = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return effective.astimezone(_ICT_TZ).strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    raw = str(value).strip()
    if not raw:
        return "—"
    try:
        parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed_dt.tzinfo is not None:
            parsed_dt = parsed_dt.astimezone(_ICT_TZ)
        return parsed_dt.strftime("%d/%m/%Y")
    except ValueError:
        try:
            parsed_date = date.fromisoformat(raw[:10])
            return parsed_date.strftime("%d/%m/%Y")
        except ValueError:
            return raw


def _resolve_frontend_url(override: str | None = None) -> str:
    if override and override.strip():
        return override.strip().rstrip("/")
    try:
        configured = getattr(get_settings(), "frontend_url", "") or ""
    except Exception:
        configured = ""
    cleaned = configured.strip().rstrip("/")
    return cleaned or _DEFAULT_FRONTEND_URL


class EmailTemplateRenderer:
    """Jinja2 renderer for FocusFlow's Quiet Luxury / Editorial transactional emails."""

    def __init__(self, templates_dir: Path | None = None) -> None:
        loader_dir = templates_dir or _TEMPLATES_DIR
        self._env = Environment(
            loader=FileSystemLoader(str(loader_dir)),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def _base_context(self, frontend_url: str | None = None) -> dict[str, Any]:
        base_url = _resolve_frontend_url(frontend_url)
        return {
            "frontend_url": base_url,
            "settings_url": f"{base_url}/settings",
            "support_url": f"{base_url}/settings",
            "year": 2026,
        }

    def render(
        self,
        template_name: str,
        *,
        subject: str,
        context: dict[str, Any],
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        merged_context = {
            **self._base_context(frontend_url),
            **context,
            "subject": subject,
        }
        html_body = self._env.get_template(f"{template_name}.html").render(**merged_context)
        text_body = self._env.get_template(f"{template_name}.txt").render(**merged_context).strip()
        return RenderedEmail(subject=subject, html_body=html_body, text_body=text_body)

    def render_welcome(
        self,
        *,
        full_name: str,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        base_url = _resolve_frontend_url(frontend_url)
        display_name = (full_name or "").strip() or "bạn"
        return self.render(
            "welcome",
            subject="Chào mừng bạn đến với FocusFlow",
            context={
                "full_name": display_name,
                "cta_url": f"{base_url}/roadmaps",
            },
            frontend_url=base_url,
        )

    def render_otp_register(
        self,
        *,
        otp_code: str,
        ttl_minutes: int = 10,
        max_attempts: int = 3,
        full_name: str | None = None,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        return self.render(
            "otp_register",
            subject="FocusFlow — Mã xác thực đăng ký tài khoản",
            context={
                "full_name": (full_name or "").strip() or None,
                "otp_code": otp_code,
                "formatted_otp": format_otp_code(otp_code),
                "ttl_minutes": max(1, int(ttl_minutes)),
                "max_attempts": max(1, int(max_attempts)),
            },
            frontend_url=frontend_url,
        )

    def render_otp_reset_password(
        self,
        *,
        otp_code: str,
        ttl_minutes: int = 10,
        max_attempts: int = 3,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        return self.render(
            "otp_reset_password",
            subject="FocusFlow — Mã xác thực đặt lại mật khẩu",
            context={
                "otp_code": otp_code,
                "formatted_otp": format_otp_code(otp_code),
                "ttl_minutes": max(1, int(ttl_minutes)),
                "max_attempts": max(1, int(max_attempts)),
            },
            frontend_url=frontend_url,
        )

    def render_password_changed(
        self,
        *,
        email: str,
        changed_at: datetime | None = None,
        full_name: str | None = None,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        base_url = _resolve_frontend_url(frontend_url)
        return self.render(
            "password_changed",
            subject="FocusFlow — Mật khẩu của bạn vừa được thay đổi",
            context={
                "email": email,
                "full_name": (full_name or "").strip() or None,
                "changed_at_label": format_ict_datetime(changed_at),
                "cta_url": f"{base_url}/settings",
            },
            frontend_url=base_url,
        )

    def render_overdue_task_alert(
        self,
        *,
        overdue_task_titles: list[str],
        remaining_reschedule_budget: int,
        alert_date: str | date | datetime | None = None,
        full_name: str | None = None,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        base_url = _resolve_frontend_url(frontend_url)
        header_date = (
            format_date_vn(alert_date)
            if alert_date is not None and str(alert_date).strip()
            else format_date_vn(datetime.now(UTC))
        )
        return self.render(
            "overdue_task_alert",
            subject="FocusFlow — Cảnh báo nhiệm vụ học tập quá hạn",
            context={
                "full_name": (full_name or "").strip() or None,
                "header_right_label": header_date,
                "overdue_task_titles": list(overdue_task_titles),
                "overdue_count": len(overdue_task_titles),
                "remaining_reschedule_budget": max(0, int(remaining_reschedule_budget)),
                "cta_url": f"{base_url}/dashboard",
            },
            frontend_url=base_url,
        )

    def render_dormant_roadmap_reminder(
        self,
        *,
        roadmap_id: str,
        roadmap_title: str,
        progress_percent: int,
        days_inactive: int,
        full_name: str | None = None,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        base_url = _resolve_frontend_url(frontend_url)
        clamped_progress = max(0, min(100, int(progress_percent)))
        safe_days = max(1, int(days_inactive))
        return self.render(
            "dormant_roadmap_reminder",
            subject=f"FocusFlow — Lộ trình “{roadmap_title}” đang chờ bạn quay lại",
            context={
                "full_name": (full_name or "").strip() or None,
                "roadmap_id": roadmap_id,
                "roadmap_title": roadmap_title,
                "progress_percent": clamped_progress,
                "days_inactive": safe_days,
                "cta_url": f"{base_url}/roadmaps/{roadmap_id}",
            },
            frontend_url=base_url,
        )

    def render_premium_upgraded(
        self,
        *,
        plan_code: str,
        amount_vnd: int | None = None,
        transaction_ref: str | None = None,
        premium_expires_at: datetime | str | None = None,
        full_name: str | None = None,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        base_url = _resolve_frontend_url(frontend_url)
        plan_label = (
            "Premium Hàng Năm"
            if (plan_code or "").upper() == "PREMIUM_YEARLY"
            else "Premium Hàng Tháng"
        )
        return self.render(
            "premium_upgraded",
            subject="FocusFlow — Xác nhận nâng cấp gói Premium",
            context={
                "full_name": (full_name or "").strip() or None,
                "plan_label": plan_label,
                "amount_label": format_vnd(amount_vnd),
                "transaction_ref": (transaction_ref or "").strip() or "—",
                "expires_at_label": format_date_vn(premium_expires_at),
                "cta_url": f"{base_url}/dashboard",
            },
            frontend_url=base_url,
        )

    def render_premium_downgraded(
        self,
        *,
        expired_at: datetime | str | None = None,
        max_active_roadmaps: int = 3,
        full_name: str | None = None,
        frontend_url: str | None = None,
    ) -> RenderedEmail:
        base_url = _resolve_frontend_url(frontend_url)
        return self.render(
            "premium_downgraded",
            subject="FocusFlow — Thông báo gói Premium đã hết hạn",
            context={
                "full_name": (full_name or "").strip() or None,
                "expired_at_label": format_date_vn(expired_at),
                "max_active_roadmaps": max(1, int(max_active_roadmaps)),
                "cta_url": f"{base_url}/pricing",
            },
            frontend_url=base_url,
        )


email_template_renderer = EmailTemplateRenderer()
