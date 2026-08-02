# Local GPU Media Pipeline (ComfyUI + OmniVoice)

## End-to-end flow

The implementation extends the existing livestream job path; it does not add a
second service or bypass the use case/database lifecycle.

```text
multipart request or demo CLI
  -> master JSON parser (authored scenes, anchors, overlays)
  -> one scene at a time
       -> OmniVoice WAV from one locked reference speaker
       -> Qwen-Image or Flux start frame
       -> Qwen-Image or Flux end frame
       -> Wan2.2 TI2V 5B clip from the start frame
       -> FFmpeg audio mux, optional Wav2Lip, Unicode overlay
  -> FFmpeg concat
  -> scene_plan.json + scene MP4 files + final_video.mp4
```

If ComfyUI is disabled or unreachable, the existing local image/FFmpeg path is
used. If OmniVoice is not enabled or no reference audio is supplied, the
configured Edge TTS/silent fallback is used. Set
`AI_API_LIVESTREAM_TTS_PROVIDER=omnivoice` when a missing or failed clone must
fail the job instead of falling back.

## 1. Install runtime dependencies

Use Python 3.11 for the API. Install the CUDA build of PyTorch that matches the
host first, then the optional GPU dependencies:

```bash
pip install -r requirements/gpu-local.txt
```

FFmpeg and ffprobe must be on `PATH`. The pipeline can use `imageio-ffmpeg` for
FFmpeg video operations, but ffprobe is still required for duration and stream
inspection.

Run a current local ComfyUI server on port 8188. A typical launch command is:

```bash
python ComfyUI/main.py --listen 127.0.0.1 --port 8188
```

The local API uses `/upload/image`, `/prompt`, `/history/{prompt_id}`, and
`/view`. See the official [ComfyUI server route reference](https://docs.comfy.org/development/comfyui-server/comms_routes).

## 2. Install models

The bundled Qwen workflow expects:

```text
ComfyUI/models/diffusion_models/qwen_image_edit_fp8_e4m3fn.safetensors
ComfyUI/models/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors
ComfyUI/models/vae/qwen_image_vae.safetensors
```

The default uses Qwen-Image-Edit so the uploaded reference image is actual
model conditioning rather than prompt text only. For host scenes the
pipeline passes the original full-frame teacher portrait directly; passing a
teacher/product contact sheet can make Qwen reproduce it as a split-screen or
multi-panel image. Product-only scenes use the product reference. The bundled plain
Qwen text-to-image workflow is also available as `qwen_image_api.json`.

The bundled Flux alternative expects
`ComfyUI/models/checkpoints/flux1-schnell-fp8.safetensors`.
It is text-to-image and does not consume `REFERENCE_IMAGE`; use Qwen-Image-Edit
or replace the Flux template with a Kontext/reference workflow when identity
locking is required.

The Wan2.2 5B workflow expects:

```text
ComfyUI/models/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors
ComfyUI/models/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors
ComfyUI/models/vae/wan2.2_vae.safetensors
```

Model names and native nodes follow the official
[Qwen-Image-Edit workflow](https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit),
[Flux workflow](https://docs.comfy.org/tutorials/flux/flux-1-text-to-image),
and [Wan2.2 5B workflow](https://docs.comfy.org/tutorials/video/wan/wan2_2).
Wan2.2 TI2V 5B is the low-VRAM hybrid model and the official native workflow
accepts a `start_image`. Therefore the pipeline always creates and preserves an
`end_frame.png`, but the bundled 5B template cannot enforce that frame. A
first/last-frame workflow can consume the already-provided `{{END_IMAGE}}`
placeholder, but the official native FLF model is currently 14B.

## 3. Configure the API

Copy `.env.example` to `.env`, then enable the adapters:

```dotenv
AI_API_COMFYUI_ENABLED=true
AI_API_COMFYUI_BASE_URL=http://127.0.0.1:8188
AI_API_COMFYUI_IMAGE_PROVIDER=qwen
AI_API_COMFYUI_VIDEO_FRAMES=21
AI_API_COMFYUI_VIDEO_FPS=4
AI_API_OMNIVOICE_ENABLED=true
AI_API_OMNIVOICE_DEVICE=cpu
AI_API_LIVESTREAM_TTS_PROVIDER=omnivoice
```

Default localhost ComfyUI does not require a JWT. `AI_API_COMFYUI_API_KEY` and
`AI_API_COMFYUI_BEARER_TOKEN` are available only for a protected proxy or a
remote deployment. The Comfy endpoint for generating a short-lived admin JWT
is a Comfy Cloud administrative endpoint for Firebase-authenticated admins; it
is not required for local workflow execution. See the official
[admin-token reference](https://docs.comfy.org/api-reference/admin/generate-a-short-lived-jwt-admin-token).

The bundled workflows are API-format JSON under
`services/ai_api/infrastructure/ai_models/workflows/`. To use a customized node
graph, export it from ComfyUI with **Save (API Format)** and point the matching
environment variable at it. Templates support these placeholders:

| Workflow | Placeholders |
|---|---|
| Image | `PROMPT`, `NEGATIVE_PROMPT`, `WIDTH`, `HEIGHT`, `SEED`, `REFERENCE_IMAGE`, `FILENAME_PREFIX` |
| Video | `PROMPT`, `NEGATIVE_PROMPT`, `START_IMAGE`, `END_IMAGE`, `WIDTH`, `HEIGHT`, `LENGTH`, `FPS`, `SEED`, `FILENAME_PREFIX` |

## 4. Quick demo with repository input

The no-GPU command verifies JSON parsing, scene rendering, audio mux, Unicode
Vietnamese/Korean overlays, and final concatenation:

```bash
python scripts/demo_livestream_pipeline.py --fallback-tts silent
```

Run the same input through local ComfyUI:

```bash
python scripts/demo_livestream_pipeline.py \
  --use-comfyui \
  --image-provider qwen
```

Enable the single-speaker clone with an audio file for which you have consent:

```bash
python scripts/demo_livestream_pipeline.py \
  --use-comfyui \
  --wan-frames 21 \
  --wan-fps 4 \
  --voice-reference path/to/consented-host.wav \
  --omnivoice-device cpu \
  --voice-reference-text "Optional exact transcript of the sample"
```

Defaults already select `input/master_script_test.json` and `input/teacher.png`.
Outputs are written under `data/demo-output/`.

## Operational notes

- Keep the voice reference to one clear Vietnamese speaker; the same file is
  reused for every scene to prevent speaker drift.
- The service carries the presentation preset from the reference notebook:
  Vietnamese, 24 kHz output, 32 diffusion steps, and guidance scale 2.2. Tune
  `AI_API_OMNIVOICE_SPEED` and `AI_API_OMNIVOICE_GUIDANCE_SCALE` only when the
  cloned speaker has been validated with representative scene text.
- OmniVoice is loaded lazily and cached in-process. Never run multiple API
  workers against one GPU unless memory capacity is known.
- Comfy workflow timeout defaults to 900 seconds. Provider errors are logged and
  fall back unless the selected TTS policy is strict `omnivoice`.
- Uploaded voice samples and generated media are sensitive. Move them to
  access-controlled storage and define retention/deletion in production.
- FastAPI background tasks are suitable for this demo only. Production should
  move the same use case to a durable GPU queue without changing its port.
