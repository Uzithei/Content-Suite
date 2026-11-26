# ContentSuite

ContentSuite is a local-first creator workspace for commercial creator workflows. Projects connect recording libraries, moment review, clip editing, highlight assembly, thumbnails, publishing plans, results and portable backups. See the [creator project guide](creator-projects.md) for the complete workflow.

## Design

- Dark ink and warm white surfaces with electric lime primary actions; Syne headlines and Geist interface text.
- Shared frame-based mark, favicon, and social preview. Both light and dark themes work throughout the app; an existing theme preference is preserved.
- Create, Projects, Generations and Settings form the main navigation. API tools remain secondary and existing social access gates remain authoritative.
- `/gaming` is the gaming entry page. `/?mode=gaming` applies the gaming preset once. Public visitors carry that destination through signup using the existing safe `next` parameter.
- Gaming exposes visual action and spoken reactions. It initially enables both with either-detector acceptance, full-frame vertical output, and no B-roll or speech cleanup. At least one detector is required. Unsupported workflows cannot silently submit plain highlights.
- Video clips retains the existing workflows. Switching modes restores the current visit's previous video settings. Existing saved detector settings reopen the gaming experience.
- Projects group multiple recordings and generation jobs. Generations retain the existing task and clip history; saved editor drafts and media keys remain compatible.
- Processing continues to use the existing server-reported progress, retries, and failure handling. Results, timeline editing, and download behavior are preserved.

## Local operation and attribution

`contentsuite.com` is the intended public domain, not a configured deployment. `NEXT_PUBLIC_APP_URL` remains the runtime URL source and the fallback is loopback. No external account, hosting, DNS, payment, or publishing configuration is changed by the rebrand.

Product branding, integrations and package identifiers use ContentSuite. Attribution is maintained in the root README, with source license notices retained separately. Operator identity and external service links are deployment configuration; unconfigured optional listings are not shown.

The homepage uses an existing, attributed podcast output as a real video example; it does not present that sample as gameplay detection evidence. Gameplay quality still needs representative footage and a working local model.

## Verification

Run frontend lint and type checks, the home/workflow/navigation/theme tests, locale catalog checks, and the changelog test. The ContentSuite browser suite exercises public entry, saved themes, gameplay defaults and submission, switching modes, and unavailable detectors at mobile and desktop sizes. Browser screenshots and recordings use synthetic account/project data and stay in ignored local test output.

A real processing run is separate from the mocked browser checks. Do not duplicate a running local media job solely to capture a UI screenshot.

Before opening a pull request, replace the changelog design-note link with the actual PR link and review all public text and visual evidence for private data. No PR or asset upload is part of this local implementation.

### Results

- Full frontend suite: 1,106 tests passed across 147 files. Full backend suite: 3,706 passed with two skips in an isolated database.
- Production build, lint, and TypeScript checks passed.
- Browser checks covered gaming at mobile and desktop sizes, public entry, themes, editor draft recovery, undo, preview layout, and background/browser export.
- An existing completed local gameplay clip was inspected: its MP4 download supports range requests, preview playback works, and the editor asset is ready with framing controls available. This validates the existing completed result; it is not a new detection-quality benchmark.
- Browser export verification checks exact picture duration separately from bounded AAC packet padding.

- Creator-suite acceptance assembled a saved gaming/music edit and an approved cut, produced a traced thumbnail and chapter package, then restored an independent media backup. Video, cover, chapters and publication metadata matched byte-for-byte. The compiled local frontend passed project, mobile, editor playback and live-changelog checks.
