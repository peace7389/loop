# B6: where a fixed setting is read from the brief instead of the run (2026-12-14)

From s088's review (the operator, 2026-12-14): with `--change-fixed on` a simulation may change the brief's fixed settings, and code that assumed
the brief's values broke. Every place in `harness/` and `checks/` that reads the brief's `system` (or `rdma.values(brief)`) was read. Only s087 and
s088 ran with `--change-fixed on`, so only they can be affected.

## Wrong, fixed

| Place | What it did | Fix |
|---|---|---|
| `checks/baseline/compare.py` | took a run that changed a fixed setting for the brief's | already fixed in 56ef123 (12-14 05:18) |
| `loop.py` `tree_problem`, "this case was already run" | matched simulations by the knobs alone, so one that changed a fixed setting counted as the predicted case (which always runs on the brief's settings, `checks/report_tree/run_prediction.py`) | skips simulations with `fixed_changed`, as the practical answer does since 7fea150 |

The fix changes nothing for s087 or s088: their predicted case (1 km, adaptive, DCTCP) was never run at all
(`checks/after_s088/test_b6.py`, B6.1). It matters when the only simulation at the predicted knobs changed a fixed setting (B6.2).

## Right as they are

| Place | Why it is right |
|---|---|
| `tools.measure` (window start) | reads the run's own `params.json` (`measureFromMs`) |
| `loop.py` `_from_s` (the words for a measurement's start) | names each design's own `measureFromMs` when the mode is on |
| `records.py` (series times) and `tools.py` probe step | read the run's own `simTimeMs` |
| `records.brief_ports`, `rdma.probe_columns`, `loop.py` marking text (`hostGbps`, `fabricGbps`, `leaves`, `spines`, `hostsPerLeaf`) | these settings cannot be opened (`rdma.SAFE`), so every run has the brief's |
| `loop.py` marking text (`kminKb`, `kmaxKb`) | describes the brief's values and says so ("its value is the brief's"); a run's change is shown in its own record (`fixed_body_say`) |
| `rdma.outputs` (`pfc`) | a brief that opens `pfc` keeps every pause measure |
| `loop.py` design check, `fixed_ok`, `beyond_problem` | start from the brief's values on purpose and add the design's changes |
| `loop.py` practical answer (`at_recommendation`) | already skips changed-fixed runs (7fea150) |
| `loop.py` run keys (`tools.same(tools.options(...))`, `as_run`) | include the design's fixed changes |
| `checks/report_tree/run_prediction.py` | runs the predicted case on the brief's settings by design |
| `control.py` (allowed keys, table columns) | names, not values |

## Not this kind of fault

The idle tail of s088's 1000 ms runs (every flow done by about 0.8 s, the average running to 1.0 s) is the goodput measure's own window, not a
read of the brief: it is B5.
