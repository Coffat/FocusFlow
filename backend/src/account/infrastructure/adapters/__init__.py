from typing import Any

from src.account.domain.ports.calendar_provider_port import CalendarProviderError
from src.account.infrastructure.adapters.ai_usage_query_adapter import (
    SqlAlchemyAIUsageQueryAdapter,
)
from src.account.infrastructure.adapters.autonomous_quota_facade import AutonomousQuotaFacade
from src.account.infrastructure.adapters.availability_query_adapter import (
    SqlAlchemyAvailabilityQueryAdapter,
)
from src.account.infrastructure.adapters.calendar_connection_query_adapter import (
    SqlAlchemyCalendarConnectionQueryAdapter,
)
from src.account.infrastructure.adapters.google_calendar_adapter import (
    GoogleCalendarAdapter,
)
from src.account.infrastructure.adapters.learner_profile_query_adapter import (
    LearnerProfileQueryAdapter,
    SqlAlchemyLearnerProfileQueryAdapter,
)
from src.account.infrastructure.adapters.quota_facade_adapter import (
    QuotaFacadeAdapter,
    SqlAlchemyQuotaFacadeAdapter,
)
from src.account.infrastructure.adapters.user_query_adapter import (
    SqlAlchemyUserQueryAdapter,
    UserQueryAdapter,
)
from src.account.infrastructure.adapters.weekly_availability_query_adapter import (
    SqlAlchemyWeeklyAvailabilityQueryAdapter,
)
from src.account.infrastructure.repositories.availability_repository import (
    SqlAlchemyAvailabilityRepository,
)
from src.account.infrastructure.repositories.calendar_connection_repository import (
    SqlAlchemyCalendarConnectionRepository,
)
from src.account.infrastructure.repositories.learner_profile_repository import (
    SqlAlchemyLearnerProfileRepository,
)
from src.account.public_api import register_account_port_factories


def _create_availability_query(session: Any) -> SqlAlchemyAvailabilityQueryAdapter:
    return SqlAlchemyAvailabilityQueryAdapter(
        repository=SqlAlchemyAvailabilityRepository(session),
        learner_profiles=SqlAlchemyLearnerProfileRepository(session),
    )


def _create_weekly_availability_query(
    session: Any,
    calendar_provider: Any = None,
) -> SqlAlchemyWeeklyAvailabilityQueryAdapter:
    return SqlAlchemyWeeklyAvailabilityQueryAdapter(
        session=session,
        calendar_repo=SqlAlchemyCalendarConnectionRepository(session),
        calendar_provider=calendar_provider,
    )


def _create_calendar_connection_query(
    session: Any,
    calendar_provider: Any = None,
) -> SqlAlchemyCalendarConnectionQueryAdapter:
    if calendar_provider is None:
        from src.shared_kernel.config import get_settings

        settings = get_settings()
        provider_name = settings.calendar_provider.strip().lower()
        if provider_name not in ("google", "google_calendar"):
            raise CalendarProviderError(
                f"CALENDAR_PROVIDER_NOT_CONFIGURED: Unsupported calendar_provider={settings.calendar_provider!r}. Only 'google' is supported.",
                code="CALENDAR_PROVIDER_NOT_CONFIGURED",
            )
        env_name = settings.environment.strip().lower()
        if (
            env_name in {"development", "dev", "test", "local"}
            and not settings.calendar_encryption_key.strip()
        ):
            calendar_provider = None
        else:
            calendar_provider = GoogleCalendarAdapter(settings=settings)
    repo = SqlAlchemyCalendarConnectionRepository(session)
    return SqlAlchemyCalendarConnectionQueryAdapter(
        repository=repo,
        calendar_provider=calendar_provider,
    )


register_account_port_factories(
    quota_factory=QuotaFacadeAdapter,
    availability_factory=_create_availability_query,
    learner_profile_factory=LearnerProfileQueryAdapter,
    user_query_factory=SqlAlchemyUserQueryAdapter,
    calendar_connection_query_factory=_create_calendar_connection_query,
    weekly_availability_factory=_create_weekly_availability_query,
    ai_usage_query_factory=SqlAlchemyAIUsageQueryAdapter,
    autonomous_quota_factory=AutonomousQuotaFacade,
)

__all__ = [
    "GoogleCalendarAdapter",
    "LearnerProfileQueryAdapter",
    "QuotaFacadeAdapter",
    "SqlAlchemyAIUsageQueryAdapter",
    "SqlAlchemyAvailabilityQueryAdapter",
    "SqlAlchemyCalendarConnectionQueryAdapter",
    "SqlAlchemyLearnerProfileQueryAdapter",
    "SqlAlchemyQuotaFacadeAdapter",
    "SqlAlchemyUserQueryAdapter",
    "SqlAlchemyWeeklyAvailabilityQueryAdapter",
    "UserQueryAdapter",
]
