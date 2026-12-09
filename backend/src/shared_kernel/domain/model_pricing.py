from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

_MODEL_SUFFIXES: tuple[str, ...] = (
    "-low",
    "-medium",
    "-high",
    "-thinking",
    "-preview",
    "-latest",
)

ONE_MILLION_TOKENS: Decimal = Decimal("1000000")


def resolve_canonical_gateway_model(model_name: str | None) -> str:
    """Resolve a raw or suffixed gateway model name into its canonical identifier.

    Strips provider prefixes (e.g., 'models/') and suffixes like
    -low, -medium, -high, -thinking, -preview, -latest.
    Maps gemini-4-hydrogen-{low,medium,high} to gemini-4-hydrogen and
    gemini-3.8-flash-{low,medium,high} to gemini-3.8-flash.
    """
    if not model_name:
        return "unknown"

    cleaned = model_name.strip().lower()
    if not cleaned:
        return "unknown"

    if cleaned.startswith("models/"):
        cleaned = cleaned[len("models/") :]

    changed = True
    while changed:
        changed = False
        for suffix in _MODEL_SUFFIXES:
            if cleaned.endswith(suffix):
                cleaned = cleaned[: -len(suffix)]
                changed = True
                break

    return cleaned or "unknown"


@dataclass(frozen=True)
class PricingSchedule:
    """Pricing schedule descriptor for model token consumption."""

    version: str
    effective_start_date: date
    effective_end_date: date
    input_price_per_million: Decimal
    output_price_per_million: Decimal
    gateway_cost_status: Literal["VERIFIED", "UNVERIFIED"] = "UNVERIFIED"
    verification_notes: str = ""
    cached_input_price_per_million: Decimal | None = None
    source_url: str | None = None


# Pricing Schedule Registry
LEGACY_SCHEDULE = PricingSchedule(
    version="2025-LEGACY",
    effective_start_date=date(2025, 1, 1),
    effective_end_date=date(2025, 12, 31),
    input_price_per_million=Decimal("0.075"),
    output_price_per_million=Decimal("0.300"),
    gateway_cost_status="UNVERIFIED",
    verification_notes="Legacy reference schedule (effective through 2025-12-31).",
)

GEMINI_3_8_FLASH_STANDARD_SCHEDULE = PricingSchedule(
    version="2026-Q1-STANDARD",
    effective_start_date=date(2026, 1, 1),
    effective_end_date=date(2026, 12, 31),
    input_price_per_million=Decimal("0.75"),
    output_price_per_million=Decimal("3.75"),
    gateway_cost_status="UNVERIFIED",
    verification_notes="CofHub does not expose automated verified pricing; provider list rates applied.",
)

_LEGACY_MODELS: frozenset[str] = frozenset(
    {
        "gemini-2.5-flash",
        "gemini-1.5-flash",
        "gemini-1.5-pro",
        "gemini-2.0-flash",
    }
)


class UnknownModelPricingError(ValueError):
    """No dated schedule exists; callers must explicitly represent UNPRICED."""


HYDROGEN_STANDARD_SCHEDULE = PricingSchedule(
    version="2026-12-04-HYDROGEN-STANDARD",
    effective_start_date=date(2026, 12, 4),
    effective_end_date=date.max,
    input_price_per_million=Decimal("1.50"),
    cached_input_price_per_million=Decimal("0.075"),
    output_price_per_million=Decimal("7.50"),
    source_url="https://aistudio.google.com/docs/pricing#gemini-4-hydrogen",
    verification_notes="Provider Standard list rates verified 2026-12-04; gateway bill unverified. "
    "Start is verification date, not an asserted launch date. Historical records are unchanged.",
)


def get_pricing_schedule(canonical_model: str, as_of_date: date) -> PricingSchedule:
    canonical_model = resolve_canonical_gateway_model(canonical_model)
    if canonical_model in _LEGACY_MODELS:
        return LEGACY_SCHEDULE
    if canonical_model == "gemini-3.8-flash":
        if as_of_date <= LEGACY_SCHEDULE.effective_end_date:
            return LEGACY_SCHEDULE
        if as_of_date <= GEMINI_3_8_FLASH_STANDARD_SCHEDULE.effective_end_date:
            return GEMINI_3_8_FLASH_STANDARD_SCHEDULE
    if (
        canonical_model == "gemini-4-hydrogen"
        and as_of_date >= HYDROGEN_STANDARD_SCHEDULE.effective_start_date
    ):
        return HYDROGEN_STANDARD_SCHEDULE
    raise UnknownModelPricingError(f"UNPRICED: {canonical_model} at {as_of_date.isoformat()}")


@dataclass(frozen=True, slots=True)
class ModelPricingOverride:
    """Immutable per-workflow quote, scoped to exactly one canonical model."""

    model: str
    input_price_per_million: Decimal
    cached_input_price_per_million: Decimal
    output_price_per_million: Decimal
    version: str

    def schedule_for(self, model: str, on: date) -> PricingSchedule | None:
        if resolve_canonical_gateway_model(model) != resolve_canonical_gateway_model(self.model):
            return None
        return PricingSchedule(
            self.version,
            on,
            on,
            self.input_price_per_million,
            self.output_price_per_million,
            verification_notes="Admin estimate; gateway bill unverified.",
            cached_input_price_per_million=self.cached_input_price_per_million,
        )
