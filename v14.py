#!/usr/bin/env python3
"""
BPQT V14 - large-scale attempt-rate convergence experiment.

Runs BunchQueueModel (bpqt_model.py) at large agent counts, in parallel
processes, saving one JSON record per run so an interrupted job can resume.

Example (pilot, 10k agents, 3 runs/mode, 85% aggression):
    python v14.py --scales 10000 --runs 3 --agg 85 --workers 5 --tag pilot
Example (full):
    nohup python v14.py --scales 5000 20000 50000 --runs 10 --agg 85 --workers 5 --tag v14 > v14.log 2>&1 &
"""
import argparse, json, os, time, resource
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
from bpqt_model import BunchQueueModel, AgentType

MODES = {'A-Fixed': 'fixed', 'B-Random': 'random', 'C-ConvAttempt': 'convergent_attempt'}
# pct_aggressive / pct_normal pairs as used in V12/V13
AGG = {75: (0.75, 0.15), 85: (0.85, 0.10), 90: (0.90, 0.05)}
# Grids for the V13 scales; larger scales keep V13 density (~5.6 cells/agent, h/w ~ 1.43)
V13_GRIDS = {100: (20, 30), 1000: (65, 90), 5000: (140, 200)}

def grid_for(n):
    if n in V13_GRIDS:
        return V13_GRIDS[n]
    cells = 5.6 * n
    w = int(round((cells / 1.43) ** 0.5))
    return w, int(round(cells / w))

def one_run(n, label, agg, run, max_steps, seed):
    w, h = grid_for(n)
    pa, pn = AGG[agg]
    t0 = time.time()
    m = BunchQueueModel(n, w, h, pa, pn, MODES[label], 20, seed=seed)
    m.run(max_steps)
    idle, util, passive, fc = m.get_metrics()
    lat = {t.name: (float(np.mean(v)) if v else None) for t, v in m.latencies.items()}
    return dict(n=n, grid=[w, h], mode=label, agg=agg, run=run, seed=seed,
                passive=float(passive), lat_by_type=lat, idle=float(idle), util=float(util),
                final_coeff=float(fc), model_steps=m.steps, exited=m.exited_count,
                completed=(m.exited_count == n), wall_s=round(time.time() - t0, 1),
                peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scales', type=int, nargs='+', default=[10000])
    ap.add_argument('--agg', type=int, nargs='+', default=[85], choices=list(AGG))
    ap.add_argument('--modes', nargs='+', default=list(MODES), choices=list(MODES))
    ap.add_argument('--runs', type=int, default=10)
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument('--max-steps-factor', type=float, default=1.0,
                    help='max loop iterations = factor * max(3000, 0.5*n); a ceiling only, runs stop when the queue drains')
    ap.add_argument('--tag', default='v14')
    a = ap.parse_args()

    out = f'{a.tag}_results.jsonl'
    done = set()
    if os.path.exists(out):
        for line in open(out):
            r = json.loads(line); done.add((r['n'], r['mode'], r['agg'], r['run']))
    jobs = []
    for n in a.scales:                       # largest scales last; interleave modes so partial results are balanced
        for agg in a.agg:
            for run in range(a.runs):
                for label in a.modes:
                    if (n, label, agg, run) in done: continue
                    seed = (1_000_003 * n + 1009 * agg + run) % (2**32 - 1)   # same seed across modes; wrapped into NumPy's valid range
                    jobs.append((n, label, agg, run, int(a.max_steps_factor * max(3000, 0.5 * n)), seed))
    print(f'{len(jobs)} runs to do ({len(done)} already done), workers={a.workers}', flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers) as ex, open(out, 'a') as f:
        futs = [ex.submit(one_run, *j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            r = fu.result()
            f.write(json.dumps(r) + '\n'); f.flush()
            print(f"[{i}/{len(jobs)} {(time.time()-t0)/60:.1f}min] n={r['n']} {r['mode']:<14} agg={r['agg']}% "
                  f"run={r['run']} passive={r['passive']:.1f} exited={r['exited']}/{r['n']} "
                  f"wall={r['wall_s']}s rss={r['peak_rss_mb']}MB", flush=True)
    print('DONE', flush=True)

if __name__ == '__main__':
    main()
