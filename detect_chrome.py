"""Load each (page, client) that hit counter 4872 in the crawl in Chrome, twice: once plain, reading
whether Chrome's own counter 4872 fires live (a `disabled-by-default-blink.feature_usage` trace),
and once with `preload_chrome.js` in mode A (today's behavior) in every frame, recording which
shadowed names each frame reads or writes while a matching named element exists. Mobile pages load
with the crawl's mobile emulation (harness.py). Tracing is browser-wide, so each worker has its own
browser and loads one page at a time.

Usage: detect_chrome.py PAIRS.jsonl OUT.jsonl [workers]
PAIRS.jsonl lines: {"page": ..., "client": "desktop"|"mobile"}. Resumable: skips pairs in OUT.
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
import harness, dns_check, chrome_preload
from harness import scrub, clip

CHROME = os.environ.get("CHROME", "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary")
SETTLE = 5000
INIT_A = chrome_preload.init_js("A")


async def context(browser, client):
    mobile = client == "mobile"
    major = browser.version.split(".")[0]
    return await browser.new_context(
        viewport={"width": 360, "height": 640} if mobile else {"width": 1366, "height": 768},
        device_scale_factor=3 if mobile else 1, is_mobile=mobile, has_touch=mobile,
        user_agent=("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "
                    f"Chrome/{major}.0.0.0 Mobile Safari/537.36") if mobile else browser.ua,
        ignore_https_errors=True)


async def load(page, url, rec):
    try:
        resp = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        rec["status"] = resp.status if resp else None
        try:
            await page.wait_for_load_state("load", timeout=15000)
        except Exception:
            rec["loadTimeout"] = True
        await page.wait_for_timeout(SETTLE)
    except Exception as e:
        rec["error"] = clip(scrub(str(e).splitlines()[0]), 200)


async def counted(browser, cdp, url, client):
    """Visit without the preload; True if Chrome counted 4872 in any frame."""
    events, done = [], asyncio.Event()
    on_data = lambda e: events.extend(x for x in e["value"] if x.get("name") == "FeatureFirstUsed")
    on_done = lambda e: done.set()
    cdp.on("Tracing.dataCollected", on_data)
    cdp.on("Tracing.tracingComplete", on_done)
    await cdp.send("Tracing.start", {"traceConfig": {"includedCategories": ["disabled-by-default-blink.feature_usage"]},
                                     "transferMode": "ReportEvents"})
    rec = {}
    ctx = await context(browser, client)
    try:
        await load(await ctx.new_page(), url, rec)
    finally:
        await ctx.close()
        await cdp.send("Tracing.end")
        await asyncio.wait_for(done.wait(), 30)
        cdp.remove_listener("Tracing.dataCollected", on_data)
        cdp.remove_listener("Tracing.tracingComplete", on_done)
    feats = {e["args"].get("feature") for e in events}
    rec["counter4872"] = 4872 in feats
    rec["counter4873"] = 4873 in feats
    return rec


async def detected(browser, url, client):
    rec, shadow = {}, []
    ctx = await context(browser, client)
    await ctx.add_init_script(INIT_A)
    page = await ctx.new_page()
    page.on("console", lambda m: m.text.startswith("__SHADOW__") and len(shadow) < 200 and shadow.append(m.text[10:]))
    try:
        await load(page, url, rec)
    finally:
        await ctx.close()
    out = []
    for s in shadow:
        try:
            e = json.loads(s)
        except Exception:
            continue
        e["stack"] = scrub(e.get("stack", ""))[:600]
        e["frame"] = scrub(e.get("frame") or "")
        out.append(e)
    rec["shadow"] = out
    return rec


async def worker(p, q, out, n):
    browser = cdp = None
    while not q.empty():
        pair = q.get_nowait()
        url, client = pair["page"], pair["client"]
        rec = dict(pair)
        skip = await asyncio.to_thread(dns_check.page_blocked, url)
        if skip:
            rec["skipped"] = skip
        else:
            for attempt in range(2):
                try:
                    if browser is None or not browser.is_connected():
                        browser = await harness.launch(p, CHROME, "before")
                        cdp = await browser.browser.new_browser_cdp_session()
                    rec["plain"] = await asyncio.wait_for(counted(browser, cdp, url, client), 90)
                    rec["A"] = await asyncio.wait_for(detected(browser, url, client), 90)
                    break
                except Exception as e:
                    rec["error"] = clip(scrub(f"{type(e).__name__}: {e}".splitlines()[0]), 200)
                    if browser:
                        try:
                            await asyncio.wait_for(browser.close(), 20)
                        except Exception:
                            pass
                    browser = cdp = None
        out.write(json.dumps(rec) + "\n")
        out.flush()
        print(n, client, rec.get("plain", {}).get("counter4872"), len(rec.get("A", {}).get("shadow", [])),
              rec.get("skipped") or rec.get("error") or "", url, flush=True)
    if browser:
        await browser.close()


async def main():
    pairs_file, out_file = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    done = set()
    if os.path.exists(out_file):
        done = {(r["page"], r["client"]) for r in map(json.loads, open(out_file))}
    q = asyncio.Queue()
    for l in open(pairs_file):
        r = json.loads(l)
        if (r["page"], r["client"]) not in done:
            q.put_nowait(r)
    print("to do", q.qsize(), flush=True)
    async with async_playwright() as p:
        with open(out_file, "a") as out:
            await asyncio.gather(*(worker(p, q, out, i) for i in range(n)))

asyncio.run(main())
