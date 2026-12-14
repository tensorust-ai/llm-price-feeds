"""Atom feeds of LLM API price changes, one per provider, from the history of the public llm-prices table.

usage: python build_feeds.py <llm-prices checkout with full history> <out dir>
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

FIELDS = ["input", "output", "cache_read", "batch_input", "batch_output"]
LABEL = {"input": "input", "output": "output", "cache_read": "cached input", "batch_input": "batch input", "batch_output": "batch output"}
SITE = "https://tools.tensorust.com"
PRO = "https://prices.tensorust.com/"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def versions(repo):
    out = []
    for line in git(repo, "log", "--reverse", "--format=%H %cI", "--", "prices.json").splitlines():
        sha, date = line.split(" ", 1)
        try:
            doc = json.loads(git(repo, "show", f"{sha}:prices.json"))
        except (subprocess.CalledProcessError, ValueError):
            continue
        rows = {(m["provider"], m["model"]): m for m in doc.get("models", []) if m.get("provider") and m.get("model")}
        out.append((sha, date, rows))
    return out


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def diff(vs):
    events = []
    for (_, _, old), (sha, date, new) in zip(vs, vs[1:]):
        for key, m in new.items():
            p, model = key
            if key not in old:
                events.append({"at": date, "sha": sha, "provider": p, "model": model, "kind": "added", "input": num(m.get("input")), "output": num(m.get("output"))})
                continue
            o = old[key]
            for f in FIELDS:
                a, b = num(o.get(f)), num(m.get(f))
                if a is not None and b is not None and a != b:
                    events.append({"at": date, "sha": sha, "provider": p, "model": model, "kind": "changed", "field": f, "old": a, "new": b,
                                   "change_pct": round((b - a) / a * 100, 1) if a else None})
        for key in old.keys() - new.keys():
            events.append({"at": date, "sha": sha, "provider": key[0], "model": key[1], "kind": "removed"})
    events.sort(key=lambda e: (e["at"], e["provider"], e["model"]), reverse=True)
    return events


def title(e):
    if e["kind"] == "changed":
        d = "cut" if e["new"] < e["old"] else "raised"
        pct = f" ({e['change_pct']:+g}%)" if e.get("change_pct") is not None else ""
        return f"{e['model']}: {LABEL[e['field']]} price {d} from ${e['old']:g} to ${e['new']:g} per 1M tokens{pct}"
    if e["kind"] == "added":
        price = f" at ${e['input']:g} in / ${e['output']:g} out per 1M tokens" if e.get("input") is not None and e.get("output") is not None else ""
        return f"{e['model']}: newly listed{price}"
    return f"{e['model']}: no longer listed"


def slug(p):
    return re.sub(r"[^a-z0-9_-]+", "-", p.lower())


def atom(provider, events, updated):
    ch = f"feed-{slug(provider) if provider else 'all'}"
    tag = f"?channel={ch}&utm_source={ch}&utm_medium=rss"
    name = provider or "all providers"
    self_url = f"{SITE}/feeds/llm-prices/{slug(provider) if provider else 'all'}.atom"
    parts = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        f"<title>LLM API price changes: {escape(name)}</title>",
        f'<subtitle>Every price change, new model and removal in the public llm-prices table for {escape(name)}. Hourly prices and webhook alerts: llm-prices Pro.</subtitle>',
        f'<link rel="self" href="{escape(self_url)}"/>',
        f'<link href="{escape(SITE + "/llm-price-changes")}"/>',
        f"<id>{escape(self_url)}</id>",
        f"<updated>{updated}</updated>",
        "<author><name>Tensorust</name><uri>https://tensorust.com</uri></author>",
    ]
    for e in events[:200]:
        page = f"{PRO}models/{e['provider']}/{e['model']}{tag}"
        eid = f"tag:tensorust.com,2026:llm-price/{e['sha'][:12]}/{e['provider']}/{e['model']}/{e.get('field', e['kind'])}"
        body = (f"<p>{escape(title(e))}.</p><p>Provider: {escape(e['provider'])}. Recorded {escape(e['at'][:10])} in the public price table.</p>"
                f'<p>The public table refreshes when providers publish. <a href="{escape(PRO + tag)}">llm-prices Pro</a> checks every price hourly and sends a signed webhook '
                f'the moment a model you use changes price, with full history and your real bill recomputed.</p>')
        parts += ["<entry>", f"<title>{escape(title(e))}</title>", f'<link href="{escape(page)}"/>', f"<id>{escape(eid)}</id>",
                  f"<updated>{e['at']}</updated>", f'<category term="{escape(e["provider"])}"/>', f'<content type="html">{escape(body)}</content>', "</entry>"]
    parts.append("</feed>")
    return "\n".join(parts)


def main():
    repo, out = sys.argv[1], sys.argv[2]
    vs = versions(repo)
    if len(vs) < 2:
        raise SystemExit("need at least two versions of prices.json")
    events = diff(vs)
    os.makedirs(out, exist_ok=True)
    updated = vs[-1][1]
    providers = sorted({k[0] for k in vs[-1][2]} | {e["provider"] for e in events})
    with open(os.path.join(out, "changes.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": updated, "providers": [{"provider": p, "slug": slug(p), "events": sum(1 for e in events if e["provider"] == p)} for p in providers],
                   "events": events[:2000]}, f, separators=(",", ":"))
    with open(os.path.join(out, "all.atom"), "w", encoding="utf-8") as f:
        f.write(atom("", events, updated))
    for p in providers:
        with open(os.path.join(out, f"{slug(p)}.atom"), "w", encoding="utf-8") as f:
            f.write(atom(p, [e for e in events if e["provider"] == p], updated))
    # Freshness contract: rebuilt every 6 hours; a watchdog re-runs the build if no run succeeded in ~6 hours.
    # "updated" is the last price change; "generated_utc" is when this build ran. Stale after stale_after_utc.
    now = datetime.now(timezone.utc).replace(microsecond=0)
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "llm-price-feeds", "generated_utc": now.isoformat().replace("+00:00", "Z"), "updated": updated,
                   "refresh_interval_minutes": 360,
                   "stale_after_utc": (now + timedelta(hours=12)).isoformat().replace("+00:00", "Z"),
                   "events": len(events), "providers": len(providers),
                   "files": ["changes.json", "all.atom"] + [f"{slug(p)}.atom" for p in providers]}, f, indent=1)
    print(len(vs), "versions", len(events), "events", len(providers), "providers")


if __name__ == "__main__":
    main()
