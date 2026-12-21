from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from src.account.application.dtos.auth import (
    AuthConfigResponseSchema,
    ConfirmPasswordResetCommand,
    ConfirmPasswordResetSchema,
    GoogleAuthCommand,
    GoogleAuthRequestSchema,
    LoginCommand,
    LoginRequestSchema,
    LoginResponseSchema,
    MessageResponseSchema,
    RefreshTokenCommand,
    RefreshTokenRequestSchema,
    RegisterCommand,
    RegisterRequestSchema,
    RequestPasswordResetOtpCommand,
    RequestPasswordResetOtpSchema,
    RequestRegisterOtpCommand,
    ResendRegisterOtpCommand,
    ResendRegisterOtpSchema,
    UserProfileSchema,
    VerifyPasswordResetOtpCommand,
    VerifyPasswordResetOtpResponseSchema,
    VerifyPasswordResetOtpSchema,
    VerifyRegisterOtpCommand,
    VerifyRegisterOtpSchema,
)
from src.account.application.ports.auth_ports import (
    RefreshTokenRepositoryPort,
    TokenProviderPort,
)
from src.account.application.use_cases.auth.google_auth_use_case import (
    GoogleAuthUseCase,
)
from src.account.application.use_cases.auth.login_use_case import (
    LoginUseCase,
)
from src.account.application.use_cases.auth.password_reset_otp_use_case import (
    ConfirmPasswordResetUseCase,
    RequestPasswordResetOtpUseCase,
    VerifyPasswordResetOtpUseCase,
)
from src.account.application.use_cases.auth.refresh_token_use_case import (
    RefreshTokenUseCase,
)
from src.account.application.use_cases.auth.register_otp_use_case import (
    RequestRegisterOtpUseCase,
    ResendRegisterOtpUseCase,
    VerifyRegisterOtpUseCase,
)
from src.account.application.use_cases.auth.register_use_case import (
    RegisterUseCase,
)
from src.account.domain.exceptions.auth_exceptions import (
    AccountLockedError,
    InvalidCredentialsError,
    InvalidOtpError,
    InvalidTokenError,
    RateLimitError,
    SessionStoreUnavailableError,
    UserAlreadyExistsError,
)
from src.account.domain.models.user_consent import hash_ip_address, truncate_user_agent
from src.account.domain.services.session_policy import refresh_family_ttl_seconds
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_confirm_password_reset_use_case,
    get_current_user,
    get_google_auth_use_case,
    get_login_use_case,
    get_refresh_token_repository,
    get_refresh_token_use_case,
    get_register_use_case,
    get_request_password_reset_otp_use_case,
    get_request_register_otp_use_case,
    get_resend_register_otp_use_case,
    get_token_provider,
    get_verify_password_reset_otp_use_case,
    get_verify_register_otp_use_case,
)
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.security.rate_limiter import (
    enforce_rate_limit,
    hash_email,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


_DEV_TEST_ENVIRONMENTS = frozenset({"development", "dev", "test", "local"})
REFRESH_TOKEN_COOKIE_PATH = "/api/v1/auth"


def _is_dev_or_test_environment() -> bool:
    """Return True only in local development or automated test environments."""
    env = (get_settings().environment or "").strip().lower()
    return env in _DEV_TEST_ENVIRONMENTS


def _is_secure_cookie() -> bool:
    """Return True outside local dev/test environments so auth cookies require HTTPS."""
    return not _is_dev_or_test_environment()


def _refresh_cookie_max_age(role: str) -> int:
    settings = get_settings()
    return refresh_family_ttl_seconds(
        role,
        default_days=settings.refresh_token_expire_days,
        admin_max_hours=settings.admin_session_max_hours,
    )


def _set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    access_token_max_age: int,
    refresh_token_max_age: int = 7 * 24 * 3600,
    persistent: bool = True,
) -> None:
    """Set HttpOnly auth cookies with refresh_token scoped strictly to /api/v1/auth.

    When persistent is False (remember_me=False), omits Max-Age so cookies act as
    browser session cookies while keeping server-side JWT and refresh TTLs intact (ADR-008).
    """
    secure = _is_secure_cookie()
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=access_token_max_age if persistent else None,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=refresh_token_max_age if persistent else None,
        path=REFRESH_TOKEN_COOKIE_PATH,
    )


def _clear_auth_cookies(response: Response) -> None:
    """Clear auth cookies including legacy root-path refresh_token for smooth browser migration."""
    secure = _is_secure_cookie()
    response.delete_cookie(
        key="access_token", path="/", secure=secure, httponly=True, samesite="lax"
    )
    response.delete_cookie(
        key="refresh_token",
        path=REFRESH_TOKEN_COOKIE_PATH,
        secure=secure,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        key="refresh_token", path="/", secure=secure, httponly=True, samesite="lax"
    )


def _session_store_unavailable_response() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "code": "SESSION_STORE_UNAVAILABLE",
            "detail": "Dịch vụ phiên đăng nhập tạm thời không khả dụng. Vui lòng thử lại sau.",
        },
    )


@router.get(
    "/config",
    response_model=AuthConfigResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get public authentication configuration",
)
async def get_auth_config() -> AuthConfigResponseSchema:
    settings = get_settings()
    return AuthConfigResponseSchema(
        google_client_id=settings.google_client_id,
        google_sso_enabled=bool(settings.google_client_id.strip()),
    )


@router.post(
    "/login",
    response_model=LoginResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="User Login (UC-AUTH-02)",
)
async def login(
    request: Request,
    payload: LoginRequestSchema,
    response: Response,
    use_case: LoginUseCase = Depends(get_login_use_case),
) -> LoginResponseSchema | JSONResponse:
    """Authenticates credentials using Argon2id, generates HS256 JWT & 7-day Refresh Token."""
    await enforce_rate_limit(request, "auth_login_ip")
    await enforce_rate_limit(request, "auth_login_account", identifier=hash_email(payload.email))
    try:
        cmd = LoginCommand(
            email=payload.email, password=payload.password, remember_me=payload.remember_me
        )
        result = await use_case.execute(cmd)

        _set_auth_cookies(
            response,
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            access_token_max_age=result.expires_in,
            refresh_token_max_age=_refresh_cookie_max_age(result.user.role),
            persistent=payload.remember_me,
        )

        return LoginResponseSchema(
            expires_in=result.expires_in,
            user=UserProfileSchema(
                id=result.user.id,
                email=result.user.email,
                full_name=result.user.full_name,
                role=result.user.role,
                tier=result.user.tier,
                created_at=result.user.created_at,
                requires_consent=result.user.requires_consent,
            ),
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except AccountLockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except SessionStoreUnavailableError:
        return _session_store_unavailable_response()


@router.post(
    "/google",
    response_model=LoginResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Google OAuth 2.0 Single Sign-On (SSO)",
)
async def google_auth(
    request: Request,
    payload: GoogleAuthRequestSchema,
    response: Response,
    use_case: GoogleAuthUseCase = Depends(get_google_auth_use_case),
) -> LoginResponseSchema | JSONResponse:
    """Verifies Google ID Token or Access Token, auto-provisions user if new, issues JWT pair."""
    await enforce_rate_limit(request, "auth_google_ip")
    token = payload.id_token or payload.credential

    if not token and not payload.access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thiếu mã xác thực Google.",
        )

    try:
        cmd = GoogleAuthCommand(id_token=token, access_token=payload.access_token)
        result = await use_case.execute(cmd)

        _set_auth_cookies(
            response,
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            access_token_max_age=result.expires_in,
            refresh_token_max_age=_refresh_cookie_max_age(result.user.role),
        )

        return LoginResponseSchema(
            expires_in=result.expires_in,
            user=UserProfileSchema(
                id=result.user.id,
                email=result.user.email,
                full_name=result.user.full_name,
                role=result.user.role,
                tier=result.user.tier,
                created_at=result.user.created_at,
                requires_consent=result.user.requires_consent,
            ),
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except AccountLockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except SessionStoreUnavailableError:
        return _session_store_unavailable_response()


@router.post(
    "/register",
    response_model=LoginResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="User Registration (Direct fallback — dev/test only)",
)
async def register(
    request: Request,
    payload: RegisterRequestSchema,
    response: Response,
    use_case: RegisterUseCase = Depends(get_register_use_case),
) -> LoginResponseSchema | JSONResponse:
    """Direct registration fallback without OTP (UC-AUTH-01). Disabled in staging/production."""
    await enforce_rate_limit(request, "auth_register_otp_ip")
    if not _is_dev_or_test_environment():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Chức năng đăng ký trực tiếp không qua mã OTP đã bị tắt trong môi trường này. "
                "Vui lòng sử dụng quy trình xác thực email bằng mã OTP."
            ),
        )
    try:
        cmd = RegisterCommand(
            full_name=payload.full_name, email=payload.email, password=payload.password
        )
        result = await use_case.execute(cmd)

        _set_auth_cookies(
            response,
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            access_token_max_age=result.expires_in,
            refresh_token_max_age=_refresh_cookie_max_age(result.user.role),
        )

        return LoginResponseSchema(
            expires_in=result.expires_in,
            user=UserProfileSchema(
                id=result.user.id,
                email=result.user.email,
                full_name=result.user.full_name,
                role=result.user.role,
                tier=result.user.tier,
                created_at=result.user.created_at,
                requires_consent=result.user.requires_consent,
            ),
        )
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except SessionStoreUnavailableError:
        return _session_store_unavailable_response()


# --- OTP REGISTRATION ENDPOINTS ---


@router.post(
    "/register/request-otp",
    response_model=MessageResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Request OTP for User Registration",
)
async def request_register_otp(
    request: Request,
    payload: RegisterRequestSchema,
    use_case: RequestRegisterOtpUseCase = Depends(get_request_register_otp_use_case),
) -> MessageResponseSchema:
    """Step 1: Check duplicate, generate OTP, store in Redis, dispatch email."""
    await enforce_rate_limit(request, "auth_register_otp_ip")
    try:
        client_ip = request.client.host if request.client is not None else None
        cmd = RequestRegisterOtpCommand(
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            terms_privacy_accepted=payload.terms_privacy_accepted,
            age_confirmed_16_plus=payload.age_confirmed_16_plus,
            analytics_consent=payload.analytics_consent,
            policy_version=payload.policy_version,
            ip_hash=hash_ip_address(client_ip),
            user_agent=truncate_user_agent(request.headers.get("user-agent")),
        )
        message = await use_case.execute(cmd)
        return MessageResponseSchema(message=message)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc


@router.post(
    "/register/resend-otp",
    response_model=MessageResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Resend OTP for User Registration",
)
async def resend_register_otp(
    request: Request,
    payload: ResendRegisterOtpSchema,
    use_case: ResendRegisterOtpUseCase = Depends(get_resend_register_otp_use_case),
) -> MessageResponseSchema:
    """Step 1b: Resend fresh OTP using existing Redis registration session."""
    await enforce_rate_limit(request, "auth_register_otp_ip")
    try:
        cmd = ResendRegisterOtpCommand(email=payload.email)
        message = await use_case.execute(cmd)
        return MessageResponseSchema(message=message)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except InvalidOtpError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post(
    "/register/verify-otp",
    response_model=LoginResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Verify OTP and Complete Registration",
)
async def verify_register_otp(
    request: Request,
    payload: VerifyRegisterOtpSchema,
    response: Response,
    use_case: VerifyRegisterOtpUseCase = Depends(get_verify_register_otp_use_case),
) -> LoginResponseSchema | JSONResponse:
    """Step 2: Verify OTP from Redis, write to PostgreSQL, and return JWT tokens."""
    await enforce_rate_limit(request, "auth_verify_otp_ip")
    await enforce_rate_limit(
        request, "auth_verify_otp_account", identifier=hash_email(payload.email)
    )
    try:
        client_ip = request.client.host if request.client is not None else None
        cmd = VerifyRegisterOtpCommand(
            email=payload.email,
            otp_code=payload.otp_code,
            ip_hash=hash_ip_address(client_ip),
            user_agent=truncate_user_agent(request.headers.get("user-agent")),
        )
        result = await use_case.execute(cmd)

        _set_auth_cookies(
            response,
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            access_token_max_age=result.expires_in,
            refresh_token_max_age=_refresh_cookie_max_age(result.user.role),
        )

        return LoginResponseSchema(
            expires_in=result.expires_in,
            user=UserProfileSchema(
                id=result.user.id,
                email=result.user.email,
                full_name=result.user.full_name,
                role=result.user.role,
                tier=result.user.tier,
                created_at=result.user.created_at,
                requires_consent=result.user.requires_consent,
            ),
        )
    except InvalidOtpError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except SessionStoreUnavailableError:
        return _session_store_unavailable_response()


# --- OTP PASSWORD RESET ENDPOINTS ---


@router.post(
    "/password-reset/request-otp",
    response_model=MessageResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Request Password Reset OTP",
)
async def request_password_reset_otp(
    request: Request,
    payload: RequestPasswordResetOtpSchema,
    use_case: RequestPasswordResetOtpUseCase = Depends(get_request_password_reset_otp_use_case),
) -> MessageResponseSchema:
    """Step 1: Check user, generate OTP, store in Redis, dispatch email."""
    await enforce_rate_limit(request, "auth_password_reset_ip")
    await enforce_rate_limit(
        request, "auth_password_reset_account", identifier=hash_email(payload.email)
    )
    try:
        cmd = RequestPasswordResetOtpCommand(email=payload.email)
        message = await use_case.execute(cmd)
        return MessageResponseSchema(message=message)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc


@router.post(
    "/password-reset/verify-otp",
    response_model=VerifyPasswordResetOtpResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Verify OTP for Password Reset (Step 2)",
)
async def verify_password_reset_otp(
    request: Request,
    payload: VerifyPasswordResetOtpSchema,
    use_case: VerifyPasswordResetOtpUseCase = Depends(get_verify_password_reset_otp_use_case),
) -> VerifyPasswordResetOtpResponseSchema:
    """Step 2: Verify reset OTP from Redis, consume it, and issue temporary reset_token."""
    await enforce_rate_limit(request, "auth_password_reset_ip")
    await enforce_rate_limit(
        request, "auth_password_reset_account", identifier=hash_email(payload.email)
    )
    try:
        cmd = VerifyPasswordResetOtpCommand(email=payload.email, otp_code=payload.otp_code)
        result = await use_case.execute(cmd)
        return VerifyPasswordResetOtpResponseSchema(
            message=result.message, reset_token=result.reset_token
        )
    except InvalidOtpError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/password-reset/confirm",
    response_model=MessageResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Confirm Password Reset (Step 3)",
)
async def confirm_password_reset(
    request: Request,
    payload: ConfirmPasswordResetSchema,
    use_case: ConfirmPasswordResetUseCase = Depends(get_confirm_password_reset_use_case),
) -> MessageResponseSchema:
    """Step 3: Verify reset_token (or direct OTP), update password_hash in PostgreSQL with Argon2id."""
    await enforce_rate_limit(request, "auth_password_reset_ip")
    await enforce_rate_limit(
        request, "auth_password_reset_account", identifier=hash_email(payload.email)
    )
    try:
        cmd = ConfirmPasswordResetCommand(
            email=payload.email,
            new_password=payload.new_password,
            reset_token=payload.reset_token,
            otp_code=payload.otp_code,
        )
        message = await use_case.execute(cmd)
        return MessageResponseSchema(message=message)
    except InvalidOtpError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/refresh",
    response_model=LoginResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Refresh Access Token (ADR-008 RTR)",
)
async def refresh_token(
    request: Request,
    response: Response,
    payload: RefreshTokenRequestSchema | None = None,
    use_case: RefreshTokenUseCase = Depends(get_refresh_token_use_case),
) -> LoginResponseSchema | JSONResponse:
    """Consumes existing refresh token, rotates session, and issues fresh JWT access/refresh token pair."""
    await enforce_rate_limit(request, "auth_refresh_ip")
    token = (
        payload.refresh_token if payload and payload.refresh_token else None
    ) or request.cookies.get("refresh_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thiếu mã làm mới phiên đăng nhập.",
        )

    try:
        cmd = RefreshTokenCommand(raw_refresh_token=token)
        result = await use_case.execute(cmd)

        _set_auth_cookies(
            response,
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            access_token_max_age=result.expires_in,
            refresh_token_max_age=_refresh_cookie_max_age(result.user.role),
        )

        return LoginResponseSchema(
            expires_in=result.expires_in,
            user=UserProfileSchema(
                id=result.user.id,
                email=result.user.email,
                full_name=result.user.full_name,
                role=result.user.role,
                tier=result.user.tier,
                created_at=result.user.created_at,
                requires_consent=result.user.requires_consent,
            ),
        )
    except InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except AccountLockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except SessionStoreUnavailableError:
        return _session_store_unavailable_response()


@router.get(
    "/me",
    response_model=UserProfileSchema,
    status_code=status.HTTP_200_OK,
    summary="Get Current Authenticated User",
)
async def get_current_user_profile(
    current_user: UserORM = Depends(get_current_user),
) -> UserProfileSchema:
    """Retrieves profile information for currently authenticated learner."""
    return UserProfileSchema(
        id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        tier=current_user.tier,
        premium_expires_at=getattr(current_user, "premium_expires_at", None),
        created_at=current_user.created_at.isoformat(),
        requires_consent=(
            not bool(getattr(current_user, "age_verified_16_plus", False))
            or not getattr(current_user, "privacy_policy_version", None)
        ),
    )


@router.post("/logout", status_code=status.HTTP_200_OK, summary="User Logout")
async def logout(
    request: Request,
    response: Response,
    token_provider: TokenProviderPort = Depends(get_token_provider),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
) -> dict[str, str]:
    """Clears authentication cookies and invalidates session."""
    raw_refresh_token = request.cookies.get("refresh_token")
    if raw_refresh_token:
        try:
            token_hash = token_provider.hash_token(raw_refresh_token)
            await refresh_token_repo.revoke_refresh_token(token_hash)
        except Exception:
            # Best-effort revocation so logout still clears cookies if Redis is unavailable.
            pass

    _clear_auth_cookies(response)
    return {"message": "Đăng xuất thành công."}
