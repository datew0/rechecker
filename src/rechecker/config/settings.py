from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):

    openai_base_url: str | None = None
    openai_api_key: str

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

settings = Settings()