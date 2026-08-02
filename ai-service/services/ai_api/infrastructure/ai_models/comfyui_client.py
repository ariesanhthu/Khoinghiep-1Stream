"""Small synchronous client for local or remotely exposed ComfyUI servers."""

from __future__ import annotations

import copy
import json
import mimetypes
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx


class ComfyUIError(RuntimeError):
    """Raised when ComfyUI rejects or fails a workflow."""


class ComfyUIClient:
    """Execute API-format workflows and download their media outputs.

    Workflow files are deliberately external JSON templates. This keeps node IDs
    and custom-node choices out of application/domain code and lets operators
    replace the bundled native workflows without changing Python.
    """

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:8188",
        api_prefix: str = "",
        api_key: str = "",
        bearer_token: str = "",
        timeout_sec: float = 900.0,
        poll_interval_sec: float = 1.0,
        image_workflow_path: str,
        video_workflow_path: str,
        control_video_workflow_path: str | None = None,
        flux_workflow_path: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_prefix = api_prefix.strip("/")
        self.timeout_sec = timeout_sec
        self.poll_interval_sec = poll_interval_sec
        self.image_workflow_path = Path(image_workflow_path)
        self.video_workflow_path = Path(video_workflow_path)
        self.control_video_workflow_path = (
            Path(control_video_workflow_path) if control_video_workflow_path else None
        )
        self.flux_workflow_path = Path(flux_workflow_path) if flux_workflow_path else None
        self.client_id = str(uuid.uuid4())
        headers: dict[str, str] = {}
        if api_key:
            headers["X-API-Key"] = api_key
        if bearer_token:
            headers["Authorization"] = f"Bearer {bearer_token}"
        self._client = httpx.Client(headers=headers, timeout=30.0)

    def close(self) -> None:
        self._client.close()

    def is_available(self) -> bool:
        try:
            response = self._client.get(self._url("/system_stats"), timeout=3.0)
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    def generate_image(
        self,
        *,
        prompt: str,
        negative_prompt: str,
        output_path: str,
        width: int,
        height: int,
        seed: int,
        provider: str = "qwen",
        reference_image_path: str | None = None,
        filename_prefix: str = "ai-service/frame",
    ) -> str:
        workflow_path = self.image_workflow_path
        if provider.lower() == "flux" and self.flux_workflow_path:
            workflow_path = self.flux_workflow_path

        reference_name = ""
        if reference_image_path:
            reference_name = self.upload_image(reference_image_path)

        output = self.run_workflow(
            workflow_path,
            {
                "PROMPT": prompt,
                "NEGATIVE_PROMPT": negative_prompt,
                "WIDTH": width,
                "HEIGHT": height,
                "SEED": seed,
                "REFERENCE_IMAGE": reference_name,
                "FILENAME_PREFIX": filename_prefix,
            },
            expected_kind="image",
        )
        return self._write_output(output, output_path)

    def generate_video(
        self,
        *,
        prompt: str,
        negative_prompt: str,
        start_image_path: str,
        end_image_path: str | None,
        output_path: str,
        width: int,
        height: int,
        length: int,
        fps: int,
        seed: int,
        filename_prefix: str = "ai-service/video",
    ) -> str:
        start_image = self.upload_image(start_image_path)
        end_image = self.upload_image(end_image_path) if end_image_path else ""
        output = self.run_workflow(
            self.video_workflow_path,
            {
                "PROMPT": prompt,
                "NEGATIVE_PROMPT": negative_prompt,
                "START_IMAGE": start_image,
                "END_IMAGE": end_image,
                "WIDTH": width,
                "HEIGHT": height,
                "LENGTH": length,
                "FPS": fps,
                "SEED": seed,
                "FILENAME_PREFIX": filename_prefix,
            },
            expected_kind="video",
        )
        return self._write_output(output, output_path)

    def generate_controlled_video(
        self,
        *,
        prompt: str,
        negative_prompt: str,
        control_video_path: str,
        reference_image_path: str,
        output_path: str,
        width: int,
        height: int,
        length: int,
        fps: int,
        seed: int,
        model_name: str,
        strength: float = 1.0,
        filename_prefix: str = "ai-service/vace",
    ) -> str:
        if self.control_video_workflow_path is None:
            raise ComfyUIError("No control-video workflow is configured")

        control_video = self.upload_file(control_video_path)
        reference_image = self.upload_image(reference_image_path)
        output = self.run_workflow(
            self.control_video_workflow_path,
            {
                "PROMPT": prompt,
                "NEGATIVE_PROMPT": negative_prompt,
                "CONTROL_VIDEO": control_video,
                "REFERENCE_IMAGE": reference_image,
                "WIDTH": width,
                "HEIGHT": height,
                "LENGTH": length,
                "FPS": fps,
                "SEED": seed,
                "VACE_MODEL": model_name,
                "VACE_STRENGTH": strength,
                "FILENAME_PREFIX": filename_prefix,
            },
            expected_kind="video",
        )
        return self._write_output(output, output_path)

    def upload_image(self, image_path: str) -> str:
        return self.upload_file(image_path)

    def upload_file(self, file_path: str) -> str:
        path = Path(file_path)
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        with path.open("rb") as image_file:
            response = self._client.post(
                self._url("/upload/image"),
                data={"type": "input", "overwrite": "true"},
                files={"image": (path.name, image_file, media_type)},
            )
            self._raise_for_status(response, "upload media")
        payload = response.json()
        name = str(payload.get("name") or path.name)
        subfolder = str(payload.get("subfolder") or "").strip("/")
        return f"{subfolder}/{name}" if subfolder else name

    def run_workflow(
        self,
        workflow_path: str | Path,
        values: dict[str, Any],
        *,
        expected_kind: str,
    ) -> bytes:
        workflow = self._load_api_workflow(workflow_path)
        rendered = _render_placeholders(workflow, values)
        response = self._client.post(
            self._url("/prompt"),
            json={"prompt": rendered, "client_id": self.client_id},
        )
        self._raise_for_status(response, "queue workflow")
        payload = response.json()
        if payload.get("error"):
            raise ComfyUIError(
                f"ComfyUI rejected workflow: {payload['error']}; "
                f"node_errors={payload.get('node_errors', {})}"
            )
        prompt_id = payload.get("prompt_id")
        if not prompt_id:
            raise ComfyUIError(f"ComfyUI response has no prompt_id: {payload}")

        descriptor = self._wait_for_output(str(prompt_id), expected_kind)
        query = urlencode(
            {
                "filename": descriptor["filename"],
                "subfolder": descriptor.get("subfolder", ""),
                "type": descriptor.get("type", "output"),
            }
        )
        media_response = self._client.get(self._url(f"/view?{query}"), timeout=60.0)
        self._raise_for_status(media_response, "download output")
        return media_response.content

    def _wait_for_output(self, prompt_id: str, expected_kind: str) -> dict[str, Any]:
        deadline = time.monotonic() + self.timeout_sec
        while time.monotonic() < deadline:
            response = self._client.get(self._url(f"/history/{prompt_id}"))
            self._raise_for_status(response, "read workflow history")
            payload = response.json()
            record = payload.get(prompt_id, payload) if isinstance(payload, dict) else {}
            status = record.get("status", {}) if isinstance(record, dict) else {}
            status_text = str(status.get("status_str", "")).lower()
            if status_text in {"error", "failed"}:
                messages = status.get("messages") or record.get("messages") or []
                raise ComfyUIError(f"ComfyUI workflow failed: {messages}")

            outputs = record.get("outputs", {}) if isinstance(record, dict) else {}
            descriptors = _find_media_descriptors(outputs)
            selected = _select_descriptor(descriptors, expected_kind)
            if selected:
                return selected
            if status.get("completed"):
                raise ComfyUIError(
                    f"Workflow completed without a downloadable {expected_kind} output"
                )
            time.sleep(self.poll_interval_sec)

        raise ComfyUIError(f"Timed out waiting for ComfyUI prompt {prompt_id}")

    def _load_api_workflow(self, workflow_path: str | Path) -> dict[str, Any]:
        path = Path(workflow_path)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ComfyUIError(f"Cannot load ComfyUI workflow {path}: {exc}") from exc
        if not isinstance(payload, dict):
            raise ComfyUIError(f"ComfyUI workflow must be a JSON object: {path}")
        if "nodes" in payload:
            raise ComfyUIError(
                f"{path} is UI-format JSON; export it with 'Save (API Format)'"
            )
        return payload

    def _url(self, route: str) -> str:
        prefix = f"/{self.api_prefix}" if self.api_prefix else ""
        return f"{self.base_url}{prefix}{route}"

    @staticmethod
    def _raise_for_status(response: httpx.Response, action: str) -> None:
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            body = response.text[:1000]
            raise ComfyUIError(
                f"Could not {action}: HTTP {response.status_code}: {body}"
            ) from exc

    @staticmethod
    def _write_output(data: bytes, output_path: str) -> str:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        return str(output)


def _render_placeholders(value: Any, values: dict[str, Any]) -> Any:
    """Recursively replace ``{{NAME}}`` tokens while preserving scalar types."""

    if isinstance(value, dict):
        return {key: _render_placeholders(item, values) for key, item in value.items()}
    if isinstance(value, list):
        return [_render_placeholders(item, values) for item in value]
    if not isinstance(value, str):
        return copy.deepcopy(value)

    for key, replacement in values.items():
        token = "{{" + key + "}}"
        if value == token:
            return replacement
        if token in value:
            value = value.replace(token, str(replacement))
    return value


def _find_media_descriptors(value: Any) -> list[dict[str, Any]]:
    descriptors: list[dict[str, Any]] = []
    if isinstance(value, dict):
        if isinstance(value.get("filename"), str):
            descriptors.append(value)
        for nested in value.values():
            descriptors.extend(_find_media_descriptors(nested))
    elif isinstance(value, list):
        for nested in value:
            descriptors.extend(_find_media_descriptors(nested))
    return descriptors


def _select_descriptor(
    descriptors: list[dict[str, Any]], expected_kind: str
) -> dict[str, Any] | None:
    image_suffixes = {".png", ".jpg", ".jpeg", ".webp"}
    video_suffixes = {".mp4", ".webm", ".mov", ".mkv", ".gif"}
    wanted = image_suffixes if expected_kind == "image" else video_suffixes
    for descriptor in reversed(descriptors):
        if Path(str(descriptor.get("filename", ""))).suffix.lower() in wanted:
            return descriptor
    return descriptors[-1] if descriptors else None
