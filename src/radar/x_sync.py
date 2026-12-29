"""Curated X (Twitter) wire sync supporting official X API v2 and local opencli browser bridge."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .models import clean_text, now_iso, parse_date, safe_url

DEFAULT_X_ACCOUNTS_PATH = Path(__file__).resolve().parents[2] / "config" / "x_accounts.json"
_NOISE_POST_RE = re.compile(
    r"(?:^RT\s+@|^@\w+|\bwe(?:'re| are)\s+hiring\b|\bgiveaway\b|\bhappy\s+(?:holidays?|new\s+year|thanksgiving)\b|\bmerry\s+christmas\b)",
    re.IGNORECASE,
)


def load_x_accounts(config_path: str | Path | None = None) -> list[dict[str, Any]]:
    path = Path(config_path) if config_path else DEFAULT_X_ACCOUNTS_PATH
    if not path.is_file():
        return []
    return [a for a in (json.loads(path.read_text(encoding="utf-8")).get("accounts") or []) if isinstance(a, dict) and a.get("handle")]


def _is_high_signal_post(text: str) -> bool:
    return len(cleaned := clean_text(text)) >= 28 and not _NOISE_POST_RE.search(cleaned)


def _build_post(acc: dict[str, Any], handle: str, tid: str, text: str, created: str, url: str) -> dict[str, Any]:
    ts = now_iso()
    return {
        "id": f"x:{handle}:{tid}", "platform": "x", "author_name": acc.get("name") or handle,
        "author_handle": f"@{handle}", "org": acc.get("org") or "", "tracks": list(acc.get("tracks") or ["tech"]),
        "text": text, "published_at": parse_date(created) or ts[:10], "created_at": created or ts, "url": url,
    }


def _fetch_via_x_api(account: dict[str, Any], bearer_token: str, limit: int = 5) -> list[dict[str, Any]]:
    handle = str(account["handle"]).lstrip("@")
    hdr = {"Authorization": f"Bearer {bearer_token}", "User-Agent": "embodied-radar-wire/2.0"}
    get_json = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=hdr), timeout=12).read())
    uid = (get_json(f"https://api.x.com/2/users/by/username/{urllib.parse.quote(handle)}").get("data") or {}).get("id")
    if not uid:
        return []
    qs = urllib.parse.urlencode({"max_results": max(5, min(limit, 10)), "exclude": "retweets,replies", "tweet.fields": "created_at,public_metrics"})
    out: list[dict[str, Any]] = []
    for tw in get_json(f"https://api.x.com/2/users/{uid}/tweets?{qs}").get("data") or []:
        text = clean_text(tw.get("text"))
        if _is_high_signal_post(text):
            tid = str(tw.get("id") or "")
            url = f"https://x.com/{handle}/status/{tid}" if tid else f"https://x.com/{handle}"
            out.append(_build_post(account, handle, tid, text, str(tw.get("created_at") or ""), url))
    return out


def _fetch_via_opencli(account: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    cli = shutil.which("opencli")
    if not cli:
        return []
    handle = str(account["handle"]).lstrip("@")
    proc = subprocess.run([cli, "twitter", "tweets", handle, "--limit", str(limit), "-f", "json"], capture_output=True, text=True, timeout=25)
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    rows = payload if isinstance(payload, list) else (payload.get("data") or payload.get("tweets") or [])
    out: list[dict[str, Any]] = []
    for tw in rows:
        if isinstance(tw, dict) and _is_high_signal_post(text := clean_text(tw.get("text") or tw.get("content") or tw.get("full_text"))):
            url = safe_url(tw.get("url") or tw.get("link")) or f"https://x.com/{handle}"
            tid = str(tw.get("id") or tw.get("tweet_id") or url)
            created = str(tw.get("created_at") or tw.get("time") or tw.get("date") or "")
            out.append(_build_post(account, handle, tid, text, created, url))
    return out


def sync_x_wire(output_path: str | Path, *, config_path: str | Path | None = None, per_account_limit: int = 4, max_total: int = 36) -> dict[str, Any]:
    accounts = load_x_accounts(config_path)
    bearer = os.environ.get("X_BEARER_TOKEN", "").strip()
    mode, collected, seen_urls, errors, ok_accounts = ("x_api" if bearer else "opencli"), [], set(), [], 0
    for acc in accounts:
        try:
            posts = _fetch_via_x_api(acc, bearer, per_account_limit) if bearer else _fetch_via_opencli(acc, per_account_limit)
            ok_accounts += int(bool(posts))
            for p in posts:
                if p["url"] not in seen_urls:
                    seen_urls.add(p["url"])
                    collected.append(p)
        except Exception as exc:
            errors.append(f"@{acc['handle']}: {exc}")
    collected = sorted(collected, key=lambda x: str(x.get("created_at") or x.get("published_at") or ""), reverse=True)[:max_total]
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if collected or not out.is_file():
        payload = {"generated_at": now_iso(), "mode": mode, "accounts_configured": len(accounts), "accounts_fetched": ok_accounts, "items": collected}
        tmp = out.with_name(f".{out.name}.tmp.{os.getpid()}")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, out)
    return {"mode": mode, "accounts_configured": len(accounts), "accounts_fetched": ok_accounts, "items_count": len(collected), "errors": errors, "output_path": str(out)}
