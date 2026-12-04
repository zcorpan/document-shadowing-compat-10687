"""Checks preload_chrome.js on test/chrome-preload-test.html: Chrome with mode A must match Chrome
without the preload, and Chrome with mode B must match Firefox Nightly with
dom.document.name_getter_prevent_shadowing.enabled (except `when`, which Firefox lacks). Local pages
only. Known differences, from the accessor being non-configurable: several elements with one name
give an Array in A (Blink gives an HTMLCollection), and `delete document.<name>` returns false
after a page redefines it (true without the preload)."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.async_api import async_playwright
import harness, chrome_preload
from ff import Browser

CANARY = "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary"


async def chrome(base, mode):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CANARY, chromium_sandbox=True)
        ctx = await b.new_context()
        if mode:
            await ctx.add_init_script(chrome_preload.init_js(mode))
        page = await ctx.new_page()
        res, shadow = [], []
        page.on("console", lambda m: m.text.startswith("RESULT ") and res.append(json.loads(m.text[7:])) or
                m.text.startswith("__SHADOW__") and shadow.append(json.loads(m.text[10:])))
        await page.goto(base + "chrome-preload-test.html")
        await page.wait_for_timeout(2000)
        await b.close()
        return res[0] if res else None, shadow


def firefox(base, block):
    b = Browser(block=block)
    try:
        r = b.visit(base + "chrome-preload-test.html", 2)
        return next((v for k, v in r["events"] if k == "result"), None)
    finally:
        b.quit()


async def main():
    base = harness.serve(harness.here("test")).replace("localhost", "127.0.0.1")
    plain, _ = await chrome(base, None)
    a, sa = await chrome(base, "A")
    bb, sb = await chrome(base, "B")
    fx_off, fx_on = firefox(base, False), firefox(base, True)
    print("chrome plain", plain); print("chrome A    ", a); print("chrome B    ", bb)
    print("firefox off ", fx_off); print("firefox on  ", fx_on)
    print("A shadow names", sorted({(e["name"], e["top"]) for e in sa}))
    print("B shadow names", sorted({(e["name"], e["top"]) for e in sb}))
    known = {"forms", "deleteReferrer"}
    ok = {k: v for k, v in a.items() if k not in known} == {k: v for k, v in plain.items() if k not in known}
    skip = {"when", "whenMonth", "deleteReferrer"}
    diff = {k: (bb.get(k), fx_on.get(k)) for k in fx_on if k not in skip and bb.get(k) != fx_on.get(k)}
    print("A == plain:", ok, "| B vs Firefox pref on differences:", diff)
    sys.exit(0 if ok and not diff else 1)

asyncio.run(main())
