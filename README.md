# StructDay-Bench

Public **benchmark artifacts and executable baseline runtime** for structure-conditioned, fixed-portion, **multi-day** dietary optimization under a wall-clock protocol. **No new algorithm.**

Paper / LaTeX / Access template / paper-build scripts are **not** hosted here. They live in the private research tree on Gitee (`meal-rec-ai`, path `manuscript/structday_bench_access_v1/`).

## Contents

| Path | Content |
|------|---------|
| `data/instances/pools/` | Frozen confirmatory panel (~30 MB, 12 units × pool/meta/personal) |
| `protocol/` | Wall-clock evaluation protocol; panel IDs are in `data/instances/manifest.csv` |
| `config/ga_reconciled_v1.yaml` | Shared GA / evaluator config used by the confirmatory runs |
| `dmp4p_runtime/` | Validator, shared evaluation layer, released baseline adapters, and resumable batch runtime |
| `algo/` | Minimal dependency modules required by the released runtime |
| `scripts/` | Build job plan, run batch, verify data, and rebuild tables |
| `environment.yml` | Reproducible runtime environment |
| `results/` | Aggregate baseline tables + official summary JSON (existing algos only) |
| `docs/DATA_PIPELINE.md` | NHANES raw XPT → cohort → targets → pools → instances |
| `results/cpu_revision/` | CPU-host comparison reported in the revised paper (1320 runs) |
| `results/sensitivity/` | Sensitivity runs (756 runs) and their CP-SAT slot records |
| `data/sensitivity_instances/` | Instances of the sensitivity settings (quantile levels and daily-limit percentile) |
| `scripts/sensitivity/` | Builder and extraction scripts for the sensitivity analysis |

## Quick start (reproduce confirmatory panel)

Use Linux (the batch runner uses POSIX file locks and signals). CUDA is optional; the ledger records the selected device and timing. A 10-method short CPU execution check and two RVEA schedule tests passed on the reference Linux environment. A complete rerun is hardware-dependent.

```bash
conda env create -f environment.yml
conda activate structday-bench

# 1) Check the 12 frozen pools match data/instances/manifest.csv
python3 scripts/verify_data.py

# 2) Check the plan without invoking a solver
python3 scripts/run_benchmark.py --dry-run

# 3) Full confirmatory rerun (long wall-clock; resume-safe)
python3 scripts/run_benchmark.py --out outputs/confirm_rerun --resume
```

Helpers:

```bash
python3 scripts/build_job_plan.py -o outputs/job_plan.json
```

The packaged default is **12 units × 10 methods × 3 seeds** (360 jobs). Budgets: 210 s task / 30 s slot / 7 days; nominal serial upper bound is 21 hours before overhead. Checkpoints are written per committed day and run. Restart the same command with `--resume`; code, configuration, pools, and plan must match the saved fingerprint.

**RVEA implementation:** `rvea` invokes wall-clock APD progress and reference adaptation. Its module matches the SHA256 stored in the completed experiment's freeze record (see `protocol/rvea_source_provenance.json`). The generation-fraction results remain a stored diagnostic; the released default uses the wall-clock schedule. A short execution check is available as `python scripts/smoke_runtime.py`; it does not repeat the complete published ledger.

The reference execution environment was Linux with Python 3.11.10, NumPy
2.0.2, pandas 2.2.3, OR-Tools 9.15.6755, and PyTorch 2.9.0/CUDA 12.8. CPU
execution is supported for verification and reruns, but wall-clock outcomes
are hardware-dependent and must not be substituted for the reported ledger.

## Revised results (runtime-v1.1.0)

### CPU-host comparison

The revised paper reports a rerun on one CPU host without a GPU (Dell Precision 7920,
two Intel Xeon Gold 5218B, 64 hardware threads): ten adapters × 12 instances × seeds 0–9
(1200 primary runs) and 120 control runs of CP-SAT with one search worker. The nine
evolutionary adapters ran as eight concurrent processes with `OMP_NUM_THREADS=4`;
default-worker CP-SAT ran alone. All 1320 runs completed without a program error, and
all 7221 committed days passed independent float64 reconstruction.

`results/cpu_revision/` holds `run_level.csv` (one row per run), `day_level.csv`
(one row per committed day), `cpsat_slots.csv` (status and timings of every CP-SAT slot),
and `committed_plans.json.gz` (selected candidate IDs per day).

This release adds two runtime changes used by those runs: the batch plan can set
`cpsat_num_search_workers`, and each slot record stores the raw solver status,
solver version, and timings.

### Sensitivity analysis

Three constants were varied one at a time with default-worker CP-SAT, SMS-EMOA, and RVEA,
seeds 0–2 (108 runs per setting):

| Setting | Instances |
|---|---|
| Budget 15 s slot / 105 s task | released |
| Budget 60 s slot / 420 s task | released |
| Daily food-weight limit at p50 / p95 | released pools; only `max_daily_g` changes (`data/sensitivity_instances/cap_p50`, `cap_p95`, `meta.json` only) |
| Quantiles 5/95 (control) | rebuilt; identical to the released pools, row for row and by hash |
| Quantiles 10/90 and 2.5/97.5 | rebuilt (`data/sensitivity_instances/q10_90`, `q2_97`, with the refitted category prior) |

`results/sensitivity/sensitivity_runs.csv` has one row per run and
`sensitivity_cpsat_slots.csv` one row per CP-SAT slot. The control instances equal the
released ones and are not duplicated. Checksums of every instance file are in
`data/sensitivity_instances/sha256.csv`. To run a quantile setting, build the plan with
`scripts/build_job_plan.py --snapshot-prefix` pointing at its `pools/` folder. For a
daily-limit setting, copy the released pools and replace each `meta.json`.

The pool sampling seed depends on the order of the nutrient keys in the target.
`meta.json` stores the target with sorted keys, so the original order is kept in
`data/sensitivity_instances/target_order.json`; rebuilding with sorted keys gives
different pools for U10–U12. `scripts/sensitivity/build_sensitivity_instances.py`
records how the instances were built; it needs the private research tree and the raw
NHANES files and is not runnable from this repository alone.

## Results of the original submission

### Numerical audit (29 October 2026)

The frozen logs contain 396 runs: 360 primary baseline runs and 36
generation-fraction RVEA diagnostic runs. Independent reconstruction verified
all 2,170 committed days (1,955 primary and 215 diagnostic) against the shared
hard gate, meal floors, and cross-day food-ID exclusion. Compact records with
selected candidate IDs are released in results/committed_plans.json.gz.

The audit corrected the wall-clock RVEA time column: 12 incomplete tasks had
missing wall time, and the other 24 rows held time to the seventh day rather
than final task wall time. The corrected mean task wall time is 180.2 s.
Delivered-day and all-band counts are unchanged.

The conformity intervals now resample all 12 units, including zero-delivery
units. They are descriptive unit-bootstrap intervals, not paired significance
tests.

The verified ban-coverage table counts removed candidate rows rather than
dividing food-ID counts by row counts. After seven commitments, the 220
complete primary tasks had removed 20.3–55.1% of initial candidate rows
(median 35.2%). These conditional measurements do not isolate the causal
effect of the ban. Details are in results/audit/final_consistency_audit.json.

Aggregate tables under `results/tables/` (no new solvers):

- `method_summary_noblex.csv` — method totals (days / all-band / ge7)
- `run_level_noblex.csv` — per-run rows
- `by_difficulty.csv`, `panel_units.csv`, `panel_meta.csv`

## Benchmark claim (protocol + comparison)

1. NHANES raw files → optimization **inputs** (documented pipeline).
2. Frozen evaluation **protocol** (budgets, panel, metrics).
3. **Existing** MOEA / GA / CP baselines on the same instances.
4. Compare delivered days and all-band conformity; retain failures.

## License

- Aggregate evaluation tables: CC BY 4.0.
- Frozen confirmatory pools: research reuse under the same terms as this repo’s LICENSE; upstream NHANES / FNDDS remain under NCHS / USDA terms (raw XPT not redistributed).

## Scope of the code release

This repository contains only the common benchmark runtime and the baseline
adapters selected by `scripts/build_job_plan.py`. It excludes unrelated
research algorithms from the parent development tree.  The released runtime is
enough to validate stored plans and to execute the complete confirmatory ledger
from the frozen snapshots.
