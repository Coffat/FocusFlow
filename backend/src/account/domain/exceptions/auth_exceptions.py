class AuthError(Exception):
    """Base exception for all authentication and authorization errors."""

    pass


class InvalidCredentialsError(AuthError):
    """Raised when email or password verification fails (UC-AUTH-02)."""

    def __init__(self, message: str = "Email hoặc mật khẩu không chính xác."):
        super().__init__(message)


class AccountLockedError(AuthError):
    """Raised when an account is marked as locked (UC-AUTH-02)."""

    def __init__(self, message: str = "Tài khoản hiện đang bị khóa hoặc tạm ngừng."):
        super().__init__(message)


class UserAlreadyExistsError(AuthError):
    """Raised during registration when an email is already registered."""

    def __init__(self, message: str = "Email này đã được đăng ký tài khoản."):
        super().__init__(message)


class TokenExpiredError(AuthError):
    """Raised when JWT token has expired."""

    def __init__(self, message: str = "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."):
        super().__init__(message)


class InvalidTokenError(AuthError):
    """Raised when JWT signature or claims are invalid."""

    def __init__(self, message: str = "Phiên đăng nhập không hợp lệ."):
        super().__init__(message)


class RateLimitError(AuthError):
    """Raised when an operation violates rate limits or cooldown windows."""

    def __init__(self, message: str = "Bạn thao tác quá nhanh. Vui lòng thử lại sau."):
        super().__init__(message)


class InvalidOtpError(AuthError):
    """Raised when OTP code verification fails or code has expired."""

    def __init__(self, message: str = "Mã xác thực không hợp lệ hoặc đã hết hạn."):
        super().__init__(message)


class SessionStoreUnavailableError(AuthError):
    """Raised when the backing session store (Redis) is unreachable or fails during token rotation."""

    def __init__(
        self,
        message: str = "Dịch vụ phiên đăng nhập tạm thời không khả dụng. Vui lòng thử lại sau.",
    ):
        super().__init__(message)
