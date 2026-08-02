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
    parser.add_argument(
        "--wan-frames",
        type=int,
        default=21,
        help="Wan frame count; rounded up to the supported 4n+1 form (minimum 17).",
    )
    parser.add_argument("--wan-fps", type=int, default=4)
    parser.add_argument("--motion-reference", type=Path)
    parser.add_argument(
        "--vace-model",
        default="wan2.1_vace_1.3B_fp16.safetensors",
        help="Checkpoint filename under ComfyUI/models/diffusion_models.",
    )
    parser.add_argument("--vace-width", type=int, default=480)
    parser.add_argument("--vace-height", type=int, default=832)
    parser.add_argument("--vace-strength", type=float, default=1.0)
    parser.add_argument("--enable-wav2lip", action="store_true")
    parser.add_argument("--wav2lip-dir", type=Path, default=SERVICE_ROOT / "Wav2Lip")
    parser.add_argument("--wav2lip-checkpoint", type=Path)
    parser.add_argument("--wav2lip-python", type=Path)
    parser.add_argument("--voice-reference", type=Path)
    parser.add_argument("--voice-reference-text")
    parser.add_argument(
        "--omnivoice-device",
        choices=("cpu", "cuda:0", "auto"),
        default="cpu",
        help="Keep this on CPU when ComfyUI uses the same 16 GB GPU.",
    )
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
    for path in (args.script, args.model_image):
        if not path.is_file():
            raise FileNotFoundError(path)
    if args.motion_reference and not args.motion_reference.is_file():
        raise FileNotFoundError(args.motion_reference)
    if args.motion_reference and not args.use_comfyui:
        raise ValueError("--motion-reference requires --use-comfyui")
    if args.motion_reference:
        comfyui_models = SERVICE_ROOT / "ComfyUI" / "models"
        required_models = (
            comfyui_models / "diffusion_models" / args.vace_model,
            comfyui_models / "text_encoders" / "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
            comfyui_models / "vae" / "wan_2.1_vae.safetensors",
        )
        for model_path in required_models:
            if not model_path.is_file():
                raise FileNotFoundError(model_path)
    if args.enable_wav2lip:
        checkpoint = args.wav2lip_checkpoint or (
            args.wav2lip_dir / "checkpoints" / "Wav2Lip-SD-GAN.pt"
        )
        if not (args.wav2lip_dir / "inference.py").is_file():
            raise FileNotFoundError(args.wav2lip_dir / "inference.py")
        if not checkpoint.is_file():
            raise FileNotFoundError(checkpoint)
        face_detector = (
            args.wav2lip_dir / "face_detection" / "detection" / "sfd" / "s3fd.pth"
        )
        if not face_detector.is_file():
            raise FileNotFoundError(face_detector)
        if args.wav2lip_python and not args.wav2lip_python.is_file():
            raise FileNotFoundError(args.wav2lip_python)
        args.wav2lip_checkpoint = checkpoint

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
            control_video_workflow_path=str(
                workflows / "wan_vace_1_3b_control_api.json"
            ),
        )
        if not comfyui.is_available():
            raise RuntimeError(f"ComfyUI is not reachable at {args.comfyui_url}")

    omnivoice = (
        OmniVoiceEngine(device=args.omnivoice_device) if args.voice_reference else None
    )
    config = MicroScenePipelineConfig(
        output_width=args.width,
        output_height=args.height,
        fps=args.fps,
        tts_provider="omnivoice" if args.voice_reference else args.fallback_tts,
        tts_voice=args.voice,
        comfyui_client=comfyui,
        comfyui_image_provider=args.image_provider,
        comfyui_video_frames=args.wan_frames,
        comfyui_video_fps=args.wan_fps,
        motion_reference_video_path=(
            str(args.motion_reference) if args.motion_reference else ""
        ),
        vace_model_name=args.vace_model,
        vace_width=args.vace_width,
        vace_height=args.vace_height,
        vace_strength=args.vace_strength,
        enable_wav2lip=args.enable_wav2lip,
        wav2lip_dir=str(args.wav2lip_dir),
        wav2lip_checkpoint=(
            str(args.wav2lip_checkpoint) if args.wav2lip_checkpoint else ""
        ),
        wav2lip_python=(str(args.wav2lip_python) if args.wav2lip_python else sys.executable),
        genai_skip_wav2lip=not args.enable_wav2lip,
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
