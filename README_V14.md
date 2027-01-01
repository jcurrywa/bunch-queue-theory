# BPQT V14 - large-scale runs (reconstructed V13 model)

Files: bpqt_model.py (model), v14.py (runner), summarize.py (table).
NOTE: the V13 notebook was lost. bpqt_model.py = V12 model + a reconstructed
'convergent_attempt' mode (reclassify by fraction of steps an agent *decided* to move,
instead of fraction of steps it actually moved). Validated against published V13
numbers at 100 and 1000 agents; see validation notes.

## Setup (Dell)
    source ~/bpqt-env/bin/activate
    pip install mesa numpy
    mkdir -p ~/v14 && cd ~/v14     # put the three .py files here

## Pilot (about 10 min)
    python v14.py --scales 10000 --runs 3 --agg 85 --workers 5 --tag pilot
    python summarize.py pilot_results.jsonl

## Full run (survives closing the browser / SSH)
    nohup python v14.py --scales 5000 20000 50000 --runs 10 --agg 85 --workers 5 --tag v14 > v14.log 2>&1 &
    tail -f v14.log                 # Ctrl-C stops tail only
    python summarize.py v14_results.jsonl

Resumable: rerun the same command and finished runs are skipped.
Output: <tag>_results.jsonl, one JSON record per run (send this file back).
