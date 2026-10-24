import argparse
import csv
import hashlib
import json
import math
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "eval" / "sim"))

import run_experiments as experiments
from paracache_sim import SimConfig, load_workload


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return reader.fieldnames, rows


def compare_csv(actual, archived):
    fields, rows = read_csv(actual)
    reference_fields, reference = read_csv(archived)
    if fields != reference_fields:
        raise ValueError(f"CSV schema differs: {actual.name}")
    numeric = set(experiments.METRICS)
    numeric.update(f"{key}_std" for key in experiments.METRICS)
    keys = [field for field in fields if field not in numeric]
    indexed = {tuple(row[key] for key in keys): row for row in reference}
    if len(indexed) != len(reference):
        raise ValueError(f"Duplicate archived configuration: {archived}")
    seen = set()
    checked = 0
    for row in rows:
        key = tuple(row[field] for field in keys)
        if key in seen:
            raise ValueError(f"Duplicate reproduced configuration: {key}")
        seen.add(key)
        expected = indexed[key]
        for field in numeric:
            if not math.isclose(float(row[field]), float(expected[field]),
                                rel_tol=1e-9, abs_tol=1e-10):
                raise ValueError(
                    f"Result differs: {actual.name}, {key}, {field}: "
                    f"{row[field]} versus {expected[field]}"
                )
            checked += 1
    return {"file": actual.name, "matched_rows": len(rows),
            "archived_rows": len(reference), "checked_numeric_values": checked,
            "status": "pass"}


def main():
    parser = argparse.ArgumentParser(description="Reproduce and compare archived ParaCache simulations.")
    parser.add_argument("--preset", choices=["paper", "measured", "both"], default="paper")
    parser.add_argument("--scope", choices=["paper", "all"], default="paper")
    parser.add_argument("--output", type=Path,
                        help="A new output directory; existing paths are rejected.")
    args = parser.parse_args()
    destination = (args.output or ROOT / "reproduced" / f"{args.preset}-{args.scope}").resolve()
    if destination.exists():
        raise FileExistsError(f"Choose a new output directory: {destination}")
    destination.mkdir(parents=True)
    presets = ["paper", "measured"] if args.preset == "both" else [args.preset]
    report = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "platform": platform.platform(),
        "scope": args.scope, "seeds": list(experiments.SEEDS),
        "numeric_comparison": {"relative_tolerance": 1e-9, "absolute_tolerance": 1e-10},
        "source_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in [ROOT / "eval/sim/paracache_sim.py", ROOT / "eval/sim/run_experiments.py"]
        },
        "runs": [],
    }
    for preset in presets:
        experiments.BASE = SimConfig(**experiments.PRESETS[preset])
        experiments.OUT = destination / preset
        experiments.OUT.mkdir()
        workload = load_workload(experiments.BASE)
        archive = ROOT / "eval/sim" / ("out_paper" if preset == "paper" else "out")
        groups = [("e1_placement", experiments.e1_configs()),
                  ("e2_cache", experiments.e2_configs()),
                  ("e3_bandwidth", experiments.e3_configs())]
        if args.scope == "paper":
            cache_configs = [(label, config) for label, config in experiments.e2_configs()
                             if label["part"] == "design" and label["placement"] == "k8s_rr"]
            groups = [("e2_cache", cache_configs), ("e3_bandwidth", experiments.e3_configs())]
        tables = {}
        checks = []
        for name, configs in groups:
            print(f"{preset}: {name}, {len(configs)} configurations x "
                  f"{len(experiments.SEEDS)} seeds x {len(workload)} requests", flush=True)
            tables[name] = experiments.run_grid(name, configs, workload)
            check = compare_csv(experiments.OUT / f"{name}.csv", archive / f"{name}.csv")
            expected_rows = len(configs) * 5
            if check["matched_rows"] != expected_rows:
                raise ValueError(f"Unexpected number of rows: {name}")
            if args.scope == "all" and check["matched_rows"] != check["archived_rows"]:
                raise ValueError(f"Incomplete full-grid reproduction: {name}")
            checks.append(check)
            print(f"  matched {check['matched_rows']} archived rows", flush=True)
        summary_matches = None
        if args.scope == "all":
            experiments.summary(tables["e1_placement"], tables["e2_cache"], tables["e3_bandwidth"])
            summary_matches = ((experiments.OUT / "summary.md").read_bytes()
                               == (archive / "summary.md").read_bytes())
            if not summary_matches:
                raise ValueError(f"Summary differs: {preset}")
        report["runs"].append({"preset": preset, "requests_per_seed": len(workload),
                               "configuration_count": sum(len(configs) for _, configs in groups),
                               "csv_checks": checks, "summary_byte_identical": summary_matches})
    report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["status"] = "pass"
    with (destination / "verification.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(f"PASS: {destination / 'verification.json'}", flush=True)


if __name__ == "__main__":
    main()
