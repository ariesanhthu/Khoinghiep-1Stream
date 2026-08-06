from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FACEBOOK_GATEWAY_",
        env_file=".env",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = 8003
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173"

    facebook_app_id: str
    facebook_app_secret: str
    facebook_redirect_uri: str = (
        "http://localhost:8003/api/v1/facebook/oauth/callback"
    )
    facebook_graph_api_version: str
    facebook_scopes: str

    state_signing_secret: str
    token_encryption_key: str
    database_path: str = "./data/facebook_gateway.db"
    ffmpeg_binary: str = "ffmpeg"

    @property
    def graph_base_url(self) -> str:
        version = self.facebook_graph_api_version.strip("/")
        return f"https://graph.facebook.com/{version}"

    @property
    def parsed_cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
