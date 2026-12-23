"""Extract the sensitivity runs into flat CSV files (run on the experiment host)."""
import csv, glob, json, os
H = os.path.expanduser("~/structday_cpu_revision_v1/outputs/")
# Rebuilt U10-U12 pools were first built with a wrong nutrient-key order; those instances come from the sens3 reruns.
REBUILT_AGAIN = {"9aa236fbd9ee3a8c", "cc75f7c978bdbf50", "7372adfc7e912a61"}
IN = [("budget_105s_15s", "sens_budget15r", None), ("budget_420s_60s", "sens_budget60", None),
      ("cap_p50", "sens2_cap_p50", None), ("cap_p95", "sens2_cap_p95", None)]
for name, old, new in (("rebuilt_q05_q95", "sens2_base_rebuilt", "sens3_base"), ("rebuilt_q10_q90", "sens2_q10_90", "sens3_q10_90"),
                       ("rebuilt_q025_q975", "sens2_q2_97", "sens3_q2_97")):
    IN += [(name, old, lambda i: i not in REBUILT_AGAIN), (name, new, lambda i: i in REBUILT_AGAIN)]
A = {"cpsat_band": "CP-SAT, default workers", "pymoo_smsemoa_bronze": "SMS-EMOA", "pymoo_rvea_bronze": "RVEA"}
runs, slots = [], []
for name, stem, keep in IN:
    for f in sorted(glob.glob(H + stem + "_cpsat/run_results/*.json") + glob.glob(H + stem + "_evo_shard*/run_results/*.json")):
        d = json.load(open(f))
        if keep and not keep(d["instance_id"]):
            continue
        n = int(d["n_days_delivered"])
        audit = d.get("independent_delivery_audit") or []
        assert len(audit) == n and all(x["verified"] for x in audit), f
        a = A[d["method"]]
        runs.append(dict(setting=name, adapter=a, instance_id=d["instance_id"], seed=d["seed"], delivered_days=n,
            within_range_days=int(d["n_all_bands_days"]), seven_days=int(n == 7), seven_days_all_within=int(n == 7 and d["n_all_bands_days"] == 7),
            first_day_s="" if d["t1_s"] is None else round(d["t1_s"], 3), wall_s=round(d["wall_total_s"], 3), program_error=d.get("program_error") or ""))
        if a.startswith("CP-SAT"):
            for s in d["slots"]:
                slots.append(dict(setting=name, instance_id=d["instance_id"], seed=d["seed"], slot=s["slot"], solver_status=s.get("raw_solver_status"),
                    day_committed=int(s["status"] == "committed"), search_s=round((s.get("solver_timings") or {}).get("search_s") or 0, 4)))
for p, r in (("/tmp/sensitivity_runs.csv", runs), ("/tmp/sensitivity_cpsat_slots.csv", slots)):
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(r[0])); w.writeheader(); w.writerows(r)
    print(p, len(r))