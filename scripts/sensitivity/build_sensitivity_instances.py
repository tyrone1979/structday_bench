"""Rebuild the 12 instance snapshots for the sensitivity settings.

Provenance record: this script runs inside the private meal-rec-ai research tree with the raw NHANES files,
which are not part of this repository. Its outputs are released under data/sensitivity_instances/.
"""
import ast, copy, hashlib, json, os, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
ROOT = Path.home() / "meal-rec-ai"
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
import pandas as pd
import algo.structure_category as SC
from algo.diet_structure_priors import load_ga_config
from dmp4p_runtime.pool_snapshot import build_pool_snapshot, save_snapshot
from find_bronze_multiobj import load_data

REL = Path.home() / "structday_cpu_revision_v1/outputs/bronze_search_bench/instances/aging_exact_confirm_v1/pools"
PLAN = Path.home() / "structday_cpu_revision_v1/protocol_cpu_revision/cpsat_default.json"
OUT = Path.home() / "sens_build/v3"
SETTINGS = {
    "base": dict(q_lo=0.05, q_hi=0.95, pct="p75"),
    "q10_90": dict(q_lo=0.10, q_hi=0.90, pct="p75"),
    "q2_97": dict(q_lo=0.025, q_hi=0.975, pct="p75"),
    "cap_p50": dict(q_lo=0.05, q_hi=0.95, pct="p50"),
    "cap_p95": dict(q_lo=0.05, q_hi=0.95, pct="p95"),
}

# The pool sampling seed depends on nutrient-key order; meta.json stores keys sorted, so the original order is read from the source list.
ORDER = json.load(open(REPO / "data/sensitivity_instances/target_order.json"))

def as_dict(x):
    if isinstance(x, dict):
        return x
    try:
        return json.loads(x)
    except Exception:
        return ast.literal_eval(x)

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main(names):
    feat = pd.read_csv(ROOT / "outputs/nhanes_release_reconciled_1720_v1/day_features_rebuilt.csv", low_memory=False)
    food, *_ = load_data(str(ROOT / "data/nhanes/data"), rebuild_pool_cache=os.environ.get("REBUILD_CACHE") == "1")
    ids = list(dict.fromkeys(j["instance_id"] for j in json.load(open(PLAN))["jobs"]))
    if os.environ.get("ONLY"):
        ids = [i for i in ids if i in os.environ["ONLY"].split(",")]
    rows = []
    for name in names:
        s = SETTINGS[name]
        cfg = copy.deepcopy(load_ga_config(ROOT / "config/ga_reconciled_v1.yaml"))
        cfg.setdefault("structure", {})["daily_weight_g_max_percentile"] = s["pct"]
        model = SC.fit_category_prior(feat, q_lo=s["q_lo"], q_hi=s["q_hi"], min_stratum_n=40)
        pdir = OUT / name / "category_prior"
        pdir.mkdir(parents=True, exist_ok=True)
        SC.save_category_prior(model, pdir)
        prior = SC.load_category_prior(pdir)
        prior["_active_path"] = str(pdir)
        SC.get_active_category_prior = lambda *a, **k: prior  # personal bands read this prior
        import dmp4p_runtime.pool_snapshot as PS  # pool_snapshot binds the name at import time, so patch it too
        PS.get_active_category_prior = lambda *a, **k: prior
        for iid in ids:
            meta = json.load(open(REL / iid / "meta.json"))
            raw = as_dict(meta["target"]); tgt = {k: raw[k] for k in ORDER[iid]}; assert set(tgt) == set(raw)
            snap = build_pool_snapshot(food, str(meta["structure_key"]), tgt, config=cfg, pool_seed=0, cell_pool_seed=0)
            snap["prior_provenance"] = {"category_sha256": sha(pdir / "prior.json"), **{"setting": name, **s}}
            save_snapshot(snap, OUT / name / "pools" / iid)
            pers_eq = json.load(open(OUT / name / "pools" / iid / "personal.json")) == json.load(open(REL / iid / "personal.json"))
            rel_pm = as_dict(meta["personal_meta"]) if meta.get("personal_meta") else {}
            rows.append(dict(
                setting=name, instance=iid, difficulty=None,
                pool_hash=snap["pool_hash"], released_pool_hash=meta["pool_hash"],
                n_pool=snap["n_pool"], released_n_pool=meta["n_pool"],
                max_daily_g=snap["constraint_spec"]["max_daily_g"],
                released_max_daily_g=as_dict(meta["constraint_spec"])["max_daily_g"],
                n_forbidden=len(snap["forbidden_cells"]), released_n_forbidden=len(meta["forbidden_cells"]),
                g_scale=snap["personal"]["g_scale"], released_g_scale=rel_pm.get("g_scale"), personal_eq_released=pers_eq,
            ))
            print(name, iid, "pool_match", rows[-1]["pool_hash"] == rows[-1]["released_pool_hash"], "cap", round(rows[-1]["max_daily_g"], 3), round(rows[-1]["released_max_daily_g"], 3), flush=True)
    pd.DataFrame(rows).to_csv(OUT / f"summary_{'_'.join(names)}.csv", index=False)

if __name__ == "__main__":
    main(sys.argv[1:] or list(SETTINGS))