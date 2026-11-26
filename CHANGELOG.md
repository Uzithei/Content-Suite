# Changelog

What changed in ContentSuite for people using the product. Newest dates are first.

Add a line here when a pull request changes something a user can see. Use **New**, **Improved**, **Fixed**, or **Under the hood**, describe the change in plain language, and link the pull request. Skip internal-only work, or fold it into one **Under the hood** line. Do not include customer names, email addresses, user IDs, or anything else private.

## 2026-11-27

- **Fixed:** Optional analytics and mobile subscription mappings now require deployment-specific settings, with no inherited analytics destination or mobile product defaults. ([Setup information](/about))

## 2026-11-26

- **Under the hood:** About includes the required source attribution and links. ([Source credits](/about#source-credits))

- **Improved:** Product previews and documentation now show the current ContentSuite workspace. Retired sample clips, promo videos, and old screenshots have been removed. ([Workspace preview](/demo))

- **Improved:** A refreshed studio design connects the homepage, gaming page, sign-in, creation, projects, library, and settings, with clearer navigation and new workspace illustrations. ([About ContentSuite](/about))

- **Fixed:** Published announcements are accessible from the landing page again, including keyboard controls and remembered read status. ([About ContentSuite](/about))

- **Improved:** ContentSuite now uses its own identity throughout the workspace, emails, downloads, integration tools and deployment configuration. Service and operator links are configured by the deployment. ([About ContentSuite](/about))

## 2026-11-22

- **Fixed:** Webhook validation rejects ambiguous numeric IP spellings consistently across operating systems. ([Guide](/about))

- **New:** Choose reusable thumbnail layouts, trace a subject cutout, and position it with a branded outline. Channel presets remember the default cover style, and packages and project backups retain the design. ([Guide](/about))

- **New:** Back up project media, music, editable drafts and saved exports in a local ZIP, then restore them as a separate project with publishing and assembly references preserved. Settings can remove expired workspace backup ZIPs. ([Guide](/about))

- **New:** Local projects can choose their spoken language separately from post-writing language. Saved presets carry the choice, queued jobs and retries retain it, and shared recordings keep separate transcripts for each language. ([Guide](/about))

- **Fixed:** Series, recap and trailer generation no longer read a highlight-only review option. ([Guide](/about))

- **New:** Local clip drafts support imported music with start offsets, looping, fades and speech ducking. Preview, browser exports and background exports retain stereo audio and follow the same speech timings through cuts and replays. ([Guide](/about))

- **Fixed:** Editor header controls stay separate and usable on narrow mobile screens. ([Guide](/about))

- **New:** The clip editor can crop and position a facecam independently, add source-timed punch-in zooms, and insert instant replays with matching captions and audio. Saved drafts, previews, and exports retain these edits. ([Guide](/about))

## 2026-11-21

- **New:** Projects can scan an explicitly connected local recording folder and import finished videos without moving the originals, with duplicate detection and optional list refresh while the page is open. ([Guide](/about))

- **New:** Local settings report worker, model, transcription, caption-renderer and disk readiness, with cleanup for expired temporary publishing files. ([Guide](/about))

- **New:** Upload and preview project recordings, bookmark the playhead, and review bounded analysis with a searchable transcript before approving exact cuts for rendering. ([Guide](/about))
- **New:** Saved assembly sequences combine clips from different recordings into a longer video with chapter timestamps, reusable source media, and an output that opens in the existing editor and publishing desk. ([Guide](/about))
- **Fixed:** Publishing checks thumbnail times before packaging, and long unbroken thumbnail titles wrap within the frame. ([Guide](/about))

- **New:** Projects include reusable channel caption presets and reviewed glossary corrections, frame-based thumbnails, a manual publishing calendar, downloadable video-and-copy packages, and results entry with CSV import. ([Guide](/about))
- **Improved:** Local project descriptions and editor planning use Ollama, share the gameplay inference lease, and reject hosted model fallback in local-workspace mode. ([Guide](/about))

- **New:** Creator projects keep reusable recordings, reviewed moments, linked generations, and idea boards together, with revision-safe saving and metadata import/export. ([Guide](/about))

## 2026-11-19

- **New:** Local gaming reels can target a timestamp and a written request. Only the surrounding section is downloaded or extracted, transcribed, and analyzed, while clips keep their original source timestamps. ([Local setup](/about))

- **Improved:** Local Whisper transcription shows timestamped speech in worker logs and live decoding progress with the latest recognized words on the task page. ([Local setup](/about))

- **Improved:** Gameplay reels keep the full clip title in the library instead of burning it into the video. An optional brief opening hook uses smaller, lighter text, fades away after three seconds, and stays editable in the studio. ([Design research](/about))

- **Fixed:** Local gameplay selection can recover exact dialogue attached to the wrong transcript chunk, rejects recognizable settings screens, and supports a timestamp focus that rechecks local speech and prevents unrelated clips from replacing a requested moment. ([Setup guide](/about))

- **Improved:** ContentSuite introduces a new creator workspace, Projects navigation, light and dark themes, and a gaming entry point with visible highlight detectors and full-frame vertical defaults. ([Design notes](/about))

- **New:** An optional local workspace opens directly into reel creation without sign-in or onboarding, with a simpler sidebar and persistent local clips and settings. ([Setup guide](/about))

- **New:** Self-hosted gameplay highlights can look for spoken reactions, visual moments, or both. Choose whether either detector can accept a moment or both must agree; accepted clips keep the surrounding action. ([Setup guide](/about))
