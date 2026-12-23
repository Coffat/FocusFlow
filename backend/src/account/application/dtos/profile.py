import re
import zoneinfo
from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from src.account.domain.models.user import CURRENT_PRIVACY_POLICY_VERSION


class UpdateProfileRequestDTO(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    timezone: str = Field(default="Asia/Ho_Chi_Minh")

    @field_validator("full_name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        if v not in zoneinfo.available_timezones():
            raise ValueError(f"Múi giờ '{v}' không hợp lệ.")
        return v


class LearnerSrlProfileDTO(BaseModel):
    total_completed_sessions: int = 0
    is_cold_start: bool = True
    min_sessions_required: int = 3
    optimal_focus_duration_mins: int | None = None
    estimation_bias_factor: float | None = None
    weekly_completion_rate: float = 0.0
    peak_productivity_slots: list[str] = Field(default_factory=list)
    last_aggregated_at: datetime | None = None


class ProfileResponseDTO(BaseModel):
    id: str
    email: str
    full_name: str
    timezone: str
    role: str
    tier: str
    premium_expires_at: datetime | None = None
    created_at: str
    srl_profile: LearnerSrlProfileDTO | None = None
    requires_consent: bool = False
    learner_memory_enabled: bool = True
    analytics_consent_enabled: bool = False
    processing_restricted: bool = False
    age_verified_16_plus: bool = False
    privacy_policy_version: str | None = None


class AIQuotaResponseDTO(BaseModel):
    monthly_limit: int
    used_calls: int
    reserved_calls: int
    remaining_calls: int
    tokens_consumed: int
    cycle_start: str
    cycle_end: str


class ChangePasswordRequestDTO(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_new_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Mật khẩu phải có tối thiểu 8 ký tự.")
        if not re.search(r"[a-z]", v):
            raise ValueError("Mật khẩu phải chứa ít nhất 1 chữ cái in thường.")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Mật khẩu phải chứa ít nhất 1 chữ cái in hoa.")
        if not re.search(r"\d", v):
            raise ValueError("Mật khẩu phải chứa ít nhất 1 chữ số.")
        if not re.search(r"[^a-zA-Z0-9]", v):
            raise ValueError("Mật khẩu phải chứa ít nhất 1 ký tự đặc biệt.")
        return v


class DeleteAccountRequestDTO(BaseModel):
    current_password: str | None = None
    otp_code: str | None = Field(default=None, min_length=6, max_length=6)
    confirm_permanent_deletion: bool

    @field_validator("confirm_permanent_deletion")
    @classmethod
    def must_confirm(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("Cần xác nhận xóa vĩnh viễn tài khoản.")
        return v

    @model_validator(mode="after")
    def require_password_or_otp(self) -> Self:
        has_pwd = bool(self.current_password and self.current_password.strip())
        has_otp = bool(self.otp_code and self.otp_code.strip())
        if not has_pwd and not has_otp:
            raise ValueError("Vui lòng nhập mật khẩu hiện tại hoặc mã OTP xác thực.")
        return self


class ConsentRecordDTO(BaseModel):
    id: str
    purpose: str
    granted: bool
    policy_version: str
    source: str
    created_at: datetime


class PrivacySettingsResponseDTO(BaseModel):
    learner_memory_enabled: bool
    analytics_consent_enabled: bool
    processing_restricted: bool
    age_verified_16_plus: bool
    privacy_policy_version: str | None = None
    requires_consent: bool
    consent_history: list[ConsentRecordDTO] = Field(default_factory=list)


class UpdatePrivacySettingsRequestDTO(BaseModel):
    learner_memory_enabled: bool | None = None
    analytics_consent_enabled: bool | None = None
    processing_restricted: bool | None = None


class AcceptConsentsRequestDTO(BaseModel):
    terms_privacy_accepted: bool
    age_confirmed_16_plus: bool
    analytics_consent: bool = False
    policy_version: str = Field(default=CURRENT_PRIVACY_POLICY_VERSION, max_length=32)

    @field_validator("terms_privacy_accepted")
    @classmethod
    def must_accept_terms_privacy(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("Bạn phải đồng ý Điều khoản sử dụng và Chính sách bảo mật.")
        return v

    @field_validator("age_confirmed_16_plus")
    @classmethod
    def must_confirm_age_16_plus(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError(
                "Bạn phải xác nhận từ đủ 16 tuổi trở lên để sử dụng FocusFlow theo PDPL."
            )
        return v


class DeleteAiMemoryResponseDTO(BaseModel):
    deleted_memory_items: int
    deleted_concept_masteries: int
