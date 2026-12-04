"""Optional LLM helper (Anthropic Messages API via plain HTTPS). Used only to *polish* text.

Enable by exporting ANTHROPIC_API_KEY (and optionally SANAII_LLM_MODEL). Without a key, or on any
network error, `polish()` returns None and callers fall back to the deterministic template output,
so the platform never depends on an external service being up.
"""
import json
import os
import urllib.request


def polish(instruction: str, text: str, timeout: int = 20):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    body = {"model": os.environ.get("SANAII_LLM_MODEL", "claude-sonnet-5-5"), "max_tokens": 500,
            "messages": [{"role": "user", "content": f"{instruction}\n\n---\n{text}"}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-api-key": key,
                                          "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        return "".join(b.get("text", "") for b in data.get("content", [])).strip() or None
    except Exception:
        return None
