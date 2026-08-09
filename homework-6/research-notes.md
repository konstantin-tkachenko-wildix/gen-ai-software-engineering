# Research Notes — Agent 2 (implementer)

A factual record of the context7 lookups made while writing the source. Only queries actually issued are
recorded here.

---

## Query 1: which FastAPI library to write against

- Search: `resolve-library-id` — libraryName `FastAPI`, query "mounting static files directory and returning
  JSON error responses with custom status codes"
- context7 library ID: `/websites/fastapi_tiangolo` (selected; alternatives returned were
  `/websites/fastapi_tiangolo_reference`, `/kludex/fastapi-tips`, `/benavlabs/fastapi-boilerplate`)
- Applied: fixed the library id used for Query 3.

## Query 2: which MCP Python SDK library to write against

- Search: `resolve-library-id` — libraryName `MCP Python SDK`, query "FastMCP tool and resource decorators,
  running server over stdio"
- context7 library ID: `/websites/py_sdk_modelcontextprotocol_io_v2` and
  `/modelcontextprotocol/python-sdk` (v1.12.4)
- Applied: fixed the library ids used for Queries 4 and 5.

## Query 3: FastAPI static-file mounting and JSON error responses

- Search: "mount StaticFiles directory at root with html=True and return custom JSON error responses using
  JSONResponse with status_code"
- context7 library ID: `/websites/fastapi_tiangolo`
- Applied: `web_api.py` — `app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")`
  registered **after** the `/api/*` routes so Starlette matches the API routes first, with `html=True`
  giving `index.html` at the root (confirmed by the documented `StaticFiles.get_response` index resolution).
  Errors are returned as `JSONResponse(status_code=..., content={"error": ...})` rather than
  `HTTPException`, because the specification fixes the body key to `error` and `HTTPException` renders
  `detail`.

## Query 4: FastMCP tool/resource decorators and the stdio transport

- Search: "FastMCP server @mcp.tool() and @mcp.resource() decorators with custom URI scheme, and mcp.run()
  stdio transport"
- context7 library ID: `/modelcontextprotocol/python-sdk`
- Applied: `mcp/server.py` — `@mcp.tool()` on `get_transaction_status` and `list_pipeline_results`, and a
  bare `mcp.run()` under `if __name__ == "__main__"`, since the docs confirm `run()` defaults to the
  `stdio` transport when called with no arguments. Note: current docs show the class renamed to
  `MCPServer` (`mcp.server.mcpserver`); the specification names FastMCP and the installed SDK (1.20.0)
  still exports `mcp.server.fastmcp.FastMCP`, which is what the code imports.

## Query 5: FastMCP resources with a static (non-templated) URI

- Search: "FastMCP resource decorator with a static non-parameterized URI returning a string, and importing
  FastMCP from mcp.server.fastmcp"
- context7 library ID: `/websites/py_sdk_modelcontextprotocol_io_v2`
- Applied: `mcp/server.py` — `@mcp.resource("pipeline://summary")` on a zero-argument function returning
  `str`. The docs confirm a URI without parameters registers a *static* resource (a URI with parameters
  would make it a template requiring matching function arguments), that the return value is the content,
  that a `str` return is served as text, and that the docstring becomes the client-visible description.
