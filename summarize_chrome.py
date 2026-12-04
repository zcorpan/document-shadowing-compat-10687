"""Summarizes data/detect-chrome.jsonl into data/summary-chrome.json and prints it.
Per page and client pair: whether Chrome's counter 4872 fired live (plain load), and which shadowed
names the preload saw read or written (mode A), in the top-level document or a child frame. The
294 pages of the first run (2026-10-01 root pages) are summarized separately, by what the first
run's Firefox detection found (data/detect-httparchive.jsonl)."""
import collections, json, sys
from props import CATEGORY, kind
from pages import resolve

rows = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else "data/detect-chrome.jsonl")]
for r in rows:
    r["page"] = resolve(r["page"])


def names(r, top=None):
    return sorted({e["name"] for e in r.get("A", {}).get("shadow", []) if top is None or e["top"] == top})


def state(r):
    if r.get("skipped"):
        return "skipped (blocklisted host)"
    if "A" not in r or "plain" not in r:
        return "error"
    live, acc = r["plain"].get("counter4872"), bool(names(r))
    where = ("top" if names(r, True) else "") + ("+" if names(r, True) and names(r, False) else "") + ("child frame" if names(r, False) else "")
    if live and acc:
        return "counter fired, access seen (%s)" % where
    if live:
        return "counter fired, no access seen"
    if acc:
        return "counter didn't fire, access seen (%s)" % where
    return "counter didn't fire, no access seen"


out = {"pairs": len(rows), "by_client": dict(collections.Counter(r["client"] for r in rows))}
out["states"] = dict(collections.Counter(state(r) for r in rows).most_common())
pages = collections.defaultdict(set)
for r in rows:
    for n in names(r):
        pages[n].add(r["page"])
out["names"] = {n: {"pages": len(p), "category": CATEGORY.get(n), "kind": kind(n)}
                for n, p in sorted(pages.items(), key=lambda x: -len(x[1]))}
out["non_document_attribute_names"] = {n: v for n, v in out["names"].items()
                                       if not (v["category"].startswith("Document") and v["kind"] == "attribute")}
out["distinct_pages_with_access"] = len({r["page"] for r in rows if names(r)})
out["distinct_pages"] = len({r["page"] for r in rows})

# The first run's 294 pages: desktop and mobile pairs of the same URL, by the first run's result.
first = {json.loads(l)["url"]: json.loads(l) for l in open("data/detect-httparchive.jsonl")}
groups = collections.defaultdict(collections.Counter)
for r in rows:
    f = first.get(r["page"])
    if f is None or not r.get("root"):
        continue
    g = "access seen" if f["shadow"] else ("timed out" if f["load_error"] else "loaded, no access seen")
    groups[g][state(r)] += 1
out["first_run_pages"] = {g: dict(c.most_common()) for g, c in groups.items()}
json.dump(out, open("data/summary-chrome.json", "w"), indent=1)
print(json.dumps(out, indent=1))
