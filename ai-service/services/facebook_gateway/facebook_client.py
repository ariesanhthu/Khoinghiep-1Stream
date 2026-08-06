import hashlib
import hmac
import re
from dataclasses import dataclass
from urllib.parse import urlencode, urlparse

import httpx


@dataclass(slots=True)
class FacebookPage:
    page_id: str
    name: str
    access_token: str
    picture_url: str | None
    tasks: tuple[str, ...]

    @property
    def can_create_content(self) -> bool:
        return not self.tasks or "CREATE_CONTENT" in self.tasks


@dataclass(slots=True)
class CreatedLiveVideo:
    live_video_id: str
    secure_stream_url: str


class FacebookGraphError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: int | None = None,
        subcode: int | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(_sanitize(message))
        self.code = code
        self.subcode = subcode
        self.status_code = status_code

    @property
    def public_message(self) -> str:
        suffix = f" (Meta code {self.code})" if self.code is not None else ""
        return f"Facebook rejected the request{suffix}"

    @property
    def is_token_error(self) -> bool:
        return self.code == 190

    @property
    def is_permission_error(self) -> bool:
        return self.code in {10, 200, 298}


class FacebookClient:
    def __init__(
        self,
        *,
        app_id: str,
        app_secret: str,
        redirect_uri: str,
        graph_base_url: str,
        dialog_base_url: str,
        scopes: list[str],
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._app_id = app_id
        self._app_secret = app_secret
        self._redirect_uri = redirect_uri
        self._graph_base_url = graph_base_url.rstrip("/")
        self._dialog_base_url = dialog_base_url.rstrip("/")
        self._scopes = scopes
        self._client = httpx.AsyncClient(
            timeout=timeout_seconds,
            transport=transport,
            follow_redirects=False,
        )

    async def close(self) -> None:
        await self._client.aclose()

    def build_oauth_url(self, state: str) -> str:
        query = urlencode(
            {
                "client_id": self._app_id,
                "redirect_uri": self._redirect_uri,
                "state": state,
                "scope": ",".join(self._scopes),
                "response_type": "code",
                "auth_type": "rerequest",
            }
        )
        return f"{self._dialog_base_url}/dialog/oauth?{query}"

    async def exchange_code(self, code: str) -> str:
        payload = await self._request(
            "GET",
            "/oauth/access_token",
            params={
                "client_id": self._app_id,
                "client_secret": self._app_secret,
                "redirect_uri": self._redirect_uri,
                "code": code,
            },
        )
        return self._require(payload, "access_token")

    async def exchange_long_lived_user_token(self, short_token: str) -> str:
        payload = await self._request(
            "GET",
            "/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": self._app_id,
                "client_secret": self._app_secret,
                "fb_exchange_token": short_token,
            },
        )
        return self._require(payload, "access_token")

    async def list_pages(self, user_access_token: str) -> list[FacebookPage]:
        pages: list[FacebookPage] = []
        after: str | None = None
        seen_cursors: set[str] = set()
        while True:
            params: dict[str, object] = {
                "fields": "id,name,access_token,tasks,picture.type(square)",
                "limit": 100,
            }
            if after:
                params["after"] = after
            payload = await self._request(
                "GET",
                "/me/accounts",
                params=params,
                access_token=user_access_token,
            )
            for item in payload.get("data", []):
                if not isinstance(item, dict):
                    continue
                picture = item.get("picture")
                picture_url = (
                    picture.get("data", {}).get("url")
                    if isinstance(picture, dict)
                    else None
                )
                tasks = item.get("tasks", [])
                pages.append(
                    FacebookPage(
                        page_id=self._require(item, "id"),
                        name=self._require(item, "name"),
                        access_token=self._require(item, "access_token"),
                        picture_url=str(picture_url) if picture_url else None,
                        tasks=tuple(str(task) for task in tasks),
                    )
                )

            paging = payload.get("paging", {})
            if not isinstance(paging, dict):
                break
            cursors = paging.get("cursors", {})
            cursors = cursors if isinstance(cursors, dict) else {}
            next_after = cursors.get("after") if paging.get("next") else None
            if not next_after or next_after in seen_cursors:
                break
            seen_cursors.add(str(next_after))
            after = str(next_after)
        return pages

    async def create_live_video(
        self,
        *,
        page_id: str,
        page_access_token: str,
        title: str,
        description: str,
    ) -> CreatedLiveVideo:
        payload = await self._request(
            "POST",
            f"/{page_id}/live_videos",
            params={"fields": "id,secure_stream_url"},
            data={
                "status": "LIVE_NOW",
                "title": title,
                "description": description,
            },
            access_token=page_access_token,
        )
        stream_url = payload.get("secure_stream_url")
        if not stream_url:
            raise FacebookGraphError(
                "Facebook did not return secure_stream_url; RTMPS ingest is required"
            )
        parsed = urlparse(str(stream_url))
        if parsed.scheme.lower() != "rtmps" or not parsed.netloc:
            raise FacebookGraphError("Facebook returned an invalid RTMPS ingest URL")
        return CreatedLiveVideo(
            live_video_id=self._require(payload, "id"),
            secure_stream_url=str(stream_url),
        )

    async def end_live_video(
        self, *, live_video_id: str, page_access_token: str
    ) -> None:
        await self._request(
            "POST",
            f"/{live_video_id}",
            data={"end_live_video": "true"},
            access_token=page_access_token,
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, object] | None = None,
        data: dict[str, object] | None = None,
        access_token: str | None = None,
    ) -> dict:
        request_params = dict(params or {})
        headers: dict[str, str] = {"Accept": "application/json"}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
            request_params["appsecret_proof"] = hmac.new(
                self._app_secret.encode(), access_token.encode(), hashlib.sha256
            ).hexdigest()
        try:
            response = await self._client.request(
                method,
                f"{self._graph_base_url}{path}",
                params=request_params,
                data=data,
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise FacebookGraphError("Unable to reach Facebook Graph API") from exc
        return self._decode(response)

    @staticmethod
    def _decode(response: httpx.Response) -> dict:
        try:
            payload = response.json()
        except ValueError as exc:
            raise FacebookGraphError(
                "Facebook returned a non-JSON response",
                status_code=response.status_code,
            ) from exc
        if not isinstance(payload, dict):
            raise FacebookGraphError(
                "Facebook returned an invalid response",
                status_code=response.status_code,
            )
        if response.is_error or "error" in payload:
            error = payload.get("error") if isinstance(payload.get("error"), dict) else {}
            raise FacebookGraphError(
                str(error.get("message", "Facebook Graph API request failed")),
                code=_as_int(error.get("code")),
                subcode=_as_int(error.get("error_subcode")),
                status_code=response.status_code,
            )
        return payload

    @staticmethod
    def _require(payload: dict, key: str) -> str:
        value = payload.get(key)
        if not value:
            raise FacebookGraphError(f"Facebook response is missing '{key}'")
        return str(value)


def _as_int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _sanitize(message: str) -> str:
    message = re.sub(r"(?i)(access[_ -]?token|appsecret_proof)=[^&\s]+", r"\1=<redacted>", message)
    message = re.sub(r"(?i)rtmps?://\S+", "<redacted-stream-url>", message)
    return message[:500]
