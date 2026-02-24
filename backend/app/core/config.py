from pydantic import Field
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DEV_JWT_SECRET = "local-dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = Field(default="local", alias="ENV")
    app_name: str = Field(default="EstateOps API", alias="APP_NAME")
    cors_origins: str = Field(
        default="http://localhost:5178,http://127.0.0.1:5178",
        alias="CORS_ORIGINS",
    )

    jwt_secret: str = Field(default=LOCAL_DEV_JWT_SECRET, alias="JWT_SECRET")
    jwt_alg: str = Field(default="HS256", alias="JWT_ALG")
    access_token_expire_minutes: int = Field(default=480, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    allow_demo_users: bool = Field(default=False, alias="ALLOW_DEMO_USERS")
    public_tracking_enabled: bool = Field(default=True, alias="PUBLIC_TRACKING_ENABLED")
    public_tracking_require_pin: bool = Field(default=False, alias="PUBLIC_TRACKING_REQUIRE_PIN")
    public_tracking_pin_salt: str = Field(default="local-public-track-salt", alias="PUBLIC_TRACKING_PIN_SALT")
    public_tracking_rate_limit_per_minute: int = Field(default=30, alias="PUBLIC_TRACKING_RATE_LIMIT_PER_MINUTE")
    email_notifications_enabled: bool = Field(default=False, alias="EMAIL_NOTIFICATIONS_ENABLED")
    smtp_host: str = Field(default="localhost", alias="SMTP_HOST")
    smtp_port: int = Field(default=1025, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_use_tls: bool = Field(default=False, alias="SMTP_USE_TLS")
    email_from_address: str = Field(default="no-reply@estateops.local", alias="EMAIL_FROM_ADDRESS")
    email_subject_prefix: str = Field(default="[EstateOps]", alias="EMAIL_SUBJECT_PREFIX")

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@db:5432/estateops",
        alias="DATABASE_URL",
    )

    seed_data_zip: str = Field(default="/data/estateops_synthetic_dataset.zip", alias="SEED_DATA_ZIP")
    auto_seed_on_startup: bool = Field(default=False, alias="AUTO_SEED_ON_STARTUP")
    reset_db_on_startup: bool = Field(default=False, alias="RESET_DB_ON_STARTUP")

    @model_validator(mode="after")
    def validate_jwt_secret(self):
        if self.env.lower() != "local" and self.jwt_secret == LOCAL_DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET must be set to a non-default value outside local environment.")
        if self.env.lower() != "local":
            if self.allow_demo_users:
                raise ValueError("ALLOW_DEMO_USERS must be false outside local environment.")
            if self.auto_seed_on_startup:
                raise ValueError("AUTO_SEED_ON_STARTUP must be false outside local environment.")
            if self.reset_db_on_startup:
                raise ValueError("RESET_DB_ON_STARTUP must be false outside local environment.")
            if self.public_tracking_enabled and not self.public_tracking_require_pin:
                raise ValueError("PUBLIC_TRACKING_REQUIRE_PIN must be true when public tracking is enabled outside local.")
            if self.email_notifications_enabled and not self.email_from_address.strip():
                raise ValueError("EMAIL_FROM_ADDRESS must be set when email notifications are enabled.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
