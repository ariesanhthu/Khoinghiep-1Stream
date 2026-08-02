"""Tests for OmniVoice response compatibility without loading a model."""

import numpy as np

from services.ai_api.infrastructure.ai_models.omnivoice_engine import _unpack_audio


def test_unpack_audio_dict_does_not_use_numpy_truthiness() -> None:
    waveform = np.zeros(16, dtype=np.float32)

    unpacked, sample_rate = _unpack_audio(
        {"audio": waveform, "sample_rate": 16000},
        24000,
    )

    assert unpacked is waveform
    assert sample_rate == 16000
