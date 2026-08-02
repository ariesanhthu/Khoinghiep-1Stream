"""Deterministic tests for ComfyUI workflow templating and output discovery."""

import json
from pathlib import Path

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


def test_wan22_workflow_connects_both_endpoint_images() -> None:
    workflow_path = (
        Path(__file__).parents[2]
        / "services/ai_api/infrastructure/ai_models/workflows/wan22_5b_i2v_api.json"
    )
    workflow = json.loads(workflow_path.read_text(encoding="utf-8"))

    latent_inputs = workflow["7"]["inputs"]
    end_image_node = latent_inputs["end_image"][0]

    assert latent_inputs["start_image"] == ["4", 0]
    assert workflow[end_image_node]["class_type"] == "LoadImage"
    assert workflow[end_image_node]["inputs"]["image"] == "{{END_IMAGE}}"


def test_vace_workflow_connects_control_video_and_identity_reference() -> None:
    workflow_path = (
        Path(__file__).parents[2]
        / "services/ai_api/infrastructure/ai_models/workflows/wan_vace_1_3b_control_api.json"
    )
    workflow = json.loads(workflow_path.read_text(encoding="utf-8"))

    assert workflow["4"]["inputs"]["file"] == "{{CONTROL_VIDEO}}"
    assert workflow["6"]["inputs"]["image"] == "{{REFERENCE_IMAGE}}"
    assert workflow["9"]["class_type"] == "WanVaceToVideo"
    assert workflow["9"]["inputs"]["control_video"] == ["5", 0]
    assert workflow["9"]["inputs"]["reference_image"] == ["6", 0]
