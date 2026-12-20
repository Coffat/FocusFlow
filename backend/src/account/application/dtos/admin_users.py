"""DTOs for Admin user, tier and AI-quota management (UC-26)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AdminUserQuotaDTO(BaseModel):
    monthly_limit: int
    used_calls: int
    reserved_calls: int


class AdminUserDTO(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    tier: Literal["FREE", "PREMIUM"]
    premium_expires_at: datetime | None = None
    is_locked: bool
    created_at: datetime
    quota: AdminUserQuotaDTO | None = None
    active_roadmaps: int = 0


class AdminUserListDTO(BaseModel):
    items: list[AdminUserDTO]
    total: int


class AdminLockUserRequestDTO(BaseModel):
    is_locked: bool
    reason: str = Field(min_length=3, max_length=500)


class AdminChangeTierRequestDTO(BaseModel):
    tier: Literal["FREE", "PREMIUM"]
    duration_days: int = Field(default=30, ge=1, le=366)
    reason: str = Field(min_length=3, max_length=500)


class AdminUpdateQuotaRequestDTO(BaseModel):
    monthly_limit: int | None = Field(default=None, ge=1, le=1000)
    reset_used_calls: bool = False
    reason: str = Field(min_length=3, max_length=500)


class AdminRevealPiiRequestDTO(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class AdminRevealPiiResponseDTO(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    reason: str
    revealed_at: datetime
