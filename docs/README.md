# ContentSuite documentation

Start with [Setup](setup.md) to run the app, then follow [Creator projects](creator-projects.md) for the recording-to-publication workflow. For the no-login workspace with Whisper and Ollama, use [Local gameplay moments](gameplay-moments.md#no-login-local-workspace).

## Using the workspace

- [App guide](app-guide.md): navigation, accounts, generations, and settings.
- [Creator projects](creator-projects.md): recordings, reviewed moments, assemblies, thumbnails, publishing packages, results, and backups.
- [Clip studio](editor.md): timeline editing, captions, drafts, and exports.
- [Local gameplay moments](gameplay-moments.md): detectors, timestamp requests, local models, and workspace setup.
- [Workflows](workflows.md): highlights, series, topics, recaps, and trailers.
- [Automatic framing](automatic-framing.md): crop decisions, full-frame output, and layout checks.
- [Troubleshooting](troubleshooting.md): startup, processing, authentication, storage, and provider issues.

## Development

- [Architecture](architecture.md): services, queues, processing, and data storage.
- [Development](development.md): installation, commands, code organization, and testing.
- [API reference](api-reference.md): authentication, endpoints, and streaming.
- [Local workflow testing](testing-local.md): isolated services and end-to-end processing checks.
- [Workflow evaluation](workflows-eval.md): fixtures, planning metrics, and quality review.
- [Git workflow](git-workflow.md): local hooks, branches, commits, and reviews.
- [Feature tours](feature-tours.md): adding contextual product guidance.
- [Contributing](../CONTRIBUTING.md): contribution and verification requirements.

## Deployment and operations

- [Setup](setup.md): Docker installation and first-run checks.
- [Configuration](configuration.md): operating modes, environment variables, and optional integrations.
- [Deployment and upgrades](project-independence.md): service identity, existing data, and coordinated upgrades.
- [Serving rollout](../deploy/serving/README.md): staging, readiness, switching, and draining releases.
- [Media storage](media-storage.md): local files, object storage, replication, and retention.
- [Remote render workers](render-worker.md) and [autoscaling](autoscaling.md): worker configuration and shared state.
- [Dependency security](security-updates.md): locked dependencies, image scans, and release checks.
- [Observability](observability.md) and [production monitoring](production-monitoring.md): optional telemetry and operator health checks.
- [YouTube downloads](youtube-download.md) and [stream bandwidth](stream-bandwidth.md): import configuration, recovery, and transfer limits.

## Optional integrations

- [MCP client](../mcp/README.md) and [MCP OAuth](mcp-oauth.md): connecting assistant clients.
- [OpenRouter analysis](openrouter-analysis.md): hosted model routing and fallback behavior.
- [Feedback inbox](feedback.md): submissions, administrative triage, and webhook delivery.
- [Cancellation reviews](cancellation-reviews.md): configured billing-review processing.
- [Product-update emails](product-update-emails.md): preferences, signed unsubscribe links, and delivery requirements.

## Project references

The [project README](../README.md) introduces ContentSuite and contains source attribution. The [quick start](../QUICKSTART.md) provides a Docker walkthrough. Keep the [source license](../LICENSE) and bundled third-party notices with distributions.
