"""compare.py for Firefox (harness_firefox.Session): A and A2 with the pref off, B with it on, desktop.
One before and one after session per slot, in threads. Appends to <out-dir>/results.jsonl in
compare.py's shape; resumable.
Usage: compare_firefox.py <firefox> <sample.jsonl> <out-dir> [--concurrency N]"""
import argparse, json, os, queue, threading
os.environ['FIREFOX_PREF_ONLY'] = '1'  # before importing change (via harness)
import harness, harness_firefox

ap = argparse.ArgumentParser()
ap.add_argument('firefox')
ap.add_argument('sample')
ap.add_argument('out_dir')
ap.add_argument('--concurrency', type=int, default=4)
args = ap.parse_args()
os.makedirs(f'{args.out_dir}/shots', exist_ok=True)
results_path = f'{args.out_dir}/results.jsonl'
done = set()
if os.path.exists(results_path):
    done = {(r['page'], r['client']) for r in map(json.loads, open(results_path))}
lock = threading.Lock()
q = queue.Queue()
for i, l in enumerate(open(args.sample)):
    r = json.loads(l)
    if r['client'] == 'desktop' and (r['page'], r['client']) not in done:
        q.put((i, r))
print('to do', q.qsize(), flush=True)


def slot():
    with harness_firefox.Session(args.firefox, 'before') as before, harness_firefox.Session(args.firefox, 'after') as after:
        while True:
            try:
                idx, r = q.get_nowait()
            except queue.Empty:
                return
            visits = {}
            order = ['A', 'B', 'A2'] if idx % 2 else ['A', 'A2', 'B']
            for tag in order:
                s = after if tag == 'B' else before
                visits[tag] = s.visit(r['page'], 'desktop', shot=f"{args.out_dir}/shots/{idx}-{tag}.png")
            a, a2, b = visits['A'], visits['A2'], visits['B']
            res = {'idx': idx, **r, 'order': ''.join(order), **visits,
                   'textRatioAA2': harness.text_ratio(a, a2), 'textRatioAB': harness.text_ratio(a, b),
                   'pixAA2': harness.pixel_diff(a.get('shot'), a2.get('shot')),
                   'pixAB': harness.pixel_diff(a.get('shot'), b.get('shot'))}
            with lock, open(results_path, 'a') as f:
                f.write(json.dumps(harness.scrub_record(res)) + '\n')
            print(idx, res['textRatioAB'], res['pixAB'], r['page'], flush=True)


ts = [threading.Thread(target=slot) for _ in range(args.concurrency)]
for t in ts:
    t.start()
for t in ts:
    t.join()
