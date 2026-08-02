"""Integration tests for REST API endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from services.ai_api.api.deps import get_livestream_video_use_case
from services.ai_api.domain.entities.job import Job


class TestHealthEndpoints:
    """Test health check endpoints."""

    @pytest.mark.asyncio
    async def test_health(self, client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_readiness(self, client: AsyncClient):
        response = await client.get("/readiness")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("ready", "degraded")
        assert "services" in data


class TestVideoEndpoints:
    """Test video generation REST endpoints."""

    @pytest.mark.asyncio
    async def test_get_video_config(self, client: AsyncClient):
        response = await client.get("/v1/video/config")
        assert response.status_code == 200
        data = response.json()
        assert "config" in data

    @pytest.mark.asyncio
    async def test_generate_video_requires_auth(self, client: AsyncClient):
        response = await client.post(
            "/v1/video/generate",
            json={"prompt": "test"},
        )
        # Should fail without API key
        assert response.status_code in (401, 422)

    @pytest.mark.asyncio
    async def test_generate_video_with_auth(self, client: AsyncClient, api_key_header: dict):
        response = await client.post(
            "/v1/video/generate",
            json={"prompt": "A cat walking in the park"},
            headers=api_key_header,
        )
        assert response.status_code == 200
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "done"

    @pytest.mark.asyncio
    async def test_livestream_accepts_master_json_and_voice_reference(
        self,
        client: AsyncClient,
        api_key_header: dict,
    ):
        captured = {}

        class FakeLivestreamUseCase:
            async def create_job(self, **_kwargs):
                job = Job(id="master-json-job")
                job.start_processing()
                return job

            async def attach_inputs(self, _job_id, request):
                captured["request"] = request

            async def run_job(self, _job_id, _request):
                captured["ran"] = True

        from services.ai_api.main import app

        app.dependency_overrides[get_livestream_video_use_case] = FakeLivestreamUseCase
        master = (
            b'{"scenes":[{"scene_id":"S001","order":1,'
            b'"scene_type":"HOOK","voiceover":"Xin chao",'
            b'"visual_goal":"Host greets viewers"}]}'
        )
        response = await client.post(
            "/v1/video/livestream/jobs",
            headers=api_key_header,
            data={"product_name": "Course"},
            files={
                "master_script": ("master.json", master, "application/json"),
                "model_image": ("teacher.png", b"png", "image/png"),
                "product_image": ("course.png", b"png", "image/png"),
                "voice_reference": ("voice.wav", b"wav", "audio/wav"),
            },
        )

        assert response.status_code == 200
        assert response.json()["job_id"] == "master-json-job"
        assert captured["request"].script.startswith('{"scenes"')
        assert captured["request"].voice_reference_audio_path.endswith("voice_reference.wav")
        assert captured["ran"] is True


class TestTTSEndpoints:
    """Test TTS REST endpoints."""

    @pytest.mark.asyncio
    async def test_list_voices(self, client: AsyncClient):
        response = await client.get("/v1/tts/voices")
        assert response.status_code == 200
        data = response.json()
        assert "voices" in data
        assert len(data["voices"]) > 0

    @pytest.mark.asyncio
    async def test_synthesize_with_auth(self, client: AsyncClient, api_key_header: dict):
        response = await client.post(
            "/v1/tts/synthesize",
            json={"text": "Xin chào Việt Nam", "voice": "vi-female-01"},
            headers=api_key_header,
        )
        assert response.status_code == 200
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "done"
