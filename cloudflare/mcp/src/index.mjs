import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import {
  getPublicOfficeActivity,
  getSystemHealth,
  getWorkflowSummary
} from "./tools.mjs";

function createServer(env) {
  const server = new McpServer({
    name: "Albiruni Studio Read-only",
    version: "0.1.0"
  });

  server.registerTool(
    "get_public_office_activity",
    {
      description: "Use this to read the sanitized public office activity projection. Returns role-level activity only; never exposes employee identities, content titles, IDs, URLs, prompts, approvals, credentials, or provider details."
    },
    async () => ({
      content: [{ type: "text", text: JSON.stringify(await getPublicOfficeActivity(env)) }]
    })
  );

  server.registerTool(
    "get_system_health",
    {
      description: "Use this to check the freshness and availability of public telemetry only. It does not inspect private infrastructure, secrets, deployments, or account configuration."
    },
    async () => ({
      content: [{ type: "text", text: JSON.stringify(await getSystemHealth(env)) }]
    })
  );

  server.registerTool(
    "get_workflow_summary",
    {
      description: "Use this to read aggregate workflow counts derived from the sanitized public activity snapshot. It returns no content IDs, filenames, employee identities, private workflow logs, Drive links, or YouTube details."
    },
    async () => ({
      content: [{ type: "text", text: JSON.stringify(await getWorkflowSummary(env)) }]
    })
  );

  return server;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/health") {
      if (request.method !== "GET") return new Response(null, { status: 405, headers: { Allow: "GET" } });
      return new Response(JSON.stringify({
        service: "albiruni-studio-readonly-mcp",
        status: "ok",
        tools: 3,
        access: "read-only"
      }), {
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": "no-store",
          "X-Robots-Tag": "noindex, nofollow",
          "X-Content-Type-Options": "nosniff"
        }
      });
    }
    if (url.pathname !== "/mcp") {
      return new Response("Not found", { status: 404, headers: { "X-Robots-Tag": "noindex, nofollow" } });
    }
    const handler = createMcpHandler(() => createServer(env), { legacy: "reject" });
    return handler(request, env, ctx);
  }
};
