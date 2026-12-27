"""Mirror free public catalog observations for existing dashboard and Atom subscribers."""
import datetime as dt
import json
from pathlib import Path
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

ROOT = "https://tools.tensorust.com/feeds/llm-prices/"
UTC = dt.timezone.utc

def fetch(name):
    req = urllib.request.Request(ROOT + name, headers={"User-Agent": "Tensorust free feed mirror/1"})
    with urllib.request.urlopen(req, timeout=25) as r:
        if r.geturl() != req.full_url or r.headers.get("X-Catalog-Source") != "public-catalog":
            raise ValueError("No current public snapshot")
        body = r.read(6000000)
        if not body or len(body) == 6000000:
            raise ValueError("Unexpected feed size")
        return body

def build(out):
    files = {"changes.json": fetch("changes.json")}
    new = json.loads(files["changes.json"])
    old = json.loads((out / "changes.json").read_bytes())
    def stamp(s):
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    if stamp(new["updated"]) < stamp(old["updated"]) or not new["events"]:
        raise ValueError("Stale or empty feed")
    events = new["events"]
    if old.get("observation") is None and not all(e in events for e in old["events"]):
        raise ValueError("Check historical coverage")
    if not all(e["model"] and e["provider"] and e["kind"] and stamp(e["at"]) for e in events):
        raise ValueError("Dashboard columns missing")
    slugs = [p["slug"] for p in new["providers"]]
    if not all(re.fullmatch("[a-z0-9_-]+", s) for s in slugs) or len(set(slugs)) != len(slugs):
        raise ValueError("Invalid provider list")
    names = [s + ".atom" for s in ["all"] + slugs]
    if not set(x.name for x in out.glob("*.atom")).issubset(names):
        raise ValueError("Check missing providers")
    counts = {p["slug"] + ".atom": p["events"] for p in new["providers"]}
    counts["all.atom"] = len(events)
    with ThreadPoolExecutor(4) as pool:
        for name, body in zip(names, pool.map(fetch, names)):
            feed = ET.fromstring(body)
            if feed.findtext("{*}id") != ROOT + name or len(feed.findall("{*}entry")) != min(200,counts[name]):
                raise ValueError("Unexpected feed " + name)
            if feed.findtext("{*}updated") != new["updated"]:
                raise ValueError("Inconsistent observation " + name)
            files[name] = body
    now = dt.datetime.now(UTC).replace(microsecond=0)
    manifest = dict(name="llm-price-feeds", generated_utc=now.isoformat().replace("+00:00","Z"),
                    updated=new["updated"], refresh_interval_minutes=360,
                    stale_after_utc=(now+dt.timedelta(hours=12)).isoformat().replace("+00:00","Z"),
                    events=len(events), providers=len(slugs), files=list(files), source=ROOT)
    files["manifest.json"] = (json.dumps(manifest, indent=1)+"\n").encode()
    for name, body in files.items():
        (out / name).write_bytes(body)
    print(new["updated"], len(events), len(slugs), len(files))

if __name__ == "__main__":
    build(Path(sys.argv[1]))
