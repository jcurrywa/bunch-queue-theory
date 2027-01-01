import json, sys, collections, numpy as np
rows=[json.loads(l) for l in open(sys.argv[1])]
g=collections.defaultdict(list)
for r in rows: g[(r['n'],r['agg'],r['mode'])].append(r)
print(f"{'n':>7} {'agg':>4} {'mode':<14} {'runs':>4} {'passive mean':>13} {'sd':>6} {'idle%':>6} {'fcoeff':>6} {'all done':>8}")
for k in sorted(g):
    v=g[k]; p=[x['passive'] for x in v]
    print(f"{k[0]:>7} {k[1]:>3}% {k[2]:<14} {len(v):>4} {np.mean(p):>13.1f} {np.std(p):>6.1f} {100*np.mean([x['idle'] for x in v]):>6.1f} {np.mean([x['final_coeff'] for x in v]):>6.2f} {all(x['completed'] for x in v)!s:>8}")
for n in sorted({k[0] for k in g}):
    for agg in sorted({k[1] for k in g if k[0]==n}):
        a=g.get((n,agg,'A-Fixed')); c=g.get((n,agg,'C-ConvAttempt'))
        if a and c: 
            A=np.mean([x['passive'] for x in a]); C=np.mean([x['passive'] for x in c])
            print(f"  n={n} agg={agg}%: C vs A = {100*(A-C)/A:.1f}% lower passive latency")
