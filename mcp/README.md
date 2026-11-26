# ContentSuite MCP

Use ContentSuite's task, clip, workflow, and download tools from an MCP client. The Python package is `contentsuite-mcp`, the module is `contentsuite_mcp`, and tool names use the `contentsuite_` prefix.

## Local setup

From your checkout:

```bash
cd mcp
uv sync --frozen
CONTENTSUITE_API_URL=http://localhost:8000 CONTENTSUITE_APP_URL=http://localhost:3107 uv run contentsuite-mcp
```

Set `CONTENTSUITE_API_KEY` to a key created in your own ContentSuite installation. Never commit the key. See [.env.example](.env.example) for timeouts, output directories, signed-header authentication, and server options. Defaults stay on loopback; no public hosted service is assumed.

For Claude Code, replace the path with your checkout:

```bash
claude mcp add contentsuite -- uv run --directory /path/to/contentsuite/mcp contentsuite-mcp
```

Supply authentication through the client's environment configuration. The key belongs in an authorization header or environment variable, never in a URL.

## HTTP transport

```dotenv
CONTENTSUITE_MCP_TRANSPORT=http
CONTENTSUITE_MCP_HOST=127.0.0.1
CONTENTSUITE_MCP_PORT=9100
CONTENTSUITE_MCP_REQUIRE_BEARER_AUTH=true
CONTENTSUITE_API_URL=http://localhost:8000
CONTENTSUITE_APP_URL=http://localhost:3107
```

Streamable HTTP is served at `/mcp`; `/sse` supports legacy SSE clients. Configure `CONTENTSUITE_MCP_PUBLIC_URL` with your own HTTPS endpoint when exposing the service. Cloud assistants cannot connect to your computer's loopback address.

For OAuth, configure the same `MCP_OAUTH_SECRET` in the MCP service and backend. Clients sign in through your configured app URL and request the `contentsuite` scope. See [OAuth implementation](../docs/mcp-oauth.md) and [API reference](../docs/api-reference.md).

## Upgrading

Update the frontend, API, workers and MCP together. Configure renamed environment variables and reconnect clients. See [the upgrade guide](../docs/project-independence.md) before updating a running installation.

## Notices

Source attribution is recorded in the [project README](../README.md#attribution). Retained [source license notices](LICENSE) and separately agreed distribution terms apply.
