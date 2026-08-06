import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4

from .models import (
    ChannelStatus,
    FacebookChannel,
    LiveDestination,
    LiveSession,
    SessionStatus,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


class GatewayStore:
    def __init__(self, database_path: str) -> None:
        path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._lock = Lock()
        self._init_schema()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def _init_schema(self) -> None:
        with self._lock, self._connection:
            self._connection.executescript(
                """
                PRAGMA journal_mode = WAL;
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS facebook_channels (
                    channel_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL,
                    facebook_page_id TEXT NOT NULL,
                    page_name TEXT NOT NULL,
                    page_picture_url TEXT,
                    encrypted_page_token TEXT NOT NULL,
                    status TEXT NOT NULL,
                    connected_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(workspace_id, facebook_page_id)
                );

                CREATE INDEX IF NOT EXISTS idx_facebook_channels_workspace
                ON facebook_channels(workspace_id, status);

                CREATE TABLE IF NOT EXISTS live_sessions (
                    session_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL,
                    destinations_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_live_sessions_workspace
                ON live_sessions(workspace_id, status);
                """
            )

    def upsert_channel(
        self,
        *,
        workspace_id: str,
        facebook_page_id: str,
        page_name: str,
        page_picture_url: str | None,
        encrypted_page_token: str,
        status: ChannelStatus = ChannelStatus.READY,
    ) -> FacebookChannel:
        now = utc_now().isoformat()
        with self._lock, self._connection:
            existing = self._connection.execute(
                """
                SELECT channel_id, connected_at
                FROM facebook_channels
                WHERE workspace_id = ? AND facebook_page_id = ?
                """,
                (workspace_id, facebook_page_id),
            ).fetchone()
            channel_id = existing["channel_id"] if existing else str(uuid4())
            connected_at = existing["connected_at"] if existing else now
            self._connection.execute(
                """
                INSERT INTO facebook_channels (
                    channel_id, workspace_id, facebook_page_id, page_name,
                    page_picture_url, encrypted_page_token, status,
                    connected_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(workspace_id, facebook_page_id) DO UPDATE SET
                    page_name = excluded.page_name,
                    page_picture_url = excluded.page_picture_url,
                    encrypted_page_token = excluded.encrypted_page_token,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    channel_id,
                    workspace_id,
                    facebook_page_id,
                    page_name,
                    page_picture_url,
                    encrypted_page_token,
                    status,
                    connected_at,
                    now,
                ),
            )
        return self.get_channel(workspace_id, channel_id)[0]

    def list_channels(self, workspace_id: str) -> list[FacebookChannel]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT * FROM facebook_channels
                WHERE workspace_id = ? AND status != ?
                ORDER BY connected_at DESC
                """,
                (workspace_id, ChannelStatus.DISCONNECTED),
            ).fetchall()
        return [self._row_to_channel(row) for row in rows]

    def get_channel(
        self, workspace_id: str, channel_id: str
    ) -> tuple[FacebookChannel, str]:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT * FROM facebook_channels
                WHERE workspace_id = ? AND channel_id = ?
                """,
                (workspace_id, channel_id),
            ).fetchone()
        if row is None:
            raise KeyError(channel_id)
        return self._row_to_channel(row), str(row["encrypted_page_token"])

    def set_channel_status(
        self, workspace_id: str, channel_id: str, status: ChannelStatus
    ) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                """
                UPDATE facebook_channels SET status = ?, updated_at = ?
                WHERE workspace_id = ? AND channel_id = ?
                """,
                (status, utc_now().isoformat(), workspace_id, channel_id),
            )

    def disconnect_channel(self, workspace_id: str, channel_id: str) -> bool:
        now = utc_now().isoformat()
        with self._lock, self._connection:
            cursor = self._connection.execute(
                """
                UPDATE facebook_channels
                SET status = ?, encrypted_page_token = '', updated_at = ?
                WHERE workspace_id = ? AND channel_id = ? AND status != ?
                """,
                (
                    ChannelStatus.DISCONNECTED,
                    now,
                    workspace_id,
                    channel_id,
                    ChannelStatus.DISCONNECTED,
                ),
            )
        return cursor.rowcount > 0

    def channel_has_active_session(self, workspace_id: str, channel_id: str) -> bool:
        active = (
            SessionStatus.PREPARING,
            SessionStatus.STREAMING,
            SessionStatus.STOPPING,
        )
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT destinations_json FROM live_sessions
                WHERE workspace_id = ? AND status IN (?, ?, ?)
                """,
                (workspace_id, *active),
            ).fetchall()
        for row in rows:
            destinations = json.loads(row["destinations_json"])
            if any(item.get("channel_id") == channel_id for item in destinations):
                return True
        return False

    def create_session(
        self,
        *,
        workspace_id: str,
        source_url: str,
        title: str,
        description: str,
        destinations: list[LiveDestination],
    ) -> LiveSession:
        now = utc_now()
        session = LiveSession(
            session_id=str(uuid4()),
            workspace_id=workspace_id,
            source_url=source_url,
            title=title,
            description=description,
            status=SessionStatus.PREPARING,
            destinations=destinations,
            created_at=now,
            updated_at=now,
        )
        self.save_session(session)
        return session

    def save_session(self, session: LiveSession) -> None:
        session.updated_at = utc_now()
        destinations_json = json.dumps(
            [item.model_dump(mode="json") for item in session.destinations]
        )
        with self._lock, self._connection:
            self._connection.execute(
                """
                INSERT INTO live_sessions (
                    session_id, workspace_id, source_url, title, description,
                    status, destinations_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    status = excluded.status,
                    destinations_json = excluded.destinations_json,
                    updated_at = excluded.updated_at
                """,
                (
                    session.session_id,
                    session.workspace_id,
                    session.source_url,
                    session.title,
                    session.description,
                    session.status,
                    destinations_json,
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                ),
            )

    def get_session(self, session_id: str) -> LiveSession:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM live_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            raise KeyError(session_id)
        destinations = [
            LiveDestination.model_validate(item)
            for item in json.loads(row["destinations_json"])
        ]
        return LiveSession(
            session_id=row["session_id"],
            workspace_id=row["workspace_id"],
            source_url=row["source_url"],
            title=row["title"],
            description=row["description"],
            status=SessionStatus(row["status"]),
            destinations=destinations,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def list_active_sessions(self) -> list[LiveSession]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT session_id FROM live_sessions
                WHERE status IN (?, ?, ?)
                ORDER BY created_at ASC
                """,
                (
                    SessionStatus.PREPARING,
                    SessionStatus.STREAMING,
                    SessionStatus.STOPPING,
                ),
            ).fetchall()
        return [self.get_session(str(row["session_id"])) for row in rows]

    @staticmethod
    def _row_to_channel(row: sqlite3.Row) -> FacebookChannel:
        return FacebookChannel(
            channel_id=row["channel_id"],
            workspace_id=row["workspace_id"],
            facebook_page_id=row["facebook_page_id"],
            page_name=row["page_name"],
            page_picture_url=row["page_picture_url"],
            status=ChannelStatus(row["status"]),
            connected_at=datetime.fromisoformat(row["connected_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
