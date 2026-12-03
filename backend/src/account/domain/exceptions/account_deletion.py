"""Domain errors for GDPR account deletion (FR-PROFILE-002)."""


class AccountDeletionError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AccountDeletionNotFoundError(AccountDeletionError):
    """User no longer exists or is already deleted."""


class AccountDeletionInvalidPasswordError(AccountDeletionError):
    """Supplied current password does not match."""


class AccountDeletionForbiddenError(AccountDeletionError):
    """Admin accounts cannot self-delete."""


class AccountDeletionBlockedError(AccountDeletionError):
    """Pending payment transactions block deletion."""
