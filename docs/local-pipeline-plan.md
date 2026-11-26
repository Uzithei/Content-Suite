# Local reel pipeline on Apple Silicon with 16 GB memory

Status: initial repository audit and proposed implementation, 19 November 2026. The subsequent gameplay feature is documented separately in [Local gameplay moments](./gameplay-moments.md). Recommendations below distinguish the broader target architecture from the currently implemented feature. Model research and primary-source citations are in [Local model research](./local-model-research.md).

For current implemented behavior, use [Creator projects](creator-projects.md): the local-workspace policy, shared inference lease, local copy/editing, captured speech-language choices and portable backups have since shipped locally. This document preserves the initial audit; optional MLX, diarization and model-quality benchmarking proposals below are not claims of implemented features.

## Recommendation

Use **Qwen3.5 9B, Q4_K_M, through native macOS Ollama** as the initial quality-oriented text model. Use the same model for selection, reranking, titles, workflow planning, and editing to avoid loading several models. Benchmark **Qwen3.5 4B** as the faster, lower-memory alternative. This is a practical starting choice, not a measured winner on this application's footage.

Add **MLX Whisper large-v3-turbo** for native Apple Silicon transcription with word timestamps. Compare full large-v3 if the actual languages or difficult audio justify the extra latency. Keep the current OpenCV/YuNet and FFmpeg stages for visual processing and rendering. LLMs are useful for editorial decisions; exact timestamps, subtitle layout, cropping, and encoding should stay deterministic or use specialized models.

The 9B Q4 model download is approximately 6.6 GB, not its total runtime memory. macOS, the application, model execution buffers, context cache, decoding, and rendering all share 16 GB. Run one heavy stage at a time. Avoid a 27B model or gpt-oss:20b as the default for the complete application: their weight footprints leave insufficient headroom. See the research note for exact variants and alternatives.

The initial audit assumed speech-led footage. For gameplay streams, use independent spoken-reaction and visual-event detectors, with configurable either/both acceptance; a transcript-only selector misses silent highlights. Qwen3.5 can inspect sampled frames from candidate moments without processing the entire stream with a vision model. Multilingual and code-switched speech must be tested on representative examples. The gameplay guide records the implemented sampling budget and remaining audio-classification limitations.

## Review coverage

The repository inventory contains roughly 1,390 tracked files. This review traced the processing and provider paths and inspected the surrounding frontend, authentication, storage, MCP, deployment, and evaluation integration. It is not a claim that every source line, asset, or migration has been independently audited.

| Area | Role and local implications |
|---|---|
| `frontend/src/app`, `frontend/src/components`, `frontend/src/lib`, `frontend/src/server` | Next.js UI, editor, browser export, authentication, backend proxying, admin settings, and optional hosted integrations. Keep the app local and show the selected local providers and unavailable features accurately. |
| `frontend/prisma`, `init.sql`, backend migrations | Local PostgreSQL remains necessary; preserve migration compatibility and existing task/editor data. |
| `backend/src/api`, `services`, `repositories` | Task creation, orchestration, durable checkpoints, model configuration, publishing, and media access. Most zero-cost work belongs here and in media/model adapters. |
| `backend/src/ai.py`, `workflows` | Highlights, reranking, B-roll cues, series, topic, recap, and trailer planning. Ollama integration already exists. |
| `backend/src/media`, `video_utils.py`, `clip_editor.py` | Transcription, source analysis, subtitle timings, cropping, audio, and FFmpeg rendering. Most stages are already local. |
| `backend/src/workers` | Separate video, AI edit, and cron queues. Current concurrency assumes more resources and network-bound AI calls. |
| `backend/src/media_storage.py`, local volume and replication helpers | Local media storage is supported. API and workers must agree on the media directory; scratch files are not shared state across machines. |
| `mcp/src` | Optional REST client, not another inference engine. Its defaults point to the hosted application; use explicit local URLs or omit it. |
| `docker-compose.yml`, Dockerfiles, `deploy`, `start.sh` | Hosted and self-host deployment support. Default backend architecture is unsuitable for optimal Apple Silicon processing. |
| `backend/tests`, `frontend/e2e`, `backend/scripts/workflow_eval.py`, `docs` | Useful existing regression and real-media checks. Evaluation fixtures need a portable manifest; some current fixture paths refer to another workstation. |

## Current pipeline and required changes

| Stage | Current implementation | Local target |
|---|---|---|
| Import | Local upload; yt-dlp; optional proxy, Apify, RapidAPI, and stream providers | Prefer local uploads or direct yt-dlp. On failure, request a local file instead of invoking a paid downloader. |
| Normalize/extract audio | FFmpeg in `media/source_limits.py` and `media/transcription.py` | Preserve audio-track selection; extract local audio for ASR. |
| Transcribe | AssemblyAI default; OpenAI Whisper and YouTube captions also supported | Add MLX Whisper adapter while preserving the transcript contract. YouTube captions are optional input, not a dependable word-timed subtitle replacement. |
| Speaker identification | AssemblyAI speaker labels; Whisper adapter writes `speaker: None` | Optional local diarization after ASR; otherwise clearly retain non-speaker-directed framing. Do not invent speaker identity with the LLM. |
| Select moments | Timestamped transcript windows, candidate extraction, deterministic validation in `ai.py` | Keep grounding and duration checks; add smaller token-budgeted windows and serialized local calls. |
| Rank/title/plan | `LLM`, `RERANK_LLM`, and shared workflow runner | Initially use one 9B model; short structured answers and bounded repairs. |
| Frame | OpenCV/YuNet, scene context, optical flow, speaker framing | Retain existing local implementation. Speaker-directed multi-person cuts need actual speaker labels. |
| Captions/cleanup | Cached word timings, timeline helpers, ASS/libass, deterministic pause/filler cleanup | Preserve exact timings and source-range mappings; validate ASR boundaries and multilingual fonts. |
| B-roll | Local LLM can plan cues; footage search/download requires Pexels | Disable network stock search for fully local operation; add an optional local asset library later. |
| AI editing | Anthropic by default; explicit Ollama branch uses a constrained JSON schema | Set `AI_EDIT_MODEL` explicitly; share the local inference resource gate with generation. |
| Social post copy | Hardcoded Anthropic model and Anthropic-key check | Route through the shared provider abstraction so drafting works locally without publishing. |
| Encode/export | FFmpeg/libx264 and browser export | Keep the current encoder as the reference; separately benchmark native VideoToolbox output quality and compatibility. |
| Store | Local disk or S3-compatible storage | Local disk plus local PostgreSQL/Redis; no cloud mirror. |
| Notifications/publishing/telemetry | Optional SES, social OAuth, webhooks, PostHog, Axiom and browser analytics | Disable for the local profile. Publishing is separate from generating downloadable reels. |

## Findings that matter most

1. **Self-hosting is not a no-paid-services guarantee.** `Config.self_host` disables monetization, but does not prohibit remote inference or provider fallbacks. `LLM` can be inferred from available hosted keys. Invalid transcription-provider strings silently become AssemblyAI. A local-only setting must reject remote providers and invalid configuration explicitly. Evidence: [config.py](../backend/src/config.py).

2. **An empty environment value is insufficient if saved admin settings exist.** `_get_runtime_setting` can recover keys from the database, and an admin-preferred model can override an environment value. Enforce the local policy after resolving settings and at provider invocation. Avoid inspecting or changing unrelated saved credentials. Evidence: [runtime_settings.py](../backend/src/runtime_settings.py) and [config.py](../backend/src/config.py).

3. **Generation, editing, and social copy do not have a single model policy.** Highlights and workflows use the shared Ollama-capable factory. Editing uses its own `AI_EDIT_MODEL`, and social copy constructs an Anthropic model directly; `SocialService.generate_caption` also rejects a missing Anthropic key. Changing only `LLM` does not cover every feature. Evidence: [ai.py](../backend/src/ai.py), [workflows/llm.py](../backend/src/workflows/llm.py), [ai_edit_service.py](../backend/src/services/ai_edit_service.py), [social_caption_service.py](../backend/src/services/social_caption_service.py), [social_service.py](../backend/src/services/social_service.py).

4. **The present Whisper path does not select Apple GPU execution.** It calls `whisper.load_model(model_name)` without a device argument and retains models indefinitely in `_WHISPER_MODEL_CACHE`. Upstream Whisper chooses CUDA when available and CPU otherwise; this does not automatically select MPS. Add a native MLX implementation with an explicit lifecycle rather than assuming the current provider uses Metal. Evidence: [transcription.py](../backend/src/media/transcription.py), [common.py](../backend/src/media/common.py), [upstream loader](https://github.com/openai/whisper/blob/main/whisper/__init__.py).

5. **Local transcription changes framing capabilities.** The Whisper cache contains word timings but no speaker labels. `build_speaker_turns` returns no speaker-directed timeline without at least two identified speakers. Single-person and scene-aware cropping still work. Evidence: [transcription.py](../backend/src/media/transcription.py), [speaker_framing.py](../backend/src/media/speaker_framing.py).

6. **Concurrency and context must be coordinated across processes.** Video worker `max_jobs` is 4; AI edit worker `max_jobs` is 16. Highlights, outline windows, and topic extraction each have concurrency 3. The per-user render limit does not serialize AI edits, ASR, and independent worker processes. Workflow local limits also allow 9,000-word full outlines and 6,000-word windows, which do not fit an 8K context once prompts, schemas, and output are included. Evidence: [tasks.py](../backend/src/workers/tasks.py), [ai_worker.py](../backend/src/workers/ai_worker.py), [ai.py](../backend/src/ai.py), [outline.py](../backend/src/workflows/outline.py), [topic.py](../backend/src/workflows/topic.py).

7. **Structured output differs between local paths.** The editor already uses Ollama `/api/chat`, `format=<schema>`, `think=false`, and an 8,192-token context. The main model factory uses Pydantic AI `OllamaModel`, while `_uses_native_output` excludes Ollama; core typed results therefore follow a different output path. Test tool calls and native JSON-schema output with the exact installed runtime before consolidating them. A prompt requesting JSON alone is not a guarantee. Evidence: [ai.py](../backend/src/ai.py), [ai_edit_service.py](../backend/src/services/ai_edit_service.py), [Pydantic AI Ollama documentation](https://ai.pydantic.dev/models/ollama/).

8. **Caches can obscure model comparisons.** The ordinary source/highlights cache keys omit the transcription and LLM model identities. Workflow/outline keys include LLM names, and task checkpoint keys include transcription settings, but those are distinct caches; changing a model is not consistently reflected everywhere. Introduce stage-specific fingerprints before benchmarking. Preserve valid rendered clips on retry and avoid invalidating downloads merely because a prompt changed. Evidence: [task_service.py](../backend/src/services/task_service.py), [task_checkpoint_repository.py](../backend/src/repositories/task_checkpoint_repository.py).

9. **The default container deployment is not a native Mac inference setup.** Compose defaults backend services to `linux/amd64`. An ARM64 CPU image avoids emulation, but adding MLX inside a Linux container does not provide macOS Metal execution. Use native inference and media workers; containers can still host PostgreSQL/Redis. Native API and workers should share the same media directory. Evidence: [docker-compose.yml](../docker-compose.yml), [Ollama Docker documentation](https://docs.ollama.com/docker).

10. **Optional features need an explicit local story.** API key creation requires email verification and the current mail sender uses SES; normal browser signup does not automatically send verification email. Local MCP can be omitted initially, then receive a deliberate local authentication/onboarding path. Cancellation-review AI is an optional hosted administration feature and should remain disabled. Evidence: [auth.ts](../frontend/src/lib/auth.ts), [api_keys.py](../backend/src/api/routes/api_keys.py), [email_service.py](../backend/src/services/email_service.py), [MCP configuration](../mcp/src/contentsuite_mcp/config.py).

## Implementation order

### 1. Guarantee local operation

Add a validated local-only runtime policy and a documented Mac profile. This policy is **proposed**, not a currently supported environment switch.

- Resolve all generation, reranking, editing, and post-copy models through one provider policy. Permit local model names and approved local endpoints; reject cloud model tags and hosted inference even if credentials exist.
- Reject AssemblyAI, paid downloader fallbacks, remote stock search, remote storage, and optional outgoing integrations in that profile. Let direct public downloads be an explicit import choice. Local-only inference and completely offline operation are different modes.
- Check API, video worker, AI edit worker, and cron behavior, including admin setting refreshes. Verify that a failed local inference call cannot switch to a hosted model.
- Add a preflight that reports missing local models, executables, fonts, migrations, and directory mismatches before accepting a long job.

Acceptance: with hosted credentials present in a synthetic test configuration, local mode makes zero hosted-provider calls. Invalid provider/model choices fail visibly. An uploaded demo video can complete with internet access denied after dependencies and weights are installed.

### 2. Add efficient local transcription

Introduce an optional macOS MLX dependency and an ASR adapter behind `media/transcription.py`. Keep `words`, `utterances`, `text`, `language_code`, millisecond timings, and source timeline coordinates compatible with captions, cleanup, and workflow planners. Convert all numeric second timestamps consistently, including integer-valued seconds. Validate nonnegative monotonic bounds and preserve gaps correctly.

Use a short-lived ASR process or an explicit unload boundary so its model memory is released before text inference. Pin model revision and settings in cache metadata. Add optional VAD with accurate offsets and compare timestamp drift before making it the default. Evaluate additional alignment only when subtitle evidence shows it is needed.

Acceptance: real demo audio produces usable word-synced captions; no timestamp drift after trimming or pause removal; silence does not generate spurious subtitles; a second identical run reuses its transcript; changing ASR settings invalidates only the relevant results.

### 3. Fit text inference to 16 GB

- Start at an 8K context budget. Reserve room for the system prompt, JSON schema, and output; split transcript inputs using estimated tokens and sentence boundaries rather than a fixed word count. Extend toward 16K only after measuring memory.
- Use sequential overlapping windows, then deduplicate and rerank a compact candidate list. Short videos can skip an unnecessary extra ranking pass.
- Have the model select existing sentence/unit IDs where practical; derive times and text in code. Extend the unit-based approach already used by workflows.
- Use a compact selection schema; calculate deterministic fields locally. Generate richer titles and explanations only for retained candidates. Keep current grounding, duration, and source-boundary validation.
- Use one inference slot across processes, not just one semaphore per module. A Redis-backed lease or a single local inference owner can coordinate ASR and text stages with cancellation and crash recovery.
- Make worker/window concurrency configurable, start at one, and add bounded queue-aware timeouts. Do not let serialized calls time out merely because another local job is running.
- Disable unnecessary reasoning with the model's actual API controls; do not assume a text prompt switch works for every model.

Acceptance: a longer demo video completes without out-of-memory failures, sustained swap growth, or unnoticed dropped windows; valid edits still run through the same resource policy; partial retries reuse completed stages.

### 4. Optimize framing and rendering after correctness

Use the existing local face and scene analysis. Add local diarization only if multi-speaker tests establish that it improves cuts; keep a useful fallback for unknown speakers and overlap. A speech model does not identify who a person is.

Benchmark `h264_videotoolbox` in a native FFmpeg build against the current libx264 output. Check subtitles, filters, bitrate/quality, audio sync, and player compatibility. It accelerates supported encoding work, not every filter or analysis stage. Start with one render job and a modest clip count. Keep intermediate files and reusable analysis cached, with source/model fingerprints.

### 5. Evaluate quality before choosing the final default

Reuse [workflow evaluation](./workflows-eval.md) and [local workflow checks](./testing-local.md), with portable, licensed demo fixtures and explicit local model settings. Do not run the evaluation script with its hosted default. Existing unit tests establish plumbing and invariants, not which model makes the best reels.

Compare the 4B and 9B candidates, then a larger alternative only if it fits comfortably. Use the same transcript, prompt, schema, quantization, and context settings; separate cold and warm timings and control every cache layer. Evaluate at least:

- A short talking head and a longer podcast with multiple speakers.
- A screen-recording/tutorial clip where the original frame matters.
- Actual target languages, including code-switching if relevant.
- Noise, silence, music, rapid speech, and overlapping speech.
- Highlights plus every intended workflow and a set of real editor commands.

Measure total time, per-stage time, peak memory, swap change, structured-output success, repair count, subtitle accuracy, clipping of spoken words, duplicate selections, coherent openings/endings, grounded titles, and framing quality. Human blind comparisons should decide editorial quality; a model judging itself is insufficient.

## Configuration available today

These existing settings select local generation and editing on a native backend. They do **not** implement the proposed MLX provider, global concurrency controls, social-caption support, or strict local policy. Use a clean local database without saved provider overrides and leave hosted credentials/integrations absent. Database, authentication, Redis, frontend URLs, and media-directory setup still follow the existing development instructions.

```dotenv
SELF_HOST=true
MEDIA_STORAGE=local
TRANSCRIPTION_PROVIDER=whisper
WHISPER_MODEL_SIZE=small
LLM=ollama:qwen3.5:9b
RERANK_LLM=ollama:qwen3.5:9b
AI_EDIT_MODEL=ollama:qwen3.5:9b
OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
YOUTUBE_DOWNLOAD_PROVIDER=yt_dlp
YOUTUBE_METADATA_PROVIDER=yt_dlp
APIFY_STREAM_PROVIDERS=false
YOUTUBE_PROXY_URL=
WORKFLOWS_ACCESS=all
VIDEO_JOB_USER_CONCURRENCY=1
MAX_CLIPS=3
FAST_MODE_MAX_CLIPS=3
SOCIAL_PUBLISHING_ACCESS=off
CANCELLATION_REVIEWS_ENABLED=false
```

The `small` Whisper choice is a conservative CPU baseline for the existing code, not the recommended final transcription engine. Confirm the actual downloaded quantization: model tags can change. Native AI editing also requires running its separate AI worker; `run_workers.py` starts video and optionally cron workers, not the AI edit worker.

For the **Ollama server process**, initial settings to test are `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, and `OLLAMA_CONTEXT_LENGTH=8192`. Configure the server, not only the backend client. These settings alone do not resize the application's prompts or unload the separate ASR process. The macOS app needs its documented environment configuration and restart; a terminal-managed server can receive environment variables directly. See [Ollama FAQ](https://docs.ollama.com/faq).

The intended final schedule is:

```text
Local upload / explicitly selected direct public download
  -> FFmpeg audio extraction
  -> MLX Whisper transcription and word timings
  -> optional local diarization
  -> release ASR memory
  -> local LLM: select -> rerank -> titles/workflow plan
  -> release LLM memory when no further planning is needed
  -> local face/scene analysis -> crop -> subtitles -> encode
  -> local files and downloadable reels
```

B-roll planning, if enabled with local assets, must be included before the LLM release boundary or deliberately reacquire the inference slot. AI editing shares that slot rather than running unrestricted beside ASR.

There are no per-reel inference API charges in this design. Electricity, local storage, and initial model/dependency downloads remain resource costs. Free local generation does not require social account connections or cloud publishing.
