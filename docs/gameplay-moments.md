# Local gameplay moments

Highlights now has two optional detectors under **Settings → Advanced**:

- **Spoken reactions:** finds surprised, excited, laughing-related, and funny reactions using the timed transcript. Each accepted reaction must include an exact quote from the timed transcript, including teasing, roasts, and punchlines. A wrong model-supplied unit ID can be corrected only when the quote uniquely identifies its real timing; ambiguous repetitions and invented quotes are rejected.
- **Visual moments:** scans small frames locally for candidate regions, then asks a local vision model to examine six chronological frames around each region. Motion alone does not accept a moment. The model must identify actual gameplay developing across frames; menus and static pictures are rejected. When Tesseract is installed, a local text check also rejects recognizable calibration and text-size menus. Visual judgement receives no transcript.

Enable either detector independently. With both enabled, **Accept a moment when** offers:

| Rule | What is accepted |
|---|---|
| Either detector finds it | A supported spoken reaction or a supported visual event. Useful for discovering gameplay highlights. |
| Both detectors agree | Both types of evidence within eight seconds of one another. More selective; can miss good silent action or funny commentary over ordinary gameplay. |

**Focus timestamp (seconds)** optionally restricts acceptance to evidence within eight seconds of a specific source timestamp. Leave it blank for discovery. Enter `395` for 6:35 in a full video; enter `50` if that moment is 50 seconds into an uploaded excerpt. Focused selection ranks nearby evidence by distance to that point and returns an error if no supported moment matches, rather than substituting a different highlight.

With local Whisper, a focused request also re-transcribes a short audio window around that point without carrying earlier decoded text forward. This helps when a long transcription skips the reaction or gets stuck repeating earlier words. The replacement keeps source timestamps and surrounding captions. It adds local processing time and does not guarantee accurate names or multilingual captions.

With both off, generation uses the existing highlights pipeline. Changing to another workflow drops these highlights-only options. Detector selections persist with the normal create settings and task options. The focus timestamp stays with its task but is not saved as a default for unrelated videos. No database migration is required.

**Opening hook** defaults to **No header** for gameplay moments: the descriptive clip title stays in the library and speech captions remain visible. **Brief teaser** lets the same local model suggest a separate, grounded opening line of at most six words and 48 characters. A clear opening can still return no teaser. Overlong suggestions are omitted rather than truncated. The hook fades away after three seconds; edit its text, position, or timing, or remove it, in the studio. Generation and editor export use the same smaller title scale and lighter outline, without changing spoken-caption styling. See the [public Shorts research](./gaming-reel-design-research.md) for examples and the limits of those comparisons.

The spoken pipeline does not yet classify raw audio events. It can miss wordless laughter, screams, and reactions that ASR omits. Loudness is not treated as proof of laughter. The visual pipeline samples candidate regions rather than inspecting every event; sparse frame sampling can miss short actions or misunderstand transitions. Review the resulting clips before publishing.

## Local setup

This feature uses the existing local Whisper implementation and Ollama. MLX transcription remains a follow-up from the [pipeline audit](./local-pipeline-plan.md); setting `TRANSCRIPTION_PROVIDER=mlx_whisper` is not supported.

Recommended initial model: `qwen3.5:9b-q4_K_M` for both speech interpretation and image judgement. Its roughly 6.6 GB download is not its full runtime memory use. A 4B variant is the lower-memory alternative. See [model research](./local-model-research.md). Ollama weights must be installed beforehand; Whisper downloads its configured weights on first use.

For a native macOS backend, configure the API and video worker consistently:

```dotenv
SELF_HOST=true
MEDIA_STORAGE=local
TRANSCRIPTION_PROVIDER=whisper
WHISPER_MODEL=turbo
LLM=ollama:qwen3.5:9b-q4_K_M
RERANK_LLM=ollama:qwen3.5:9b-q4_K_M
AI_EDIT_MODEL=ollama:qwen3.5:9b-q4_K_M
OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
WORKFLOWS_ACCESS=all
YOUTUBE_DOWNLOAD_PROVIDER=yt_dlp
YOUTUBE_METADATA_PROVIDER=yt_dlp
YOUTUBE_PROXY_URL=
APIFY_API_TOKEN=
RAPIDAPI_YOUTUBE_API_KEY=
YOUTUBE_DATA_API_KEY=
GOOGLE_API_KEY=
```

Use local PostgreSQL/Redis and the existing [development setup](./development.md). Keep hosted provider, email, telemetry, remote storage, and stock-footage integrations disabled for an entirely local installation. Saved admin settings can override empty environment settings, so review the effective provider configuration. The new mode rejects paid download configurations and hosted inference rather than falling back to them.

Install the selected model with `ollama pull qwen3.5:9b-q4_K_M`, then start native Ollama. Configure its server with `OLLAMA_NO_CLOUD=1`, `OLLAMA_NUM_PARALLEL=1`, and `OLLAMA_MAX_LOADED_MODELS=1`. Downloading weights needs internet access; inference uses the local endpoint. Do not use an Ollama cloud model or remote model alias. The vision capability is checked before image inference.

The API rejects an incompatible local configuration before accepting a generation. Workflow access must also be enabled for the account/platform: set `WORKFLOWS_ACCESS=all` and turn on the `workflows` web feature flag in the local admin settings. A fresh database defaults that flag to off, so the environment setting alone does not expose Advanced controls. Turn stock B-roll off. New moment detection supports local video uploads and YouTube video/VOD imports; it is not a live stream recorder. YouTube uses the existing duration/size limits and direct downloading can still fail; uploading a local file avoids a paid downloader.

## Processing and resource limits

1. Obtain the full source video. Visual detection cannot run against the audio-only import optimization.
2. Transcribe locally when speech detection or subtitles need it. Visual-only runs without subtitles skip ASR, and a video without an audio track can still produce visual clips.
3. Release cached Whisper weights before loading the text/vision model.
4. Examine bounded transcript windows sequentially. Ground exact supporting quotes in actual word timestamps, with confidence at least 70/100; preserve sentence boundaries where possible.
5. Scan one 160×90 grayscale frame every two seconds. Propose at most 48 regions, mixing motion peaks and samples spread across the entire source, then include up to 24 strong reaction regions. This is a search budget, not a guarantee of exhaustive event coverage.
6. Inspect each proposal using up to six JPEGs with a maximum dimension of 512 pixels. Accept only explicit visual evidence with confidence at least 70/100. This confidence is model output, not a calibrated probability or a promise of virality.
7. Apply the selected acceptance rule, merge nearby evidence, deduplicate heavily overlapping clips, and honor the requested clip count and duration preset.
8. Render contiguous source ranges with setup and aftermath. Initial moment clips intentionally preserve pauses/fillers inside these ranges so silent action is not removed. Existing framing and caption rendering are reused; select the original layout if a vertical crop hides important gameplay or HUD information.

A local file lease serializes these opt-in analysis pipelines across workers sharing the same media directory. It does not coordinate independent Ollama clients or ordinary generation/edit jobs. Avoid starting those concurrently on a 16 GB machine. Model requests are sequential, use an 8K context with short bounded outputs, and release the model when detection finishes. The lease covers import/transcription/selection, not the subsequent render loop.

Completed detector windows are checkpointed. A failed or cancelled run can reuse completed judgements. Detection caches are separated from ordinary highlights and fingerprints include detector settings, the model name, and transcript content. Model aliases can change weights; for reproducible comparisons use pinned model names/revisions and new tasks. Once a render plan is committed, retries preserve it.

Local Whisper reports timestamped speech as it finishes decoding windows. The task page shows the current audio position, transcription percentage, and latest recognized text; overall task progress advances from 30% to 49% during transcription. Progress arrives at decoding boundaries, not continuously on a timer. Focused rechecks show their source timestamps separately. The complete sequence of decoded lines is in the worker log; keep these logs private because they contain the video's speech. Jobs already running when this feature is installed retain their original logging behavior until the worker is reloaded after they finish.

The selected evidence and acceptance rule are stored in each clip's `workflow_meta.moment_detection`; the clip's reasoning also identifies the contributing detectors. No matches means a clear failure message, with no arbitrary fallback clip. An enabled detector failing does not silently become a different acceptance mode.

## Verification

Backend tests: `tests/unit/test_moments.py` covers acceptance combinations, event matching, source bounds, configuration rejection, independent visual judgement, silent footage, fabricated quotes, checkpoint reuse and invalidation, and scan coverage. Frontend tests cover toggle behavior and omission of inactive acceptance settings. Existing workflow and home tests protect ordinary highlights and recreation behavior.

Real quality validation requires representative, user-owned gameplay footage and an installed vision model. One live test exposed a mismatched quote unit ID, a calibration-screen false positive, and unstable transcription that omitted the reaction. Regression tests cover quote grounding, menu rejection, focus filtering, and preservation of caption timestamps during focused transcription. This is not a benchmark of general discovery quality. In particular, compare missed reactions, irrelevant high-motion scenes, event timing, title grounding, cropping, total runtime, and peak memory. Synthetic media and mocked model responses establish plumbing; they do not establish highlight quality on a particular game.

After those corrections, the focused live rerun produced a 25-second vertical clip containing the requested reaction, supported by spoken evidence. Both visual checks rejected the menu screen. The export included video, audio, and captions, but the captions still misspelled a spoken name; transcription proofreading remains necessary.

## No-login local workspace

For a native, single-user installation on this Mac, set these **server-side frontend** environment values and restart the frontend:

```dotenv
LOCAL_WORKSPACE=true
SELF_HOST=true
NEXT_PUBLIC_SELF_HOST=true
NEXT_PUBLIC_APP_URL=http://localhost:3107
BACKEND_INTERNAL_URL=http://127.0.0.1:8000
# Use your local PostgreSQL URL, including its own credentials.
DATABASE_URL=postgresql://USER:PASSWORD@127.0.0.1:55432/DATABASE
```

Keep the frontend bound to loopback (`next dev --hostname 127.0.0.1 --port 3107`). This mode opens Create directly, uses one persistent local workspace for clips/preferences, and removes onboarding, account controls, hosted status notices, and service promotions. Uploads, library, and editing still use signed requests to the backend. No account signup, password, or session cookie is needed.

A fresh installation creates a dedicated local owner. To keep work already created in a local account, set the private server-side `LOCAL_WORKSPACE_USER_ID` to that local account's ID; do not put real IDs in committed configuration. An invalid ID fails rather than silently creating a different owner.

This bypass is disabled by default. It only activates with explicit self-host flags and loopback frontend, backend, and PostgreSQL URLs. Requests with remote hosts or cross-origin browser headers are rejected. It does not enable anonymous access on hosted installations or a LAN deployment. The backend's provider settings and workflow feature flag still apply.

To verify a running local workspace without logging in:

```sh
cd frontend
LOCAL_WORKSPACE_E2E=1 pnpm exec playwright test --config playwright.workspace.config.ts
```

## Clip a specific moment

In Gaming, choose **Clip a specific moment**, enter a timestamp (`m:ss`, `h:mm:ss`, seconds, or a timestamped YouTube link), and describe the action or dialogue you want. A timestamp in the source link fills the time field; you can change it. Keep spoken reactions, visual moments, or both enabled. The existing acceptance rule still applies.

The timestamp marks the event, not a hard trim start. The preview shows the inspection window: normally 30 seconds before and 60 after; long reels use 60 before and 90 after. At the source edges, the window shifts/clamps to available footage. One reel is selected using the description and nearby evidence, with setup and aftermath. No supported match produces an explicit failure rather than an unrelated reel.

The pipeline fetches only that section through direct yt-dlp, or cuts it locally when the full video is already cached or uploaded. Whisper and local Ollama analyze only the excerpt. Section failures never fall back to a whole-video download or paid provider. Uploaded files still need to finish uploading before extraction. The feature requires the free local configuration; hosted limits and billing are unchanged.

Requests store `moment_directed: true` and `moment_focus_seconds` in `workflow_options.advanced`, with the description in `instructions`. Timestamps and directed mode are not saved as defaults for other videos. Excerpt transcripts and checkpoints use local time; saved clips, evidence, and editor source ranges use the original video timeline. Excerpt media and word timings have their own cache keys and cannot overwrite a full-source transcript.
