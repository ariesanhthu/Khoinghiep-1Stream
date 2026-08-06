from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl, field_validator


class ChannelStatus(StrEnum):
    READY = "ready"
    PERMISSION_ERROR = "permission_error"
    TOKEN_EXPIRED = "token_expired"
    DISCONNECTED = "disconnected"


class SessionStatus(StrEnum):
    PREPARING = "preparing"
    STREAMING = "streaming"
    PARTIAL_FAILURE = "partial_failure"
    FAILED = "failed"
    STOPPING = "stopping"
    STOPPED = "stopped"


class DestinationStatus(StrEnum):
    CREATING = "creating"
    READY = "ready"
    STREAMING = "streaming"
    FAILED = "failed"
    STOPPED = "stopped"


class FacebookChannel(BaseModel):
    channel_id: str
    workspace_id: str
    facebook_page_id: str
    page_name: str
    page_picture_url: str | None = None
    status: ChannelStatus
    connected_at: datetime
    updated_at: datetime


class CreateLiveSessionRequest(BaseModel):
    workspace_id: str = Field(min_length=1, max_length=100)
    channel_ids: list[str] = Field(min_length=2, max_length=10)
    source_url: HttpUrl
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=5000)

    @field_validator("channel_ids")
    @classmethod
    def require_distinct_channels(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Facebook channel IDs must be distinct")
        return value

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be blank")
        return title


class LiveDestination(BaseModel):
    channel_id: str
    facebook_page_id: str
    page_name: str
    live_video_id: str | None = None
    status: DestinationStatus
    error: str | None = None


class LiveSession(BaseModel):
    session_id: str
    workspace_id: str
    source_url: str
    title: str
    description: str
    status: SessionStatus
    destinations: list[LiveDestination]
    created_at: datetime
    updated_at: datetime
