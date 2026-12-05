# Compat impact of not letting named elements shadow `document`'s prototype chain (whatwg/html#10687)

Today `Document` has `[LegacyOverrideBuiltIns]`, so `<form name=cookie>` makes `document.cookie`
return the form. The same goes for every property on `document`'s prototype chain (`Document`,
`Node`, `EventTarget`, `Object.prototype`). The proposal is that named elements never shadow those
properties. The goal is a security property: markup injected into a page can't replace
`document.currentScript`, `document.cookie`, `document.createElement`, … as the page's scripts see
them.

Firefox Nightly has implemented this since Firefox 143
(`dom.document.name_getter_prevent_shadowing.enabled`, on in Nightly only). It covers every Web IDL
member of `HTMLDocument` and its ancestors (attributes, methods, event handlers, constants), plus the
`Object.prototype` names. All numbers below come from files in this repo:
- `summarize.py` recomputes the first run's into `data/summary.json`.
- `summarize_chrome.py` recomputes the Chrome detection's into `data/summary-chrome.json`.
- `summarize_compare.py` recomputes the before/after ratings' into `data/summary-compare.json`.

## Verdict

- In Firefox the change looks web compatible. On 479 desktop page loads (all pages that read a
  shadowed name, minus most of one cluster), 1 page got worse, cosmetically, and 4 improved.
- In Chrome the change also looks web compatible. It breaks one thing: an old calendar script on a
  form named `when`. It's on 30 pages, 4 sites (Mexico's official gazette, Diario Oficial de la
  Federación, on three hosts, and 3 small sites). With the cosmetic page, Chrome makes 11–16 pages
  worse per crawl and client, about 0.00005% of all pages, or 2–4% of the pages that hit Chrome's
  counter. Chrome has `EventTarget.prototype.when` (the Observable API), so without shadowing
  `document.when` is that method and the script throws. Firefox and Safari don't have `when`.
- Everything else scripts read through shadowing is a `Document` attribute, and the scripts expect
  the real property. In practice the change fixes analytics, Google Translate and ad scripts more
  often than it breaks anything.

The `when` breakage is functional (a date picker stops working), but I think it's acceptable:
- It's about 20× under Blink's typical 0.001%-of-page-loads threshold for removals
  ([XSLT intent](https://groups.google.com/a/chromium.org/g/blink-dev/c/CxL4gYZeSJA)). That threshold
  is a field usage rate; the field estimate is similar (the counter's ~0.002% of page loads × 2–4%).
- The change is a security fix, which justifies more breakage than usual.
- 24 of the 30 pages are the gazette, one owner to contact before shipping.

Against: the script looks unmaintained, so the small sites may never fix it. What could overturn
this: breakage only on interaction, or pages the crawl can't see (see How much the data can tell).
A browser that doesn't accept it could leave `EventTarget` (or `when`) shadowable instead. The same
tradeoff comes back for every member added to the prototype chain later (see Variants).

## What this research did

1. Listed every page that hit Chrome's counter for a shadowed `document` property in the
   2026-09-01, 2026-10-01 and 2026-11-01 HTTP Archive crawls: 1,085 pages on 585 sites, root and
   secondary pages, desktop and mobile.
2. Loaded each one in Chrome Canary as the crawl's client, with a script in every frame that logs
   each read or write of a shadowed name. 986 pages read one.
3. Loaded those pages three times in Chrome and, for desktop, also in Firefox Nightly:
   - A and A2: today's behavior, twice. A2 measures the page's own noise: ads, carousels, timing.
   - B: named elements don't shadow.

   The pages that differed beyond noise were reviewed by eye and rated broken, worse, neutral,
   improved, no visible change, or not assessable.
4. Earlier (the first run, sections 1–5 below), the same was done with Firefox only: on the 294
   root pages of the 2026-10-01 crawl, on a Common Crawl sample, and with a local build without
   `[LegacyOverrideBuiltIns]`.

## Results

Before/after on every page and client pair that read a shadowed name, except partcommunity.com
(capped at 6 of 341 pairs, see below). Ratings in `out-chrome/review.csv` and
`out-firefox/review.csv`. Ratings were done per pair; counts are distinct pages (a page rated differently on desktop and mobile
counts in both rows).

| Rating | Chrome, mode B (992 pairs, 720 pages) | Firefox pref on (479 desktop pairs) |
|---|---|---|
| broken | 0 | 0 |
| worse | 31 pages: 30 functional or lost content (`when`), 1 cosmetic | 1 cosmetic |
| improved | 4 | 4 |
| neutral | 1 | 1 |
| no visible change | 677 | 467 |
| not assessable | 10 (load errors, HTTP 403/503) | 6 |

Pages rated worse:

- The `when` calendar script reads `document.when.<select>` with `<form name=when>`.
  - On the Diario Oficial de la Federación (dof.gob.mx, diariooficial.gob.mx,
    diariooficial.segob.gob.mx; 24 pages), the date lookup calendar in the sidebar
    stays at January with no day grid ([review image](out-chrome/review/053.png)).
  - On madhubanmurli.net, the Date/Month/Year picker shows 1 January instead of today, so "Play"
    plays the wrong day's audio ([review image](out-chrome/review/032.png)).
  - On elwierda.co.za, the sidebar calendar and clock stay empty
    ([review image](out-chrome/review/127.png)).
  - On szemelyisegek.hu, the sidebar month calendar is missing
    ([review image](out-chrome/review/481.png)).
- rajhlinky.wz.cz, in both browsers: the free host's floating ad script fails today on
  `<iframe name=body>`. Without shadowing the ad renders, over the restaurant's text
  ([review image](out-firefox/review/153.png)). The first run rated this improved, since the
  script now works. This run rates it worse (cosmetic), since the reader loses text.

Improved:
- zipperenzo.nl (3 pages in Chrome, 2 in Firefox): the Google Translate widget loads; today it fails on
  `<form name=cookie>` ([first run's review image](review/a4c882f7e2a4.jpg)).
- suadmondaily.blogspot.com (both): the sidebar's Translate dropdown and Facebook box render.
- raridurgapura.org (Firefox only, `head`): Translate loads.

This run's review images for these are withheld (gitignored): they show the tester's UI
language.

Two Korean government civil-petition pages (announce.incheon.go.kr, minwon.chungnam.go.kr) throw in
both browsers, with nothing visible on load. Their menu frame's onload `yskmenuck()` reads
`document.forms.urls` from `<form name=forms>`, and without shadowing `document.forms` is the
collection. The function sets hidden fields and then calls its breadcrumb and menu-highlight
helpers, which don't run. Whether that changes anything on interaction wasn't checked.

partcommunity.com (one site template, 341 pairs, 272 pages, `<form name=scripts>` read by gtm.js
and Cloudflare Turnstile): the 6 compared pairs show no visible change in Chrome; in Firefox, 3 show
no visible change and 1 isn't assessable.

## How much the data can tell

- The Chrome before/after covers every page that read a shadowed name in detection, except
  partcommunity.com, so it's a census of the counter's pages in three crawls, not a sample. The
  shares above are those pages over all pages of the client in each crawl (root and secondary),
  from `data/summary-compare.json`.
- Field usage is higher than the crawl can see: chromestatus has the counter at about 0.002% of
  page loads per month (2025-09 to 2026-10). The crawl rate is similar: 458 of 21,394,877 desktop
  pages in 2026-11-01 hit it.
- What would overturn the verdict:
  - breakage only on interaction (form submission, clicks; the Korean pages above);
  - pages behind a login or on intranets, which the crawl doesn't see;
  - pages that read a shadowed name only after detection's 5 s wait after load.
- Safari wasn't tested. It doesn't have `when`, so it would see what Firefox sees on those pages.

## Expansion run (2026-12)

Scope agreed at kickoff:

- Pages: every root and secondary page that hit counter 4872 in the 2026-09-01, 2026-10-01 or
  2026-11-01 crawl, desktop and mobile (`queries/4872-pages-3crawls.sql`, 0.575 TiB). That's 1,085
  distinct pages (329 root, 756 secondary) on 585 sites, in 1,485 page and client pairs (792
  desktop, 693 mobile; `crawl/chrome-pairs.jsonl`), including the first run's 294 pages.
- Detection in Chrome Canary 161 (`detect_chrome.py`), each pair loaded as the crawl's client
  (mobile: 360×640, DPR 3, mobile UA). Each pair was loaded twice:
  - plain, reading from a trace whether Chrome's own counter 4872 fires;
  - with `preload_chrome.js` (mode A, today's behavior) in every frame, logging which names each
    frame reads or writes while a named element shadows them.
- Before/after on pages that access a shadowed name:
  - Chrome: A and A2 with the preload in mode A, and B with it in mode B (named elements don't
    shadow). This covers `when` and other Chrome-only names, child frames and mobile.
  - Firefox Nightly 164: the pref off (A, A2) and on (B), for desktop pages.
- Budget: 3 TiB for the whole expansion, including follow-up queries.
- Origin of `[LegacyOverrideBuiltIns]` on `Document` (web-archeologist):
  - It was added in 2009
    ([f355f4a](https://github.com/whatwg/html/commit/f355f4a44cb833de93a52ce37eed8cc2d5f9c8c2))
    to match IE, tested with `<iframe name=body>`. No site was named.
  - `Window` got the same the same day
    ([3ec3a2c](https://github.com/whatwg/html/commit/3ec3a2c694d452d84ccf9794fc668423b7fef5f1))
    and lost it in 2010 after browser testing
    ([5589d42](https://github.com/whatwg/html/commit/5589d4236f27ecc643c3b97f5d4f7080ba8ce721)).
  - In whatwg/html#2212 (2018), bzbarsky noted IE no longer seemed to do it on `Document`.

### Checking the preload

Chrome has no switch for the change, so `preload_chrome.js` emulates it. Blink installs named items
as own native data properties on the `document` wrapper, so the preload defines non-configurable
own accessors for every name in `props.py`, which win over them.
- Mode A returns what Chrome returns today: the element, an `<iframe>`'s window, or a list.
- Mode B returns the prototype's value.

`test/run_chrome_preload_test.py` checks it on `test/chrome-preload-test.html`, including a
cross-origin child frame: mode A matches Chrome without the preload, and mode B matches Firefox
Nightly with the pref on. Two known differences come from the accessor being non-configurable:
- several elements with one name give an `Array` in mode A, where Chrome gives an `HTMLCollection`;
- `delete document.<name>` returns false after a page redefines it.

`sanity/sanity.html` (`<form name=cookie>`, `<form name=hidden>`) checks each setup at the start of
each comparison run.

### Detection results

`data/summary-chrome.json`, per pair:

| State | Pairs |
|---|---|
| counter fired, access seen in the top-level document | 1,252 |
| counter fired, access seen in a child frame only | 73 |
| counter fired, no access seen | 3 |
| counter didn't fire, access seen (load timeouts on the plain visit) | 2 |
| counter didn't fire, no access seen (page changed since the crawl, or access needs more) | 78 |
| page didn't load (no DOMContentLoaded in 30 s, both visits) | 76 |
| error | 1 |

986 of the 1,085 pages read a shadowed name. Names, by pages:

| Name | Pages | Main callers |
|---|---|---|
| `scripts` | 328 | gtm.js and Cloudflare Turnstile on partcommunity.com (272 pages) |
| `forms` | 293 | inline scripts on one Australian car-dealer site template (284 pages) |
| `cookie` | 139 | Matomo, gtag.js |
| `hidden` | 106 | gtag.js, reCAPTCHA, jQuery, Yandex Metrica |
| `title` | 46 | analytics.js, gtag.js |
| `when` | 30 | the calendar script above, 4 sites |
| `body`, `head`, `all`, `links`, `domain`, `images`, `constructor`, `referrer` | 13, 9, 8, 5, 5, 2, 1, 1 | jQuery, widgets, ad scripts; `constructor` is Yandex Metrica's watch.js on meteonova.ru |

The first run's 122 pages that loaded in Firefox without a detected access are explained by page
(`first_run_pages_by_page`):
- 110 read a shadowed name in Chrome's top-level document. 109 of those are partcommunity.com,
  which Firefox detection didn't see read `scripts`; why wasn't investigated.
- 2 read one only in a child frame, which the first run's detection didn't cover.
- 1 hit the counter with no access seen.
- 9 didn't hit the counter in Chrome either.

### Comparison sample

`make_compare_sample.py` writes `data/compare-chrome.jsonl`: every pair with an access, except
partcommunity.com, capped at 6 pairs since it's one template. That's 992 pairs: 875 top-level, 73
child frame only, and 44 with a name other than a `Document` attribute (`when`, `constructor`).
Its polling loop missed the last 114 detection rows. They were found by checking coverage before
the analysis and compared afterwards.

`compare.py` (Chrome) and `compare_firefox.py` (desktop pairs) loaded each pair as A, A2 and B with
a full-page screenshot, text and errors (`out-*/results.jsonl`). `analyze.py` auto-rated pairs
within the A/A2 noise (`out-*/auto.csv`) and wrote A|B images for the rest (`out-*/review/`, A
left, B right): 108 in Chrome and 48 in Firefox. Reviewer agents rated those, and the worse and
improved ratings were spot-checked by eye. Two Chrome pairs were rechecked live, twice before and
twice after (`out-chrome/recheck/`): shikokuhenro-tomonokai.jp, whose first B load was
rate-limited, and justfit.ch.

Scripts changed mid-run, and the affected rows were rerun:
- `harness.py`'s measurement now reads `title`, `body` and the rest through `document`'s prototype
  chain. Shadowing broke the direct reads, and some pages replace the `Document` global.
- The preload's stack capture once cut off the page's caller.

## First run (2026-11): Firefox only

### 1. Use counter and HTTP Archive

Chrome's `DOMClobberedShadowedDocumentPropertyAccessed` (4872) fires when the `document` named
getter returns an element for a name that `GetRealNamedPropertyInPrototypeChain` also finds. That
covers the whole prototype chain, including `Object.prototype` and properties scripts add to the
prototypes
([`local_window_proxy.cc`](https://chromium.googlesource.com/chromium/src/+/6ca4e60b94475/third_party/blink/renderer/bindings/core/v8/local_window_proxy.cc#606)).
On chromestatus it averaged about 0.002% of page loads per month from 2025-09 to 2026-10.

`queries/4872-pages.sql` (2026-10-01 crawl, root pages, 114 GB processed) returns 268 desktop and
196 mobile pages that hit 4872 (out of 11,650,352 and 15,366,242 root pages), 294 distinct URLs.

### 2. Common Crawl

`scan.py` looked at 255,716 HTML responses in 12 WARCs from CC-MAIN-2026-39 for named elements
whose name is on `document`'s prototype chain in Chrome Canary 158, Firefox Nightly 161 or
Safari TP (`props.py`). "Named elements" follows the HTML Standard's named getter filter:
`embed`/`form`/`iframe`/`img`/`object` with `name`, `object` with `id`, `img` with `id` and a
non-empty `name`. 24 pages have one:
- 23 with `Document` attribute names (`links`, `domain`, `cookie`, `forms`, `fonts`, `body`,
  `title`);
- 1 with a method name (`<form name=write>` on a zboard page, whose submit handler gets the form
  via `this`).

None of the 24 has an inline script reading `document.<name>`.

### 3. Detection in Firefox

`preload.js` (a WebDriver BiDi preload script, Firefox Nightly with the pref off) defines an own
accessor on `document` for every name in `props.py`. Own properties take priority over named
properties, so the accessor sees every get and set. It logs those made while a matching named
element exists and returns the prototype's value. `test/preload-test.html` checks it against the
pref: same results in the top-level document. The preload didn't run in child frames.

`detect.py` loaded the 294 HTTP Archive URLs (31 hit the 30 s load timeout; events up to then are
recorded) and the 24 Common Crawl URLs. 142 of the HTTP Archive pages accessed a shadowed name.
The other 152 didn't: 30 of them hit the timeout first, and 122 loaded without one (see Detection
results above for what Chrome saw on them). The pages that did access one:

| Name | Pages (HTTP Archive) | Main callers |
|---|---|---|
| `hidden` | 57 | gtag.js, jQuery 3.5.1, Yandex Metrica, Bootstrap |
| `cookie` | 47 | Matomo, gtag.js, GTM, Cookiebot, analytics.js |
| `title` | 16 | analytics.js, gtag.js, ga.js |
| `scripts` | 11 | gtm.js |
| `body` | 5 | jQuery, jstree, ad scripts |
| `head` | 5 | jQuery, Font Awesome, wp-emoji, widgets |
| `when` | 3 | same-site calendar script (relies on getting the form) |
| `all`, `forms`, `domain`, `images`, `links` | 2 each | fbevents.js, ga.js, Dreamweaver `MM_*` helpers, old sniffing |

Common Crawl pages: `domain` (3) and `cookie` (2), with 2 load errors. Nearly all callers are
libraries that expect the real property.

Script-added properties: the preload only covers built-in names, but counter 4872 also fires for
properties that scripts add to the prototypes. `detect_expando.py` loaded the 294 HTTP Archive URLs
again (30 hit the load timeout and were still checked). About 6 s after load, it compared the own
property names of each object on `document`'s prototype chain with the same objects on
example.com, then matched new names against the named elements' names (`test/expando-test.html`
checks it). One page added properties (spareparts.paus.de: `clone`, `concat`, `forEach`, `map`, …
on `Object.prototype`), 157 had named elements, and no name matched.

### 4. Before/after in Firefox Nightly

`ffcompare.py` loaded each of the 147 pages that accessed a shadowed name (142 HTTP Archive, 5
Common Crawl) three times at 1366×900: A and A2 with the pref off, B with it on. It recorded JS
errors, text length, scroll size and a full-page screenshot. `ffanalyze.py` flagged 16 pages where
B differs from A beyond the A/A2 noise (`out/flags.json`). `review/` has an A|B image per flagged
page (A left, B right), and `review/ratings.csv` has the ratings:

| Rating | Pages |
|---|---|
| broken / worse | 0 |
| improved (visible) | 2 |
| no visible change | 14 (6 lose a script error, 8 noise or measurement artifacts) |

- zipperenzo.nl: today cookie code fails on `<form name=cookie>`, and the hero images and Google
  Translate widget don't load; with blocking they do
  ([review image](review/a4c882f7e2a4.jpg)).
- rajhlinky.wz.cz: today the host's floating ad script fails on `<iframe name=body>`; with
  blocking it renders ([review image](review/4d9092e1fa33.jpg)). The expansion rates this worse,
  see Results.

### 5. Local build without `[LegacyOverrideBuiltIns]`

`ffcompare_build.py` loaded the same 147 pages four times: Firefox Nightly with the pref off (A,
A2) and on (B), as above, and a local Firefox build that drops `[LegacyOverrideBuiltIns]` from
`HTMLDocument` ([bug 1923580](https://bugzil.la/1923580)), labeled C. `ffanalyze.py` flagged 16
pages for each of B and C (`out-build/flags-B.json`, `out-build/flags-C.json`). 13 are flagged for
both, with the same script errors gone, including zipperenzo.nl and rajhlinky.wz.cz. The other
three each way only read `cookie`, `hidden` or `title`, which B and C both protect, and their
differences are noise:
- for C: an 8px height difference, slideshow timing and an extra CSP report-only message;
- for B: a React hydration error and pixel differences.

On these pages, C breaks nothing that B doesn't.

## Variants

- Drop `[LegacyOverrideBuiltIns]` from `Document` (Web IDL's default named property visibility).
  Nothing on the prototype chain is shadowed, including members added later and properties scripts
  add. It's the simplest spec change. But each new member on `Document`, `Node`, `EventTarget` or
  `Object.prototype` then also stops pages that use that name for a form from finding it. `when`
  shows this: Chrome added it while shadowing still kept those pages working, and they'd break
  only when shadowing goes.
- Protect only `Document`'s own members (or a fixed list, e.g. today's standard members): every
  name scripts read in this data except `when` and `constructor` (one page, no visible change) is a
  `Document` attribute, so this keeps all the
  improvements and avoids the `when` breakage. New members on the protected interfaces then aren't
  shadowable, and new members elsewhere stay as safe to add as today, but aren't protected against
  clobbering.

Firefox's implementation is between the two: every Web IDL member at build time (so new members are
covered as they ship), but not script-added properties. No page in this data shadows a
script-added property, so the before/after comparison applies to dropping `[LegacyOverrideBuiltIns]`
too.

With the `when` breakage acceptable, I'd recommend dropping `[LegacyOverrideBuiltIns]`. It meets the
goal fully, and the `Document`-only variant would keep `Node` and `EventTarget` members such as
`appendChild` and `addEventListener` clobberable just to spare four sites.

## Not covered

- Accesses after load or on interaction (form submission, clicks).
- Firefox was compared on desktop pages only. Chrome was Canary 161, while the crawl runs Chrome
  stable.
- Script-added properties were checked in Firefox only (a polyfill that only runs in Chrome or
  Safari would be missed), and only those still present about 6 s after load.
- 76 pairs didn't load in Chrome within 30 s, and 78 loaded without the counter firing.
- Firefox's per-name telemetry for all properties (Firefox 143 until its removal in 2026-09) isn't
  public.

## Reproduce

This research was done with the [`httparchive` skill](https://github.com/zcorpan-ai/web-platform-skills/blob/main/docs/httparchive.md) (the expansion with 0.42.0 (6358d90); the first run's version wasn't recorded). The steps below are standalone and rerun the same analysis without the skill.

```sh
python3 -m venv .venv && .venv/bin/pip install warcio selectolax selenium pillow playwright pyobjc-framework-Vision nudenet
bq query --use_legacy_sql=false --format=csv --max_rows=100000 < queries/4872-pages.sql > queries/4872-pages.csv
.venv/bin/python scan.py data/cc-hits.jsonl ~/git/commoncrawl/cc-data/CC-MAIN-2026-39/*.warc.gz
.venv/bin/python test/run_preload_test.py
.venv/bin/python detect.py data/httparchive-urls.txt data/detect-httparchive.jsonl 4
.venv/bin/python detect.py data/cc-urls.txt data/detect-cc.jsonl 4
.venv/bin/python detect_expando.py data/httparchive-urls.txt data/detect-expando-httparchive.jsonl 4
.venv/bin/python ffcompare.py data/compare-urls-0.txt out   # and -1, -2, -3
.venv/bin/python ffanalyze.py out > out/flags.json
.venv/bin/python ffcompare_build.py FIREFOX_BINARY <(cat data/compare-urls-*.txt) out-build
.venv/bin/python ffanalyze.py out-build B > out-build/flags-B.json
.venv/bin/python ffanalyze.py out-build C > out-build/flags-C.json
python3 summarize.py

# Expansion
bq query --use_legacy_sql=false --format=csv --max_rows=100000 < queries/4872-pages-3crawls.sql > queries/4872-pages-3crawls.csv
.venv/bin/python test/run_chrome_preload_test.py
.venv/bin/python detect_chrome.py crawl/chrome-pairs.jsonl data/detect-chrome.jsonl 6
python3 summarize_chrome.py
python3 make_compare_sample.py
.venv/bin/python compare.py CHROME_BINARY data/compare-chrome.jsonl out-chrome --concurrency 3
.venv/bin/python compare_firefox.py FIREFOX_BINARY data/compare-chrome.jsonl out-firefox --concurrency 2
python3 redact_pages.py out-chrome/results.jsonl out-firefox/results.jsonl data/compare-chrome.jsonl
.venv/bin/python nsfw_check.py out-chrome && .venv/bin/python analyze.py out-chrome
.venv/bin/python nsfw_check.py out-firefox && .venv/bin/python analyze.py out-firefox
python3 summarize_compare.py
```

`redact_pages.py` replaces page URLs and hosts that contain a term from the tester's location with
`pair:<N>` (`pages.py` resolves them). `data/cc-hits-v1.jsonl` is an earlier scan whose prefilter
matched lowercase attribute names only; the final scan found the same 24 pages. `ff_probe.py`
showed that Firefox's "shadowing blocked" console warning doesn't reach WebDriver BiDi, which is
why detection uses a preload.

## License

MIT, see [LICENSE](LICENSE), for the scripts, analysis and text written for this research. Content from the crawl and the live web (`queries/`, `crawl/`, screenshots, page snippets) and third-party code (`vendor/`) belongs to its owners and isn't covered.
