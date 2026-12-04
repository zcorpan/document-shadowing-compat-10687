"""The Chrome preload (`preload_chrome.js`) as an init script for mode "A" (today) or "B" (blocked)."""
import json, os
from props import CATEGORY

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "\n".join(l for l in open(os.path.join(HERE, "preload_chrome.js")).read().split("\n")
                if not l.startswith("//")).strip()


def init_js(mode):
    return "(%s)(%s, %s);" % (SRC, json.dumps(mode), json.dumps(sorted(CATEGORY)))
