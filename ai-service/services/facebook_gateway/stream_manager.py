import asyncio
import logging
import re
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

ExitCallback = Callable[[str, int, str], Awaitable[None]]


@dataclass(slots=True)
class RunningStream:
    process: asyncio.subprocess.Process
    stderr_tail: deque[str] = field(default_factory=lambda: deque(maxlen=30))
    stopping: bool = False
    ready: bool = False
    watcher: asyncio.Task[None] | None = None


class StreamManager:
    def __init__(self, ffmpeg_binary: str, startup_grace_seconds: float = 2.0) -> None:
        self._ffmpeg_binary = ffmpeg_binary
        self._startup_grace_seconds = startup_grace_seconds
        self._streams: dict[str, RunningStream] = {}
        self._lock = asyncio.Lock()
        self._exit_callback: ExitCallback | None = None

    def set_exit_callback(self, callback: ExitCallback) -> None:
        self._exit_callback = callback

    @staticmethod
    def build_command(
        ffmpeg_binary: str, source_url: str, output_urls: list[str]
    ) -> list[str]:
        if len(output_urls) < 2:
            raise ValueError("At least two stream outputs are required")
        tee_outputs = "|".join(
            "[f=flv:onfail=ignore:flvflags=no_duration_filesize]"
            + _escape_tee_url(url)
            for url in output_urls
        )
        return [
            ffmpeg_binary,
            "-hide_banner",
            "-nostdin",
            "-loglevel",
            "warning",
            "-re",
            "-i",
            source_url,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-tune",
            "zerolatency",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-g",
            "60",
            "-keyint_min",
            "60",
            "-sc_threshold",
            "0",
            "-b:v",
            "4000k",
            "-maxrate",
            "4000k",
            "-bufsize",
            "8000k",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            "-f",
            "tee",
            tee_outputs,
        ]

    async def start(
        self, *, session_id: str, source_url: str, output_urls: list[str]
    ) -> None:
        command = self.build_command(self._ffmpeg_binary, source_url, output_urls)
        async with self._lock:
            if session_id in self._streams:
                raise RuntimeError(f"Session {session_id} already has an FFmpeg process")
            try:
                process = await asyncio.create_subprocess_exec(
                    *command,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                )
            except OSError as exc:
                raise RuntimeError("Unable to start FFmpeg") from exc
            running = RunningStream(process=process)
            self._streams[session_id] = running
            running.watcher = asyncio.create_task(self._watch(session_id, running))

        await asyncio.sleep(self._startup_grace_seconds)
        if process.returncode is not None:
            summary = "\n".join(running.stderr_tail)
            raise RuntimeError(
                f"FFmpeg exited during startup (code={process.returncode}): {summary}"
            )
        running.ready = True

    async def is_running(self, session_id: str) -> bool:
        async with self._lock:
            running = self._streams.get(session_id)
            return running is not None and running.process.returncode is None

    async def stop(self, session_id: str) -> None:
        async with self._lock:
            running = self._streams.get(session_id)
            if running is None or running.process.returncode is not None:
                return
            running.stopping = True
            running.process.terminate()
        try:
            await asyncio.wait_for(running.process.wait(), timeout=10)
        except TimeoutError:
            running.process.kill()
            await running.process.wait()
        if running.watcher:
            await running.watcher

    async def stop_all(self) -> None:
        async with self._lock:
            session_ids = list(self._streams)
        await asyncio.gather(*(self.stop(item) for item in session_ids))

    async def _watch(self, session_id: str, running: RunningStream) -> None:
        process = running.process
        if process.stderr is not None:
            while line := await process.stderr.readline():
                clean = _redact(line.decode(errors="replace").strip())
                if clean:
                    running.stderr_tail.append(clean)
                    logger.warning("ffmpeg[%s]: %s", session_id, clean)
        return_code = await process.wait()
        async with self._lock:
            current = self._streams.get(session_id)
            if current is running:
                self._streams.pop(session_id, None)
        if running.ready and not running.stopping and self._exit_callback:
            summary = "\n".join(running.stderr_tail)
            await self._exit_callback(session_id, return_code, summary)


def _escape_tee_url(url: str) -> str:
    return url.replace("\\", "\\\\").replace("|", "\\|")


def _redact(value: str) -> str:
    value = re.sub(r"(?i)(?:rtmps?|https?)://\S+", "<redacted-url>", value)
    value = re.sub(
        r"(?i)(access[_ -]?token|appsecret_proof)=([^&\s]+)",
        r"\1=<redacted>",
        value,
    )
    return value[:1000]
