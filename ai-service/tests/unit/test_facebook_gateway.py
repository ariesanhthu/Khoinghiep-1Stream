from urllib.parse import parse_qs

import httpx
import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from services.facebook_gateway.facebook_client import FacebookClient, FacebookGraphError
from services.facebook_gateway.models import (
    CreateLiveSessionRequest,
    DestinationStatus,
    LiveDestination,
)
from services.facebook_gateway.security import SignedState, TokenCipher
from services.facebook_gateway.store import GatewayStore
from services.facebook_gateway.stream_manager import StreamManager, _redact


def test_live_session_request_requires_distinct_channels() -> None:
    with pytest.raises(ValidationError):
        CreateLiveSessionRequest(
            workspace_id="demo",
            channel_ids=["same", "same"],
            source_url="https://media.example/video.mp4",
            title="Test live",
        )


def test_signed_state_detects_tampering_and_expiry() -> None:
    signer = SignedState("a" * 32)
    value = signer.dumps({"workspace_id": "demo"})
    assert signer.loads(value)["workspace_id"] == "demo"

    with pytest.raises(ValueError, match="signature"):
        signer.loads(value[:-1] + ("A" if value[-1] != "A" else "B"))

    expired_signer = SignedState("b" * 32, ttl_seconds=-1)
    expired = expired_signer.dumps({"workspace_id": "demo"})
    with pytest.raises(ValueError, match="expired"):
        expired_signer.loads(expired)


def test_token_cipher_round_trip() -> None:
    cipher = TokenCipher(Fernet.generate_key().decode())
    encrypted = cipher.encrypt("page-secret-token")
    assert encrypted != "page-secret-token"
    assert cipher.decrypt(encrypted) == "page-secret-token"


def test_store_upserts_pages_and_protects_workspace(tmp_path) -> None:
    store = GatewayStore(str(tmp_path / "gateway.db"))
    first = store.upsert_channel(
        workspace_id="workspace-a",
        facebook_page_id="page-1",
        page_name="Page One",
        page_picture_url=None,
        encrypted_page_token="encrypted-1",
    )
    updated = store.upsert_channel(
        workspace_id="workspace-a",
        facebook_page_id="page-1",
        page_name="Page One Updated",
        page_picture_url="https://example.test/page.jpg",
        encrypted_page_token="encrypted-2",
    )
    assert updated.channel_id == first.channel_id
    assert updated.page_name == "Page One Updated"
    assert len(store.list_channels("workspace-a")) == 1
    with pytest.raises(KeyError):
        store.get_channel("workspace-b", first.channel_id)

    session = store.create_session(
        workspace_id="workspace-a",
        source_url="https://example.test/video.mp4",
        title="Live",
        description="",
        destinations=[
            LiveDestination(
                channel_id=first.channel_id,
                facebook_page_id="page-1",
                page_name="Page One",
                status=DestinationStatus.CREATING,
            )
        ],
    )
    assert store.channel_has_active_session("workspace-a", first.channel_id)
    session.status = "stopped"
    store.save_session(session)
    assert not store.channel_has_active_session("workspace-a", first.channel_id)
    store.close()


@pytest.mark.asyncio
async def test_facebook_client_paginates_pages_and_uses_bearer_token() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        query = parse_qs(request.url.query.decode())
        if request.url.path.endswith("/me/accounts") and "after" not in query:
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "page-a",
                            "name": "Page A",
                            "access_token": "token-a",
                            "tasks": ["CREATE_CONTENT"],
                        }
                    ],
                    "paging": {
                        "next": "https://graph.facebook.com/next",
                        "cursors": {"after": "cursor-2"},
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "page-b",
                        "name": "Page B",
                        "access_token": "token-b",
                        "tasks": ["ANALYZE"],
                    }
                ]
            },
        )

    client = _facebook_client(httpx.MockTransport(handler))
    pages = await client.list_pages("user-token")
    await client.close()

    assert [page.page_id for page in pages] == ["page-a", "page-b"]
    assert pages[0].can_create_content
    assert not pages[1].can_create_content
    assert len(requests) == 2
    assert requests[0].headers["Authorization"] == "Bearer user-token"
    assert "access_token" not in parse_qs(requests[0].url.query.decode())
    assert "appsecret_proof" in parse_qs(requests[0].url.query.decode())


@pytest.mark.asyncio
async def test_facebook_client_requires_secure_rtmps_ingest() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"id": "live-1", "stream_url": "rtmp://facebook.test/secret"},
        )

    client = _facebook_client(httpx.MockTransport(handler))
    with pytest.raises(FacebookGraphError, match="secure_stream_url"):
        await client.create_live_video(
            page_id="page-a",
            page_access_token="page-token",
            title="Live",
            description="",
        )
    await client.close()


def test_ffmpeg_command_fans_out_and_redacts_urls() -> None:
    command = StreamManager.build_command(
        "ffmpeg",
        "https://media.example/video.mp4",
        [
            "rtmps://live-api-s.facebook.com:443/rtmp/key-a",
            "rtmps://live-api-s.facebook.com:443/rtmp/key-b",
        ],
    )
    assert command.count("-f") == 1
    assert command[-1].count("[f=flv:onfail=ignore") == 2
    assert "key-a" in command[-1] and "key-b" in command[-1]
    assert "secret-key" not in _redact(
        "Unable to write rtmps://live-api-s.facebook.com/rtmp/secret-key"
    )


def _facebook_client(transport: httpx.AsyncBaseTransport) -> FacebookClient:
    return FacebookClient(
        app_id="app-id",
        app_secret="app-secret",
        redirect_uri="https://app.example/callback",
        graph_base_url="https://graph.facebook.com/v26.0",
        dialog_base_url="https://www.facebook.com/v26.0",
        scopes=["pages_show_list", "pages_manage_posts"],
        transport=transport,
    )
