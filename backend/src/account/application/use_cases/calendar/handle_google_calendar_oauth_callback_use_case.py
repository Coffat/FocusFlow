from datetime import UTC, datetime
from uuid import UUID

import httpx

from src.account.application.dtos.calendar import (
    CalendarConnectionResponseDTO,
    CalendarOAuthCallbackRequestDTO,
)
from src.account.application.ports.calendar_connection_repository_port import (
    CalendarConnectionRepositoryPort,
)
from src.account.application.ports.oauth_state_store_port import OAuthStateStorePort
from src.account.domain.models.calendar_connection import CalendarConnection
from src.account.domain.ports.calendar_provider_port import (
    CalendarAuthError,
    CalendarProviderPort,
)
from src.account.domain.services.oauth_state import verify_signed_oauth_state
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import Settings, get_settings
from src.shared_kernel.infrastructure.security.encryption import (
    decrypt_token,
    encrypt_token,
)

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


class HandleGoogleCalendarOAuthCallbackUseCase:
    """Exchange authorization code, encrypt refresh token via Fernet, and initialize CalendarConnection."""

    def __init__(
        self,
        repository: CalendarConnectionRepositoryPort,
        calendar_provider: CalendarProviderPort,
        state_store: OAuthStateStorePort,
        secret_key: str | None = None,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
        uow: AsyncUnitOfWork | None = None,
    ) -> None:
        self._repository = repository
        self._calendar_provider = calendar_provider
        self._state_store = state_store
        self._settings = settings or get_settings()
        self._secret_key = secret_key if secret_key is not None else self._settings.secret_key
        self._http_client = http_client
        self._uow = uow

    async def execute(
        self,
        user_id: UUID,
        request: CalendarOAuthCallbackRequestDTO,
    ) -> CalendarConnectionResponseDTO:
        # Fail closed: require valid HMAC-signed, unexpired, user-bound, one-time OAuth state.
        if not request.state:
            raise CalendarAuthError("Thiếu tham số xác thực liên kết lịch.")

        verified_state = verify_signed_oauth_state(
            state=request.state,
            secret_key=self._secret_key,
            now=datetime.now(UTC),
        )
        if verified_state.user_id != user_id:
            raise CalendarAuthError("Phiên liên kết lịch không hợp lệ hoặc không khớp người dùng.")

        stored_user_id = await self._state_store.consume_nonce(verified_state.nonce)
        if stored_user_id is None or stored_user_id != user_id:
            raise CalendarAuthError(
                "Phiên liên kết lịch không hợp lệ, đã hết hạn hoặc đã được sử dụng."
            )

        sync_type = verified_state.sync_type
        effective_redirect_uri = verified_state.redirect_uri or self._settings.google_redirect_uri

        # Exchange authorization code for refresh token
        provider_name = self._settings.calendar_provider.strip().lower()
        if provider_name not in ("google", "google_calendar"):
            raise CalendarAuthError("Nhà cung cấp lịch được cấu hình hiện chưa được hỗ trợ.")
        if (
            not self._settings.google_client_id.strip()
            or not self._settings.google_client_secret.strip()
        ):
            raise CalendarAuthError(
                "Tính năng liên kết Google Calendar chưa được cấu hình trên hệ thống."
            )

        token_payload = {
            "client_id": self._settings.google_client_id,
            "client_secret": self._settings.google_client_secret,
            "code": request.code,
            "grant_type": "authorization_code",
            "redirect_uri": effective_redirect_uri,
        }
        try:
            if self._http_client is not None:
                resp = await self._http_client.post(GOOGLE_TOKEN_URL, data=token_payload)
            else:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(GOOGLE_TOKEN_URL, data=token_payload)
            if resp.is_error:
                raise CalendarAuthError(
                    "Không thể hoàn tất xác thực với Google Calendar. Vui lòng thử lại."
                )
            data = resp.json()
            refresh_token_opt = data.get("refresh_token")
            if not refresh_token_opt:
                existing = await self._repository.get_by_user_id_and_provider(user_id, "GOOGLE")
                if existing and existing.oauth_refresh_token_encrypted:
                    refresh_token = decrypt_token(
                        existing.oauth_refresh_token_encrypted,
                        key=self._settings.calendar_encryption_key or None,
                    )
                else:
                    raise CalendarAuthError(
                        "Google chưa cấp quyền đồng bộ dài hạn. Vui lòng kết nối và cấp quyền lại."
                    )
            else:
                refresh_token = refresh_token_opt
        except httpx.HTTPError as exc:
            raise CalendarAuthError(
                "Lỗi kết nối mạng khi xác thực với Google Calendar. Vui lòng thử lại sau."
            ) from exc

        encrypted_refresh_token = encrypt_token(
            refresh_token,
            key=self._settings.calendar_encryption_key or None,
        )

        # External calendar setup
        external_cal_id = "primary"
        if sync_type == "two_way":
            try:
                external_cal_id = await self._calendar_provider.create_secondary_calendar(
                    refresh_token=refresh_token,
                    title="FocusFlow",
                )
            except Exception:
                external_cal_id = "primary"

        connection = await self._repository.get_by_user_id_and_provider(user_id, "GOOGLE")
        if connection is None:
            connection = CalendarConnection(
                user_id=user_id,
                provider="GOOGLE",
                external_calendar_id=external_cal_id,
                oauth_refresh_token_encrypted=encrypted_refresh_token,
                sync_status="ACTIVE",
            )
        else:
            connection.oauth_refresh_token_encrypted = encrypted_refresh_token
            connection.source_calendars_json = connection.busy_source_calendar_ids
            connection.external_calendar_id = external_cal_id
            connection.source_calendars_json = connection.busy_source_calendar_ids
            connection.mark_active()

        if self._uow is not None:
            async with self._uow as uow:
                saved = await self._repository.save(connection)
                await uow.commit()
        else:
            saved = await self._repository.save(connection)

        return CalendarConnectionResponseDTO(
            connected=saved.is_active,
            provider=saved.provider,
            sync_status=saved.sync_status,
            external_calendar_id=saved.external_calendar_id,
            source_calendars=saved.source_calendars_json,
            last_synced_at=saved.last_synced_at,
            error_detail=saved.error_detail,
        )
