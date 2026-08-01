# Homework 5: Configure MCP Servers

**Author**: Konstantin Tkachenko

## Overview

This homework configures four MCP servers in Claude Code and demonstrates working interactions with each one:

1. **GitHub MCP** — connected via the official GitHub Copilot MCP HTTP endpoint; used to list pull requests and summarize repository activity.
2. **Filesystem MCP** — connected via `@modelcontextprotocol/server-filesystem`; used to browse and read local project files.
3. **Jira MCP** — connected via `mcp-atlassian` (`uvx`); used to query the last 5 bug tickets from a Wildix project.
4. **Custom Lorem Ipsum MCP** — a custom server built with [FastMCP](https://github.com/punkpeye/fastmcp) (TypeScript). Exposes a Resource URI and a `read` Tool that return a configurable number of words from `lorem-ipsum.md`.

> **Note**: The custom server is implemented in TypeScript (`server.ts`) using the TypeScript FastMCP library instead of the Python version. The functionality is identical to the Python FastMCP spec: same Resource/Tool semantics, same `word_count` parameter, same stdio transport.

## Resources vs Tools

- **Resources** are URI-addressable data sources that Claude reads passively (like a file or API endpoint). In this project, `lorem://content` is a resource.
- **Tools** are named actions that Claude explicitly invokes with structured parameters. In this project, the `read` tool is callable with an optional `word_count` argument.

## Project Structure

```
homework-5/
├── README.md
├── HOWTORUN.md
├── mcp.json                         (MCP server configurations)
├── custom-mcp-server/
│   ├── server.ts                    (custom FastMCP server)
│   ├── lorem-ipsum.md               (source text)
│   ├── package.json
│   └── tsconfig.json
└── docs/
    └── screenshots/
        ├── github-mcp-result.png
        ├── filesystem-mcp-result.png
        ├── jira-mcp-result.png
        └── custom-mcp-read-tool-result.png
```
