"""Pure transactional email templates for FocusFlow (Architectural Focus design system)."""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Literal

DEFAULT_FRONTEND_URL = "https://focusflow.coftech.dev"

BadgeTone = Literal["brand", "success", "warning", "danger", "security"]

# FocusFlow — Architectural Focus email palette
_CANVAS_BG = "#FBF9F8"
_CARD_BG = "#FFFFFF"
_CARD_BORDER = "#E7E5E2"
_SURFACE_MUTED = "#F6F4F1"
_BRAND_PRIMARY = "#005234"
_BRAND_SECONDARY = "#246B4A"
_INK_PRIMARY = "#1C1917"
_INK_SECONDARY = "#44403C"
_INK_MUTED = "#78716C"

_BADGE_STYLES: dict[BadgeTone, tuple[str, str, str]] = {
    # (text_color, background_color, border_color)
    "brand": ("#005234", "#EBF5EF", "#CBE5D6"),
    "success": ("#005234", "#EBF5EF", "#CBE5D6"),
    "warning": ("#B45309", "#FFFBEB", "#FDE68A"),
    "danger": ("#B91C1C", "#FEF2F2", "#FECACA"),
    "security": ("#334155", "#F1F5F9", "#CBD5E1"),
}

_FONT_STACK = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
_MONO_STACK = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, Courier, monospace"


@dataclass(frozen=True, slots=True)
class RenderedEmail:
    """Immutable rendered email payload ready for multipart SMTP dispatch."""

    subject: str
    plain_text: str
    html: str


def format_vnd(amount: int) -> str:
    """Format an integer VND amount with dot thousands separators (e.g. 199000 -> '199.000 ₫')."""
    return f"{amount:,}".replace(",", ".") + " ₫"


def _escape(value: str) -> str:
    return html.escape(value, quote=True)


def _sanitize_header_text(value: str) -> str:
    """Strip CR/LF characters so user/external text can never inject email headers."""
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())


def _safe_name(full_name: str | None) -> str:
    cleaned = (full_name or "").strip()
    return cleaned if cleaned else "bạn"


def _normalize_frontend_url(frontend_url: str | None) -> str:
    cleaned = (frontend_url or "").strip().rstrip("/")
    if cleaned.startswith(("https://", "http://")):
        return cleaned
    return DEFAULT_FRONTEND_URL


def _build_detail_rows_html(rows: list[tuple[str, str, bool]]) -> str:
    """Render a crisp 2-column key-value summary table inside the email card.

    Each tuple is ``(label, raw_value, is_monospace)``. Values are HTML-escaped here.
    """
    rendered_rows: list[str] = []
    last_idx = len(rows) - 1
    for idx, (label, value, is_mono) in enumerate(rows):
        border_bottom = f"border-bottom:1px solid {_CARD_BORDER};" if idx < last_idx else ""
        value_font = f"font-family:{_MONO_STACK};font-size:13px;" if is_mono else "font-size:14px;"
        rendered_rows.append(
            f"""
            <tr>
              <td style="padding:10px 14px;{border_bottom}font-family:{_FONT_STACK};font-size:13px;color:{_INK_MUTED};vertical-align:top;width:42%;">
                {_escape(label)}
              </td>
              <td style="padding:10px 14px;{border_bottom}font-family:{_FONT_STACK};{value_font}font-weight:600;color:{_INK_PRIMARY};text-align:right;vertical-align:top;">
                {_escape(value)}
              </td>
            </tr>
            """
        )
    return f"""
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background-color:{_SURFACE_MUTED};border:1px solid {_CARD_BORDER};border-radius:12px;border-collapse:separate;margin:0 0 22px 0;">
      <tbody>
        {"".join(rendered_rows)}
      </tbody>
    </table>
    """


def _render_branded_html(
    *,
    title: str,
    preheader: str,
    badge_label: str,
    badge_tone: BadgeTone,
    body_html: str,
    cta_label: str | None = None,
    cta_url: str | None = None,
    cta_bg: str = _BRAND_PRIMARY,
    footnote_html: str | None = None,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> str:
    """Render a table-based FocusFlow branded HTML email compatible with major mail clients."""
    base_url = _normalize_frontend_url(frontend_url)
    badge_fg, badge_bg, badge_border = _BADGE_STYLES[badge_tone]

    cta_block = ""
    if cta_label and cta_url:
        safe_cta_url = _escape(cta_url)
        safe_cta_label = _escape(cta_label)
        cta_block = f"""
        <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:24px 0 8px 0;">
          <tr>
            <td align="center" bgcolor="{cta_bg}" style="border-radius:9999px;background-color:{cta_bg};">
              <a href="{safe_cta_url}" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:13px 26px;font-family:{_FONT_STACK};font-size:14px;font-weight:600;color:#FFFFFF;text-decoration:none;border-radius:9999px;line-height:1.2;">
                {safe_cta_label}
              </a>
            </td>
          </tr>
        </table>
        """

    footnote_block = ""
    if footnote_html:
        footnote_block = f"""
        <div style="margin-top:20px;padding-top:16px;border-top:1px solid {_CARD_BORDER};font-family:{_FONT_STACK};font-size:12px;line-height:1.6;color:{_INK_MUTED};">
          {footnote_html}
        </div>
        """

    safe_base_url = _escape(base_url)
    display_domain = _escape(base_url.replace("https://", "").replace("http://", ""))

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="light">
  <title>{_escape(title)}</title>
</head>
<body style="margin:0;padding:0;background-color:{_CANVAS_BG};color:{_INK_PRIMARY};-webkit-font-smoothing:antialiased;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;font-size:1px;line-height:1px;color:{_CANVAS_BG};">
    {_escape(preheader)}
  </div>
  <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background-color:{_CANVAS_BG};width:100%;">
    <tr>
      <td align="center" style="padding:32px 16px;">
        <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="max-width:560px;background-color:{_CARD_BG};border:1px solid {_CARD_BORDER};border-radius:16px;overflow:hidden;border-collapse:separate;">
          <!-- Brand Accent Bar -->
          <tr>
            <td style="height:4px;background-color:{_BRAND_PRIMARY};font-size:0;line-height:0;">&nbsp;</td>
          </tr>
          <!-- Header -->
          <tr>
            <td style="padding:28px 32px 16px 32px;">
              <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
                <tr>
                  <td align="left" valign="middle" style="font-family:{_FONT_STACK};font-size:21px;font-weight:700;letter-spacing:-0.4px;color:{_INK_PRIMARY};">
                    <span style="display:inline-block;width:10px;height:10px;border-radius:9999px;background-color:{_BRAND_PRIMARY};margin-right:8px;vertical-align:middle;"></span>Focus<span style="color:{_BRAND_PRIMARY};">Flow</span>
                  </td>
                  <td align="right" valign="middle">
                    <span style="display:inline-block;padding:5px 11px;border-radius:9999px;background-color:{badge_bg};border:1px solid {badge_border};font-family:{_FONT_STACK};font-size:11px;font-weight:700;letter-spacing:0.4px;color:{badge_fg};text-transform:uppercase;">
                      {_escape(badge_label)}
                    </span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <!-- Main Body -->
          <tr>
            <td style="padding:8px 32px 28px 32px;font-family:{_FONT_STACK};font-size:15px;line-height:1.65;color:{_INK_SECONDARY};">
              <h1 style="margin:0 0 16px 0;font-family:{_FONT_STACK};font-size:22px;font-weight:700;line-height:1.3;letter-spacing:-0.3px;color:{_INK_PRIMARY};">
                {_escape(title)}
              </h1>
              {body_html}
              {cta_block}
              {footnote_block}
            </td>
          </tr>
        </table>
        <!-- Footer -->
        <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="max-width:560px;">
          <tr>
            <td align="center" style="padding:20px 16px 8px 16px;font-family:{_FONT_STACK};font-size:12px;line-height:1.6;color:{_INK_MUTED};">
              &copy; 2026 FocusFlow &bull; Nền tảng học tập cá nhân hóa thông minh<br>
              <a href="{safe_base_url}" target="_blank" rel="noopener noreferrer" style="color:{_BRAND_SECONDARY};text-decoration:none;font-weight:600;">{display_domain}</a>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def render_otp_email(
    otp_code: str,
    purpose: str,
    ttl_minutes: int = 5,
    max_attempts: int = 3,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render OTP verification email for account registration, password reset, or deletion."""
    if purpose == "register":
        subject = "FocusFlow — Mã xác thực đăng ký tài khoản"
        heading = "Xác thực đăng ký tài khoản"
        badge_label = "XÁC THỰC TÀI KHOẢN"
        badge_tone: BadgeTone = "brand"
        purpose_label = "đăng ký tài khoản học tập"
    elif purpose == "delete_account":
        subject = "FocusFlow — Mã xác thực xóa tài khoản"
        heading = "Xác thực xóa tài khoản"
        badge_label = "BẢO MẬT TÀI KHOẢN"
        badge_tone = "security"
        purpose_label = "xác nhận xóa vĩnh viễn tài khoản"
    else:
        subject = "FocusFlow — Mã xác thực đặt lại mật khẩu"
        heading = "Xác thực đặt lại mật khẩu"
        badge_label = "BẢO MẬT TÀI KHOẢN"
        badge_tone = "security"
        purpose_label = "đặt lại mật khẩu tài khoản"
    effective_ttl = max(1, int(ttl_minutes))
    effective_attempts = max(1, int(max_attempts))

    plain_text = (
        "Xin chào,\n\n"
        f"Bạn vừa yêu cầu mã xác thực OTP để {purpose_label} trên nền tảng FocusFlow.\n\n"
        f"Mã xác thực của bạn là: {otp_code}\n\n"
        f"Mã có hiệu lực trong {effective_ttl} phút, chỉ sử dụng 1 lần duy nhất "
        f"(tối đa {effective_attempts} lần nhập sai).\n"
        "Vì lý do an toàn, tuyệt đối không chia sẻ mã này với bất kỳ ai. "
        "Nếu bạn không thực hiện yêu cầu này, vui lòng bỏ qua email.\n\n"
        "Trân trọng,\n"
        "Đội ngũ FocusFlow\n"
    )

    body_html = f"""
    <p style="margin:0 0 18px 0;">
      Xin chào, bạn vừa yêu cầu mã xác thực một lần (OTP) để <strong>{_escape(purpose_label)}</strong> trên nền tảng FocusFlow. Vui lòng nhập mã bên dưới để tiếp tục:
    </p>
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background-color:{_SURFACE_MUTED};border:1px dashed #CBE5D6;border-radius:12px;margin:0 0 18px 0;">
      <tr>
        <td align="center" style="padding:22px 16px;">
          <div style="font-family:{_MONO_STACK};font-size:34px;font-weight:800;letter-spacing:10px;color:{_BRAND_PRIMARY};line-height:1.15;">
            {_escape(otp_code)}
          </div>
          <div style="margin-top:10px;font-family:{_FONT_STACK};font-size:12px;color:{_INK_MUTED};">
            Hiệu lực trong <strong>{effective_ttl} phút</strong> &bull; Tối đa <strong>{effective_attempts} lần</strong> nhập sai
          </div>
        </td>
      </tr>
    </table>
    <p style="margin:0;font-size:13px;color:{_INK_MUTED};">
      Vì lý do an toàn, tuyệt đối không chia sẻ mã OTP này với bất kỳ ai (kể cả nhân viên hỗ trợ).
    </p>
    """

    footnote_html = "Nếu bạn không gửi yêu cầu này, tài khoản của bạn vẫn an toàn và bạn có thể bỏ qua email này."

    html_content = _render_branded_html(
        title=heading,
        preheader=f"Mã xác thực FocusFlow có hiệu lực trong {effective_ttl} phút.",
        badge_label=badge_label,
        badge_tone=badge_tone,
        body_html=body_html,
        footnote_html=footnote_html,
        frontend_url=frontend_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)


def render_welcome_email(
    full_name: str,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render welcome email sent once after a learner registers a new account."""
    name = _safe_name(full_name)
    base_url = _normalize_frontend_url(frontend_url)
    dashboard_url = f"{base_url}/dashboard"
    subject = "Chào mừng bạn đến với FocusFlow — Bắt đầu lộ trình học tập"

    plain_text = (
        f"Xin chào {name},\n\n"
        "Chào mừng bạn gia nhập FocusFlow — nền tảng lập kế hoạch và điều phối tự học cá nhân hóa tích hợp AI.\n\n"
        "Để bắt đầu hiệu quả ngay hôm nay:\n"
        "1. Thiết lập khung giờ rảnh thực tế trong tuần để lịch học luôn vừa sức.\n"
        "2. Tạo lộ trình học tập đầu tiên với AI chia cột mốc rõ ràng.\n"
        "3. Tập trung thực thi từng phiên học và theo dõi tiến độ thích ứng.\n\n"
        f"Truy cập Trang tổng quan: {dashboard_url}\n\n"
        "Chúc bạn có những phiên học tập thật tập trung,\n"
        "Đội ngũ FocusFlow\n"
    )

    body_html = f"""
    <p style="margin:0 0 16px 0;">
      Xin chào <strong>{_escape(name)}</strong>,
    </p>
    <p style="margin:0 0 20px 0;">
      Tài khoản FocusFlow của bạn đã sẵn sàng. Từ bây giờ, bạn có thể biến mục tiêu học tập dài hạn thành các cột mốc rõ ràng và lịch học vừa khớp với nhịp sống hàng tuần.
    </p>
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background-color:{_SURFACE_MUTED};border:1px solid {_CARD_BORDER};border-radius:12px;margin:0 0 8px 0;">
      <tr>
        <td style="padding:16px 18px;">
          <div style="font-family:{_FONT_STACK};font-size:13px;font-weight:700;color:{_BRAND_PRIMARY};margin-bottom:10px;text-transform:uppercase;letter-spacing:0.3px;">
            3 bước khởi đầu nhanh
          </div>
          <p style="margin:0 0 8px 0;font-size:14px;color:{_INK_PRIMARY};">
            <strong>1. Thiết lập giờ rảnh</strong> — Khai báo khung giờ bạn thực sự có thể học mỗi tuần.
          </p>
          <p style="margin:0 0 8px 0;font-size:14px;color:{_INK_PRIMARY};">
            <strong>2. Tạo lộ trình cùng AI</strong> — Nhận bản phác thảo chặng học &amp; nhiệm vụ có ước lượng thời lượng.
          </p>
          <p style="margin:0;font-size:14px;color:{_INK_PRIMARY};">
            <strong>3. Học sâu &amp; thích ứng</strong> — Tập trung theo phiên học, tự điều chỉnh nhẹ nhàng khi lịch trình thay đổi.
          </p>
        </td>
      </tr>
    </table>
    """

    html_content = _render_branded_html(
        title="Chào mừng bạn đến với FocusFlow",
        preheader="Tài khoản FocusFlow của bạn đã sẵn sàng — bắt đầu lộ trình học tập đầu tiên ngay hôm nay.",
        badge_label="CHÀO MỪNG",
        badge_tone="success",
        body_html=body_html,
        cta_label="Mở Trang tổng quan",
        cta_url=dashboard_url,
        footnote_html=(
            "Mẹo nhỏ: Gói Miễn phí bao gồm <strong>30 lượt AI/tháng</strong> và tối đa <strong>3 lộ trình hoạt động</strong> cùng lúc."
        ),
        frontend_url=base_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)


def render_password_changed_email(
    full_name: str,
    changed_at_display: str,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render security confirmation email after password change or reset."""
    name = _safe_name(full_name)
    base_url = _normalize_frontend_url(frontend_url)
    reset_url = f"{base_url}/forgot-password"
    subject = "FocusFlow — Xác nhận mật khẩu đã được thay đổi"

    plain_text = (
        f"Xin chào {name},\n\n"
        f"Mật khẩu tài khoản FocusFlow của bạn vừa được cập nhật vào lúc {changed_at_display}.\n"
        "Để bảo vệ tài khoản, toàn bộ các phiên đăng nhập trước đó trên thiết bị khác đã được đăng xuất tự động.\n\n"
        "Nếu chính bạn thực hiện thay đổi này, bạn không cần làm thêm thao tác nào.\n"
        f"Nếu bạn KHÔNG thực hiện thay đổi này, vui lòng đặt lại mật khẩu ngay tại: {reset_url}\n\n"
        "Trân trọng,\n"
        "Đội ngũ Bảo mật FocusFlow\n"
    )

    details_html = _build_detail_rows_html(
        [
            ("Thời gian cập nhật", changed_at_display, False),
            ("Phiên đăng nhập cũ", "Đã thu hồi toàn bộ", False),
        ]
    )

    body_html = f"""
    <p style="margin:0 0 16px 0;">
      Xin chào <strong>{_escape(name)}</strong>,
    </p>
    <p style="margin:0 0 18px 0;">
      Mật khẩu đăng nhập tài khoản FocusFlow của bạn vừa được thay đổi thành công. Để đảm bảo an toàn, toàn bộ phiên đăng nhập cũ trên các thiết bị khác đã được thu hồi.
    </p>
    {details_html}
    <p style="margin:0;font-size:14px;color:{_INK_SECONDARY};">
      Nếu bạn <strong>không</strong> thực hiện thay đổi này, hãy đặt lại mật khẩu ngay lập tức để bảo vệ tài khoản.
    </p>
    """

    html_content = _render_branded_html(
        title="Mật khẩu tài khoản đã được thay đổi",
        preheader=f"Mật khẩu FocusFlow của bạn đã được cập nhật lúc {changed_at_display}.",
        badge_label="BẢO MẬT",
        badge_tone="security",
        body_html=body_html,
        cta_label="Đặt lại mật khẩu ngay",
        cta_url=reset_url,
        cta_bg="#334155",
        footnote_html=(
            "Nếu chính bạn vừa cập nhật mật khẩu, bạn có thể bỏ qua email thông báo bảo mật này."
        ),
        frontend_url=base_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)


def render_overdue_alert_email(
    overdue_task_titles: list[str],
    remaining_reschedule_budget: int,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render UC-25 overdue task alert email (BUSR-23: never auto-reschedule without consent)."""
    base_url = _normalize_frontend_url(frontend_url)
    dashboard_url = f"{base_url}/dashboard"
    subject = "FocusFlow — Cảnh báo nhiệm vụ học tập quá hạn"
    cleaned_titles = [t.strip() for t in overdue_task_titles if t and t.strip()]
    task_count = len(cleaned_titles)
    safe_budget = max(0, int(remaining_reschedule_budget))

    if cleaned_titles:
        tasks_list_str = "\n".join(f"- {t}" for t in cleaned_titles)
    else:
        tasks_list_str = "- (Xem chi tiết tại mục Cần chú ý trên Trang tổng quan)"

    plain_text = (
        "Xin chào,\n\n"
        f"Hệ thống ghi nhận bạn có {task_count} nhiệm vụ học tập đã quá hạn:\n"
        f"{tasks_list_str}\n\n"
        f"Số lượt dời lịch bằng AI còn lại trong tuần của bạn: {safe_budget}.\n"
        "FocusFlow không tự động dời ngày học khi chưa có sự đồng ý của bạn. "
        f"Vui lòng truy cập Trang tổng quan (mục Cần chú ý) để sắp xếp lại lịch học: {dashboard_url}\n\n"
        "Trân trọng,\n"
        "Đội ngũ FocusFlow\n"
    )

    if cleaned_titles:
        items_html = "".join(
            f"""
            <tr>
              <td style="padding:8px 12px;border-bottom:1px solid #FDE68A;font-family:{_FONT_STACK};font-size:14px;color:{_INK_PRIMARY};">
                <span style="display:inline-block;width:7px;height:7px;border-radius:9999px;background-color:#B45309;margin-right:10px;vertical-align:middle;"></span>{_escape(title)}
              </td>
            </tr>
            """
            for title in cleaned_titles
        )
    else:
        items_html = f"""
        <tr>
          <td style="padding:10px 12px;font-family:{_FONT_STACK};font-size:14px;color:{_INK_SECONDARY};">
            Vui lòng mở mục Cần chú ý trên Trang tổng quan để xem danh sách chi tiết.
          </td>
        </tr>
        """

    body_html = f"""
    <p style="margin:0 0 16px 0;">
      Xin chào, FocusFlow ghi nhận bạn hiện có <strong>{task_count} nhiệm vụ học tập đã quá hạn</strong> cần xem xét:
    </p>
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background-color:#FFFBEB;border:1px solid #FDE68A;border-radius:12px;border-collapse:separate;margin:0 0 18px 0;">
      <tbody>
        {items_html}
      </tbody>
    </table>
    {_build_detail_rows_html([("Số lượt dời lịch bằng AI còn lại trong tuần", f"{safe_budget} lượt", False)])}
    <p style="margin:0;font-size:14px;color:{_INK_SECONDARY};">
      Để tôn trọng kế hoạch cá nhân, FocusFlow <strong>không tự động dời ngày học</strong>. Hãy mở mục <em>Cần chú ý</em> để chọn sắp xếp lại bằng AI hoặc điều chỉnh thủ công.
    </p>
    """

    html_content = _render_branded_html(
        title=f"Bạn có {task_count} nhiệm vụ học tập đã quá hạn",
        preheader=f"{task_count} nhiệm vụ học tập đã quá hạn • Còn {safe_budget} lượt dời lịch bằng AI trong tuần.",
        badge_label="NHIỆM VỤ QUÁ HẠN",
        badge_tone="warning",
        body_html=body_html,
        cta_label="Mở mục Cần chú ý",
        cta_url=dashboard_url,
        footnote_html=(
            "Gợi ý: Bạn có thể giữ nguyên lịch gốc, chọn dời lịch Domino hoặc nhờ AI đề xuất phương án bù lịch phù hợp với giờ rảnh."
        ),
        frontend_url=base_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)


def render_payment_success_email(
    full_name: str,
    plan_label: str,
    amount_vnd: int,
    transaction_ref: str,
    expires_at_display: str,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render billing receipt email when a Premium subscription payment succeeds."""
    name = _safe_name(full_name)
    base_url = _normalize_frontend_url(frontend_url)
    settings_url = f"{base_url}/settings"
    amount_display = format_vnd(amount_vnd)
    subject = "FocusFlow — Thanh toán thành công & kích hoạt gói Premium"

    plain_text = (
        f"Xin chào {name},\n\n"
        f"Cảm ơn bạn đã nâng cấp! Giao dịch thanh toán cho gói {plan_label} đã hoàn tất và tài khoản Premium của bạn đã được kích hoạt.\n\n"
        f"- Gói dịch vụ: {plan_label}\n"
        f"- Số tiền thanh toán: {amount_display}\n"
        f"- Mã giao dịch: {transaction_ref}\n"
        f"- Hiệu lực đến: {expires_at_display}\n"
        "- Quyền lợi mở khóa: 300 lượt AI/tháng & tối đa 15 lộ trình hoạt động cùng lúc.\n\n"
        f"Xem chi tiết gói đăng ký tại: {settings_url}\n\n"
        "Trân trọng,\n"
        "Đội ngũ FocusFlow\n"
    )

    details_html = _build_detail_rows_html(
        [
            ("Gói đăng ký", plan_label, False),
            ("Số tiền đã thanh toán", amount_display, False),
            ("Mã giao dịch", transaction_ref, True),
            ("Hiệu lực đến", expires_at_display, False),
            ("Quyền lợi mở khóa", "300 lượt AI/tháng • 15 lộ trình", False),
        ]
    )

    body_html = f"""
    <p style="margin:0 0 16px 0;">
      Xin chào <strong>{_escape(name)}</strong>,
    </p>
    <p style="margin:0 0 18px 0;">
      Thanh toán của bạn đã được xác nhận thành công. Gói <strong>{_escape(plan_label)}</strong> đã được kích hoạt ngay lập tức trên tài khoản FocusFlow của bạn.
    </p>
    {details_html}
    <p style="margin:0;font-size:14px;color:{_INK_SECONDARY};">
      Bạn đã sẵn sàng tận dụng tối đa 300 lượt trợ lý AI mỗi tháng và theo đuổi song song đến 15 lộ trình học tập.
    </p>
    """

    html_content = _render_branded_html(
        title="Kích hoạt gói Premium thành công",
        preheader=f"Biên lai thanh toán {amount_display} • Gói {plan_label} hiệu lực đến {expires_at_display}.",
        badge_label="THANH TOÁN THÀNH CÔNG",
        badge_tone="success",
        body_html=body_html,
        cta_label="Quản lý gói đăng ký",
        cta_url=settings_url,
        footnote_html=(
            "Vui lòng lưu lại mã giao dịch này để đối chiếu khi cần hỗ trợ từ đội ngũ FocusFlow."
        ),
        frontend_url=base_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)


def render_payment_failed_email(
    full_name: str,
    plan_label: str,
    amount_vnd: int,
    transaction_ref: str,
    failure_reason: str | None,
    status_label: str,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render billing notification when a payment fails, is cancelled, or expires."""
    name = _safe_name(full_name)
    base_url = _normalize_frontend_url(frontend_url)
    checkout_url = f"{base_url}/checkout"
    amount_display = format_vnd(amount_vnd)
    clean_status = _sanitize_header_text(status_label) or "chưa hoàn tất"
    reason_display = (
        failure_reason.strip()
        if failure_reason and failure_reason.strip()
        else "Giao dịch không thể hoàn tất tại cổng thanh toán hoặc đã quá thời gian chờ."
    )
    subject = f"FocusFlow — Giao dịch thanh toán {clean_status}"

    plain_text = (
        f"Xin chào {name},\n\n"
        f"Giao dịch thanh toán gói {plan_label} của bạn hiện ở trạng thái: {clean_status}.\n\n"
        f"- Gói dịch vụ: {plan_label}\n"
        f"- Số tiền: {amount_display}\n"
        f"- Mã giao dịch: {transaction_ref}\n"
        f"- Trạng thái: {clean_status}\n"
        f"- Lý do: {reason_display}\n\n"
        "Tài khoản của bạn chưa bị trừ phí hoặc thay đổi gói dịch vụ. "
        "Nếu ngân hàng/ví điện tử đã ghi nhận trừ tiền, vui lòng giữ lại mã giao dịch để chúng tôi đối soát ngay.\n\n"
        f"Thử thanh toán lại tại: {checkout_url}\n\n"
        "Trân trọng,\n"
        "Đội ngũ FocusFlow\n"
    )

    details_html = _build_detail_rows_html(
        [
            ("Gói đăng ký", plan_label, False),
            ("Số tiền", amount_display, False),
            ("Mã giao dịch", transaction_ref, True),
            ("Trạng thái", clean_status, False),
            ("Chi tiết", reason_display, False),
        ]
    )

    body_html = f"""
    <p style="margin:0 0 16px 0;">
      Xin chào <strong>{_escape(name)}</strong>,
    </p>
    <p style="margin:0 0 18px 0;">
      Rất tiếc, giao dịch nâng cấp gói <strong>{_escape(plan_label)}</strong> của bạn hiện <strong>{_escape(clean_status)}</strong>.
    </p>
    {details_html}
    <p style="margin:0;font-size:14px;color:{_INK_SECONDARY};">
      Bạn có thể tạo phiên thanh toán mới bất cứ lúc nào. Nếu tài khoản ngân hàng hoặc ví điện tử đã bị trừ tiền nhưng gói chưa kích hoạt, hãy gửi mã giao dịch <strong>{_escape(transaction_ref)}</strong> để đội ngũ hỗ trợ đối soát thủ công.
    </p>
    """

    html_content = _render_branded_html(
        title="Giao dịch thanh toán chưa hoàn tất",
        preheader=f"Giao dịch {transaction_ref} ({amount_display}) {clean_status}.",
        badge_label="CHƯA HOÀN TẤT",
        badge_tone="danger",
        body_html=body_html,
        cta_label="Thử thanh toán lại",
        cta_url=checkout_url,
        footnote_html=(
            "Mọi dữ liệu lộ trình và lịch học hiện tại của bạn đều được giữ nguyên an toàn."
        ),
        frontend_url=base_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)


def render_subscription_downgraded_email(
    full_name: str,
    expired_at_display: str,
    max_active_roadmaps: int = 3,
    frontend_url: str = DEFAULT_FRONTEND_URL,
) -> RenderedEmail:
    """Render notification email when an expired Premium subscription reverts to Free."""
    name = _safe_name(full_name)
    base_url = _normalize_frontend_url(frontend_url)
    settings_url = f"{base_url}/settings"
    safe_cap = max(1, int(max_active_roadmaps))
    subject = "FocusFlow — Gói Premium đã hết hạn, chuyển về gói Miễn phí"

    plain_text = (
        f"Xin chào {name},\n\n"
        f"Gói Premium của bạn đã hết hạn vào lúc {expired_at_display} và tài khoản đã tự động chuyển về gói Miễn phí.\n\n"
        "Những thay đổi trên gói Miễn phí:\n"
        "- Hạn mức trợ lý AI: 30 lượt/tháng.\n"
        f"- Lộ trình hoạt động đồng thời: tối đa {safe_cap} lộ trình (hệ thống ưu tiên giữ lại các lộ trình có hạn hoàn thành gần nhất).\n"
        "- Các lộ trình vượt giới hạn chỉ được tạm dừng an toàn và không bị xóa dữ liệu.\n\n"
        f"Bạn có thể gia hạn gói Premium bất cứ lúc nào để mở khóa lại toàn bộ lộ trình tại: {settings_url}\n\n"
        "Trân trọng,\n"
        "Đội ngũ FocusFlow\n"
    )

    details_html = _build_detail_rows_html(
        [
            ("Thời điểm hết hạn", expired_at_display, False),
            ("Gói hiện tại", "Miễn phí (FREE)", False),
            ("Hạn mức AI hàng tháng", "30 lượt / tháng", False),
            ("Lộ trình hoạt động tối đa", f"{safe_cap} lộ trình", False),
        ]
    )

    body_html = f"""
    <p style="margin:0 0 16px 0;">
      Xin chào <strong>{_escape(name)}</strong>,
    </p>
    <p style="margin:0 0 18px 0;">
      Gói Premium của bạn đã hết hạn vào lúc <strong>{_escape(expired_at_display)}</strong>. Tài khoản FocusFlow của bạn đã chuyển về gói Miễn phí theo chính sách chu kỳ dịch vụ.
    </p>
    {details_html}
    <p style="margin:0;font-size:14px;color:{_INK_SECONDARY};">
      Toàn bộ tiến độ và lịch sử học tập của bạn vẫn được lưu giữ nguyên vẹn. Các lộ trình vượt quá giới hạn {safe_cap} lộ trình hoạt động sẽ được tạm dừng theo thứ tự ưu tiên hạn hoàn thành gần nhất và tự động sẵn sàng khi bạn gia hạn lại.
    </p>
    """

    html_content = _render_branded_html(
        title="Gói Premium đã hết hạn",
        preheader=f"Tài khoản của bạn đã chuyển về gói Miễn phí (tối đa {safe_cap} lộ trình hoạt động).",
        badge_label="HẾT HẠN GÓI PREMIUM",
        badge_tone="warning",
        body_html=body_html,
        cta_label="Gia hạn gói Premium",
        cta_url=settings_url,
        footnote_html=(
            "Cảm ơn bạn đã đồng hành cùng FocusFlow Premium. Bạn có thể nâng cấp lại bất kỳ lúc nào tại trang Cài đặt."
        ),
        frontend_url=base_url,
    )
    return RenderedEmail(subject=subject, plain_text=plain_text, html=html_content)
