"""Tests for OmniVoice response compatibility without loading a model."""

import numpy as np

from services.ai_api.infrastructure.ai_models.omnivoice_engine import (
    OmniVoiceEngine,
    _unpack_audio,
)


def test_unpack_audio_dict_does_not_use_numpy_truthiness() -> None:
    waveform = np.zeros(16, dtype=np.float32)

    unpacked, sample_rate = _unpack_audio(
        {"audio": waveform, "sample_rate": 16000},
        24000,
    )

    assert unpacked is waveform
    assert sample_rate == 16000


def test_synthesize_uses_notebook_voice_clone_preset(tmp_path) -> None:
    reference = tmp_path / "reference.wav"
    reference.write_bytes(b"reference")
    captured = {}

    class FakeModel:
        def generate(self, **kwargs):
            captured.update(kwargs)
            return np.zeros(16, dtype=np.float32)

    engine = OmniVoiceEngine(speed=1.2, guidance_scale=2.2)
    engine._model = FakeModel()
    engine.synthesize(
        text="Xin chào cả nhà",
        reference_audio_path=str(reference),
        output_path=str(tmp_path / "scene.wav"),
    )

    assert captured["language"] == "vi"
    assert captured["num_step"] == 32
    assert captured["speed"] == 1.2
    assert captured["guidance_scale"] == 2.2
