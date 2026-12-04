from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables (or a local .env file)."""

    model_config = SettingsConfigDict(env_prefix="MARS_", env_file=".env", extra="ignore")

    environment: str = "local"  # local | staging | production
    version: str = "0.1.0"  # overridden by the CI with the commit SHA


settings = Settings()
