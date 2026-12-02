# ChatGPT + Cloudflare: two MCP connections

This guide prepares two separate integrations. Neither connection is created by this document, and neither Worker is deployed by this change.

## 1. Cloudflare Account MCP (official Cloudflare service)

- MCP endpoint: `https://mcp.cloudflare.com/mcp`
- Authentication: Cloudflare OAuth consent; do not paste an API token into ChatGPT.
- Purpose: inspect the Cloudflare account and read permitted Workers configuration/status.
- Permission policy: grant only read scopes required for account discovery and Workers inspection. Do not grant Workers Scripts Edit, KV Write, DNS Edit, Zone Write, R2 Write, D1 Write, or other write permissions.
- The official server is broad and includes an API execution tool. Treat every write-capable API call as prohibited for this project even if the server offers it. Use only read operations.
- Re-authorize with a narrowly scoped permission set if Cloudflare offers optional scope selection. Do not approve a broad preset merely to make a read request work.

## 2. Albiruni Studio MCP (project-specific Worker)

- Endpoint will be supplied only after an owner-approved staging deployment.
- Tools: `get_public_office_activity`, `get_system_health`, `get_workflow_summary`.
- Read-only data source: sanitized public-office snapshot in a dedicated staging KV namespace.
- No Drive, YouTube, GitHub write, deployment, approval, secrets, or private CEO-dashboard tools.
- The Worker is separate from the public-site Worker and has no production binding.
- Current endpoint is not yet deployed. Do not invent or use a workers.dev URL before Cloudflare assigns it.

## ChatGPT plan and UI availability

OpenAI's current documentation states that custom MCP server connections are available to Business and Enterprise/Edu workspaces; Pro supports custom MCP servers with read/fetch permissions. Free is not listed as supported. If the ChatGPT account does not show the custom MCP connection option, the server can still be prepared and tested with an MCP Inspector or another supported MCP client, but it cannot be attached directly to that Free account through the documented ChatGPT flow.

When custom MCP is available in ChatGPT on the web:
1. Open ChatGPT Settings and the Apps/Plugins connection area.
2. Choose the option to add a custom MCP server.
3. For Cloudflare Account MCP, enter `https://mcp.cloudflare.com/mcp`, choose OAuth, and grant only read-only scopes.
4. For Albiruni Studio MCP, enter the exact staging `/mcp` URL after it has been deployed and reviewed. Use OAuth only if a future private-data requirement is approved; the first release contains public sanitized data only.
5. Review the tool list and leave any write-capable tool disabled or unused.

Official references:
- OpenAI custom MCP availability and setup: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- Cloudflare API MCP endpoint and OAuth: https://developers.cloudflare.com/agents/model-context-protocol/cloudflare/servers-for-cloudflare/
- Cloudflare remote MCP server guide: https://developers.cloudflare.com/agents/model-context-protocol/guides/remote-mcp-server/
