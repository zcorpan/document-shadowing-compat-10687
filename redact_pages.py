"""Replaces page URLs that contain a term from .publish-terms (e.g. a place name in a host) with
`pair:<N>` (and its host elsewhere with `pair-<N>.invalid`), the page's line in crawl/chrome-pairs.jsonl, in files from live loads (in place).
pages.resolve() maps them back. Usage: redact_pages.py FILE..."""
import json, re, sys

terms = [t.strip().lower() for t in open(".publish-terms") if t.strip() and not re.fullmatch(r"[0-9a-f.:]+", t.strip())]
index = {}
for l in open("crawl/chrome-pairs.jsonl"):
    r = json.loads(l)
    index.setdefault(r["page"], r["pair"])
for path in sys.argv[1:]:
    s = open(path).read()
    n = 0
    for page, i in index.items():
        if any(t in page.lower() for t in terms) and page in s:
            s = s.replace(json.dumps(page)[1:-1], f"pair:{i}")
            n += 1
    for page, i in index.items():  # the host elsewhere (root_page, frame origins, stacks)
        host = page.split("/")[2]
        if any(t in host.lower() for t in terms) and host in s:
            s = s.replace(host, f"pair-{i}.invalid")
    open(path, "w").write(s)
    print(path, n, "pages redacted")
