# Current ContentSuite captures

These assets show the ContentSuite studio interface, captured locally on 26 November 2026 with synthetic demo data. They are UI demonstrations, not claims about generated clip quality or live customer activity.

- `projects-desktop.png`: desktop projects page from `e2e/studio-refresh.spec.ts`.
- `projects-mobile.png`: mobile projects page from the same test, captured at 390 pixels wide.
- `workspace-tour.mp4`: current projects page, entering a synthetic project title, and switching themes. Recorded by the `record the current workspace with synthetic data` test in `e2e/media-cleanup.spec.ts`. Loading frames and empty recording margins were trimmed; the UI was not altered.
- `workspace-tour.gif`: reduced-size preview of the same recording for Markdown viewers.

The existing `public/blog/contentsuite-editor.png` is a current editor screenshot using a synthetic test video and is retained separately. The project keeps its current brand icons and runtime transition assets; retired upstream samples and promotional media are not distributed as previews.

Regenerate UI captures against an isolated local frontend with stubbed APIs. Inspect the captured result before replacing these files. Never use customer videos, real account details, or external account-backed services for demonstration captures.
