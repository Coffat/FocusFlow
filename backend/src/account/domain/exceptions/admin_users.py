"""Domain errors for Admin user management (UC-26)."""


class AdminUserError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AdminUserForbiddenError(AdminUserError):
    """Caller is not ADMIN or targets a protected account."""


class AdminUserNotFoundError(AdminUserError):
    """Target user does not exist."""


class AdminUserInvalidOperationError(AdminUserError):
    """Operation violates a business rule (e.g. quota below reserved calls)."""
