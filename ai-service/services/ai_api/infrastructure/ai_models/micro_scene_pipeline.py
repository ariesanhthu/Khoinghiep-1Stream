"""Micro-scene livestream video pipeline.

This module implements the MVP from docs/gen.md:
split a long seller script into short scenes, synthesize audio per scene,
turn a keyframe into a short clip, optionally run Wav2Lip for host scenes,
and concatenate the scene clips into one vertical video.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import subprocess
import sys
import unicodedata
import wave
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from services.ai_api.application.ports.livestream_pipeline import (
    GeneratedScene,
    LivestreamPipelineResult,
    ProgressCallback,
)
from services.ai_api.domain.entities.scene import SceneChunk, SceneType

logger = logging.getLogger(__name__)


DEFAULT_NEGATIVE_PROMPT = """
distorted face, different person, changed hairstyle, changed outfit,
extra fingers, broken hands, warped product, wrong logo, fake text,
unreadable label, duplicated product, heavy motion blur, low quality,
overly cinematic, fantasy style, deformed mouth, bad teeth,
collage, storyboard, contact sheet, split screen, multi-panel layout,
multiple camera views, duplicated person, second person, extra person,
picture in picture, stacked frames, tiled image, black bars
""".strip()


IMAGE_PROMPT_TEMPLATE = """
Create a vertical 9:16 ecommerce livestream keyframe.

CHARACTER LOCK:
- same person as the provided model reference image
- same face identity, same hairstyle, same outfit
- natural skin texture, realistic Vietnamese livestream host
- no face change, no age change, no hairstyle change

PRODUCT LOCK:
- use the provided product reference image as the accurate product source
- product package shape and main color must stay accurate
- do not invent new label text or logo
- if product text is unclear, leave space for overlay instead of generating fake text

SCENE:
{visual_goal}

HOST ACTION:
{host_action}

PRODUCT ACTION:
{product_action}

CAMERA:
{camera}, vertical livestream framing, stable tripod, clean ecommerce layout

LIGHTING:
soft studio lighting, bright but natural, product-focused, clean background

STYLE:
realistic ecommerce livestream, modern Vietnamese shop, clean and trustworthy

SAFE ZONE:
leave empty space at lower third for price/comment overlays

NEGATIVE PROMPT:
{negative_prompt}
""".strip()


MOTION_PROMPT_TEMPLATE = """
Create a very short seamless livestream motion clip.

SCENE TYPE:
{scene_type}

MOTION:
{motion_prompt}

STRICT MOTION RULES:
- subtle movement only
- natural blinking
- small head movement
- calm breathing
- stable camera
- no large body movement
- no fast hand gesture
- no scene change
- first and last frame should be visually similar for looping

DURATION:
{duration_sec} seconds

ASPECT RATIO:
9:16 vertical livestream video
""".strip()


VEO_PROMPT_TEMPLATE = """
{aspect_ratio} ecommerce livestream video, target duration {duration_target_sec} seconds.

[REFERENCE INPUTS]
Use the provided model reference image for the host's general appearance,
outfit, framing, and livestream setup.
Use the provided product reference image for product shape, color, and packaging.
Do not treat the combined reference image as a split-screen layout.

[VISUAL LOCK]
Vietnamese livestream host for {product_name}. {brand_style}
Keep the same reference host look, visible facial appearance, hairstyle,
outfit, background, lighting, camera angle, and body framing across scenes.
Product context: {product_description}

[SCENE GOAL]
{visual_goal}

[HOST ACTION]
{host_action}

[PRODUCT ACTION]
{product_action}

[SPEECH / MOUTH MOTION]
The host appears to speak this Vietnamese line naturally:
"{speech_text}"
Keep the spoken-language feeling Vietnamese, friendly, and livestream-native.

[MOTION]
{motion_prompt}
Subtle movement only: natural blinking, small head nod, calm breathing, tiny hand movement.
No large gesture. No body turn. No scene transition. Stable camera.
The first and last frames should be visually similar for looping or stitching.

[PRODUCT RULES]
Use the uploaded product reference only as visual truth.
Do not invent product label text, price, logo, or readable claims.
If exact text is needed, leave clean space for later overlay.

[NEGATIVE]
{negative_prompt}
""".strip()


VEO_SAFE_NEGATIVE_PROMPT = """
changed outfit, changed hairstyle, warped product, wrong product shape,
fake logo, unreadable product text, invented label, extra fingers,
broken hands, heavy camera movement, fast cuts, scene change,
heavy motion blur, low quality, fantasy style
""".strip()


MOTION_RULES: dict[SceneType, str] = {
    "HOST_TALK": "small head nod, natural blinking, slight mouth-ready expression",
    "HOST_PHONE_READING": "looking down at phone, small nod, natural blinking, calm breathing",
    "PRODUCT_CLOSEUP": "slow camera push-in, product remains centered and accurate",
    "PRODUCT_BEAUTY": "subtle light movement, product stays still, clean background",
    "CTA": "static product shot with animated text overlay, no AI product redraw",
    "TRANSITION": "short soft fade transition",
}


@dataclass
class MicroScenePipelineConfig:
    """Runtime config for local media tools and output formatting."""

    output_width: int = 720
    output_height: int = 1280
    fps: int = 25
    tts_provider: str = "auto"
    tts_voice: str = "vi-VN-HoaiMyNeural"
    enable_wav2lip: bool = False
    wav2lip_dir: str = "/content/Wav2Lip"
    wav2lip_checkpoint: str = "/content/Wav2Lip/checkpoints/Wav2Lip-SD-GAN.pt"
    wav2lip_python: str = sys.executable
    wav2lip_resize_factor: int = 1
    wav2lip_pads: tuple[int, int, int, int] = (0, 20, 0, 0)

    # Google GenAI client (Imagen 3 + Veo 2) — None means use local only
    genai_client: object | None = None
    genai_aspect_ratio: str = "16:9"
    genai_use_imagen: bool = False
    genai_skip_wav2lip: bool = True
    genai_enhance_prompt: bool = True

    # ComfyUI native workflow client (Qwen/Flux frames + Wan2.2 TI2V 5B)
    comfyui_client: object | None = None
    comfyui_image_provider: str = "qwen"
    comfyui_seed: int = 42
    comfyui_video_frames: int | None = None
    comfyui_video_fps: int = 4
    lock_scene_composition: bool = True
    motion_reference_video_path: str = ""
    vace_model_name: str = "wan2.1_vace_1.3B_fp16.safetensors"
    vace_width: int = 480
    vace_height: int = 832
    vace_strength: float = 1.0

    # Optional lazy OmniVoice adapter. A reference file is required per job or config.
    omnivoice_engine: object | None = None
    voice_reference_audio_path: str = ""
    voice_reference_text: str = ""


def split_sentence_to_chunks(text: str, max_words: int = 12) -> list[str]:
    """Split Vietnamese seller copy into short chunks for stable rendering."""

    normalized = re.sub(r"\s+", " ", text.strip())
    if not normalized:
        return []

    parts = re.split(r"(?<=[.!?])\s+|[,;]\s*", normalized)
    chunks: list[str] = []

    for part in parts:
        words = part.strip().split()
        if not words:
            continue

        current: list[str] = []
        for word in words:
            current.append(word)
            if len(current) >= max_words:
                chunks.append(" ".join(current))
                current = []

        if current:
            chunks.append(" ".join(current))

    return chunks


def classify_scene_type(text: str, order: int) -> SceneType:
    """Classify a text chunk into a simple visual scene type."""

    lower = _strip_accents(text.lower())

    if any(k in lower for k in ["comment", "binh luan", "hoi", "inbox"]):
        return "HOST_PHONE_READING"

    if any(
        k in lower
        for k in [
            "gia",
            "sale",
            "uu dai",
            "chot",
            "mua",
            "dat hang",
            "click",
        ]
    ):
        return "CTA"

    if any(
        k in lower
        for k in [
            "san pham",
            "thiet ke",
            "chat lieu",
            "thanh phan",
            "cong dung",
            "serum",
            "kem",
            "mau",
        ]
    ):
        return "PRODUCT_CLOSEUP" if order > 1 else "HOST_TALK"

    return "HOST_TALK"


def should_lipsync(scene_type: str) -> bool:
    """Return whether this scene benefits from Wav2Lip."""

    return scene_type not in {"PRODUCT_CLOSEUP", "PRODUCT_BEAUTY", "CTA", "TRANSITION"}


def parse_master_script(script: str) -> tuple[list[SceneChunk], dict] | None:
    """Parse a master-script JSON payload while preserving its authored scene plan."""

    if not script.lstrip().startswith("{"):
        return None
    try:
        payload = json.loads(script)
    except json.JSONDecodeError:
        return None
    raw_scenes = payload.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        return None

    global_rules = payload.get("global_rules") or {}
    base_visual_lock = str(payload.get("base_visual_lock") or "").strip()
    camera = str(global_rules.get("camera") or "medium close-up, fixed camera")
    brand_lock = str(global_rules.get("consistency_rule") or "").strip()
    scenes: list[SceneChunk] = []
    for index, raw in enumerate(raw_scenes, start=1):
        text = str(raw.get("voiceover") or "").strip()
        if not text:
            continue
        scene_type = str(raw.get("scene_type") or "HOST_TALK")
        visual_goal = str(raw.get("visual_goal") or base_visual_lock).strip()
        start_anchor = str(raw.get("start_anchor") or "").strip()
        end_anchor = str(raw.get("end_anchor") or "").strip()
        host_action = str(raw.get("host_action") or "natural subtle movement").strip()
        duration = float(
            raw.get("duration_target_sec") or global_rules.get("scene_duration_sec") or 5.0
        )
        frame_prompt = _build_master_frame_prompt(
            base_visual_lock=base_visual_lock,
            consistency_rule=brand_lock,
            visual_goal=visual_goal,
            host_action=host_action,
            anchor=start_anchor,
            camera=camera,
        )
        motion_prompt = MOTION_PROMPT_TEMPLATE.format(
            scene_type=scene_type,
            motion_prompt=(
                f"{host_action}. Begin at: {start_anchor or visual_goal}. "
                f"Finish at: {end_anchor or visual_goal}."
            ),
            duration_sec=duration,
        )
        scenes.append(
            SceneChunk(
                scene_id=str(raw.get("scene_id") or f"S{index:03d}"),
                clip_id=str(raw.get("clip_id") or "") or None,
                order=int(raw.get("order") or index),
                scene_type=scene_type,
                text=text,
                visual_goal=visual_goal,
                emotion="friendly",
                camera=camera,
                host_action=host_action,
                product_action="show course material clearly"
                if raw.get("needs_course_overlay")
                else "none",
                duration_target_sec=duration,
                image_prompt=frame_prompt,
                negative_prompt=DEFAULT_NEGATIVE_PROMPT,
                motion_prompt=motion_prompt,
                overlay_text=str(raw.get("overlay_text") or "").strip() or None,
                use_lipsync=bool(raw.get("needs_lipsync", True)),
                use_product_overlay=bool(raw.get("needs_course_overlay", False)),
                start_anchor=start_anchor,
                end_anchor=end_anchor,
                korean_text=str(raw.get("korean_text") or ""),
                romanization=str(raw.get("romanization") or ""),
                vietnamese_meaning=str(raw.get("vietnamese_meaning") or ""),
                comment_overlay=str(raw.get("comment_overlay") or ""),
            )
        )
    return scenes, payload


def _build_master_frame_prompt(
    *,
    base_visual_lock: str,
    consistency_rule: str,
    visual_goal: str,
    host_action: str,
    anchor: str,
    camera: str,
) -> str:
    return (
        "Photorealistic vertical 9:16 educational livestream frame filling the entire canvas. "
        "Use the uploaded portrait as the exact host identity and scene reference. "
        "Create exactly ONE continuous full-frame camera shot containing exactly ONE woman. "
        "Do not create a collage, storyboard, contact sheet, split screen, stacked panels, "
        "multiple camera angles, duplicated host, inset image, border, or black bar. "
        f"VISUAL LOCK: {base_visual_lock} {consistency_rule} "
        f"SCENE: {visual_goal} HOST ACTION: {host_action} "
        f"FRAME ANCHOR: {anchor or visual_goal} CAMERA: {camera}. "
        "The host stays seated behind the same desk, centered in a medium close-up, "
        "looking toward the camera. Stable composition, natural studio light, "
        "accurate hands and face, no extra people. Keep every board, screen, book, "
        "card and sign completely blank: no letters, words, numbers, captions, subtitles, "
        "logos or pseudo-text. All readable text will be added later as a verified overlay."
    ).strip()


def build_scene_overlay_text(scene: SceneChunk) -> str:
    """Build verified display text without asking an image model to spell it."""

    teaching_lines = [
        scene.korean_text.strip(),
        scene.romanization.strip(),
        scene.vietnamese_meaning.strip(),
    ]
    teaching_lines = [line for line in teaching_lines if line]
    if teaching_lines:
        return "\n".join(teaching_lines)
    return (scene.overlay_text or scene.comment_overlay or "").strip()


def split_script_to_scenes(
    product_name: str,
    product_description: str,
    brand_style: str,
    script: str,
) -> list[SceneChunk]:
    """Rule-based fallback scene splitter from docs/gen.md."""

    chunks = split_sentence_to_chunks(script, max_words=12)
    scenes: list[SceneChunk] = []

    for i, chunk in enumerate(chunks, start=1):
        scene_type = classify_scene_type(chunk, i)
        motion = MOTION_RULES.get(scene_type, "subtle motion")
        is_product_scene = scene_type in {"PRODUCT_CLOSEUP", "PRODUCT_BEAUTY", "CTA"}
        visual_goal = (
            f"Livestream scene for {product_name}. {product_description or brand_style}"
        ).strip()

        scene = SceneChunk(
            scene_id=f"S{i:03d}",
            order=i,
            scene_type=scene_type,
            text=chunk,
            visual_goal=visual_goal,
            emotion="friendly" if scene_type == "HOST_TALK" else "helpful",
            camera="medium shot" if scene_type.startswith("HOST") else "product close-up",
            host_action=motion if scene_type.startswith("HOST") else "none",
            product_action="show product clearly" if is_product_scene else "none",
            duration_target_sec=3.0,
            image_prompt=IMAGE_PROMPT_TEMPLATE.format(
                visual_goal=visual_goal,
                host_action=motion if scene_type.startswith("HOST") else "none",
                product_action="show product clearly" if is_product_scene else "none",
                camera="medium shot" if scene_type.startswith("HOST") else "product close-up",
                negative_prompt=DEFAULT_NEGATIVE_PROMPT,
            ),
            negative_prompt=DEFAULT_NEGATIVE_PROMPT,
            motion_prompt=MOTION_PROMPT_TEMPLATE.format(
                scene_type=scene_type,
                motion_prompt=motion,
                duration_sec=3.0,
            ),
            overlay_text=chunk if scene_type == "CTA" else None,
            use_lipsync=should_lipsync(scene_type),
            use_product_overlay=is_product_scene,
        )
        scenes.append(scene)

    return scenes


def build_veo_prompt(
    *,
    scene: SceneChunk,
    product_name: str,
    product_description: str,
    brand_style: str,
    aspect_ratio: str = "9:16",
) -> str:
    """Build the Google Veo-specific prompt used by the API path."""

    motion_prompt = MOTION_RULES.get(scene.scene_type, "subtle livestream motion")
    if scene.motion_prompt and "ASPECT RATIO:" not in scene.motion_prompt:
        motion_prompt = scene.motion_prompt

    return VEO_PROMPT_TEMPLATE.format(
        aspect_ratio=aspect_ratio,
        duration_target_sec=max(5, int(scene.duration_target_sec)),
        product_name=product_name or "the uploaded product",
        product_description=product_description
        or "Use only the uploaded product image as factual visual reference.",
        brand_style=brand_style or "clean ecommerce livestream style",
        visual_goal=scene.visual_goal,
        host_action=scene.host_action or "natural livestream host presence",
        product_action=scene.product_action or "keep product visible and accurate",
        speech_text=scene.text.replace('"', "'"),
        motion_prompt=motion_prompt,
        negative_prompt=VEO_SAFE_NEGATIVE_PROMPT,
    )


def _dimensions_for_aspect_ratio(aspect_ratio: str) -> tuple[int, int]:
    """Return a practical HD canvas for the configured Veo aspect ratio."""

    normalized = aspect_ratio.strip().lower().replace(" ", "")
    if normalized == "16:9":
        return 1280, 720
    if normalized == "9:16":
        return 720, 1280
    if normalized == "1:1":
        return 1024, 1024
    return 1280, 720


def get_media_duration(path: str, fallback: float | None = None) -> float:
    """Return media duration in seconds using ffprobe."""

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        path,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        return float(data["format"]["duration"])
    except (FileNotFoundError, subprocess.CalledProcessError, KeyError, ValueError) as exc:
        if fallback is not None:
            logger.warning("Could not probe duration for %s, using %.2fs: %s", path, fallback, exc)
            return fallback
        raise RuntimeError("ffprobe is required to read generated media duration") from exc


async def synthesize_edge_tts(
    text: str,
    output_path: str,
    voice: str = "vi-VN-HoaiMyNeural",
) -> str:
    """Generate an audio file using Edge-TTS."""

    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("edge-tts is not installed") from exc

    communicate = edge_tts.Communicate(text=text, voice=voice, rate="+0%", volume="+0%")
    await communicate.save(output_path)
    return output_path


def write_silent_wav(
    text: str,
    output_path: str,
    sample_rate: int = 22050,
    duration_sec: float | None = None,
) -> str:
    """Create a deterministic silent WAV fallback for offline/local runs."""

    words = max(1, len(text.split()))
    selected_duration = duration_sec or min(max(words * 0.34, 1.0), 5.0)
    total_frames = int(selected_duration * sample_rate)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(output_path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(b"\x00\x00" * total_frames)

    return output_path


def generate_tts(
    text: str,
    output_path: str,
    voice: str,
    provider: str = "auto",
    fallback_duration_sec: float | None = None,
) -> str:
    """Generate scene audio, falling back to silence in auto mode."""

    provider = provider.lower()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    if provider == "silent":
        return write_silent_wav(text, output_path, duration_sec=fallback_duration_sec)

    try:
        asyncio.run(synthesize_edge_tts(text, output_path, voice=voice))
        return output_path
    except Exception:
        if provider == "edge":
            raise
        logger.exception("Edge-TTS failed; using silent fallback audio")
        return write_silent_wav(text, output_path, duration_sec=fallback_duration_sec)


def make_base_video_from_image(
    image_path: str,
    audio_path: str,
    output_path: str,
    width: int = 720,
    height: int = 1280,
    fps: int = 25,
    fallback_duration_sec: float = 3.0,
) -> str:
    """Create a vertical video from a static keyframe and mux scene audio."""

    _ensure_ffmpeg()
    duration = get_media_duration(audio_path, fallback=fallback_duration_sec) + 0.15
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},format=yuv420p"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        image_path,
        "-i",
        audio_path,
        "-t",
        str(duration),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-shortest",
        "-movflags",
        "+faststart",
        output_path,
    ]
    _run(cmd)
    return output_path


def mux_audio_to_video(
    video_path: str,
    audio_path: str,
    output_path: str,
    width: int = 720,
    height: int = 1280,
    fps: int = 25,
    fallback_duration_sec: float = 3.0,
) -> str:
    """Mux TTS audio into a Veo-generated video (which has no audio).

    Also normalizes resolution and fps to match the pipeline standard.
    """
    _ensure_ffmpeg()
    duration = get_media_duration(audio_path, fallback=fallback_duration_sec)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},format=yuv420p"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        video_path,
        "-i",
        audio_path,
        "-t",
        str(duration + 0.15),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-shortest",
        "-movflags",
        "+faststart",
        output_path,
    ]
    _run(cmd)
    return output_path


def prepare_motion_control_video(
    input_path: str,
    output_path: str,
    *,
    width: int,
    height: int,
    fps: int,
    frames: int,
) -> str:
    """Normalize and loop a motion reference to the exact VACE input shape."""

    _ensure_ffmpeg()
    duration = frames / fps
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},format=yuv420p"
    )
    _run(
        [
            "ffmpeg",
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            input_path,
            "-t",
            str(duration),
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            output_path,
        ]
    )
    return output_path


def run_wav2lip(
    wav2lip_dir: str,
    checkpoint_path: str,
    face_video_or_image: str,
    audio_path: str,
    output_path: str,
    pads: tuple[int, int, int, int] = (0, 20, 0, 0),
    resize_factor: int = 2,
    python_executable: str = sys.executable,
) -> str:
    """Run Wav2Lip inference and copy its result to the scene output path."""

    # Wav2Lip must run from its own directory because inference.py imports
    # repository-local modules.  Resolve every external path before changing
    # cwd so project-relative scene paths still point at the intended files.
    wav2lip_path = Path(wav2lip_dir).resolve()
    checkpoint_path = str(Path(checkpoint_path).resolve())
    face_video_or_image = str(Path(face_video_or_image).resolve())
    audio_path = str(Path(audio_path).resolve())
    output_path = str(Path(output_path).resolve())
    # Do not resolve this symlink: virtualenv launchers rely on argv[0] being
    # the path inside .venv in order to select the environment correctly.
    python_executable = str(Path(python_executable).absolute())
    result_path = wav2lip_path / "results" / "result_voice.mp4"

    cmd = [
        python_executable,
        "inference.py",
        "--checkpoint_path",
        checkpoint_path,
        "--face",
        face_video_or_image,
        "--audio",
        audio_path,
        "--pads",
        str(pads[0]),
        str(pads[1]),
        str(pads[2]),
        str(pads[3]),
        "--resize_factor",
        str(resize_factor),
    ]

    _run(cmd, cwd=str(wav2lip_path))
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(result_path, output_path)
    return output_path


def add_text_overlay(input_video: str, output_video: str, text: str) -> str:
    """Add a Unicode-safe lower third using Pillow and FFmpeg overlay."""

    _ensure_ffmpeg()
    from PIL import Image, ImageDraw, ImageFont

    width, height = _get_video_dimensions(input_video)
    duration = get_media_duration(input_video)
    overlay_width = max(200, width - 80)
    overlay_height = max(160, int(height * 0.22))
    font_size = max(24, int(width * 0.058))
    font = _load_overlay_font(ImageFont, font_size)
    overlay = Image.new("RGBA", (overlay_width, overlay_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(
        (0, 0, overlay_width - 1, overlay_height - 1),
        radius=max(12, int(font_size * 0.45)),
        fill=(0, 0, 0, 150),
    )
    lines = _wrap_overlay_text(draw, text, font, overlay_width - 48)
    line_height = font_size + max(6, font_size // 5)
    text_height = line_height * len(lines)
    y = max(10, (overlay_height - text_height) // 2)
    for line in lines:
        box = draw.textbbox((0, 0), line, font=font)
        text_width = box[2] - box[0]
        draw.text(((overlay_width - text_width) // 2, y), line, font=font, fill="white")
        y += line_height

    overlay_path = Path(output_video).with_suffix(".overlay.png")
    overlay.save(overlay_path)

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        input_video,
        "-loop",
        "1",
        "-i",
        str(overlay_path),
        "-filter_complex",
        "[0:v][1:v]overlay=x=(W-w)/2:y=H-h-90:format=auto,format=yuv420p[v]",
        "-map",
        "[v]",
        "-map",
        "0:a?",
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-shortest",
        "-movflags",
        "+faststart",
        output_video,
    ]
    try:
        _run(cmd)
    finally:
        overlay_path.unlink(missing_ok=True)
    return output_video


def _get_video_dimensions(path: str) -> tuple[int, int]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height",
        "-of",
        "json",
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    stream = json.loads(result.stdout)["streams"][0]
    return int(stream["width"]), int(stream["height"])


def _load_overlay_font(image_font_module: object, size: int):
    candidates = [
        Path("C:/Windows/Fonts/malgun.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return image_font_module.truetype(str(candidate), size=size)
    return image_font_module.load_default(size=size)


def _wrap_overlay_text(draw: object, text: str, font: object, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.strip().splitlines():
        words = re.sub(r"\s+", " ", paragraph.strip()).split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            box = draw.textbbox((0, 0), candidate, font=font)
            if current and box[2] - box[0] > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines[:3] or [""]


def normalize_video(
    input_path: str,
    output_path: str,
    width: int = 720,
    height: int = 1280,
    fps: int = 25,
) -> str:
    """Normalize a video to the pipeline's common concat settings."""

    _ensure_ffmpeg()
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},format=yuv420p"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        input_path,
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        output_path,
    ]
    _run(cmd)
    return output_path


def concat_scene_clips(scene_video_paths: Sequence[str], output_path: str) -> str:
    """Concatenate rendered scene clips into one final MP4."""

    _ensure_ffmpeg()
    if not scene_video_paths:
        raise ValueError("Cannot concatenate an empty scene list")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    list_path = output.parent / "concat_list.txt"

    with list_path.open("w", encoding="utf-8") as f:
        for path in scene_video_paths:
            f.write(f"file '{Path(path).resolve().as_posix()}'\n")

    copy_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_path),
        "-c",
        "copy",
        str(output),
    ]

    try:
        _run(copy_cmd)
    except subprocess.CalledProcessError:
        logger.warning("Fast concat failed; retrying with re-encode")
        reencode_cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_path),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(output),
        ]
        _run(reencode_cmd)

    return str(output)


class MicroSceneVideoPipeline:
    """Local MVP implementation for the livestream video generator."""

    def __init__(
        self,
        config: MicroScenePipelineConfig,
        public_url_prefix: str = "/outputs",
    ) -> None:
        self._config = config
        self._public_url_prefix = public_url_prefix.rstrip("/")

    def plan_scenes(
        self,
        product_name: str,
        product_description: str,
        brand_style: str,
        script: str,
    ) -> list[SceneChunk]:
        """Use an authored master JSON plan, or split plain seller copy as fallback."""

        master = parse_master_script(script)
        if master is not None:
            return master[0]

        return split_script_to_scenes(
            product_name=product_name,
            product_description=product_description,
            brand_style=brand_style,
            script=script,
        )

    def generate(
        self,
        *,
        job_id: str,
        product_name: str,
        product_description: str,
        brand_style: str,
        script: str,
        model_image_path: str,
        job_dir: str,
        voice: str | None = None,
        voice_reference_audio_path: str | None = None,
        voice_reference_text: str | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> LivestreamPipelineResult:
        """Render all scenes and concatenate them into the final livestream video."""

        job_path = Path(job_dir)
        job_path.mkdir(parents=True, exist_ok=True)

        self._notify(progress_callback, "planning_scenes", 0.10, "Splitting script")
        scenes = self.plan_scenes(product_name, product_description, brand_style, script)
        if not scenes:
            raise ValueError("Script did not produce any scenes")

        plan_dir = job_path / "plan"
        plan_dir.mkdir(parents=True, exist_ok=True)
        scene_plan_path = plan_dir / "scene_plan.json"
        scene_plan_path.write_text(
            json.dumps([scene.model_dump() for scene in scenes], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        # One immutable visual source for the whole job prevents image models
        # from redesigning the teacher, classroom and lighting per scene.
        canonical_frame_path = job_path / "canonical_frame.png"
        shutil.copy2(model_image_path, canonical_frame_path)

        generated_scenes: list[GeneratedScene] = []
        scene_paths: list[str] = []
        total = len(scenes)

        for idx, scene in enumerate(scenes):
            progress = 0.20 + (idx / total) * 0.65
            self._notify(
                progress_callback,
                "generating_scenes",
                progress,
                f"Generating {scene.scene_id}",
            )
            scene_video = self.generate_scene_clip(
                scene=scene,
                job_dir=str(job_path),
                product_name=product_name,
                product_description=product_description,
                brand_style=brand_style,
                model_image_path=(
                    str(canonical_frame_path)
                    if self._config.lock_scene_composition
                    else model_image_path
                ),
                voice=voice or self._config.tts_voice,
                voice_reference_audio_path=voice_reference_audio_path,
                voice_reference_text=voice_reference_text,
            )
            scene_paths.append(scene_video)
            generated_scenes.append(
                GeneratedScene(
                    scene=scene,
                    video_path=scene_video,
                    public_url=f"{self._public_url_prefix}/livestream/{job_id}/scenes/{scene.scene_id}/scene_final.mp4",
                )
            )

        self._notify(progress_callback, "post_processing", 0.90, "Concatenating final video")
        final_dir = job_path / "final"
        final_path = final_dir / "final_video.mp4"
        concat_scene_clips(scene_paths, str(final_path))
        duration_sec = get_media_duration(
            str(final_path), fallback=sum(s.duration_target_sec for s in scenes)
        )

        self._notify(progress_callback, "done", 1.0, "Done")
        return LivestreamPipelineResult(
            final_video_path=str(final_path),
            final_video_url=f"{self._public_url_prefix}/livestream/{job_id}/final/final_video.mp4",
            scene_plan_path=str(scene_plan_path),
            scenes=generated_scenes,
            duration_sec=duration_sec,
        )

    def generate_scene_clip(
        self,
        *,
        scene: SceneChunk,
        job_dir: str,
        model_image_path: str,
        voice: str,
        product_name: str = "",
        product_description: str = "",
        brand_style: str = "",
        voice_reference_audio_path: str | None = None,
        voice_reference_text: str | None = None,
    ) -> str:
        """Render one scene into scene_final.mp4.

        Strategy:
          1. If a GenAI client is available, use a Veo-specific prompt and
             uploaded references. Imagen is optional and off by default.
          2. On *any* GenAI failure, transparently fall back to the local
             pipeline (static image + FFmpeg).
        """

        scene_dir = Path(job_dir) / "scenes" / scene.scene_id
        scene_dir.mkdir(parents=True, exist_ok=True)

        audio_path = scene_dir / "audio.wav"
        keyframe_path = scene_dir / "keyframe.png"
        start_frame_path = scene_dir / "start_frame.png"
        end_frame_path = scene_dir / "end_frame.png"
        base_video_path = scene_dir / "base.mp4"
        lipsync_video_path = scene_dir / "lipsync.mp4"
        final_scene_path = scene_dir / "scene_final.mp4"

        # ── TTS audio (single OmniVoice clone when a consented reference is supplied) ──
        selected_reference = (
            voice_reference_audio_path or self._config.voice_reference_audio_path or None
        )
        selected_reference_text = (
            voice_reference_text or self._config.voice_reference_text or None
        )
        omnivoice = self._config.omnivoice_engine
        used_omnivoice = False
        if selected_reference and omnivoice is not None:
            try:
                omnivoice.synthesize(
                    text=scene.text,
                    reference_audio_path=selected_reference,
                    reference_text=selected_reference_text,
                    output_path=str(audio_path),
                )
                used_omnivoice = True
            except Exception:
                if self._config.tts_provider.lower() == "omnivoice":
                    raise
                logger.exception(
                    "[%s] OmniVoice failed; falling back to configured TTS", scene.scene_id
                )
        if not used_omnivoice:
            fallback_provider = self._config.tts_provider
            if fallback_provider.lower() == "omnivoice":
                raise RuntimeError("OmniVoice TTS requires one reference audio file")
            generate_tts(
                scene.text,
                str(audio_path),
                voice=voice,
                provider=fallback_provider,
                fallback_duration_sec=scene.duration_target_sec,
            )

        source_image = model_image_path

        genai = self._config.genai_client
        genai_available = (
            genai is not None and hasattr(genai, "is_available") and genai.is_available()
        )
        comfyui = self._config.comfyui_client
        comfyui_available = (
            comfyui is not None
            and hasattr(comfyui, "is_available")
            and comfyui.is_available()
        )
        render_width, render_height = (
            _dimensions_for_aspect_ratio(self._config.genai_aspect_ratio)
            if genai_available and not comfyui_available
            else (self._config.output_width, self._config.output_height)
        )

        common_kwargs = {
            "width": render_width,
            "height": render_height,
            "fps": self._config.fps,
            "fallback_duration_sec": scene.duration_target_sec,
        }

        # ── Try local ComfyUI first (Qwen/Flux frames + Wan2.2 TI2V 5B) ──
        used_genai_video = False
        if comfyui_available:
            try:
                # A composed teacher/product sheet makes image-edit models copy the
                # layout as multiple panels. Give Qwen one full-frame visual truth.
                reference_path = Path(source_image)
                start_prompt = scene.image_prompt or _build_master_frame_prompt(
                    base_visual_lock=brand_style,
                    consistency_rule="Keep the same host and background.",
                    visual_goal=scene.visual_goal,
                    host_action=scene.host_action,
                    anchor=scene.start_anchor,
                    camera=scene.camera,
                )
                end_prompt = _build_master_frame_prompt(
                    base_visual_lock=brand_style,
                    consistency_rule="Keep the exact same host, outfit, background and framing.",
                    visual_goal=scene.visual_goal,
                    host_action=(
                        f"Show only this final pose: {scene.end_anchor or scene.visual_goal}. "
                        "Make the final hand position clearly visible while keeping the gesture small and natural."
                    ),
                    anchor=scene.end_anchor or scene.visual_goal,
                    camera=scene.camera,
                )
                (scene_dir / "start_frame_prompt.txt").write_text(
                    start_prompt, encoding="utf-8"
                )
                (scene_dir / "end_frame_prompt.txt").write_text(end_prompt, encoding="utf-8")
                seed = self._config.comfyui_seed
                if self._config.lock_scene_composition:
                    shutil.copy2(reference_path, start_frame_path)
                    shutil.copy2(reference_path, end_frame_path)
                else:
                    seed += scene.order * 2
                    comfyui.generate_image(
                        prompt=start_prompt,
                        negative_prompt=scene.negative_prompt,
                        output_path=str(start_frame_path),
                        width=self._config.output_width,
                        height=self._config.output_height,
                        seed=seed,
                        provider=self._config.comfyui_image_provider,
                        reference_image_path=str(reference_path),
                        filename_prefix=f"ai-service/{scene.scene_id}/start",
                    )
                    comfyui.generate_image(
                        prompt=end_prompt,
                        negative_prompt=scene.negative_prompt,
                        output_path=str(end_frame_path),
                        width=self._config.output_width,
                        height=self._config.output_height,
                        seed=seed + 1,
                        provider=self._config.comfyui_image_provider,
                        reference_image_path=str(start_frame_path),
                        filename_prefix=f"ai-service/{scene.scene_id}/end",
                    )
                shutil.copy2(start_frame_path, keyframe_path)
                raw_video_path = scene_dir / "wan22_5b_raw.mp4"
                requested_frames = self._config.comfyui_video_frames
                if requested_frames is None:
                    requested_frames = int(
                        scene.duration_target_sec * self._config.comfyui_video_fps
                    )
                target_frames = normalize_wan_frame_count(requested_frames)
                if self._config.motion_reference_video_path:
                    control_video_path = scene_dir / "motion_control.mp4"
                    raw_video_path = scene_dir / "wan_vace_raw.mp4"
                    prepare_motion_control_video(
                        self._config.motion_reference_video_path,
                        str(control_video_path),
                        width=self._config.vace_width,
                        height=self._config.vace_height,
                        fps=self._config.comfyui_video_fps,
                        frames=target_frames,
                    )
                    comfyui.generate_controlled_video(
                        prompt=scene.motion_prompt,
                        negative_prompt=scene.negative_prompt,
                        control_video_path=str(control_video_path),
                        reference_image_path=str(start_frame_path),
                        output_path=str(raw_video_path),
                        width=self._config.vace_width,
                        height=self._config.vace_height,
                        length=target_frames,
                        fps=self._config.comfyui_video_fps,
                        seed=seed,
                        model_name=self._config.vace_model_name,
                        strength=self._config.vace_strength,
                        filename_prefix=f"ai-service/{scene.scene_id}/wan_vace",
                    )
                else:
                    comfyui.generate_video(
                        prompt=scene.motion_prompt,
                        negative_prompt=scene.negative_prompt,
                        start_image_path=str(start_frame_path),
                        end_image_path=str(end_frame_path),
                        output_path=str(raw_video_path),
                        width=self._config.output_width,
                        height=self._config.output_height,
                        length=target_frames,
                        fps=self._config.comfyui_video_fps,
                        seed=seed,
                        filename_prefix=f"ai-service/{scene.scene_id}/wan22_5b",
                    )
                mux_audio_to_video(
                    str(raw_video_path),
                    str(audio_path),
                    str(base_video_path),
                    **common_kwargs,
                )
                used_genai_video = True
                logger.info("[%s] ComfyUI frames + Wan2.2 video generated", scene.scene_id)
            except Exception:
                if self._config.motion_reference_video_path:
                    raise
                logger.exception(
                    "[%s] ComfyUI pipeline failed, trying the next provider", scene.scene_id
                )

        # ── Existing GenAI provider remains a fallback when configured ──
        if genai_available and not used_genai_video:
            try:
                veo_prompt = build_veo_prompt(
                    scene=scene,
                    product_name=product_name,
                    product_description=product_description,
                    brand_style=brand_style,
                    aspect_ratio=self._config.genai_aspect_ratio,
                )
                (scene_dir / "veo_prompt.txt").write_text(veo_prompt, encoding="utf-8")
                veo_reference_path = scene_dir / "veo_reference.png"

                # Step A: prepare the image reference for Veo.
                logger.info("[%s] Preparing Veo reference image", scene.scene_id)
                if self._config.genai_use_imagen:
                    img_result = genai.generate_image(
                        prompt=scene.image_prompt or veo_prompt,
                        output_path=str(keyframe_path),
                        aspect_ratio=self._config.genai_aspect_ratio,
                    )
                    if img_result:
                        shutil.copy2(keyframe_path, veo_reference_path)
                    else:
                        logger.info(
                            "[%s] Imagen returned nothing, using references", scene.scene_id
                        )
                        shutil.copy2(model_image_path, veo_reference_path)
                else:
                    shutil.copy2(model_image_path, veo_reference_path)

                # Step B: generate video with Veo (image-to-video).
                logger.info("[%s] Trying Veo for scene video", scene.scene_id)
                veo_video_path = scene_dir / "veo_raw.mp4"
                vid_result = genai.generate_video(
                    prompt=veo_prompt,
                    output_path=str(veo_video_path),
                    reference_image_path=str(veo_reference_path),
                    reference_image_paths=[model_image_path],
                    aspect_ratio=self._config.genai_aspect_ratio,
                    duration_seconds=max(5, int(scene.duration_target_sec)),
                    negative_prompt=VEO_SAFE_NEGATIVE_PROMPT,
                    enhance_prompt=self._config.genai_enhance_prompt,
                    generate_audio=False,
                )
                if vid_result:
                    # Veo video has no audio → mux TTS audio in
                    mux_audio_to_video(
                        str(veo_video_path),
                        str(audio_path),
                        str(base_video_path),
                        **common_kwargs,
                    )
                    used_genai_video = True
                    logger.info("[%s] Veo video + TTS muxed", scene.scene_id)
                else:
                    logger.info("[%s] Veo returned nothing, falling back to local", scene.scene_id)

            except Exception:
                logger.exception(
                    "[%s] GenAI pipeline failed, falling back to local", scene.scene_id
                )

        # ── Fallback: local pipeline (static image + FFmpeg) ──
        if not used_genai_video:
            if not keyframe_path.exists():
                shutil.copy2(source_image, keyframe_path)

            make_base_video_from_image(
                str(keyframe_path),
                str(audio_path),
                str(base_video_path),
                **common_kwargs,
            )

        # ── Wav2Lip for local fallback / non-Veo clips ──
        current_video = str(base_video_path)
        if self._can_run_wav2lip(scene) and not (
            used_genai_video and self._config.genai_skip_wav2lip
        ):
            run_wav2lip(
                wav2lip_dir=self._config.wav2lip_dir,
                checkpoint_path=self._config.wav2lip_checkpoint,
                face_video_or_image=str(base_video_path),
                audio_path=str(audio_path),
                output_path=str(lipsync_video_path),
                pads=self._config.wav2lip_pads,
                resize_factor=self._config.wav2lip_resize_factor,
                python_executable=self._config.wav2lip_python,
            )
            current_video = str(lipsync_video_path)

        # ── Overlay text ──
        overlay_text = build_scene_overlay_text(scene)
        if overlay_text:
            try:
                add_text_overlay(current_video, str(final_scene_path), overlay_text)
            except subprocess.CalledProcessError:
                logger.exception(
                    "Failed to add overlay for %s; using clip without overlay", scene.scene_id
                )
                shutil.copy2(current_video, final_scene_path)
        else:
            shutil.copy2(current_video, final_scene_path)

        return str(final_scene_path)

    def _can_run_wav2lip(self, scene: SceneChunk) -> bool:
        if not self._config.enable_wav2lip:
            return False
        if not scene.use_lipsync or not should_lipsync(scene.scene_type):
            return False

        wav2lip_dir = Path(self._config.wav2lip_dir)
        checkpoint = Path(self._config.wav2lip_checkpoint)
        inference_file = wav2lip_dir / "inference.py"
        if not wav2lip_dir.exists() or not checkpoint.exists() or not inference_file.exists():
            logger.warning("Wav2Lip is enabled but files are missing; skipping lip-sync")
            return False
        return True

    @staticmethod
    def _notify(
        callback: ProgressCallback | None,
        status: str,
        progress: float,
        current_step: str,
    ) -> None:
        if callback:
            callback(status, progress, current_step)


def normalize_wan_frame_count(value: int) -> int:
    """Return the nearest supported Wan frame count at or above the request."""

    requested = max(17, value)
    return ((requested - 1 + 3) // 4) * 4 + 1


def _ensure_ffmpeg() -> None:
    if _ffmpeg_executable() is None:
        raise RuntimeError("ffmpeg is required for livestream video generation")


def _run(cmd: Sequence[str], cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    executable_cmd = list(cmd)
    if executable_cmd and executable_cmd[0] == "ffmpeg":
        ffmpeg = _ffmpeg_executable()
        if ffmpeg:
            executable_cmd[0] = ffmpeg
    logger.debug("Running command: %s", " ".join(executable_cmd))
    return subprocess.run(executable_cmd, cwd=cwd, check=True, text=True, capture_output=True)


def _ffmpeg_executable() -> str | None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return stripped.replace("\u0111", "d").replace("\u0110", "D")


def scene_plan_to_dicts(scenes: Iterable[SceneChunk]) -> list[dict]:
    """Small helper for API responses and tests."""

    return [scene.model_dump() for scene in scenes]
