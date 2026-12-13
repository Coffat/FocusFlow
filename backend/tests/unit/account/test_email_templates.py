from __future__ import annotations

import pytest

from src.account.infrastructure.email.email_templates import (
    DEFAULT_FRONTEND_URL,
    RenderedEmail,
    format_vnd,
    render_otp_email,
    render_overdue_alert_email,
    render_password_changed_email,
    render_payment_failed_email,
    render_payment_success_email,
    render_subscription_downgraded_email,
    render_welcome_email,
)


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (0, "0 ₫"),
        (99_000, "99.000 ₫"),
        (199_000, "199.000 ₫"),
        (990_000, "990.000 ₫"),
        (1_250_000, "1.250.000 ₫"),
    ],
)
def test_format_vnd(amount: int, expected: str) -> None:
    assert format_vnd(amount) == expected


def _assert_branded_shell(rendered: RenderedEmail) -> None:
    assert isinstance(rendered, RenderedEmail)
    assert rendered.subject.strip()
    assert rendered.plain_text.strip()
    assert rendered.html.strip()
    assert "<!DOCTYPE html>" in rendered.html
    assert "#FBF9F8" in rendered.html
    assert "#FFFFFF" in rendered.html
    assert "#E7E5E2" in rendered.html
    assert "#005234" in rendered.html
    assert "max-width:560px" in rendered.html
    assert "FocusFlow" in rendered.plain_text
    assert "2026 FocusFlow" in rendered.html


def test_render_otp_email_register() -> None:
    rendered = render_otp_email(
        otp_code="482910",
        purpose="register",
        ttl_minutes=5,
        max_attempts=3,
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "đăng ký tài khoản" in rendered.subject
    assert "482910" in rendered.plain_text
    assert "482910" in rendered.html
    assert "5 phút" in rendered.plain_text
    assert "3 lần" in rendered.html
    assert "#EBF5EF" in rendered.html  # Forest green brand badge


def test_render_otp_email_reset_password() -> None:
    rendered = render_otp_email(
        otp_code="739201",
        purpose="reset_password",
        ttl_minutes=10,
        max_attempts=5,
        frontend_url="https://focusflow.coftech.dev/",
    )
    _assert_branded_shell(rendered)
    assert "đặt lại mật khẩu" in rendered.subject
    assert "739201" in rendered.plain_text
    assert "739201" in rendered.html
    assert "10 phút" in rendered.html
    assert "#334155" in rendered.html  # Security slate badge


def test_render_welcome_email() -> None:
    rendered = render_welcome_email(
        full_name="Nguyễn Minh Anh",
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "Chào mừng" in rendered.subject
    assert "Nguyễn Minh Anh" in rendered.plain_text
    assert "Nguyễn Minh Anh" in rendered.html
    assert "https://focusflow.coftech.dev/dashboard" in rendered.html
    assert "https://focusflow.coftech.dev/dashboard" in rendered.plain_text


def test_render_welcome_email_empty_name_fallback() -> None:
    rendered = render_welcome_email(full_name="   ")
    assert "Xin chào bạn" in rendered.plain_text
    assert "<strong>bạn</strong>" in rendered.html


def test_render_password_changed_email() -> None:
    rendered = render_password_changed_email(
        full_name="Trần Bảo Long",
        changed_at_display="13/12/2026 17:30 (Asia/Ho_Chi_Minh)",
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "mật khẩu" in rendered.subject.lower()
    assert "Trần Bảo Long" in rendered.html
    assert "13/12/2026 17:30 (Asia/Ho_Chi_Minh)" in rendered.html
    assert "13/12/2026 17:30 (Asia/Ho_Chi_Minh)" in rendered.plain_text
    assert "#334155" in rendered.html
    assert "https://focusflow.coftech.dev/forgot-password" in rendered.html


def test_render_overdue_alert_email_with_tasks() -> None:
    rendered = render_overdue_alert_email(
        overdue_task_titles=["Ôn tập SQL Index", "Đọc chương 4 System Design"],
        remaining_reschedule_budget=2,
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "quá hạn" in rendered.subject
    assert "Ôn tập SQL Index" in rendered.plain_text
    assert "Ôn tập SQL Index" in rendered.html
    assert "Đọc chương 4 System Design" in rendered.html
    assert "2" in rendered.plain_text
    assert "#B45309" in rendered.html
    assert "#FFFBEB" in rendered.html
    assert "https://focusflow.coftech.dev/dashboard" in rendered.html


def test_render_overdue_alert_email_empty_list_graceful() -> None:
    rendered = render_overdue_alert_email(
        overdue_task_titles=[],
        remaining_reschedule_budget=0,
    )
    _assert_branded_shell(rendered)
    assert "0 nhiệm vụ" in rendered.plain_text
    assert "Cần chú ý" in rendered.html


def test_render_payment_success_email() -> None:
    rendered = render_payment_success_email(
        full_name="Lê Thu Hà",
        plan_label="Premium Hàng Tháng",
        amount_vnd=99_000,
        transaction_ref="FF-PM-1234567890ABCDEF",
        expires_at_display="12/01/2027 17:30 (Asia/Ho_Chi_Minh)",
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "Thanh toán thành công" in rendered.subject
    assert "99.000 ₫" in rendered.plain_text
    assert "99.000 ₫" in rendered.html
    assert "FF-PM-1234567890ABCDEF" in rendered.html
    assert "12/01/2027 17:30 (Asia/Ho_Chi_Minh)" in rendered.html
    assert "https://focusflow.coftech.dev/settings" in rendered.html


def test_render_payment_failed_email() -> None:
    rendered = render_payment_failed_email(
        full_name="Phạm Quốc Huy",
        plan_label="Premium Hàng Năm",
        amount_vnd=990_000,
        transaction_ref="FF-PY-ABCDEF1234567890",
        failure_reason="Số dư không đủ",
        status_label="thất bại",
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "thất bại" in rendered.subject
    assert "990.000 ₫" in rendered.html
    assert "FF-PY-ABCDEF1234567890" in rendered.html
    assert "Số dư không đủ" in rendered.html
    assert "#B91C1C" in rendered.html
    assert "#FEF2F2" in rendered.html
    assert "https://focusflow.coftech.dev/checkout" in rendered.html


def test_render_subscription_downgraded_email() -> None:
    rendered = render_subscription_downgraded_email(
        full_name="Đỗ Quang Minh",
        expired_at_display="13/12/2026 00:10 (Asia/Ho_Chi_Minh)",
        max_active_roadmaps=3,
        frontend_url="https://focusflow.coftech.dev",
    )
    _assert_branded_shell(rendered)
    assert "Miễn phí" in rendered.subject
    assert "13/12/2026 00:10 (Asia/Ho_Chi_Minh)" in rendered.html
    assert "3 lộ trình" in rendered.html
    assert "#B45309" in rendered.html
    assert "#FFFBEB" in rendered.html
    assert "https://focusflow.coftech.dev/settings" in rendered.html


def test_all_templates_escape_xss_and_reject_unsafe_urls() -> None:
    xss_payload = '<script>alert("xss")</script><img src=x onerror=alert(1)>'
    unsafe_url = "javascript:alert(1)"

    rendered_cases = [
        render_otp_email(xss_payload, "register", 5, 3, unsafe_url),
        render_welcome_email(xss_payload, unsafe_url),
        render_password_changed_email(xss_payload, xss_payload, unsafe_url),
        render_overdue_alert_email([xss_payload], 2, unsafe_url),
        render_payment_success_email(
            xss_payload, xss_payload, 199_000, xss_payload, xss_payload, unsafe_url
        ),
        render_payment_failed_email(
            xss_payload,
            xss_payload,
            199_000,
            xss_payload,
            xss_payload,
            "thất bại\r\nBcc: attacker@evil.com",
            unsafe_url,
        ),
        render_subscription_downgraded_email(xss_payload, xss_payload, 3, unsafe_url),
    ]

    for rendered in rendered_cases:
        assert "<script>" not in rendered.html
        assert "onerror=alert(1)>" not in rendered.html
        assert "&lt;script&gt;" in rendered.html
        assert "javascript:alert(1)" not in rendered.html
        assert DEFAULT_FRONTEND_URL in rendered.html
        assert "\r" not in rendered.subject
        assert "\n" not in rendered.subject
