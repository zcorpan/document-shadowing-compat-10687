"""Appends to data/compare-chrome.jsonl the pairs in data/detect-chrome.jsonl where the preload saw a
shadowed-name access and that aren't in it yet (append-only, so compare.py's indexes stay stable).
Clusters of one site template are capped: at most CAP pairs per registrable domain listed in CLUSTERS.
Strata: 'non-attribute' (a name other than a Document attribute), 'child frame', 'top'."""
import json, os, urllib.parse
from props import CATEGORY, kind
from pages import resolve

OUT = "data/compare-chrome.jsonl"
CLUSTERS = {"partcommunity.com"}
CAP = 6


def stratum(names, frames):
    if any(not (CATEGORY.get(n, "").startswith("Document") and kind(n) == "attribute") for n in names):
        return "non-attribute"
    return "child frame" if not frames.get(True) else "top"


have = [json.loads(l) for l in open(OUT)] if os.path.exists(OUT) else []
seen = {(resolve(r["page"]), r["client"]) for r in have}
count = {}
for r in have:
    d = ".".join(urllib.parse.urlsplit(resolve(r["page"])).hostname.split(".")[-2:])
    count[d] = count.get(d, 0) + 1
new = []
for l in open("data/detect-chrome.jsonl"):
    r = json.loads(l)
    sh = r.get("A", {}).get("shadow", [])
    if not sh or (resolve(r["page"]), r["client"]) in seen:
        continue
    d = ".".join(urllib.parse.urlsplit(resolve(r["page"])).hostname.split(".")[-2:])
    if d in CLUSTERS:
        if count.get(d, 0) >= CAP:
            continue
    count[d] = count.get(d, 0) + 1
    names = sorted({e["name"] for e in sh})
    frames = {True: any(e["top"] for e in sh), False: any(not e["top"] for e in sh)}
    new.append({"page": r["page"], "client": r["client"], "root": r["root"], "rank": r["rank"],
                "names": names, "stratum": stratum(names, frames)})
with open(OUT, "a") as f:
    for r in new:
        f.write(json.dumps(r) + "\n")
print("added", len(new), "total", len(have) + len(new))
