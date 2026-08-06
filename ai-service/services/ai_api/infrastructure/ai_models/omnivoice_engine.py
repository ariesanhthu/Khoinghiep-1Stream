"""Lazy, single-reference OmniVoice adapter derived from the project notebooks."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any


class OmniVoiceEngine:
    """Clone one consented reference voice for all scenes in a job."""

    def __init__(
        self,
        *,
        model_id: str = "k2-fsa/OmniVoice",
        language: str = "vi",
        speed: float = 1.0,
        num_steps: int = 32,
        guidance_scale: float = 2.2,
        sample_rate: int = 24000,
        device: str = "auto",
    ) -> None:
        self.model_id = model_id
        self.language = language
        self.speed = speed
        self.num_steps = num_steps
        self.guidance_scale = guidance_scale
        self.sample_rate = sample_rate
        self.device = device
        self._model: Any | None = None
        self._lock = threading.Lock()

    def is_available(self) -> bool:
        try:
            import omnivoice  # noqa: F401
            import soundfile  # noqa: F401

            return True
        except ImportError:
            return False

    def synthesize(
        self,
        *,
        text: str,
        reference_audio_path: str,
        output_path: str,
        reference_text: str | None = None,
    ) -> str:
        reference = Path(reference_audio_path)
        if not reference.is_file():
            raise FileNotFoundError(f"OmniVoice reference audio not found: {reference}")

        import numpy as np
        import soundfile as sf

        model = self._get_model()
        kwargs: dict[str, Any] = {
            "text": text,
            "ref_audio": str(reference),
            "ref_text": reference_text,
            "speed": self.speed,
            "num_step": self.num_steps,
            "guidance_scale": self.guidance_scale,
        }
        try:
            result = model.generate(language=self.language, **kwargs)
        except TypeError:
            try:
                result = model.generate(language_id=self.language, **kwargs)
            except TypeError:
                minimal = {"text": text, "ref_audio": str(reference)}
                if reference_text:
                    minimal["ref_text"] = reference_text
                result = model.generate(**minimal)

        waveform, sample_rate = _unpack_audio(result, self.sample_rate)
        audio = np.asarray(waveform).squeeze()
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        sf.write(output, audio, sample_rate)
        return str(output)

    def _get_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                import torch
                from omnivoice import OmniVoice
            except ImportError as exc:
                raise RuntimeError(
                    "OmniVoice is not installed; install requirements/gpu-local.txt"
                ) from exc

            if self.device == "auto":
                device_map = "cuda:0" if torch.cuda.is_available() else "cpu"
            else:
                device_map = self.device
            dtype = torch.float16 if device_map.startswith("cuda") else torch.float32
            self._model = OmniVoice.from_pretrained(
                self.model_id,
                device_map=device_map,
                dtype=dtype,
                load_asr=True,
            )
        return self._model


def _unpack_audio(result: Any, default_sample_rate: int) -> tuple[Any, int]:
    sample_rate = default_sample_rate
    value = result
    if isinstance(value, dict):
        for key in ("audio", "wav", "waveform"):
            if value.get(key) is not None:
                waveform = value[key]
                break
        else:
            raise RuntimeError("OmniVoice response contains no audio waveform")
        sample_rate = int(value.get("sample_rate") or value.get("sampling_rate") or sample_rate)
    elif isinstance(value, tuple):
        if not value:
            raise RuntimeError("OmniVoice returned an empty tuple")
        waveform = value[0]
        if len(value) > 1 and isinstance(value[1], int):
            sample_rate = value[1]
    elif isinstance(value, list):
        if not value:
            raise RuntimeError("OmniVoice returned an empty list")
        waveform = value[0]
    else:
        waveform = value

    if hasattr(waveform, "detach"):
        waveform = waveform.detach().cpu().float().numpy()
    return waveform, sample_rate
