"""Summarizes the before/after ratings (out-chrome/review.csv, out-firefox/review.csv) into
data/summary-compare.json: ratings per pair, distinct pages and sites per rating and cause, and the
worse pages' share of each crawl's pages per client (root and secondary), and of the pages there that hit
counter 4872."""
import csv, json, re, urllib.parse
from collections import Counter, defaultdict
from pages import resolve

pairs = {(r["page"], r["client"]): r for r in map(json.loads, open("crawl/chrome-pairs.jsonl"))}
sample = [json.loads(l) for l in open("data/compare-chrome.jsonl")]
totals, hits = {}, Counter()
for r in csv.DictReader(open("queries/4872-pages-3crawls.csv")):
    if r["page"] != "(total)":
        hits[(r["date"], r["client"])] += 1
    else:
        totals.setdefault((r["date"], r["client"]), 0)
        totals[(r["date"], r["client"])] += int(r["rank"])


def site(page):
    if page.startswith("pair:"):  # redacted (see redact_pages.py)
        return f"pair-{page[5:]}.invalid"
    h = urllib.parse.urlsplit(page).hostname
    return re.sub(r"^www\.", "", h)


def cause(note):
    for key, label in [("name=when", "when calendar script"), ("injected ad", "free host's ad over text"),
                       ("Translate", "Google Translate widget starts"), ("yskmenuck", "menu frame reads document.forms")]:
        if key in note:
            return label
    return None


out = {}
for d in ["out-chrome", "out-firefox"]:
    rows = list(csv.DictReader(open(f"{d}/review.csv")))
    by = defaultdict(list)
    for r in rows:
        s = sample[int(r["idx"])]
        by[r["rating"]].append((s["page"], s["client"], s["stratum"], r["note"]))
    causes = defaultdict(lambda: {"pairs": 0, "pages": set(), "sites": set()})
    for rating, items in by.items():
        for page, client, stratum, note in items:
            c = cause(note)
            if c:
                k = f"{rating}: {c}"
                causes[k]["pairs"] += 1
                causes[k]["pages"].add(page)
                causes[k]["sites"].add(site(page))
    worse = {(p, c) for p, c, _, _ in by.get("worse", []) + by.get("broken", [])}
    share = {}
    for (date, client), total in sorted(totals.items()):
        n = sum(1 for p, c in worse if c == client and date in pairs[(resolve(p), c)]["dates"])
        share[f"{date} {client}"] = {"worse pages": n, "pages": total, "percent": round(100 * n / total, 6),
                                     "counter pages": hits[(date, client)], "percent of counter pages": round(100 * n / hits[(date, client)], 1)}
    out[d[4:]] = {
        "pairs": len(rows),
        "ratings (pairs)": dict(Counter(r["rating"] for r in rows).most_common()),
        "ratings (distinct pages)": {k: len({p for p, *_ in v}) for k, v in by.items()},
        "ratings (sites)": {k: len({site(p) for p, *_ in v}) for k, v in by.items()},
        "causes": {k: {"pairs": v["pairs"], "pages": len(v["pages"]), "sites": sorted(v["sites"])} for k, v in sorted(causes.items())},
        "worse share of crawl": share,
    }
json.dump(out, open("data/summary-compare.json", "w"), indent=1)
print(json.dumps({k: {x: v[x] for x in ("ratings (pairs)", "ratings (distinct pages)", "ratings (sites)", "causes")} for k, v in out.items()}, indent=1))
