"""Application configuration read from the environment.

No credential is ever hard-coded here. Every secret comes from the process
environment or from an untracked ``.env`` file; ``.env.example`` documents the
names with placeholder values only.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent

# Values that are documented placeholders, not usable credentials.
PLACEHOLDER_VALUES = frozenset(
    {
        "",
        "api_di_groq",
        "changeme",
        "change-me",
        "placeholder",
        "your-key-here",
        "your_key_here",
        "your-anon-key",
        "your-service-role-key",
        "your-jwt-secret",
        "todo",
    }
)


def _is_real_secret(value: str | None) -> bool:
    return (value or "").strip().lower() not in PLACEHOLDER_VALUES


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


class Settings(BaseSettings):
    """Runtime configuration.

    The service must be able to boot with no Supabase project configured: in
    that state data endpoints answer ``503 supabase_not_configured`` instead of
    crashing, and ``/health`` reports which dependencies are missing.
    """

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        str_strip_whitespace=True,
    )

    @field_validator("app_env")
    @classmethod
    def _known_env(cls, value: str) -> str:
        """Only the environments the app knows how to behave in."""
        allowed = {
            "local",
            "test",
            "dev",
            "development",
            "staging",
            "preview",
            "production",
            "prod",
        }
        candidate = (value or "").strip().lower()
        if candidate and candidate not in allowed:
            raise ValueError(f"APP_ENV non valido: {value}")
        return candidate

    # --- application -----------------------------------------------------
    # Required: an unset environment is a boot error, never a silent default.
    # preview: un deploy pubblico di verifica, trattato come "deployed"
    # (niente /docs, stessi controlli di configurazione della produzione).
    app_env: str = ""
    log_level: str = "INFO"
    api_prefix: str = "/v1"
    backend_cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174"
    )

    # --- Demo environment -------------------------------------------------
    # A public demo is opt-in. It exposes /docs, /business/docs and the reset
    # endpoint; it never bypasses authentication or RLS, and every demo row is
    # filtered by `is_demo`.
    demo_mode: bool = False
    # A production boot with DEMO_MODE=true needs a second, explicit signal: a
    # demo password on a public site is a cost, not a convenience.
    demo_confirm_production: bool = False
    demo_match_runs_per_day: int = 3
    demo_uploads_per_day: int = 5
    demo_tailorings_per_day: int = 20

    # --- Supabase --------------------------------------------------------
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    supabase_jwks_url: str = ""
    supabase_storage_bucket: str = "cv-uploads"

    # --- Authentication ---------------------------------------------------
    # Optional secret for signing the local sign-up CAPTCHA. When empty, the
    # service-role key is used as the signing key.
    captcha_secret: str = ""
    captcha_ttl_seconds: int = 600
    # Where Supabase sends the user after verifying the email. The backend
    # appends the signed pending-consent token and the email to this URL.
    auth_confirm_redirect_url: str = "http://127.0.0.1:5173/auth/conferma"
    # Stateless carrier for consents expressed before confirmation. Empty =
    # CAPTCHA_SECRET, then SUPABASE_SERVICE_ROLE_KEY.
    auth_pending_secret: str = ""
    auth_pending_ttl_seconds: int = 7 * 24 * 60 * 60
    auth_signup_admin_fallback: bool = False
    auth_rate_limit_per_minute: int = 30
    auth_rate_limit_window_seconds: int = 60
    # Per-email brute-force protection, independent from the IP limiter.
    auth_login_rate_limit_per_window: int = 10
    auth_login_window_seconds: int = 15 * 60

    # Anti-abuse caps, enforced by `consume_quota` before the work starts.
    # 0 disables that specific limit. Search and send have no monthly ceiling:
    # they are free and only the daily rate limits below apply.
    quota_monthly_profile: int = 5
    quota_monthly_search: int = 0
    quota_monthly_tailoring: int = 0
    quota_monthly_letter: int = 0
    quota_monthly_send: int = 0
    quota_daily_profile: int = 5
    quota_daily_search: int = 200
    quota_daily_tailoring: int = 0
    quota_daily_letter: int = 0
    quota_daily_send: int = 10

    # Monthly AI credit pool per plan. Tailoring and letter each cost credits;
    # the free plan includes none (the pricing page says so) and there is no
    # purchase flow: extra credits are granted by an admin script.
    ai_credits_free: int = 0
    ai_credits_pack: int = 5
    ai_credits_pass: int = 40
    ai_credits_cost_tailoring: int = 1
    ai_credits_cost_letter: int = 1
    # Esercitazione del colloquio (B2C) e questionario generato (B2B).
    ai_credits_cost_interview: int = 1
    ai_credits_cost_questionnaire: int = 1

    # Public waitlist: no account, so it is limited per IP and per email.
    waitlist_rate_limit_per_hour: int = 10
    waitlist_email_rate_limit_per_day: int = 3

    # Business demo requests: public form, limited per IP and per email.
    business_lead_rate_limit_per_hour: int = 5
    business_lead_email_rate_limit_per_day: int = 2

    # Feedback: free text from the user, so it is both limited and de-duplicated.
    feedback_rate_limit_per_hour: int = 10
    feedback_rate_limit_per_day: int = 30
    feedback_dedupe_minutes: int = 10

    # Per-user limits for expensive operations (LLM, PDF Agent, email).
    search_rate_limit_per_minute: int = 20
    llm_rate_limit_per_minute: int = 10
    upload_rate_limit_per_minute: int = 20
    send_rate_limit_per_minute: int = 5

    # --- Business portal -------------------------------------------------
    # Recipient and allowlist are explicit environment values: no admin
    # address is hard-coded in the repository.
    business_admin_email: str = ""
    business_admin_emails: str = ""
    business_portal_url: str = "http://127.0.0.1:5174"
    # Link pubblici (questionario) e indirizzi mostrati sulle due home.
    # Vuoto: il link usa l'origine della richiesta, così non finisce su localhost.
    public_app_url: str = ""
    support_email: str = "ciao@example.com"
    sales_email: str = "business@example.com"
    questionnaire_ttl_days: int = 14
    business_cors_origins: str = (
        "http://localhost:5174,http://127.0.0.1:5174"
    )
    # sync: run the match inside the request (safe on serverless, where a
    # background task is frozen after the response). worker: leave the run
    # queued for a durable worker, which must exist outside this app.
    business_match_execution_mode: str = "sync"
    business_prefilter_limit: int = 400
    business_max_results: int = 100
    business_match_rate_limit_per_minute: int = 20
    # Writes other than a match (onboarding, job drafts, contact requests).
    business_write_rate_limit_per_minute: int = 30

    # --- LLM providers ---------------------------------------------------
    llm_provider: str = "auto"  # auto | groq | gemini | fake
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    # Hard cap on generated tokens: without it an answer has no price ceiling.
    llm_max_output_tokens: int = 1200
    # Listino del provider, per milione di token. Zero = costo non stimato.
    llm_price_input_usd_per_million: float = 0.0
    llm_price_output_usd_per_million: float = 0.0

    # --- PDF Agent -------------------------------------------------------
    pdf_agent_url: str = ""
    pdf_agent_token: str = ""
    pdf_agent_timeout_seconds: float = 60.0

    # --- Job sources -----------------------------------------------------
    # Catalogo italiano: Remotive (remoto globale) più Adzuna, Jooble e
    # Careerjet filtrati sull'Italia; Jobicy e inPA non richiedono chiavi.
    # Arbeitnow è un portale tedesco: resta disponibile ma spento per default.
    sources_enabled: str = "remotive,adzuna,jooble,careerjet,jobicy,inpa"
    source_timeout_seconds: float = 15.0
    source_max_results: int = 40
    source_rate_limit_per_minute: int = 12
    # Fan-out is parallel with one wall-clock budget: a slow source cannot add
    # its own timeout to every other source.
    source_fanout_budget_seconds: float = 20.0
    source_fanout_workers: int = 4
    # Adzuna: chiave gratuita self-service su developer.adzuna.com.
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "it"
    # Jooble: una chiave per dominio regionale; l'Italia usa it.jooble.org.
    jooble_api_key: str = ""
    jooble_host: str = "it.jooble.org"
    # Careerjet: ``affid`` del conto partner, locale italiano.
    careerjet_affid: str = ""
    careerjet_locale: str = "it_IT"
    # Jobicy: remoto, nessuna chiave; ``geo`` è il paese accettato.
    jobicy_geo: str = "italy"
    # inPA: concorsi della PA dalla REST pubblica di WordPress.
    inpa_base_url: str = "https://www.inpa.gov.it/wp-json/wp/v2/posts"

    # --- Orchestration ---------------------------------------------------
    step_timeout_seconds: float = 120.0
    step_max_attempts: int = 3
    worker_poll_seconds: float = 5.0
    idempotency_ttl_hours: int = 24
    # "sync" executes a run inside the request; "worker" leaves it to the queue.
    run_execution_mode: str = "sync"

    # --- Email / candidature ---------------------------------------------
    # Platform SMTP: the service sends on the user's behalf. MAIL_FROM is the
    # visible sender (display name = candidate), MAIL_SENDER is the ApplyMe
    # envelope domain used in the Sender header, and replies go to the user's
    # confirmed address through Reply-To.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_security: str = "starttls"  # starttls | ssl | none
    smtp_timeout_seconds: float = 20.0
    mail_from: str = ""
    mail_from_name: str = "ApplyMe"
    mail_sender: str = ""

    # --- Uploads ---------------------------------------------------------
    max_cv_bytes: int = 8 * 1024 * 1024
    # Per-user storage quota, applied by the backend (not only by the UI).
    max_cv_documents: int = 5
    max_cv_storage_bytes: int = 25 * 1024 * 1024

    # --- Derived helpers -------------------------------------------------
    @property
    def cors_origins(self) -> list[str]:
        return _split_csv(self.backend_cors_origins)

    @property
    def enabled_sources(self) -> list[str]:
        return _split_csv(self.sources_enabled)

    @property
    def business_origins(self) -> list[str]:
        return _split_csv(self.business_cors_origins)

    @property
    def business_admin_addresses(self) -> list[str]:
        return _split_csv(self.business_admin_emails) or (
            [self.business_admin_email] if self.business_admin_email else []
        )

    @property
    def business_admin_recipient(self) -> str:
        return self.business_admin_email or (
            self.business_admin_addresses[0] if self.business_admin_addresses else ""
        )

    def is_business_admin(self, email: str | None) -> bool:
        candidate = (email or "").strip().lower()
        return bool(candidate) and candidate in {
            address.lower() for address in self.business_admin_addresses
        }

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url) and _is_real_secret(self.supabase_anon_key)

    @property
    def service_role_configured(self) -> bool:
        return self.supabase_configured and _is_real_secret(self.supabase_service_role_key)

    @property
    def jwks_url(self) -> str:
        if self.supabase_jwks_url:
            return self.supabase_jwks_url
        if not self.supabase_url:
            return ""
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def supabase_issuer(self) -> str:
        if not self.supabase_url:
            return ""
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def groq_configured(self) -> bool:
        return _is_real_secret(self.groq_api_key)

    @property
    def gemini_configured(self) -> bool:
        return _is_real_secret(self.gemini_api_key)

    @property
    def pdf_agent_configured(self) -> bool:
        return bool(self.pdf_agent_url)

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and (self.mail_from or self.smtp_username))

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @property
    def is_preview(self) -> bool:
        return self.app_env.lower() in {"preview", "staging"}

    @property
    def is_deployed(self) -> bool:
        """True for anything public: production and preview share the strict boot."""
        return self.is_production or self.is_preview

    @property
    def is_local(self) -> bool:
        return self.app_env.lower() in {"local", "test", "dev", "development"}

    def production_problems(self) -> list[str]:
        """Everything a production boot needs, in one list.

        The secrets must be distinct: reusing the service role key as the
        CAPTCHA or pending-signup secret would let a leaked token do far more
        than sign a redirect.
        """
        problems: list[str] = []
        redirect = self.auth_confirm_redirect_url or ""
        if not redirect or "127.0.0.1" in redirect or "localhost" in redirect:
            problems.append("AUTH_CONFIRM_REDIRECT_URL (url pubblico di conferma)")
        if not _is_real_secret(self.captcha_secret):
            problems.append("CAPTCHA_SECRET")
        elif self.captcha_secret == self.supabase_service_role_key:
            problems.append("CAPTCHA_SECRET (deve essere diverso dalla service role key)")
        if not _is_real_secret(self.auth_pending_secret):
            problems.append("AUTH_PENDING_SECRET")
        elif self.auth_pending_secret in {
            self.supabase_service_role_key,
            self.captcha_secret,
        }:
            problems.append("AUTH_PENDING_SECRET (deve essere un segreto distinto)")
        if not _is_real_secret(self.pdf_agent_token):
            problems.append("PDF_AGENT_TOKEN")
        if not self.groq_configured:
            problems.append("GROQ_API_KEY")
        if self.demo_mode and self.is_production and not self.demo_confirm_production:
            problems.append(
                "DEMO_MODE richiede DEMO_CONFIRM_PRODUCTION=true in produzione"
            )
        return problems

    def missing_dependencies(self) -> list[str]:
        missing: list[str] = []
        if not self.supabase_configured:
            missing.append("supabase")
        if not self.service_role_configured:
            missing.append("supabase_service_role")
        if not self.groq_configured and self.llm_provider in {"auto", "groq"}:
            missing.append("groq")
        if not self.pdf_agent_configured:
            missing.append("pdf_agent")
        return missing


@lru_cache
def get_settings() -> Settings:
    return Settings()
