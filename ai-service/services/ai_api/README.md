# AI API

Job-oriented media orchestration service for video, speech, and livestream
micro-scene rendering. Domain ports isolate model, storage, and persistence
implementations from application use cases.

```bash
uvicorn services.ai_api.main:app --reload --port 8000
```

The default video and TTS adapters are deterministic mocks suitable for API
integration and architecture review. The livestream path additionally supports
local ComfyUI Qwen/Flux + Wan2.2 5B generation and single-reference OmniVoice
cloning. See [Local GPU Media Pipeline](../../docs/comfyui-local-pipeline.md).
