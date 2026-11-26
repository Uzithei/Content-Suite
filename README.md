# ContentSuite

A local-first creator workspace for turning recordings into reviewed clips, highlight videos, thumbnails, and publishing packages.

Keep the recording, editing decisions, and finished assets together in a project. Start with gameplay highlights or short-form video, review the moments that matter, and prepare several outputs without importing the source again.

## Inside ContentSuite

Current ContentSuite UI, captured in a local browser with synthetic demo data. These screenshots show the workspace interface, not example output from the upstream product.

![ContentSuite projects workspace](frontend/public/showcase/projects-desktop.png)

[Mobile workspace screenshot](frontend/public/showcase/projects-mobile.png) · [Caption editor screenshot](frontend/public/blog/contentsuite-editor.png) · [Short UI walkthrough](frontend/public/showcase/workspace-tour.mp4)

<details>
<summary>Watch the current workspace in light and dark themes</summary>

![ContentSuite workspace walkthrough](frontend/public/showcase/workspace-tour.gif)

The recording shows a synthetic project title being entered and the theme changing. No project is submitted.

</details>

[Capture provenance](frontend/public/showcase/README.md)

## The workflow

1. **Collect recordings.** Upload videos, reuse project sources, or import completed recordings from an explicitly connected local folder.
2. **Review moments.** Find spoken reactions and visual gameplay events, inspect the supporting evidence, and approve exact source ranges.
3. **Edit and assemble.** Adjust captions, facecam framing, zooms, replays, and music. Combine saved clips into a longer highlight video with chapters.
4. **Prepare a release.** Design a thumbnail, draft titles and descriptions, and download video, captions, and publication metadata together.
5. **Keep the project portable.** Plan releases, record results, and back up recordings, editable drafts, and exports for restoration into a separate project.

Channel presets retain caption choices, glossary corrections, and thumbnail styles. Spoken language and writing language are separate settings. Publishing plans and results entry work locally; connected-platform features are optional integrations.

See the [creator project guide](docs/creator-projects.md) for the complete workflow and [design notes](docs/contentsuite.md) for the current interface and validation record.

## Run locally

Use the [local workspace guide](docs/gameplay-moments.md#no-login-local-workspace) for the no-login creator workspace and its Whisper/Ollama configuration. The [development guide](docs/development.md) covers running the frontend, API, and worker on the host.

For Docker, follow [Setup](docs/setup.md). From your checkout, create the configuration file if it does not already exist:

```bash
cp .env.example .env
```

Configure the chosen operating mode and providers before starting the stack:

```bash
docker compose up -d --build
docker compose logs -f
```

The template exposes the frontend at [localhost:3107](http://localhost:3107) and the API at [localhost:8000](http://localhost:8000). Existing installations may use a different frontend port. PostgreSQL and Redis are required.

The general environment template includes hosted-provider options; copying it alone does not configure local-only processing. Follow the local workspace guide for model installation, endpoint configuration, and provider restrictions. Model downloads require internet access. Optional online imports and integrations have their own network requirements.

## Project layout

| Directory | Purpose |
|---|---|
| `frontend/` | Next.js workspace, project desk, editor, and browser exports |
| `backend/` | FastAPI endpoints, durable projects, processing workers, and media pipeline |
| `mcp/` | Inherited optional MCP client; configure its endpoint explicitly before use |
| `docs/` | Setup, workflows, architecture, and development guides |

Package names, API headers, worker queues, and generated downloads use the ContentSuite namespace. See [the upgrade guide](docs/project-independence.md) before updating an existing installation.

## Development

See [Development](docs/development.md) for dependencies and test database setup.

```bash
make check
make test
```

Browser workflows have separate commands documented in the development guide. Prior validation results are recorded in the design and implementation notes; they do not replace checks against a new release.



## Source credits

ContentSuite is an independently modified version based on SupoClip, not an official or endorsed release. [Original repository](https://github.com/FujiwaraChoki/supoclip) · [Official website](https://www.supoclip.com/).

The upstream license and attribution notices are retained in [LICENSE](LICENSE). Product branding and the new studio interface use ContentSuite.
