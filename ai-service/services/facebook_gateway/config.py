import re
from functools import lru_cache

from pydantic import field_validator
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
    facebook_scopes: str = (
        "pages_show_list,pages_read_engagement,pages_manage_posts"
    )

    state_signing_secret: str
    token_encryption_key: str
    database_path: str = "./data/facebook_gateway.db"
    ffmpeg_binary: str = "ffmpeg"
    ffmpeg_startup_grace_seconds: float = 2.0
    graph_timeout_seconds: float = 30.0

    @field_validator("facebook_graph_api_version")
    @classmethod
    def validate_graph_version(cls, value: str) -> str:
        version = value.strip().strip("/")
        if not re.fullmatch(r"v\d+\.\d+", version):
            raise ValueError("must look like vXX.0 and be a currently supported version")
        return version

    @field_validator("state_signing_secret")
    @classmethod
    def validate_state_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("must contain at least 32 characters")
        return value

    @property
    def graph_base_url(self) -> str:
        return f"https://graph.facebook.com/{self.facebook_graph_api_version}"

    @property
    def facebook_dialog_base_url(self) -> str:
        return f"https://www.facebook.com/{self.facebook_graph_api_version}"

    @property
    def parsed_cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def parsed_facebook_scopes(self) -> list[str]:
        return [item.strip() for item in self.facebook_scopes.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
