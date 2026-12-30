"""Curated X (Twitter) wire sync via official X API v2 or local opencli bridge."""
from __future__ import annotations
import json, os, re, shutil, subprocess, urllib.parse, urllib.request
from pathlib import Path
from typing import Any
from .archiver import _atomic_write
from .models import clean_text, now_iso, parse_date, safe_url

DEFAULT_X_ACCOUNTS_PATH = Path(__file__).resolve().parents[2] / "config" / "x_accounts.json"
_NOISE_RE = re.compile(r"(?:^RT\s+@|^@\w+|\bwe(?:'re| are)\s+hiring\b|\bgiveaway\b"
                       r"|\bhappy\s+(?:holidays?|new\s+year|thanksgiving)\b|\bmerry\s+christmas\b)", re.I)

def load_x_accounts(config_path: str | Path | None = None) -> list[dict[str, Any]]:
    p = Path(config_path or DEFAULT_X_ACCOUNTS_PATH)
    return [a for a in ((json.loads(p.read_text("utf-8")).get("accounts") or []) if p.is_file() else [])
            if isinstance(a, dict) and a.get("handle")]

def _fetch_account(acc: dict[str, Any], bearer: str, limit: int) -> list[dict[str, Any]]:
    h, ts, rows = str(acc["handle"]).lstrip("@"), now_iso(), []
    if bearer:
        hdr = {"Authorization": f"Bearer {bearer}", "User-Agent": "embodied-radar-wire/2.0"}
        gj = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=hdr), timeout=12).read())
        if uid := (gj(f"https://api.x.com/2/users/by/username/{urllib.parse.quote(h)}").get("data") or {}).get("id"):
            qs = urllib.parse.urlencode({"max_results": max(5, min(limit, 10)), "exclude": "retweets,replies", "tweet.fields": "created_at"})
            rows = gj(f"https://api.x.com/2/users/{uid}/tweets?{qs}").get("data") or []
    elif cli := shutil.which("opencli"):
        pr = subprocess.run([cli, "twitter", "tweets", h, "--limit", str(limit), "-f", "json"], capture_output=True, text=True, timeout=25)
        pl = json.loads(pr.stdout) if (pr.returncode == 0 and pr.stdout.strip()) else []
        rows = pl if isinstance(pl, list) else (pl.get("data") or pl.get("tweets") or [])
    out: list[dict[str, Any]] = []
    for tw in (rows if isinstance(rows, list) else []):
        txt = clean_text(tw.get("text") or tw.get("content") or tw.get("full_text")) if isinstance(tw, dict) else ""
        if len(txt) >= 28 and not _NOISE_RE.search(txt):
            tid, cr = str(tw.get("id") or tw.get("tweet_id") or ""), str(tw.get("created_at") or tw.get("time") or tw.get("date") or "")
            u = (f"https://x.com/{h}/status/{tid}" if tid else f"https://x.com/{h}") if bearer else (
                safe_url(tw.get("url") or tw.get("link")) or f"https://x.com/{h}")
            out.append({"id": f"x:{h}:{tid or u}", "platform": "x", "author_name": acc.get("name") or h, "author_handle": f"@{h}",
                        "org": acc.get("org") or "", "tracks": list(acc.get("tracks") or ["tech"]), "text": txt,
                        "published_at": parse_date(cr) or ts[:10], "created_at": cr or ts, "url": u})
    return out

def sync_x_wire(output_path: str | Path, *, config_path: str | Path | None = None,
                per_account_limit: int = 4, max_total: int = 36) -> dict[str, Any]:
    accs, bearer = load_x_accounts(config_path), os.environ.get("X_BEARER_TOKEN", "").strip()
    mode, items, seen, errs, ok_c = ("x_api" if bearer else "opencli"), [], set(), [], 0
    for acc in accs:
        try:
            ps = _fetch_account(acc, bearer, per_account_limit)
            ok_c += int(bool(ps))
            items.extend(p for p in ps if not (p["url"] in seen or seen.add(p["url"])))  # type: ignore[func-returns-value]
        except Exception as exc:
            errs.append(f"@{acc['handle']}: {exc}")
    items = sorted(items, key=lambda x: str(x.get("created_at") or x.get("published_at") or ""), reverse=True)[:max_total]
    out = Path(output_path)
    if items or not out.is_file():
        doc = {"generated_at": now_iso(), "mode": mode, "accounts_configured": len(accs), "accounts_fetched": ok_c, "items": items}
        _atomic_write(out, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    return {"mode": mode, "accounts_configured": len(accs), "accounts_fetched": ok_c,
            "items_count": len(items), "errors": errs, "output_path": str(out)}
