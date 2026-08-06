import logging
from contextlib import asynccontextmanager
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from .config import get_settings
from .facebook_client import FacebookClient, FacebookGraphError
from .models import (
    CreateLiveSessionRequest,
    DestinationStatus,
    LiveDestination,
    LiveSession,
    SessionStatus,
)
from .security import SignedState, TokenCipher
from .store import GatewayStore
from .stream_manager import StreamManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
store = GatewayStore(settings.database_path)
cipher = TokenCipher(settings.token_encryption_key)
state_signer = SignedState(settings.state_signing_secret)
facebook = FacebookClient(
    app_id=settings.facebook_app_id,
    app_secret=settings.facebook_app_secret,
    redirect_uri=settings.facebook_redirect_uri,
    graph_base_url=settings.graph_base_url,
    scopes=settings.facebook_scopes,
)
streams = StreamManager(settings.ffmpeg_binary)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title="1Stream Facebook Gateway", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/facebook/oauth/start")
async def oauth_start(
    workspace_id: str = Query(min_length=1, max_length=100),
) -> dict[str, str]:
    state = state_signer.dumps({"workspace_id": workspace_id})
    return {"authorization_url": facebook.build_oauth_url(state)}


@app.get("/api/v1/facebook/oauth/callback")
async def oauth_callback(code: str, state: str) -> RedirectResponse:
    try:
        payload = state_signer.loads(state)
        workspace_id = str(payload["workspace_id"])
        short_token = await facebook.exchange_code(code)
        long_token = await facebook.exchange_long_lived_user_token(short_token)
        pages = await facebook.list_pages(long_token)
        for page in pages:
            store.upsert_channel(
                workspace_id=workspace_id,
                facebook_page_id=page.page_id,
                page_name=page.name,
                page_picture_url=page.picture_url,
                encrypted_page_token=cipher.encrypt(page.access_token),
            )
    except (ValueError, KeyError, FacebookGraphError) as exc:
        logger.exception("Facebook OAuth callback failed")
        query = urlencode({"facebook": "error", "message": str(exc)})
        return RedirectResponse(f"{settings.frontend_url}/facebook/channels?{query}")

    query = urlencode({"facebook": "connected", "count": len(pages)})
    return RedirectResponse(f"{settings.frontend_url}/facebook/channels?{query}")


@app.get("/api/v1/facebook/channels")
async def list_channels(workspace_id: str = Query(min_length=1)) -> dict:
    return {"items": store.list_channels(workspace_id)}


@app.delete("/api/v1/facebook/channels/{channel_id}", status_code=204)
async def disconnect_channel(channel_id: str, workspace_id: str = Query(min_length=1)):
    if not store.disconnect_channel(workspace_id, channel_id):
        raise HTTPException(status_code=404, detail="Facebook channel not found")


@app.post("/api/v1/facebook/live-sessions", response_model=LiveSession, status_code=201)
async def create_live_session(request: CreateLiveSessionRequest) -> LiveSession:
    resolved = []
    for channel_id in request.channel_ids:
        try:
            channel, encrypted_token = store.get_channel(
                request.workspace_id, channel_id
            )
        except KeyError as exc:
            raise HTTPException(
                status_code=404, detail=f"Channel not found: {channel_id}"
            ) from exc
        if channel.status != "ready":
            raise HTTPException(
                status_code=409, detail=f"Channel is not ready: {channel_id}"
            )
        resolved.append((channel, cipher.decrypt(encrypted_token)))

    session = store.create_session(
        workspace_id=request.workspace_id,
        source_url=str(request.source_url),
        title=request.title,
        description=request.description,
        destinations=[
            LiveDestination(
                channel_id=channel.channel_id,
                facebook_page_id=channel.facebook_page_id,
                page_name=channel.page_name,
                status=DestinationStatus.CREATING,
            )
            for channel, _ in resolved
        ],
    )

    output_urls: list[str] = []
    try:
        for destination, (channel, token) in zip(
            session.destinations, resolved, strict=True
        ):
            created = await facebook.create_live_video(
                page_id=channel.facebook_page_id,
                page_access_token=token,
                title=request.title,
                description=request.description,
            )
            destination.live_video_id = created.live_video_id
            destination.status = DestinationStatus.READY
            output_urls.append(created.stream_url)

        if len(output_urls) < 2:
            raise RuntimeError("Facebook did not return at least two stream destinations")

        await streams.start(
            session_id=session.session_id,
            source_url=session.source_url,
            output_urls=output_urls,
        )
        for destination in session.destinations:
            destination.status = DestinationStatus.STREAMING
        session.status = SessionStatus.STREAMING
    except (FacebookGraphError, RuntimeError, OSError, ValueError) as exc:
        logger.exception("Unable to start Facebook multistream")
        session.status = SessionStatus.FAILED
        for destination in session.destinations:
            if destination.status != DestinationStatus.STREAMING:
                destination.status = DestinationStatus.FAILED
                destination.error = str(exc)
        store.save_session(session)
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    store.save_session(session)
    return session


@app.get(
    "/api/v1/facebook/live-sessions/{session_id}", response_model=LiveSession
)
async def get_live_session(session_id: str) -> LiveSession:
    try:
        return store.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Live session not found") from exc


@app.post(
    "/api/v1/facebook/live-sessions/{session_id}/stop", response_model=LiveSession
)
async def stop_live_session(session_id: str) -> LiveSession:
    try:
        session = store.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Live session not found") from exc

    if session.status == SessionStatus.STOPPED:
        return session

    session.status = SessionStatus.STOPPING
    store.save_session(session)
    await streams.stop(session_id)

    for destination in session.destinations:
        if not destination.live_video_id:
            destination.status = DestinationStatus.STOPPED
            continue
        try:
            _, encrypted_token = store.get_channel(
                session.workspace_id, destination.channel_id
            )
            await facebook.end_live_video(
                live_video_id=destination.live_video_id,
                page_access_token=cipher.decrypt(encrypted_token),
            )
            destination.status = DestinationStatus.STOPPED
        except (KeyError, ValueError, FacebookGraphError) as exc:
            destination.status = DestinationStatus.FAILED
            destination.error = str(exc)

    session.status = (
        SessionStatus.STOPPED
        if all(item.status == DestinationStatus.STOPPED for item in session.destinations)
        else SessionStatus.PARTIAL_FAILURE
    )
    store.save_session(session)
    return session
