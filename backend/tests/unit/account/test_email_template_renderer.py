from __future__ import annotations

from datetime import UTC, datetime

from src.account.infrastructure.email.template_renderer import (
    EmailTemplateRenderer,
    format_date_vn,
    format_ict_datetime,
    format_otp_code,
    format_vnd,
)


def _renderer() -> EmailTemplateRenderer:
    return EmailTemplateRenderer()


def _assert_editorial_shell(html: str, frontend_url: str = "https://app.focusflow.vn") -> None:
    assert 'role="presentation"' in html
    assert "#FAF8F5" in html
    assert "#FFFFFF" in html
    assert "#005234" in html
    assert "#EFECE7" in html
    assert "Newsreader" in html
    assert "FF" in html
    assert "FocusFlow" in html
    assert "&copy; 2026 FocusFlow" in html
    assert f"{frontend_url}/settings" in html


def test_formatting_helpers() -> None:
    assert format_otp_code("482915") == "482 915"
    assert format_otp_code(" 482 915 ") == "482 915"
    assert format_vnd(99000) == "99.000 ₫"
    assert format_vnd(1188000) == "1.188.000 ₫"
    assert format_vnd(None) == "—"
    dt = datetime(2026, 5, 15, 7, 30, tzinfo=UTC)
    assert format_ict_datetime(dt) == "14:30 · 15/05/2026 (ICT)"
    assert format_date_vn(dt) == "15/05/2026"
    assert format_date_vn("2026-06-01") == "01/06/2026"


def test_render_welcome() -> None:
    rendered = _renderer().render_welcome(
        full_name="Nguyễn Minh Anh",
        frontend_url="https://app.focusflow.vn/",
    )
    assert "Chào mừng" in rendered.subject
    _assert_editorial_shell(rendered.html_body)
    assert "Nguyễn Minh Anh" in rendered.html_body
    assert "https://app.focusflow.vn/roadmaps" in rendered.html_body
    assert "Đội ngũ FocusFlow" in rendered.html_body
    assert "01" in rendered.html_body and "02" in rendered.html_body and "03" in rendered.html_body
    assert "Nguyễn Minh Anh" in rendered.text_body
    assert "https://app.focusflow.vn/roadmaps" in rendered.text_body


def test_render_otp_register() -> None:
    rendered = _renderer().render_otp_register(
        otp_code="482915",
        ttl_minutes=10,
        max_attempts=3,
        frontend_url="https://app.focusflow.vn",
    )
    assert "đăng ký" in rendered.subject.lower()
    _assert_editorial_shell(rendered.html_body)
    assert "#F7F5F0" in rendered.html_body
    assert "482 915" in rendered.html_body
    assert "10 phút" in rendered.html_body
    assert "482 915" in rendered.text_body


def test_render_otp_reset_password() -> None:
    rendered = _renderer().render_otp_reset_password(
        otp_code="739201",
        ttl_minutes=10,
        max_attempts=3,
        frontend_url="https://app.focusflow.vn",
    )
    assert "đặt lại mật khẩu" in rendered.subject.lower()
    _assert_editorial_shell(rendered.html_body)
    assert "#F7F5F0" in rendered.html_body
    assert "739 201" in rendered.html_body
    assert "739 201" in rendered.text_body


def test_render_password_changed() -> None:
    changed_at = datetime(2026, 5, 15, 2, 15, tzinfo=UTC)
    rendered = _renderer().render_password_changed(
        email="learner@focusflow.vn",
        changed_at=changed_at,
        full_name="Minh Anh",
        frontend_url="https://app.focusflow.vn",
    )
    assert "Mật khẩu" in rendered.subject
    _assert_editorial_shell(rendered.html_body)
    assert "learner@focusflow.vn" in rendered.html_body
    assert "09:15 · 15/05/2026 (ICT)" in rendered.html_body
    assert "#9B2C2C" in rendered.html_body
    assert "https://app.focusflow.vn/settings" in rendered.html_body
    assert "09:15 · 15/05/2026 (ICT)" in rendered.text_body


def test_render_overdue_task_alert() -> None:
    rendered = _renderer().render_overdue_task_alert(
        overdue_task_titles=["Đọc chương 3: Asyncio", "Làm bài tập FastAPI"],
        remaining_reschedule_budget=2,
        alert_date="2026-05-15",
        full_name="Minh Anh",
        frontend_url="https://app.focusflow.vn",
    )
    assert "quá hạn" in rendered.subject.lower()
    _assert_editorial_shell(rendered.html_body)
    assert "15/05/2026" in rendered.html_body
    assert "Đọc chương 3: Asyncio" in rendered.html_body
    assert "Làm bài tập FastAPI" in rendered.html_body
    assert "Còn lại 2 lượt" in rendered.html_body
    assert "https://app.focusflow.vn/dashboard" in rendered.html_body
    assert "- Đọc chương 3: Asyncio" in rendered.text_body


def test_render_dormant_roadmap_reminder() -> None:
    rendered = _renderer().render_dormant_roadmap_reminder(
        roadmap_id="rm-123",
        roadmap_title="Làm chủ Python Async",
        progress_percent=64,
        days_inactive=9,
        full_name="Minh Anh",
        frontend_url="https://app.focusflow.vn",
    )
    assert "Làm chủ Python Async" in rendered.subject
    _assert_editorial_shell(rendered.html_body)
    assert "#F7F5F0" in rendered.html_body
    assert "64%" in rendered.html_body
    assert "9 ngày" in rendered.html_body
    assert "https://app.focusflow.vn/roadmaps/rm-123" in rendered.html_body
    assert "https://app.focusflow.vn/roadmaps/rm-123" in rendered.text_body


def test_render_premium_upgraded() -> None:
    rendered = _renderer().render_premium_upgraded(
        plan_code="PREMIUM_MONTHLY",
        amount_vnd=99000,
        transaction_ref="FF-2026-0001",
        premium_expires_at="2026-06-15T00:00:00+00:00",
        full_name="Minh Anh",
        frontend_url="https://app.focusflow.vn",
    )
    assert "Premium" in rendered.subject
    _assert_editorial_shell(rendered.html_body)
    assert "Premium Hàng Tháng" in rendered.html_body
    assert "99.000 ₫" in rendered.html_body
    assert "FF-2026-0001" in rendered.html_body
    assert "15/06/2026" in rendered.html_body
    assert "300 lượt AI/tháng" in rendered.html_body
    assert "15 lộ trình" in rendered.html_body
    assert "https://app.focusflow.vn/dashboard" in rendered.html_body
    assert "99.000 ₫" in rendered.text_body


def test_render_premium_downgraded() -> None:
    rendered = _renderer().render_premium_downgraded(
        expired_at="2026-06-15T00:00:00+00:00",
        max_active_roadmaps=3,
        full_name="Minh Anh",
        frontend_url="https://app.focusflow.vn",
    )
    assert "hết hạn" in rendered.subject.lower()
    _assert_editorial_shell(rendered.html_body)
    assert "15/06/2026" in rendered.html_body
    assert "3 lộ trình" in rendered.html_body
    assert "EDF" in rendered.html_body
    assert "https://app.focusflow.vn/pricing" in rendered.html_body
    assert "https://app.focusflow.vn/pricing" in rendered.text_body


def test_html_autoescape_prevents_xss_injection() -> None:
    payload = '<script>alert("xss")</script>'
    welcome = _renderer().render_welcome(full_name=payload)
    assert payload not in welcome.html_body
    assert "&lt;script&gt;alert(&#34;xss&#34;)&lt;/script&gt;" in welcome.html_body

    overdue = _renderer().render_overdue_task_alert(
        overdue_task_titles=[payload],
        remaining_reschedule_budget=1,
    )
    assert payload not in overdue.html_body
    assert "&lt;script&gt;" in overdue.html_body

    dormant = _renderer().render_dormant_roadmap_reminder(
        roadmap_id="rm-1",
        roadmap_title=payload,
        progress_percent=150,
        days_inactive=7,
    )
    assert payload not in dormant.html_body
    assert "&lt;script&gt;" in dormant.html_body
    assert "100%" in dormant.html_body
