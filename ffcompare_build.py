"""Like ffcompare.py, plus a run (C) in a local Firefox build without `[LegacyOverrideBuiltIns]` on
`HTMLDocument` (whatwg/html#13161): Firefox Nightly pref off (A, A2), pref on (B), local build (C).

Usage: ffcompare_build.py FIREFOX_BINARY URLS.txt OUTDIR [workers]
Resumable: skips URLs already in OUTDIR/results.jsonl.
"""
import hashlib, json, os, sys, threading, queue
from ffcompare import run


def worker(q, outdir, binary, lock):
    while True:
        try:
            url = q.get_nowait()
        except queue.Empty:
            break
        h = hashlib.sha1(url.encode()).hexdigest()[:12]
        rec = {"url": url, "id": h}
        for label, block, b in [("A", False, None), ("A2", False, None), ("B", True, None), ("C", False, binary)]:
            rec[label] = run(url, block, os.path.join(outdir, "shots", f"{h}-{label}.png"), b)
        with lock:
            with open(os.path.join(outdir, "results.jsonl"), "a") as f:
                f.write(json.dumps(rec) + "\n")
        print(h, url, {k: (rec[k].get("load_error"), len(rec[k].get("errors", []))) for k in "A A2 B C".split()}, flush=True)


def main():
    binary, urls_file, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    os.makedirs(os.path.join(outdir, "shots"), exist_ok=True)
    res = os.path.join(outdir, "results.jsonl")
    done = {json.loads(l)["url"] for l in open(res)} if os.path.exists(res) else set()
    q = queue.Queue()
    for url in dict.fromkeys(l.strip() for l in open(urls_file)):
        if url and url not in done:
            q.put(url)
    lock = threading.Lock()
    ts = [threading.Thread(target=worker, args=(q, outdir, binary, lock)) for _ in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    main()
