from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_JWT_DEFAULT = "change-me-in-production"


class Settings(BaseSettings):
    """Application settings, loaded from environment / .env. Never hardcode secrets."""

    # Errors about a wrong value must not show the value, it can be a secret.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    # Anything but "development" is treated as production, including a missing value.
    env: str = "production"
    cors_origins: str = "http://localhost:5173"

    # OpenAI (primary LLM reasoning)
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_base_url: str = "https://api.openai.com/v1"

    # OpenRouter (fallback LLM reasoning)
    openrouter_api_key: str = ""
    openrouter_model: str = "openrouter/free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # LLM provider chain: fall back to OpenRouter if OpenAI fails/runs out
    llm_fallback_enabled: bool = True

    # Ingestion sources (optional — fixtures used when absent)
    tmdb_api_key: str = ""
    rawg_api_key: str = ""
    # OMDb: poster fallback when TMDb has none (movies/tv). Blank → placeholder only.
    omdb_api_key: str = ""

    # Database
    database_url: str = "postgresql+psycopg://memorylens:memorylens@localhost:5432/memorylens"

    # Redis, rediss:// for an encrypted connection. Blank: no Redis. The app then keeps no
    # answers and counts its limits in the database.
    redis_url: str = "redis://localhost:6379/0"

    # Auth
    jwt_secret: str = _INSECURE_JWT_DEFAULT
    jwt_access_ttl_min: int = 15
    jwt_refresh_ttl_days: int = 7

    # Limits on the paid search: per user and minute, per user and day, per day in total.
    search_rate_per_min: int = 10
    search_daily_quota: int = 50
    search_daily_total: int = 1000
    # Header in which our own reverse proxy sends the client address, e.g. "x-real-ip".
    # Blank means the socket peer. Set it only if the proxy overwrites that header.
    client_ip_header: str = ""
    # Shared with frontend/middleware.ts, which sends the visitor's address along with it.
    # Needed if the website and the API are separate projects.
    origin_secret: str = ""
    # Shared secret guarding /metrics in production (sent as X-Metrics-Token). Blank
    # in development leaves the endpoint open for local Prometheus scraping.
    metrics_token: str = ""
    # Shared secret guarding /admin/* (sent as X-Admin-Token). Blank disables the
    # admin surface entirely (fail closed) — it must be set to seed a prod catalog.
    admin_token: str = ""

    # Folder with the two local models, filled by scripts/fetch_models.py
    model_dir: str = "models"

    # Retrieval tuning
    rrf_vector_weight: float = 1.0
    rrf_keyword_weight: float = 0.6
    rerank_top_n: int = 12
    hyde_enabled: bool = False
    # Multilingual queries: local embed/rerank models are English-only, so a
    # non-English memory is translated to English for retrieval while the LLM keeps
    # the original text and answers in the user's language.
    translate_enabled: bool = True
    # The title the model names from its own knowledge is used if no catalog match reaches
    # floor + margin (0..100).
    freeform_enabled: bool = True
    freeform_confidence_floor: float = 65.0
    freeform_grey_margin: float = 8.0
    # Below this confidence (0..100) the response carries one question to the user.
    clarify_enabled: bool = True
    clarify_floor: float = 65.0
    # The catalog has no lyrics, so the model names the likely song first and the search
    # looks for that too. One more call per song search.
    song_guess_enabled: bool = True
    # Another model for recognising songs. Blank: the same as everywhere else.
    song_identify_model: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.env.lower() != "development"

    @field_validator("redis_url", "origin_secret")
    @classmethod
    def _without_spaces(cls, value: str) -> str:
        return value.strip()

    @field_validator("redis_url")
    @classmethod
    def _is_a_redis_address(cls, value: str) -> str:
        if value and not value.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must start with redis:// or rediss://, or be blank.")
        return value

    @model_validator(mode="after")
    def _require_strong_secret_in_prod(self) -> "Settings":
        """Fail fast at startup rather than silently signing tokens with the public
        default secret — anyone could forge JWTs. Dev keeps the friendly default."""
        if self.is_production and (
            not self.jwt_secret or self.jwt_secret == _INSECURE_JWT_DEFAULT
        ):
            raise ValueError(
                "JWT_SECRET must be set to a strong random value when ENV is not "
                "'development' (generate one with: openssl rand -hex 32)."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
