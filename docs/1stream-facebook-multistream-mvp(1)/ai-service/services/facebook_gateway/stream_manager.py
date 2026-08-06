import asyncio
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class RunningStream:
    process: asyncio.subprocess.Process


class StreamManager:
    def __init__(self, ffmpeg_binary: str) -> None:
        self._ffmpeg_binary = ffmpeg_binary
        self._streams: dict[str, RunningStream] = {}
        self._lock = asyncio.Lock()

    async def start(
        self, *, session_id: str, source_url: str, output_urls: list[str]
    ) -> None:
        if len(output_urls) < 2:
            raise ValueError("At least two stream outputs are required")

        command = [
            self._ffmpeg_binary,
            "-hide_banner",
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
            "|".join(f"[f=flv:onfail=ignore]{url}" for url in output_urls),
        ]

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        async with self._lock:
            if session_id in self._streams:
                process.terminate()
                raise RuntimeError(f"Session {session_id} already has an FFmpeg process")
            self._streams[session_id] = RunningStream(process=process)

        asyncio.create_task(self._drain_stderr(session_id, process))

    async def stop(self, session_id: str) -> None:
        async with self._lock:
            running = self._streams.pop(session_id, None)
        if running is None or running.process.returncode is not None:
            return

        running.process.terminate()
        try:
            await asyncio.wait_for(running.process.wait(), timeout=10)
        except TimeoutError:
            running.process.kill()
            await running.process.wait()

    async def _drain_stderr(
        self, session_id: str, process: asyncio.subprocess.Process
    ) -> None:
        if process.stderr is None:
            return
        while line := await process.stderr.readline():
            logger.warning("ffmpeg[%s]: %s", session_id, line.decode(errors="replace").strip())
        await process.wait()
        async with self._lock:
            current = self._streams.get(session_id)
            if current and current.process is process:
                self._streams.pop(session_id, None)
