# Local models for a 16 GB Apple Silicon video pipeline

Research checked against public primary sources on 19 November 2026. This is a model-selection proposal, not a measured benchmark or a claim that the application already runs without paid services. No models were downloaded and no external accounts were accessed for this research.

## Recommended starting point

Use **Qwen3.5 9B in 4-bit form through native macOS Ollama** for clip selection, ranking, titles, social copy, and structured editing instructions. Use **Whisper large-v3-turbo through `mlx-whisper`** for speech recognition and word timings. Retain deterministic code for validation, cropping, caption rendering, and video encoding. One model should not be responsible for every media operation.

This is a practical default inferred from model size, local runtime support, and the required structured-output capabilities. There is no primary-source benchmark establishing a universal winner for this application's reel-selection prompts on a base M4 with 16 GB memory. Compare the finalists on representative footage before calling any model the best.

## LLM candidates

Sizes below are published model downloads, **not total working memory**. Runtime buffers, context cache, macOS, browsers, databases, and video frames also consume unified memory. Mutable model tags can change; record the installed runtime, model digest, and quantization during evaluation.

| Candidate | Published size | Assessment for 16 GB |
| --- | --- | --- |
| Qwen3.5 9B, Q4_K_M | 6.6 GB through Ollama's llama.cpp backend; the same tag also advertises a 7.6 GB MLX variant | Recommended first candidate, with short contexts and serial processing. [Ollama model details](https://ollama.com/library/qwen3.5:9b) |
| Qwen3.5 4B, Q4_K_M | 3.3 GB; MLX variant 4.0 GB | Lower-memory alternative; evaluate whether it preserves important context when selecting clips. [Ollama model details](https://ollama.com/library/qwen3.5:4b) |
| Qwen3 8B, Q4_K_M | 5.2 GB | Useful mature compatibility baseline with tool support. [Ollama model details](https://ollama.com/library/qwen3:8b) |
| Gemma 4 12B | Approximately 7.7–8.0 GB, depending on backend | Quality challenger; less memory headroom than Qwen3.5 9B. [Ollama models](https://ollama.com/library/gemma4) |
| Qwen3 14B, Q4_K_M | 9.3 GB | Possible isolated experiments, but too little headroom to recommend for the complete video application. [Ollama model details](https://ollama.com/library/qwen3:14b) |
| gpt-oss 20B, MXFP4 | 14 GB | Avoid as the application default. Its small active-parameter count does not make its resident weights small. [Ollama model details](https://ollama.com/library/gpt-oss:20b) |
| Qwen3.8 27B | 18 GB | Newer, real release, but its default weights alone exceed the target memory budget. [Ollama listing](https://ollama.com/library/qwen3.8), [official model card](https://huggingface.co/Qwen/Qwen3.8-27B) |

For an explicit quantization, the verified Ollama tag is `qwen3.5:9b-q4_K_M`; use `ollama pull qwen3.5:9b-q4_K_M` when installing deliberately. Its listed 6.6 GB is download size, not a peak-RAM guarantee. [Exact quantized model](https://ollama.com/library/qwen3.5:9b-q4_K_M)

The official Qwen catalog currently lists Qwen3.8 27B, Flash-Next, and 2.4T variants, while its small 4B/9B general-purpose releases remain Qwen3.5. No official small Qwen3.8 release suitable for this budget was found. Community models or draft models with similar names should not be mistaken for an official small standalone release. [Qwen's model catalog](https://huggingface.co/Qwen/models), [Qwen3.8 Ollama tags](https://ollama.com/library/qwen3.8/tags)

Qwen3.5 9B supports image/text input and is Apache-2.0 licensed. It supports a much larger architectural context than needed here, but that is not a promise that a laptop can run the maximum context. Its default reasoning can be disabled through API/template parameters; the model card specifically says the older `/think` and `/nothink` prompt switches are unsupported. [Official Qwen model card](https://huggingface.co/Qwen/Qwen3.5-9B)

Gemma 4 12B is also Apache-2.0 licensed and has text, audio, image, and video input capabilities. Its published model card does not establish that its audio outputs are a drop-in replacement for an ASR system with validated word timings. [Official Gemma model card](https://huggingface.co/google/gemma-4-12B-it)

OpenAI describes gpt-oss 20B as approximately 21B total parameters with 3.6B active and says MXFP4 can fit within 16 GB. That isolated-model statement does not reserve memory for the rest of this application. Avoid selecting a mixture-of-experts model by its active parameter count alone. [Official gpt-oss model card](https://huggingface.co/openai/gpt-oss-20b)

## Runtime and output reliability

Prefer the application's existing Ollama interface for the first implementation. Current Ollama model listings include both llama.cpp and MLX variants; Ollama and MLX are no longer necessarily competing deployment choices. A direct MLX service remains an option if measured performance justifies another adapter. The community Qwen3.5 9B 4-bit MLX conversion lists approximately 5.95 GB and documents `mlx-vlm`; its packaging differs from Ollama's downloads. [MLX conversion](https://huggingface.co/mlx-community/Qwen3.5-9B-4bit)

The integration must distinguish three mechanisms:

- Tool output: Pydantic AI's default structured result asks the model to call an output tool. Test real tool-call generation, argument parsing, and validation with the existing prompts. [Pydantic AI output modes](https://pydantic.dev/docs/ai/core-concepts/output/)
- Native schema output: Pydantic AI documents `NativeOutput` for self-hosted Ollama. This is a useful candidate for extraction-only stages, where the result can be constrained without asking the model to select an artificial tool. Check the repository's pinned dependency version before changing APIs. [Pydantic AI Ollama guide](https://pydantic.dev/docs/ai/models/ollama/)
- Ollama JSON mode: `format="json"` requires JSON, whereas passing a complete JSON schema constrains the response structure. Always validate domain rules after parsing; a valid schema does not guarantee a truthful title or a sensible clip. [Ollama structured output documentation](https://docs.ollama.com/capabilities/structured-outputs)

Qwen3.5's Ollama listing explicitly advertises tool support. Use non-thinking mode for routine extraction and edits, then evaluate bounded reasoning only for difficult ranking. The current Ollama API exposes model thinking controls through `/api/show` and accepts `think` in chat requests. Do not assume every model can disable reasoning identically. [Ollama thinking documentation](https://docs.ollama.com/capabilities/thinking)

## Transcription and subtitle timing

**Default:** `mlx-community/whisper-large-v3-turbo` with `mlx-whisper`, explicitly enabling `word_timestamps=True`. The converted weights are approximately 1.61 GB. The MLX API returns words inside transcript segments and accepts local model directories, allowing offline inference after initial downloads. [MLX model package](https://huggingface.co/mlx-community/whisper-large-v3-turbo), [MLX Whisper API](https://github.com/ml-explore/mlx-examples/blob/main/whisper/README.md)

The upstream Whisper turbo model is MIT licensed and multilingual. It reduces the decoder from 32 layers to four relative to large-v3, trading some quality for faster inference. Consider full large-v3 as a quality fallback for difficult audio after benchmarking; do not run both ASR models and the LLM concurrently. [Official Whisper turbo model card](https://huggingface.co/openai/whisper-large-v3-turbo)

Word timestamps are estimates. Inspect sentence boundaries, music-only passages, pauses, names, code-switching, and overlapping speech. An LLM should never invent alignment by distributing words evenly across a sentence.

**Optional ASR alternatives:**

- Parakeet TDT 0.6B v3 supports 25 European languages under CC-BY-4.0; this is not a general replacement for Asian-language or mixed-language footage. The MLX implementation provides sentence and token alignments. Treat it as an optional candidate for supported languages, and retain the required attribution. [NVIDIA model card](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), [Parakeet MLX implementation](https://github.com/senstella/parakeet-mlx)
- Qwen3-ASR 1.7B is another current candidate. Its dedicated ForcedAligner 0.6B produces timing; ASR language coverage and aligner language coverage differ. The technical report describes 52 languages/dialects for ASR and 11 languages for alignment. A Mac implementation must demonstrate both transcript quality and compatible alignment before replacing the simpler default. [Qwen model card](https://huggingface.co/Qwen/Qwen3-ASR-1.7B), [technical report](https://arxiv.org/abs/2601.21337)
- WhisperX offers language-specific forced alignment. Its documented Mac path uses CPU, while its GPU setup targets CUDA. Its optional diarization requires gated model access, so it should not be a dependency of an account-free default. Alignment can be evaluated independently of diarization. [WhisperX documentation](https://github.com/m-bain/whisperX)

## Memory and execution policy

The following are proposed starting settings, not measured capacity guarantees:

1. Run one video job and one model request at a time.
2. Start with 4K context and try 8K only after measuring peak memory. Chunk transcript text with overlap and select stable sentence/word indices; derive timestamps from ASR data in code. Account for prompt, schema, and output tokens in each context budget.
3. Run ASR, release its model, perform LLM selection, release the LLM, then render. Keep a single LLM loaded across adjacent LLM stages to avoid needless reloads.
4. Keep optional vision passes sparse, using a small number of frames from shortlisted clips. Continuous multimodal analysis is unnecessary for ordinary spoken-video extraction.
5. Cache transcripts and candidate selection so a rendering retry does not repeat inference.

Ollama documents `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, and explicit model unloading with `keep_alive=0` or `ollama stop`. It also documents `OLLAMA_NO_CLOUD=1`. GPU acceleration for the Ollama container is unavailable under Docker Desktop on macOS, so run model inference natively. Keep cloud features disabled and select local model tags. [Ollama local FAQ](https://docs.ollama.com/faq)

Increasing context raises memory use; Ollama's current context guide defaults to 4K on hardware with less than 24 GiB VRAM. A listed 128K or 256K model context is not a sensible default for a 16 GB media-processing machine. [Ollama context documentation](https://docs.ollama.com/context-length)

Local inference removes per-request provider fees, not electricity, disk use, initial model downloads, or processing time. The pipeline also needs local storage, local database/cache services, and explicit rejection of paid fallbacks to meet a no-paid-services requirement.

## Evaluation before choosing the final default

Use consented local or synthetic fixtures covering the intended languages and content types. Compare Qwen3.5 9B, Qwen3.5 4B, and Gemma 4 12B on the same prompts and transcripts, with Qwen3 8B as a compatibility baseline. Record:

- Human preference for selected clips: a complete idea, strong opening, context preserved, little repetition.
- Structured response success before and after retries, and invalid timeline/word-index rate.
- ASR word accuracy and visible caption timing on selected clips.
- Total processing time, peak unified memory, and sustained swap growth.
- Output behavior with networking unavailable after dependencies and weights are cached.

No tokens-per-second or minutes-per-video figures are asserted here because this hardware and pipeline have not been benchmarked.

## Gameplay-specific application

For gameplay videos, combine independent transcript reaction evidence with sampled visual evidence. Qwen3.5 9B accepts images and text; the native Ollama chat API accepts a base64 `images` array on a message. This supports local judgement over chronological sampled frames, not exhaustive understanding of a multi-hour stream. Use inexpensive local frame scanning to propose regions and bound the number of vision calls. [Ollama vision API](https://docs.ollama.com/capabilities/vision), [Qwen model card](https://huggingface.co/Qwen/Qwen3.5-9B).

Keep a spoken detector for surprises, excited reactions, and funny commentary; do not use speech as evidence that a visual event happened. Requiring both detectors to agree trades recall for selectivity. A text/vision model does not hear raw laughter: reliable nonverbal laughter detection requires a separate local audio-event classifier and evaluation against game sounds. The implemented feature and its current limits are in [Local gameplay moments](./gameplay-moments.md).
