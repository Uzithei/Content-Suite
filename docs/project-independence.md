# ContentSuite deployment and upgrade guide

ContentSuite uses its own product identity, source package names, integration tools, worker queues, and deployment resources. Source attribution lives in the root README. Existing license and third-party notices remain with the distribution.

## Deployment identity

Set these before building the frontend. Empty optional destinations are not advertised as live services.

| Setting | Purpose |
|---|---|
| `NEXT_PUBLIC_APP_URL` | Public app origin; defaults to local development |
| `NEXT_PUBLIC_REPOSITORY_URL` | Optional source repository; otherwise product links lead to `/about` |
| `NEXT_PUBLIC_COMMUNITY_URL` | Optional community link |
| `NEXT_PUBLIC_MCP_URL` | Your MCP endpoint; defaults to `http://localhost:9100/mcp` |
| `NEXT_PUBLIC_COMPANY_NAME` | Actual service operator; defaults to the product name |
| `NEXT_PUBLIC_COMPANY_REGISTRATION_NUMBER`, `NEXT_PUBLIC_COMPANY_REGISTERED_ADDRESS` | Operator details; displayed only when supplied |
| `NEXT_PUBLIC_SUPPORT_EMAIL`, `NEXT_PUBLIC_PRIVACY_EMAIL` | Contact destinations for your service |
| `SUPPORT_EMAIL` | Backend email reply-to address |
| `NEXT_PUBLIC_APP_STORE_ID`, `NEXT_PUBLIC_APP_STORE_CREATOR_OFFER_URL` | Optional links for your own mobile listing and offer administration |

Public settings are compiled into client assets. Rebuild after changing them. Configure payment, OAuth, email and storage providers separately for your deployment. The commercial product's operator details and terms must describe the service you actually operate; a renamed product is not a configured payment or publishing account.

## Existing installations

This is a coordinated application upgrade. Do not roll an old frontend, API, worker, or MCP client alongside a new counterpart: the signed request headers, OAuth scope, webhook event names, and job queue names have changed together.

1. Save open editor drafts and download a project backup. Browser recovery can migrate a single valid older namespace for the exact editor endpoint, retaining the original when browser storage is full. Conflicting browser copies are not chosen automatically.
2. Pause new submissions and allow all processing and export jobs to finish. Check the database and every worker before stopping services. The new queues do not automatically consume jobs waiting under a previous name.
3. Preserve existing `DATABASE_URL`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, media paths, and credentials. Renaming the software does not rename a PostgreSQL database or role.
4. Set `UPLOADS_VOLUME_NAME`, `CLIPS_VOLUME_NAME`, `POSTGRES_DATA_VOLUME_NAME`, `REDIS_DATA_VOLUME_NAME`, `MCP_DOWNLOADS_VOLUME_NAME`, and `VECTOR_DATA_VOLUME_NAME` to the existing Docker volume names. Obtain them from your current installation before changing containers. Fresh installations default to ContentSuite volume names. Never use `down -v` during this upgrade.
5. Update API, frontend, workers, and MCP together. Reconfigure clients to use `x-contentsuite-*` signed headers and the `contentsuite-mcp` executable. MCP environment names start with `CONTENTSUITE_`; use the examples in `mcp/.env.example`.
6. Reconnect OAuth clients so they request the `contentsuite` scope. Update webhook consumers for `X-ContentSuite-*` headers and `contentsuite.*` event types. Configure deployment monitoring with the renamed service names.
7. Verify existing projects, source media, saved edits, exports, and backups before reopening submissions. Test a new generation and editor export. The source package rename does not alter task/project IDs, database table names, or saved editor schemas.

The new frontend migration updates the built-in creator-program announcement. The historical seed also uses the new identity for fresh installations, so its text checksum differs from an older checkout. Preserve the existing migration ledger and review that intentional checksum change during an upgrade; do not reset an existing database to silence a development migration warning. No migration has been applied to an existing installation as part of this source change.

New object-storage metadata uses the `contentsuite` prefix. Existing media remains readable by its stored object key; replication verification may need to recompute or refresh old metadata. No remote bucket or existing installation is modified by this source change.

## Release verification

Run frontend lint, type checks, unit tests, and the changelog test. Run backend and MCP tests, including signed-header and OAuth flows. Browser checks in `brand.spec.ts` and `contentsuite.spec.ts` cover public branding, local release links, desktop/mobile layouts, gaming entry, and theme persistence. Editor recovery tests cover namespace migration and storage-quota failure.

Use a dedicated test database and Redis instance for integration checks. Rendering tests require FFmpeg with subtitle/libass support. Keep screenshots and recordings local and use demo data. Publish only to the explicitly selected ContentSuite destination.
