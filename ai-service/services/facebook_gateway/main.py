import asyncio
import logging
import shutil
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from .config import Settings, get_settings
from .facebook_client import FacebookClient, FacebookGraphError
from .models import (
    ChannelStatus,
    CreateLiveSessionRequest,
    DestinationStatus,
    FacebookChannel,
    LiveDestination,
    LiveSession,
    SessionStatus,
)
from .security import SignedState, TokenCipher
from .store import GatewayStore
from .stream_manager import StreamManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
# OAuth codes/tokens are query parameters in Meta's token exchange flow. Do not
# let generic HTTP or access loggers print full URLs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("uvicorn.access").disabled = True


def create_app(
    app_settings: Settings | None = None,
    *,
    app_store: GatewayStore | None = None,
    facebook_client: FacebookClient | None = None,
    stream_manager: StreamManager | None = None,
) -> FastAPI:
    settings = app_settings or get_settings()
    store = app_store or GatewayStore(settings.database_path)
    cipher = TokenCipher(settings.token_encryption_key)
    state_signer = SignedState(settings.state_signing_secret)
    facebook = facebook_client or FacebookClient(
        app_id=settings.facebook_app_id,
        app_secret=settings.facebook_app_secret,
        redirect_uri=settings.facebook_redirect_uri,
        graph_base_url=settings.graph_base_url,
        dialog_base_url=settings.facebook_dialog_base_url,
        scopes=settings.parsed_facebook_scopes,
        timeout_seconds=settings.graph_timeout_seconds,
    )
    streams = stream_manager or StreamManager(
        settings.ffmpeg_binary,
        startup_grace_seconds=settings.ffmpeg_startup_grace_seconds,
    )
    session_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def end_destinations(
        session: LiveSession,
        token_overrides: dict[str, str] | None = None,
    ) -> bool:
        all_stopped = True
        for destination in session.destinations:
            if not destination.live_video_id:
                destination.status = DestinationStatus.STOPPED
                continue
            try:
                token = (token_overrides or {}).get(destination.channel_id)
                if not token:
                    _, encrypted_token = store.get_channel(
                        session.workspace_id, destination.channel_id
                    )
                    token = cipher.decrypt(encrypted_token)
                await facebook.end_live_video(
                    live_video_id=destination.live_video_id,
                    page_access_token=token,
                )
                destination.status = DestinationStatus.STOPPED
                destination.error = None
            except (KeyError, ValueError, FacebookGraphError) as exc:
                all_stopped = False
                destination.status = DestinationStatus.FAILED
                destination.error = _public_error(exc)
                logger.warning(
                    "Unable to end Facebook destination session=%s page=%s: %s",
                    session.session_id,
                    destination.facebook_page_id,
                    _public_error(exc),
                )
        return all_stopped

    async def stop_session(session_id: str) -> LiveSession:
        async with session_locks[session_id]:
            try:
                session = store.get_session(session_id)
            except KeyError as exc:
                raise HTTPException(
                    status_code=404, detail="Live session not found"
                ) from exc
            if session.status == SessionStatus.STOPPED:
                return session

            session.status = SessionStatus.STOPPING
            store.save_session(session)
            await streams.stop(session_id)
            all_stopped = await end_destinations(session)
            session.status = (
                SessionStatus.STOPPED
                if all_stopped
                else SessionStatus.PARTIAL_FAILURE
            )
            store.save_session(session)
            return session

    async def handle_stream_exit(
        session_id: str, return_code: int, stderr_summary: str
    ) -> None:
        async with session_locks[session_id]:
            try:
                session = store.get_session(session_id)
            except KeyError:
                return
            if session.status != SessionStatus.STREAMING:
                return
            logger.warning(
                "FFmpeg exited session=%s code=%s detail=%s",
                session_id,
                return_code,
                stderr_summary[-1000:],
            )
            session.status = SessionStatus.STOPPING
            store.save_session(session)
            all_stopped = await end_destinations(session)
            if return_code == 0 and all_stopped:
                session.status = SessionStatus.STOPPED
            elif all_stopped:
                session.status = SessionStatus.FAILED
            else:
                session.status = SessionStatus.PARTIAL_FAILURE
            if return_code != 0:
                for destination in session.destinations:
                    if destination.status == DestinationStatus.STOPPED:
                        destination.error = "The streaming process exited unexpectedly"
            store.save_session(session)

    streams.set_exit_callback(handle_stream_exit)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        for active_session in store.list_active_sessions():
            try:
                await stop_session(active_session.session_id)
            except Exception:
                logger.exception(
                    "Unable to stop active session during shutdown: %s",
                    active_session.session_id,
                )
        await streams.stop_all()
        await facebook.close()
        store.close()

    app = FastAPI(
        title="1Stream Facebook Gateway",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.parsed_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "facebook-gateway",
            "graph_api_version": settings.facebook_graph_api_version,
        }

    @app.get("/ready")
    async def ready() -> dict[str, str]:
        binary_exists = shutil.which(settings.ffmpeg_binary) is not None
        if not binary_exists and Path(settings.ffmpeg_binary).is_file():
            binary_exists = True
        if not binary_exists:
            raise HTTPException(status_code=503, detail="FFmpeg is not available")
        return {"status": "ready"}

    @app.get("/api/v1/facebook/oauth/start")
    async def oauth_start(
        workspace_id: str = Query(min_length=1, max_length=100),
    ) -> dict[str, str]:
        state_value = state_signer.dumps({"workspace_id": workspace_id})
        return {"authorization_url": facebook.build_oauth_url(state_value)}

    @app.get("/api/v1/facebook/oauth/callback")
    async def oauth_callback(
        state: str | None = None,
        code: str | None = None,
        error: str | None = None,
        error_reason: str | None = None,
    ) -> RedirectResponse:
        if not state:
            return _oauth_redirect(settings.frontend_url, "error", "missing_state")
        try:
            payload = state_signer.loads(state)
            workspace_id = str(payload["workspace_id"])
            if error or error_reason:
                return _oauth_redirect(settings.frontend_url, "error", "access_denied")
            if not code:
                return _oauth_redirect(settings.frontend_url, "error", "missing_code")

            short_token = await facebook.exchange_code(code)
            long_token = await facebook.exchange_long_lived_user_token(short_token)
            pages = await facebook.list_pages(long_token)
            ready_count = 0
            for page in pages:
                channel_status = (
                    ChannelStatus.READY
                    if page.can_create_content
                    else ChannelStatus.PERMISSION_ERROR
                )
                if channel_status == ChannelStatus.READY:
                    ready_count += 1
                store.upsert_channel(
                    workspace_id=workspace_id,
                    facebook_page_id=page.page_id,
                    page_name=page.name,
                    page_picture_url=page.picture_url,
                    encrypted_page_token=cipher.encrypt(page.access_token),
                    status=channel_status,
                )
        except (ValueError, KeyError, FacebookGraphError) as exc:
            logger.warning("Facebook OAuth callback failed: %s", _public_error(exc))
            return _oauth_redirect(settings.frontend_url, "error", "facebook_oauth_failed")

        query = urlencode(
            {"facebook": "connected", "count": len(pages), "ready": ready_count}
        )
        return RedirectResponse(f"{settings.frontend_url}/facebook/channels?{query}")

    @app.get("/api/v1/facebook/channels")
    async def list_channels(workspace_id: str = Query(min_length=1)) -> dict:
        return {"items": store.list_channels(workspace_id)}

    @app.delete(
        "/api/v1/facebook/channels/{channel_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    async def disconnect_channel(
        channel_id: str, workspace_id: str = Query(min_length=1)
    ) -> None:
        if store.channel_has_active_session(workspace_id, channel_id):
            raise HTTPException(
                status_code=409,
                detail="Stop the active live session before disconnecting this Page",
            )
        if not store.disconnect_channel(workspace_id, channel_id):
            raise HTTPException(status_code=404, detail="Facebook channel not found")

    @app.post(
        "/api/v1/facebook/live-sessions",
        response_model=LiveSession,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_live_session(request: CreateLiveSessionRequest) -> LiveSession:
        resolved: list[tuple[FacebookChannel, str]] = []
        for channel_id in request.channel_ids:
            try:
                channel, encrypted_token = store.get_channel(
                    request.workspace_id, channel_id
                )
            except KeyError as exc:
                raise HTTPException(
                    status_code=404, detail=f"Channel not found: {channel_id}"
                ) from exc
            if channel.status != ChannelStatus.READY:
                raise HTTPException(
                    status_code=409, detail=f"Channel is not ready: {channel_id}"
                )
            try:
                page_token = cipher.decrypt(encrypted_token)
            except ValueError as exc:
                store.set_channel_status(
                    request.workspace_id, channel_id, ChannelStatus.TOKEN_EXPIRED
                )
                raise HTTPException(
                    status_code=409, detail=f"Channel token is unavailable: {channel_id}"
                ) from exc
            resolved.append((channel, page_token))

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
        tokens = {channel.channel_id: token for channel, token in resolved}
        output_urls: list[str] = []

        try:
            for destination, (channel, token) in zip(
                session.destinations, resolved, strict=True
            ):
                try:
                    created = await facebook.create_live_video(
                        page_id=channel.facebook_page_id,
                        page_access_token=token,
                        title=request.title,
                        description=request.description,
                    )
                except FacebookGraphError as exc:
                    destination.status = DestinationStatus.FAILED
                    destination.error = exc.public_message
                    _update_channel_status_from_graph_error(
                        store, request.workspace_id, channel.channel_id, exc
                    )
                    raise
                destination.live_video_id = created.live_video_id
                destination.status = DestinationStatus.READY
                output_urls.append(created.secure_stream_url)
                store.save_session(session)

            await streams.start(
                session_id=session.session_id,
                source_url=session.source_url,
                output_urls=output_urls,
            )
            for destination in session.destinations:
                destination.status = DestinationStatus.STREAMING
                destination.error = None
            session.status = SessionStatus.STREAMING
            store.save_session(session)
            logger.info(
                "Started Facebook multistream session=%s destinations=%s",
                session.session_id,
                len(session.destinations),
            )
            return session
        except (FacebookGraphError, RuntimeError, OSError, ValueError) as exc:
            logger.warning(
                "Unable to start Facebook multistream session=%s: %s",
                session.session_id,
                _public_error(exc),
            )
            await streams.stop(session.session_id)
            await end_destinations(session, tokens)
            for destination in session.destinations:
                if destination.status == DestinationStatus.CREATING:
                    destination.status = DestinationStatus.FAILED
                    destination.error = "Destination was not created"
            session.status = SessionStatus.FAILED
            store.save_session(session)
            raise HTTPException(status_code=502, detail=_public_error(exc)) from exc

    @app.get(
        "/api/v1/facebook/live-sessions/{session_id}",
        response_model=LiveSession,
    )
    async def get_live_session(session_id: str) -> LiveSession:
        try:
            return store.get_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Live session not found") from exc

    @app.post(
        "/api/v1/facebook/live-sessions/{session_id}/stop",
        response_model=LiveSession,
    )
    async def stop_live_session(session_id: str) -> LiveSession:
        session = await stop_session(session_id)
        logger.info("Stopped Facebook multistream session=%s", session_id)
        return session

    return app


def _public_error(exc: Exception) -> str:
    if isinstance(exc, FacebookGraphError):
        return exc.public_message
    if isinstance(exc, RuntimeError) and str(exc).startswith("FFmpeg exited"):
        return "FFmpeg could not read the source or open Facebook RTMPS outputs"
    if isinstance(exc, OSError):
        return "The streaming process could not be started"
    return str(exc)[:300]


def _update_channel_status_from_graph_error(
    store: GatewayStore,
    workspace_id: str,
    channel_id: str,
    exc: FacebookGraphError,
) -> None:
    if exc.is_token_error:
        store.set_channel_status(workspace_id, channel_id, ChannelStatus.TOKEN_EXPIRED)
    elif exc.is_permission_error:
        store.set_channel_status(workspace_id, channel_id, ChannelStatus.PERMISSION_ERROR)


def _oauth_redirect(frontend_url: str, result: str, reason: str) -> RedirectResponse:
    query = urlencode({"facebook": result, "reason": reason})
    return RedirectResponse(f"{frontend_url}/facebook/channels?{query}")


app = create_app()
