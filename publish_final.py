#!/usr/bin/env python3
"""
Publishes local HTML files as WordPress posts via the Easy MCP AI endpoint.

Usage:
    python publish_final.py

Requirements:
    pip install requests
"""

import os
import re
import sys
import json
import requests

# ── Configuration ──────────────────────────────────────────────────────────────
MCP_ENDPOINT = "https://spa.melodies.world/wp-json/easy-mcp-ai/v1/mcp"
MCP_TOKEN    = "wpmcp_4d616ba6adaad8c01c2bab2d3069e071823cf4d1d96c37390d485be81fa61663"

HEADERS = {
    "Content-Type":  "application/json",
    "Authorization": f"Bearer {MCP_TOKEN}",
}

# HTML files to publish  (filename → WordPress slug)
HTML_FILES = {
    "7-types-massage-gulshan.html":        "7-types-massage-gulshan",
    "deep-tissue-vs-swedish-massage.html": "deep-tissue-vs-swedish-massage",
}
# ──────────────────────────────────────────────────────────────────────────────

_rpc_id = 0


def rpc(method: str, params: dict | None = None) -> dict:
    """Send a JSON-RPC 2.0 request and return the result dict."""
    global _rpc_id
    _rpc_id += 1
    body = {"jsonrpc": "2.0", "id": _rpc_id, "method": method}
    if params is not None:
        body["params"] = params

    resp = requests.post(MCP_ENDPOINT, headers=HEADERS, json=body, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    if "error" in data:
        raise RuntimeError(f"MCP error {data['error'].get('code')}: {data['error'].get('message')}")
    return data.get("result", {})


def call_tool(tool_name: str, arguments: dict) -> dict:
    """Call an MCP tool and return its content."""
    result = rpc("tools/call", {"name": tool_name, "arguments": arguments})
    # result.content is a list of content blocks; return the first text block's parsed value
    content = result.get("content", [])
    for block in content:
        if block.get("type") == "text":
            text = block["text"]
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"raw": text}
    return result


# ── HTML helpers ───────────────────────────────────────────────────────────────

def extract_title(html: str) -> str:
    for pattern in (r"<title[^>]*>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>"):
        m = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
        if m:
            return re.sub(r"<[^>]+>", "", m.group(1)).strip()
    return "Untitled Post"


def extract_body(html: str) -> str:
    for pattern in (r"<article[^>]*>(.*?)</article>", r"<body[^>]*>(.*?)</body>"):
        m = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
        if m:
            return m.group(1).strip()
    return html


def read_html_file(filepath: str) -> tuple[str, str]:
    with open(filepath, "r", encoding="utf-8") as fh:
        raw = fh.read()
    return extract_title(raw), extract_body(raw)


# ── Publishing logic ───────────────────────────────────────────────────────────

def discover_tools() -> list[str]:
    """Return list of available tool names from the MCP server."""
    result = rpc("tools/list")
    return [t["name"] for t in result.get("tools", [])]


def find_tool(available: list[str], *candidates: str) -> str | None:
    """Return the first candidate tool name that exists in available."""
    for name in candidates:
        if name in available:
            return name
    # Fuzzy: match any tool whose name contains a candidate keyword
    for name in candidates:
        for tool in available:
            if name.lower() in tool.lower():
                return tool
    return None


def publish_post(title: str, content: str, slug: str, tools: list[str]) -> str:
    """Create or update a WordPress post; return the published URL."""

    # ── Try to find an existing post by slug ──────────────────────────────────
    get_tool = find_tool(tools, "get_posts", "list_posts", "wp_get_posts", "search_posts")
    existing_id = None

    if get_tool:
        try:
            data = call_tool(get_tool, {"slug": slug, "per_page": 1})
            posts = data if isinstance(data, list) else data.get("posts", [])
            if posts:
                existing_id = posts[0].get("id") or posts[0].get("ID")
        except Exception:
            pass  # If search fails, we'll just create a new post

    # ── Create or update ───────────────────────────────────────────────────────
    post_args = {
        "title":   title,
        "content": content,
        "slug":    slug,
        "status":  "publish",
    }

    if existing_id:
        update_tool = find_tool(tools, "update_post", "edit_post", "wp_update_post")
        if not update_tool:
            raise RuntimeError("No update_post tool found on MCP server.")
        print(f"  Updating existing post (ID {existing_id}) …")
        result = call_tool(update_tool, {"id": existing_id, **post_args})
    else:
        create_tool = find_tool(tools, "create_post", "new_post", "wp_create_post", "insert_post")
        if not create_tool:
            raise RuntimeError("No create_post tool found on MCP server.")
        print(f"  Creating new post …")
        result = call_tool(create_tool, post_args)

    # Extract URL from result
    url = (
        result.get("link")
        or result.get("url")
        or result.get("permalink")
        or result.get("guid", {}).get("rendered", "")
        or "—"
    )
    return url


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("WordPress MCP Publisher  →  spa.melodies.world")
    print("=" * 60)

    # Step 1: initialize MCP session
    print("\nInitializing MCP session …")
    try:
        rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "massage-publisher", "version": "1.0"},
        })
        print("  Connected.")
    except Exception as exc:
        print(f"  [ERROR] Cannot reach MCP endpoint: {exc}")
        sys.exit(1)

    # Step 2: discover available tools
    print("Discovering tools …")
    try:
        tools = discover_tools()
        print(f"  Found {len(tools)} tool(s): {', '.join(tools)}")
    except Exception as exc:
        print(f"  [WARN] Could not list tools ({exc}). Will attempt common tool names.")
        tools = ["create_post", "update_post", "get_posts"]

    # Step 3: publish each HTML file
    results = []
    for filename, slug in HTML_FILES.items():
        print(f"\nProcessing: {filename}")

        if not os.path.exists(filename):
            print(f"  [SKIP] File not found: {filename}")
            results.append((filename, "skipped", None))
            continue

        try:
            title, content = read_html_file(filename)
            print(f"  Title : {title}")
            print(f"  Slug  : {slug}")

            url = publish_post(title, content, slug, tools)
            print(f"  [OK]  Published → {url}")
            results.append((filename, "published", url))

        except requests.HTTPError as exc:
            print(f"  [ERROR] HTTP {exc.response.status_code}: {exc.response.text[:300]}")
            results.append((filename, "error", str(exc)))
        except Exception as exc:
            print(f"  [ERROR] {exc}")
            results.append((filename, "error", str(exc)))

    # Step 4: summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    for fname, status, detail in results:
        marker = "✓" if status == "published" else ("~" if status == "skipped" else "✗")
        line = f"  [{marker}] {fname} — {status}"
        if detail and status == "published":
            line += f"\n       {detail}"
        print(line)
    print()


if __name__ == "__main__":
    main()
