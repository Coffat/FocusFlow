from src.evaluation.domain.exceptions.prove_exceptions import (
    ProofAlreadyGradedError,
    ProveGradingUnavailableError,
)


class EvaluationResourceNotFoundError(LookupError):
    """Raised when an evaluation resource or owned roadmap/milestone is not found."""


__all__ = [
    "EvaluationResourceNotFoundError",
    "ProofAlreadyGradedError",
    "ProveGradingUnavailableError",
]
