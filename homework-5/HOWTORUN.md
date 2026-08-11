# How to Run — Homework 5 MCP Servers

## Prerequisites

- [Node.js](https://nodejs.org/) v18+
- [Claude Code CLI](https://claude.ai/code) installed globally (`npm i -g @anthropic-ai/claude-code`)
- [uv](https://docs.astral.sh/uv/) installed (for the Jira MCP server via `uvx`)

---

## 1. Install Custom MCP Server Dependencies

```bash
cd custom-mcp-server
npm install
```

This installs `fastmcp`, `zod`, `tsx`, and TypeScript types.

---

## 2. Run the Custom MCP Server Locally (optional smoke test)

```bash
cd custom-mcp-server
npm start
```

The server starts in stdio mode. To verify it works, you can use `fastmcp dev`:

```bash
npx fastmcp dev server.ts
```

This opens an interactive inspector where you can call the `read` tool and browse the `lorem://content` resource.

---

## 3. Configure MCP Servers in Claude Code

Add the servers to your global `~/.claude.json` under `mcpServers`, or use `claude mcp add`:

### GitHub MCP
```bash
claude mcp add github --transport http \
  --url "https://api.githubcopilot.com/mcp/" \
  --header "Authorization: Bearer $GITHUB_PERSONAL_ACCESS_TOKEN"
```

### Filesystem MCP
```bash
claude mcp add filesystem \
  -- npx -y @modelcontextprotocol/server-filesystem C:\Work
```

### Jira MCP
Requires environment variables `JIRA_URL`, `JIRA_USERNAME`, and `JIRA_API_TOKEN`:
```bash
claude mcp add jira \
  -e JIRA_URL=https://your-org.atlassian.net \
  -e JIRA_USERNAME=you@example.com \
  -e JIRA_API_TOKEN=your_token \
  -- uvx mcp-atlassian
```

### Custom Lorem MCP
```bash
claude mcp add custom-lorem \
  -- npx tsx /absolute/path/to/homework-5/custom-mcp-server/server.ts
```

Verify all servers are connected:
```bash
claude mcp list
```

---

## 4. Using the `read` Tool

Once connected inside a Claude Code session, ask Claude:

```
Use the custom-lorem read tool to return 50 words.
```

Or access the resource directly:

```
Read the lorem://content resource.
```

The `read` tool accepts an optional `word_count` parameter (default: 30). Example:

```json
{ "word_count": 100 }
```

---

## 5. MCP Configuration Reference

See `mcp.json` in this directory for the full configuration structure. Substitute the `${...}` placeholders with your actual credentials before use.
