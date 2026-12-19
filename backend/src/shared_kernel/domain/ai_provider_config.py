from dataclasses import dataclass, field
from decimal import Decimal
from ipaddress import ip_address
from urllib.parse import urlsplit

from src.shared_kernel.domain.model_pricing import ModelPricingOverride


@dataclass(frozen=True, slots=True)
class SupportedAIProvider:
    id: str
    label: str
    default_base_url: str | None
    suggested_models: tuple[str, ...]


SUPPORTED_AI_PROVIDERS: tuple[SupportedAIProvider, ...] = (
    SupportedAIProvider(
        id="gemini",
        label="Google Gemini / CobHub",
        default_base_url=None,
        suggested_models=("gemini-3.8-flash", "gemini-4-hydrogen", "gemini-2.5-flash"),
    ),
    SupportedAIProvider(
        id="openai",
        label="OpenAI",
        default_base_url="https://api.openai.com/v1",
        suggested_models=("gpt-4o-mini", "gpt-4o", "o3-mini"),
    ),
    SupportedAIProvider(
        id="anthropic",
        label="Anthropic Claude",
        default_base_url="https://api.anthropic.com",
        suggested_models=(
            "claude-sonnet-4-20250514",
            "claude-3-7-sonnet-latest",
            "claude-3-5-haiku-latest",
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class AIProviderConfig:
    provider: str
    model: str
    api_key: str = field(repr=False)
    base_url: str | None = None
    model_low: str | None = None
    model_medium: str | None = None
    model_high: str | None = None
    thinking_control: str = "model_suffix"

    input_price_per_million: Decimal | None = None
    cached_input_price_per_million: Decimal | None = None
    output_price_per_million: Decimal | None = None

    def pricing_override(self, version: str = "ADMIN-PREVIEW") -> ModelPricingOverride | None:
        if (
            self.input_price_per_million is None
            or self.cached_input_price_per_million is None
            or self.output_price_per_million is None
        ):
            return None
        return ModelPricingOverride(
            self.model,
            self.input_price_per_million,
            self.cached_input_price_per_million,
            self.output_price_per_million,
            version,
        )

    def validate(self, environment: str) -> None:
        prices = (
            self.input_price_per_million,
            self.cached_input_price_per_million,
            self.output_price_per_million,
        )
        if any(price is not None for price in prices):
            if any(price is None for price in prices):
                raise ValueError("Nhập đủ ba mức giá hoặc để trống tất cả")
            if any(
                price is not None and (not price.is_finite() or price < 0 or price > 1000000)
                for price in prices
            ):
                raise ValueError("Giá phải hữu hạn, từ 0 đến 1000000 USD mỗi triệu token")

        if self.provider not in {"gemini", "openai", "anthropic"}:
            raise ValueError("Nhà cung cấp AI không hợp lệ")
        if not self.model.strip() or len(self.model) > 200:
            raise ValueError("Cần nhập model (tối đa 200 ký tự)")
        if not self.api_key.strip() and not (
            self.base_url and self.thinking_control == "model_suffix"
        ):
            raise ValueError("Cần nhập API key")
        if self.provider != "gemini" and self.thinking_control != "param":
            raise ValueError("Nhà cung cấp trực tiếp yêu cầu chế độ param")
        if self.thinking_control not in {"model_suffix", "param"}:
            raise ValueError("Chế độ suy luận không hợp lệ")
        if self.thinking_control == "model_suffix" and not self.base_url:
            raise ValueError("CobHub yêu cầu Base URL")
        for model in (self.model_low, self.model_medium, self.model_high):
            if model is not None and (not model.strip() or len(model) > 200):
                raise ValueError("Model theo mức suy luận không hợp lệ")
        if self.base_url:
            validate_endpoint(self.base_url, environment)


def validate_endpoint(url: str, environment: str) -> None:
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Base URL không hợp lệ") from exc
    production = environment.lower() == "production"
    local = host in {"localhost", "127.0.0.1", "host.docker.internal"}
    if (
        not host
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or any(char.isspace() for char in url)
        or (port is not None and port == 0)
        or (parsed.scheme != "https" and not (parsed.scheme == "http" and local and not production))
    ):
        raise ValueError("Base URL phải là HTTPS, không chứa thông tin xác thực hoặc query")
    if host in {"metadata.google.internal", "metadata", "instance-data"}:
        raise ValueError("Không cho phép endpoint metadata")
    if production and (local or host.endswith((".localhost", ".local", ".internal"))):
        raise ValueError("Production không cho phép endpoint nội bộ")
    try:
        address = ip_address(host)
    except ValueError:
        return
    # Link-local/metadata is prohibited in every environment.
    if address.is_link_local or address.is_unspecified or address.is_multicast:
        raise ValueError("Không cho phép địa chỉ metadata hoặc địa chỉ đặc biệt")
    if production and not address.is_global:
        raise ValueError("Production yêu cầu endpoint công khai")
