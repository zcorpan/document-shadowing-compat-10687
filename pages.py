"""resolve(page): the crawl URL for a `pair:<N>` reference (see redact_pages.py), else page."""
import functools, json


@functools.cache
def _pairs():
    return {r["pair"]: r for r in map(json.loads, open("crawl/chrome-pairs.jsonl"))}


def resolve(page):
    return _pairs()[int(page[5:])]["page"] if page.startswith("pair:") else page
