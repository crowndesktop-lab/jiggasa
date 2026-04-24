#!/usr/bin/env python3
"""
Publishes local HTML files as WordPress posts via the REST API.

Usage:
    python publish_final.py

Configuration:
    Set WP_URL, WP_USER, and WP_PASSWORD below before running.
"""

import os
import re
import sys
import requests
from requests.auth import HTTPBasicAuth

# ── Configuration ──────────────────────────────────────────────────────────────
WP_URL   = os.environ.get("WP_URL",   "https://your-wordpress-site.com")
WP_USER  = os.environ.get("WP_USER",  "your_username")
WP_PASS  = os.environ.get("WP_PASS",  "your_application_password")

POSTS_ENDPOINT = f"{WP_URL.rstrip('/')}/wp-json/wp/v2/posts"

# HTML files to publish (path → slug)
HTML_FILES = {
    "7-types-massage-gulshan.html":        "7-types-massage-gulshan",
    "deep-tissue-vs-swedish-massage.html": "deep-tissue-vs-swedish-massage",
}
# ──────────────────────────────────────────────────────────────────────────────


def extract_title(html: str) -> str:
    """Return the text content of the first <title> or <h1> tag found."""
    for pattern in (r"<title[^>]*>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>"):
        match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
        if match:
            return re.sub(r"<[^>]+>", "", match.group(1)).strip()
    return "Untitled Post"


def extract_body(html: str) -> str:
    """Return the inner HTML of the <article> tag, or full <body> if absent."""
    for pattern in (r"<article[^>]*>(.*?)</article>", r"<body[^>]*>(.*?)</body>"):
        match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(1).strip()
    return html


def read_html_file(filepath: str) -> tuple[str, str]:
    """Read an HTML file and return (title, body_html)."""
    with open(filepath, "r", encoding="utf-8") as fh:
        raw = fh.read()
    return extract_title(raw), extract_body(raw)


def post_to_wordpress(title: str, content: str, slug: str) -> dict:
    """Create or update a WordPress post and return the API response JSON."""
    auth    = HTTPBasicAuth(WP_USER, WP_PASS)
    payload = {
        "title":   title,
        "content": content,
        "slug":    slug,
        "status":  "publish",
    }

    # Check whether a post with this slug already exists
    search_resp = requests.get(
        POSTS_ENDPOINT,
        params={"slug": slug},
        auth=auth,
        timeout=30,
    )
    search_resp.raise_for_status()
    existing = search_resp.json()

    if existing:
        post_id = existing[0]["id"]
        print(f"  Updating existing post (ID {post_id}) …")
        resp = requests.post(
            f"{POSTS_ENDPOINT}/{post_id}",
            json=payload,
            auth=auth,
            timeout=30,
        )
    else:
        print(f"  Creating new post …")
        resp = requests.post(
            POSTS_ENDPOINT,
            json=payload,
            auth=auth,
            timeout=30,
        )

    resp.raise_for_status()
    return resp.json()


def main():
    print("=" * 60)
    print("WordPress HTML Publisher")
    print("=" * 60)

    if "your-wordpress-site.com" in WP_URL:
        print(
            "\n[ERROR] Please configure WP_URL, WP_USER, and WP_PASS.\n"
            "You can either edit publish_final.py directly or set environment variables:\n"
            "  export WP_URL=https://your-site.com\n"
            "  export WP_USER=admin\n"
            "  export WP_PASS=xxxx xxxx xxxx xxxx xxxx xxxx\n"
        )
        sys.exit(1)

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

            data = post_to_wordpress(title, content, slug)
            post_url = data.get("link", "—")
            print(f"  [OK]  Published → {post_url}")
            results.append((filename, "published", post_url))

        except requests.HTTPError as exc:
            print(f"  [ERROR] HTTP {exc.response.status_code}: {exc.response.text[:200]}")
            results.append((filename, "error", str(exc)))
        except Exception as exc:
            print(f"  [ERROR] {exc}")
            results.append((filename, "error", str(exc)))

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    for fname, status, detail in results:
        marker = "✓" if status == "published" else ("~" if status == "skipped" else "✗")
        line   = f"  [{marker}] {fname} — {status}"
        if detail and status == "published":
            line += f"\n       {detail}"
        print(line)
    print()


if __name__ == "__main__":
    main()
