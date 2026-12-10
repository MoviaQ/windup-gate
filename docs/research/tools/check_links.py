#!/usr/bin/env python3
"""Check external links in research drafts: HTTP status + page/PDF title.

Uses a local JSON cache so repeated URLs across drafts are fetched once.
Read-only: it downloads pages/PDFs to a temp dir but never edits the drafts.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CACHE = Path(__file__).with_name(".linkcache.json")
DRAFTS = Path(__file__).parent
URL_RE = re.compile(r"<(https?://[^>]+)>|(https?://[^\s>\]\"]+)")
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)


def load_cache() -> dict[str, str]:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def fetch(url: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "body"
        proc = subprocess.run(
            [
                "curl", "-sL", "--max-time", "40", "-A",
                "Mozilla/5.0 (research link check)",
                "-o", str(out), "-w", "%{http_code}", url,
            ],
            capture_output=True,
            text=True,
        )
        code = (proc.stdout or "").strip() or "???"
        body = out.read_bytes() if out.exists() else b""
        if body.startswith(b"%PDF"):
            text = subprocess.run(
                ["pdftotext", str(out), "-"], capture_output=True, text=True
            ).stdout
            title = re.sub(r"\s+", " ", text).strip()[:160]
            return f"[HTTP {code} PDF] {title or '(nie odczytano PDF)'}"
        text = body.decode("utf-8", "replace")
        match = TITLE_RE.search(text)
        title = html.unescape(re.sub(r"\s+", " ", match.group(1))).strip() if match else ""
        return f"[HTTP {code}] {title[:160] or '(brak tytulu HTML)'}"


def main(names: list[str]) -> int:
    cache = load_cache()
    for name in names:
        path = DRAFTS / name
        raw = path.read_text(encoding="utf-8")
        urls = sorted(
            {
                (a or b).rstrip(".,;:")
                for a, b in URL_RE.findall(raw)
            }
        )
        print(f"\n### {name} ({len(urls)} URL)")
        for url in urls:
            key = hashlib.sha256(url.encode()).hexdigest()
            if key not in cache:
                cache[key] = fetch(url)
                CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
            print(f"{url} -> {cache[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
