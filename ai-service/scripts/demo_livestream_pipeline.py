"""Run the existing livestream pipeline directly with the repository test input."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from services.ai_api.infrastructure.ai_models.comfyui_client import ComfyUIClient  # noqa: E402
from services.ai_api.infrastructure.ai_models.micro_scene_pipeline import (  # noqa: E402
    MicroScenePipelineConfig,
    MicroSceneVideoPipeline,
)
from services.ai_api.infrastructure.ai_models.omnivoice_engine import (  # noqa: E402
    OmniVoiceEngine,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--script",
        type=Path,
        default=SERVICE_ROOT / "input" / "master_script_test.json",
    )
    parser.add_argument("--model-image", type=Path, default=SERVICE_ROOT / "input" / "teacher.png")
    parser.add_argument(
        "--product-image", type=Path, default=SERVICE_ROOT / "input" / "course.png"
    )
    parser.add_argument("--output-dir", type=Path, default=SERVICE_ROOT / "data" / "demo-output")
    parser.add_argument("--job-id", default="master-script-test")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=1280)
    parser.add_argument("--fps", type=int, default=25)
    parser.add_argument("--use-comfyui", action="store_true")
    parser.add_argument("--comfyui-url", default="http://127.0.0.1:8188")
    parser.add_argument("--comfyui-api-prefix", default="")
    parser.add_argument("--comfyui-api-key", default="")
    parser.add_argument("--comfyui-bearer-token", default="")
    parser.add_argument("--image-provider", choices=("qwen", "flux"), default="qwen")
    parser.add_argument("--voice-reference", type=Path)
    parser.add_argument("--voice-reference-text")
    parser.add_argument("--voice", default="vi-VN-HoaiMyNeural")
    parser.add_argument(
        "--fallback-tts",
        choices=("silent", "edge", "auto"),
        default="silent",
        help="Used when no OmniVoice reference is supplied.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    for path in (args.script, args.model_image, args.product_image):
        if not path.is_file():
            raise FileNotFoundError(path)

    payload = json.loads(args.script.read_text(encoding="utf-8-sig"))
    script = json.dumps(payload, ensure_ascii=False)
    workflows = (
        SERVICE_ROOT / "services" / "ai_api" / "infrastructure" / "ai_models" / "workflows"
    )

    comfyui = None
    if args.use_comfyui:
        comfyui = ComfyUIClient(
            base_url=args.comfyui_url,
            api_prefix=args.comfyui_api_prefix,
            api_key=args.comfyui_api_key,
            bearer_token=args.comfyui_bearer_token,
            image_workflow_path=str(workflows / "qwen_image_edit_api.json"),
            flux_workflow_path=str(workflows / "flux_schnell_api.json"),
            video_workflow_path=str(workflows / "wan22_5b_i2v_api.json"),
        )
        if not comfyui.is_available():
            raise RuntimeError(f"ComfyUI is not reachable at {args.comfyui_url}")

    omnivoice = OmniVoiceEngine() if args.voice_reference else None
    config = MicroScenePipelineConfig(
        output_width=args.width,
        output_height=args.height,
        fps=args.fps,
        tts_provider="omnivoice" if args.voice_reference else args.fallback_tts,
        tts_voice=args.voice,
        comfyui_client=comfyui,
        comfyui_image_provider=args.image_provider,
        omnivoice_engine=omnivoice,
    )
    pipeline = MicroSceneVideoPipeline(config=config, public_url_prefix="/outputs")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    def progress(status: str, value: float, step: str) -> None:
        print(f"[{value:>5.0%}] {status}: {step}", flush=True)

    course = payload.get("course_information") or {}
    result = pipeline.generate(
        job_id=args.job_id,
        product_name=str(course.get("course_name") or "Korean beginner course"),
        product_description=str(course.get("teaching_topic") or ""),
        brand_style=str(payload.get("base_visual_lock") or "educational livestream"),
        script=script,
        model_image_path=str(args.model_image),
        product_image_path=str(args.product_image),
        job_dir=str(args.output_dir),
        voice=args.voice,
        voice_reference_audio_path=str(args.voice_reference) if args.voice_reference else None,
        voice_reference_text=args.voice_reference_text,
        progress_callback=progress,
    )
    print(
        json.dumps(
            {
                "final_video_path": result.final_video_path,
                "scene_plan_path": result.scene_plan_path,
                "duration_sec": result.duration_sec,
                "scenes": [scene.to_dict() for scene in result.scenes],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
