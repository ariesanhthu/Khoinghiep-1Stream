from dataclasses import dataclass
from urllib.parse import urlencode

import httpx


@dataclass(slots=True)
class FacebookPage:
    page_id: str
    name: str
    access_token: str
    picture_url: str | None


@dataclass(slots=True)
class CreatedLiveVideo:
    live_video_id: str
    stream_url: str


class FacebookGraphError(RuntimeError):
    pass


class FacebookClient:
    def __init__(
        self,
        *,
        app_id: str,
        app_secret: str,
        redirect_uri: str,
        graph_base_url: str,
        scopes: str,
    ) -> None:
        self._app_id = app_id
        self._app_secret = app_secret
        self._redirect_uri = redirect_uri
        self._graph_base_url = graph_base_url.rstrip("/")
        self._scopes = scopes

    def build_oauth_url(self, state: str) -> str:
        query = urlencode(
            {
                "client_id": self._app_id,
                "redirect_uri": self._redirect_uri,
                "state": state,
                "scope": self._scopes,
                "response_type": "code",
            }
        )
        return f"https://www.facebook.com/dialog/oauth?{query}"

    async def exchange_code(self, code: str) -> str:
        payload = await self._get(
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
        payload = await self._get(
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
        payload = await self._get(
            "/me/accounts",
            params={
                "fields": "id,name,access_token,picture.type(square)",
                "limit": 100,
                "access_token": user_access_token,
            },
        )
        pages: list[FacebookPage] = []
        for item in payload.get("data", []):
            picture_url = (
                item.get("picture", {}).get("data", {}).get("url")
                if isinstance(item.get("picture"), dict)
                else None
            )
            pages.append(
                FacebookPage(
                    page_id=self._require(item, "id"),
                    name=self._require(item, "name"),
                    access_token=self._require(item, "access_token"),
                    picture_url=picture_url,
                )
            )
        return pages

    async def create_live_video(
        self,
        *,
        page_id: str,
        page_access_token: str,
        title: str,
        description: str,
    ) -> CreatedLiveVideo:
        payload = await self._post(
            f"/{page_id}/live_videos",
            data={
                "status": "LIVE_NOW",
                "title": title,
                "description": description,
                "access_token": page_access_token,
            },
        )
        return CreatedLiveVideo(
            live_video_id=self._require(payload, "id"),
            stream_url=self._require(payload, "stream_url"),
        )

    async def end_live_video(
        self, *, live_video_id: str, page_access_token: str
    ) -> None:
        await self._post(
            f"/{live_video_id}",
            data={"end_live_video": "true", "access_token": page_access_token},
        )

    async def _get(self, path: str, *, params: dict[str, object]) -> dict:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(f"{self._graph_base_url}{path}", params=params)
        return self._decode(response)

    async def _post(self, path: str, *, data: dict[str, object]) -> dict:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{self._graph_base_url}{path}", data=data)
        return self._decode(response)

    @staticmethod
    def _decode(response: httpx.Response) -> dict:
        try:
            payload = response.json()
        except ValueError as exc:
            raise FacebookGraphError(
                f"Facebook returned non-JSON response ({response.status_code})"
            ) from exc
        if response.is_error or "error" in payload:
            error = payload.get("error", {})
            message = error.get("message", "Facebook Graph API request failed")
            code = error.get("code", "unknown")
            raise FacebookGraphError(f"{message} (code={code})")
        return payload

    @staticmethod
    def _require(payload: dict, key: str) -> str:
        value = payload.get(key)
        if not value:
            raise FacebookGraphError(f"Facebook response is missing '{key}'")
        return str(value)
