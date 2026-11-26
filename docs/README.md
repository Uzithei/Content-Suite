# ContentSuite Documentation

This directory is the documentation hub for ContentSuite. Start with the [creator project guide](creator-projects.md) for the recording-to-publication workflow. The [upgrade guide](project-independence.md) covers deployment identity and migration for existing installations.

If you are new to the project, start here:

1. Read [Setup](./setup.md) to get the app running.
2. Review [Configuration](./configuration.md) to understand environment variables and operating modes.
3. Use [App Guide](./app-guide.md) to learn the user-facing parts of the product.
4. Use [Architecture](./architecture.md) to understand how the system works end to end.
5. Use [Troubleshooting](./troubleshooting.md) when something goes wrong.

## Documentation Map

- [Creator projects](./creator-projects.md) — recordings, reviewed moments, gaming edits, assembly, thumbnails, publishing packages, results, and portable backups.

- [Setup](./setup.md)
  - Docker-first installation
  - Local development commands
  - First-run checklist
  - Production-minded setup notes
- [Video workers on other machines](./render-worker.md)
- [Autoscaling render workers](./autoscaling.md)
  - What is shared (PostgreSQL, Redis, the bucket) and what is local scratch
  - Worker-only Compose file and checks
- [Configuration](./configuration.md)
  - Required API keys
  - DataFast analytics settings
  - Processing modes
  - Auth and monetization settings
  - YouTube auth rotation settings
  - Twitch and Kick import providers
  - Feedback and email configuration
- [Feedback inbox](./feedback.md)
  - Stored submissions and admin triage
  - Webhook outbox, retries, SSRF rules, signed JSON payload
  - Rollout from the Discord environment variables
- [App Guide](./app-guide.md)
  - Main screens and routes
  - Core user workflows
  - Admin features
  - Hosted versus self-host differences
- [Architecture](./architecture.md)
  - Frontend, backend, worker, Redis, PostgreSQL
  - Queue and SSE progress flow
  - Video processing pipeline
  - Database model overview
- [API Reference](./api-reference.md)
  - Frontend proxy routes
  - Backend endpoints
  - Admin and billing endpoints
  - Notes on auth and streaming
- [Development](./development.md)
  - Repository layout
  - Commands for each app
  - Common workflows
  - Where to modify major features
- [Local pipeline plan for Apple Silicon](./local-pipeline-plan.md)
  - Repository audit, local model choices, and a staged plan for 16 GB systems
  - [Primary-source model research](./local-model-research.md)
- [Local gameplay moment detection](./gameplay-moments.md)
  - Spoken and visual detectors, acceptance controls, setup, and limitations
- [Troubleshooting](./troubleshooting.md)
  - Startup failures
  - Stuck tasks
  - Auth, fonts, billing, and YouTube issues
  - Performance and recovery guidance

## What ContentSuite Is

ContentSuite is a local-first creator workspace connecting reusable recordings, reviewed moments, clip editing, highlight assembly, thumbnails, publishing plans, results, and portable backups. Its inherited video pipeline handles transcription, clip selection, framing, captions, and rendering. The [source license](../LICENSE) continues to govern inherited material.

The current repository snapshot includes:

- `frontend/`: the main Next.js application
- `backend/`: the FastAPI API and ARQ worker code
- Root-level infrastructure files such as `docker-compose.yml`, `init.sql`, `.env.example`, and `start.sh`

## Recommended Reading Paths

For operators:

1. [Setup](./setup.md)
2. [Configuration](./configuration.md)
3. [Troubleshooting](./troubleshooting.md)

For developers:

1. [Development](./development.md)
2. [Architecture](./architecture.md)
3. [API Reference](./api-reference.md)

For product and support:

1. [App Guide](./app-guide.md)
2. [Troubleshooting](./troubleshooting.md)

## Existing Documentation Outside `docs/`

This new docs tree replaces the need to hunt across several markdown files, but these older documents still contain useful context:

- [`README.md`](../README.md)
- [`QUICKSTART.md`](../QUICKSTART.md)
- [`CLAUDE.md`](../CLAUDE.md)
- [`backend/REFACTORING_GUIDE.md`](../backend/REFACTORING_GUIDE.md)

- [ContentSuite design and validation](contentsuite.md) — brand, gaming workflow, and compatibility notes.
