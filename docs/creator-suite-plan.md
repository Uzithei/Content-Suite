# Creator suite implementation plan

The product stays local by default. Existing generations and editor sessions remain intact. A project groups multiple sources and outputs; generation jobs are work performed inside a project, not the project itself.

## Delivery stages

- [x] Project foundation: durable projects, reusable source references, planning notes, bookmarks, linked generations, revision conflicts, ownership checks, and metadata export/import.
- [x] Review: playable context, searchable transcript/evidence, accepted/rejected moments, editable source boundaries, and generation from a reviewed request.
- [x] Channel consistency: reusable glossary and caption presets, reviewed caption corrections, and language controls.
- [x] Editing: gaming layouts with independent facecam, timed zoom/replay, music and ducking; assemble reviewed clips into a longer highlight video with chapters.
- [x] Packaging: frame-based thumbnail designer, reusable branding, editable titles/descriptions, platform export packages.
- [x] Publishing desk: local calendar and readiness checks, downloadable packages, explicit manual publishing, existing optional account integrations kept separate.
- [x] Capture and planning: recording-folder imports, timestamp bookmarks, ideas/outlines connected to projects.
- [x] Feedback: manual results import, comparisons by opening/version, evidence-based iteration.
- [x] Local operation: consistent local AI routing, shared resource coordination, diagnostics/storage, portable project backup and restore.

## Acceptance

One recording can produce several reviewed short clips, a combined highlight edit, thumbnails, and a publishing plan without reimporting the source. Reloading the app preserves the project. Invalid timestamps and cross-project references are rejected. Concurrent edits cannot silently replace each other. No feature silently calls a paid provider. External account connections and uploads require separate account-specific authorization.

Verification includes backend ownership/validation/concurrency tests, frontend interaction tests, lint/type checks, and a local browser walkthrough using demo data. Media changes require a rendered preview, not only a passing schema test.

## Progress

Implemented and verified:

- Persistent projects, source references, linked generations, bookmarks/acceptance, idea boards, optimistic revisions, owned metadata import/export, and recovery from removed media references.
- Opt-in local recording folders with stable-file scanning, streamed imports, deduplication, and original preservation.
- Direct recording uploads, owned playback with byte ranges, playhead bookmarks, bounded candidate/transcript review and exact approved cuts.
- Saved assembly drafts, cross-recording saved-version assembly, chapter timestamps, and reusable outputs backed by their own source recording.
- Independent facecam crops and placement, source-timed zooms, and reversible instant replays in the clip editor, with matching background and browser rendering instructions.
- Local music imports, offset/loop/fade controls, and transcript-timed speech ducking, with stereo playback and matching browser/background export levels.
- Channel presets, whole-term and phrase glossary correction previews, editor-draft application with revision checks, and separate spoken/writing-language controls. Queued local generations capture the speech choice; retries and original-source edits retain it, with isolated transcript caches. Raw transcription remains unchanged.
- Frame-based thumbnail composition, manual publishing calendar, selected generated/editor-export versions, ZIP packaging, edited SRT output, and local description drafting.
- Manual result entry, opening/version comparison, and atomic CSV imports.
- Local readiness checks, categorized disk usage, and cleanup of expired publishing files.
- Local model/endpoint checks and a shared inference lease for gameplay, project copy, and local editor planning.

Speech-language verification: concurrency/thread isolation, queued choice persistence, processing/retry context, cache identity and source preservation tests passed alongside processing/editor regressions. A real local Whisper run produced English timed words with live progress while preserving the Hindi workspace default. Desktop/mobile save-and-reload checks and PostgreSQL project tests passed. Broader checks also caught and fixed a highlight-only review option being read by series/recap/trailer workflows.

Music verification: streamed import and ownership tests, real rendered-audio tests for fades, nonlooping offsets, speech/replay ducking and silent sources, and a browser playback regression passed. Live import, save/reload, mobile layout and both export modes passed. Decoded stereo channels from the two exports agreed within 4%, including the selected 25% speech level.

Gaming editor verification: 100 focused backend tests, including decoded-frame assertions for zoom timing, replay order and independent facecam placement; frontend editor tests, lint/type checks and changelog tests passed. A live desktop/mobile walkthrough saved the edits and downloaded both background and browser exports with matching dimensions and expected duration. Mobile header controls were corrected after visual inspection.

Recent verification: 129 focused processing/review/assembly/storage tests, 23 PostgreSQL project tests, and the desktop/mobile project workflow passed. Live checks verified analysis stopping before rendering, original-source and excerpt seeking, an exact approved cut, cross-recording assembly, chapter packaging, local tool/model readiness, and stable recording-folder import with deduplication and original preservation.

Earlier verification: frontend lint/type checks, 231 focused backend tests, PostgreSQL ownership/concurrency/deletion tests, and desktop/mobile browser workflows. Live local checks created and reloaded a project, rendered thumbnails, downloaded packages, applied a glossary correction to a prepared editor draft, rendered that corrected version, and packaged its timed SRT. A real Ollama call drafted a description without a hosted provider.

Media-inclusive backup and restore are implemented. Local ZIPs preserve recordings, clips, prepared drafts, music, saved exports, reviewed excerpts and publication/assembly references. Restoration validates checksums and media, creates independent owned records and rolls back new files on failure. Database tests removed the original media before restoring and rendering again. Live browser checks downloaded and restored a backup, played the restored draft and produced a new export and publishing package. Expired backup ZIPs can be removed in Settings; restored media is retained.

Final workflow verification passed: a saved gaming/music export and an approved source cut were assembled into a 13-second highlight video with two chapters. The live browser created a split-layout cover and manual cutout, retained them after reload on desktop/mobile, downloaded a package, backed up the complete project and restored it independently. The restored video, thumbnail, chapters and publication metadata were byte-identical to the originals. Keyboard tracing and mobile overflow checks also passed.

Final validation: 3,706 backend tests passed with two skips in a fresh isolated database; 1,106 frontend tests passed. Frontend lint, TypeScript, changelog checks and the production build passed. Live desktop/mobile checks covered restored editor playback, thumbnail cutouts and the live changelog. The local app now serves the compiled frontend. All delivery stages and the acceptance walkthrough above are complete.

Scope and limits: glossary corrections preserve raw ASR; subject cutouts are manually traced; publishing and performance entry remain manual and local. Assemblies use saved rendered inputs, with captions/effects baked in. Full media backups are limited to 8 GB; publishing ZIPs to 2 GB. Online sources keep captured sections rather than silently downloading entire VODs. Optional MLX transcription, speaker diarization and comparative model benchmarks from the initial research are separate proposals.

No hosted deployment, external account connection or automatic publication is part of this work.
