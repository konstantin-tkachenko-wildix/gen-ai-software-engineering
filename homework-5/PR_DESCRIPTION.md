# Homework 5: Configure MCP Servers

## 📋 Summary

Configured four MCP servers in Claude Code (GitHub, Filesystem, Jira, custom Lorem Ipsum) and built a custom server with FastMCP. The custom server exposes a `lorem://content` Resource URI and a `read` Tool, both returning a configurable number of words from `lorem-ipsum.md`. All servers were verified working via live interactions captured in screenshots.

## ✅ Tasks Completed

- ✅ **GitHub MCP** — connected via the GitHub Copilot HTTP endpoint; listed pull requests and repository activity
- ✅ **Filesystem MCP** — connected via `@modelcontextprotocol/server-filesystem`; browsed and read local project files
- ✅ **Jira MCP** — connected via `mcp-atlassian` (`uvx`); queried last 5 bug tickets from a Wildix project
- ✅ **Custom MCP Server** — TypeScript FastMCP server with Resource URI (`lorem://content`) and `read` Tool; `word_count` parameter defaults to 30

> **Note**: The custom server is implemented in TypeScript (`server.ts`) using the TypeScript FastMCP library rather than Python. The functionality is identical: same Resource/Tool semantics, same `word_count` parameter, stdio transport.

## 🤖 AI Tools Used — Claude Code (claude-sonnet-4-6)

- Used Claude Code to scaffold the TypeScript FastMCP server structure and write `server.ts`
- Verified the Resource vs Tool distinction in the server code manually against the FastMCP docs
- Generated `README.md`, `HOWTORUN.md`, and `mcp.json` with Claude Code; reviewed each for accuracy before committing
- MCP server registration and live testing performed manually via `claude mcp list` and Claude Code sessions

## ⚠️ Challenges Encountered & How They Were Addressed

**TypeScript instead of Python FastMCP** — The task spec calls for `server.py`, but the TypeScript FastMCP library (`fastmcp` on npm) offers the same primitives and integrates more naturally with the Node.js toolchain already in use. The implementation is functionally equivalent and the deviation is documented in the README.

**Absolute paths in custom MCP config** — Claude Code stores the custom MCP entry with absolute Windows paths. The committed `mcp.json` uses a portable `npx tsx` invocation instead, with a note in `HOWTORUN.md` explaining how to register it via `claude mcp add`.

## ▶️ How to Verify

```bash
# Install custom server dependencies
cd homework-5/custom-mcp-server
npm install

# Smoke-test the custom server interactively
npx fastmcp dev server.ts
# -> call the 'read' tool with { "word_count": 50 } and browse lorem://content

# Register all four servers (see HOWTORUN.md for full commands)
claude mcp add github --transport http --url "https://api.githubcopilot.com/mcp/" \
  --header "Authorization: Bearer $GITHUB_PERSONAL_ACCESS_TOKEN"
claude mcp add filesystem -- npx -y @modelcontextprotocol/server-filesystem C:\Work
claude mcp add jira -e JIRA_URL=... -e JIRA_USERNAME=... -e JIRA_API_TOKEN=... -- uvx mcp-atlassian
claude mcp add custom-lorem -- npx tsx homework-5/custom-mcp-server/server.ts

claude mcp list   # all four should show ✔ Connected
```

## 📸 Screenshots

**GitHub MCP**

![GitHub MCP result](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-5-submission/homework-5/docs/screenshots/github-mcp-result.png)

**Filesystem MCP**

![Filesystem MCP result](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-5-submission/homework-5/docs/screenshots/filesystem-mcp-result.png)

**Jira MCP**

![Jira MCP result](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-5-submission/homework-5/docs/screenshots/jira-mcp-result.png)

**Custom Lorem Ipsum MCP — read tool**

![Custom MCP read tool result](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-5-submission/homework-5/docs/screenshots/custom-mcp-read-tool-result.png)

**Additional interactions**

![Prompt example](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-5-submission/homework-5/docs/screenshots/prompt-1.png)

![Prompt result](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-5-submission/homework-5/docs/screenshots/prompt-result-1.png)

## 💡 Key Architecture Decisions

- **TypeScript FastMCP over Python** — keeps the project in a single language ecosystem and avoids a Python virtualenv; same MCP primitives, simpler local setup
- **`lorem://content` resource returns fixed 30 words** — the resource is passive/parameterless by MCP convention; the `read` tool handles the `word_count` parameter for dynamic requests
- **Credentials in env vars** — `mcp.json` uses `${VAR}` placeholders; real values live only in `~/.claude.json` and are never committed
