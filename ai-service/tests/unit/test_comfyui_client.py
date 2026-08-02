"""Deterministic tests for ComfyUI workflow templating and output discovery."""

from services.ai_api.infrastructure.ai_models.comfyui_client import (
    _find_media_descriptors,
    _render_placeholders,
    _select_descriptor,
)


def test_render_placeholders_preserves_number_types() -> None:
    workflow = {
        "1": {
            "inputs": {
                "text": "{{PROMPT}}",
                "width": "{{WIDTH}}",
                "prefix": "job/{{SCENE}}/start",
            }
        }
    }

    rendered = _render_placeholders(
        workflow,
        {"PROMPT": "xin chào", "WIDTH": 720, "SCENE": "S007"},
    )

    assert rendered["1"]["inputs"]["text"] == "xin chào"
    assert rendered["1"]["inputs"]["width"] == 720
    assert rendered["1"]["inputs"]["prefix"] == "job/S007/start"


def test_media_descriptor_selection_prefers_expected_extension() -> None:
    outputs = {
        "10": {"images": [{"filename": "frame.png", "type": "output"}]},
        "12": {"videos": [{"filename": "scene.mp4", "type": "output"}]},
    }

    descriptors = _find_media_descriptors(outputs)

    assert _select_descriptor(descriptors, "image")["filename"] == "frame.png"
    assert _select_descriptor(descriptors, "video")["filename"] == "scene.mp4"
