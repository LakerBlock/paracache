"""Rebuttal experiments on the ParaCache simulator.

    python run_experiments.py            # measured file sizes, 1 GbE; writes out/
    python run_experiments.py paper      # settings stated in the paper; writes out_paper/

E1  placement policies (incl. the load/locality trade-off lambda, heterogeneous nodes)
E2  cache designs and bounded-capacity eviction (LRU vs DAG-aware)
E3  client bandwidth sensitivity
Every configuration is run with SEEDS seeds; tables report mean ± std across seeds.
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from paracache_sim import DIFFICULTIES, SimConfig, load_workload, simulate

HERE = Path(__file__).resolve().parent
PRESETS = {
    "measured": {},
    # File sizes and the 10 Gb/s intra-cluster network stated in Section VII-A of the paper.
    "paper": {"input_sizes": {"pdf": 5.2, "jpg": 21.3, "jpeg": 21.3, "png": 21.1, "mp3": 11.7, "mp4": 69.6},
              "lan_bw": 1192.0},
}
BASE = SimConfig()
OUT = HERE / "out"
SEEDS = range(5)
HETERO = [1.6, 1.2, 1.0, 0.7, 0.5]      # mean 1.0
METRICS = ("local_hit", "edge_hit", "client_mb", "lan_mb", "writeback_mb", "latency_s", "latency_p95_s")


def _pooled(rows):
    n = len(rows)
    acc = sum(r["acc"] for r in rows) or 1
    lat = sorted(r["latency_s"] for r in rows)
    return {
        "local_hit": sum(r["acc_local"] for r in rows) / acc,
        "edge_hit": sum(r["acc_local"] + r["acc_peer"] for r in rows) / acc,
        "client_mb": sum(r["mb_up"] + r["mb_down"] for r in rows) / n,
        "lan_mb": sum(r["mb_lan"] for r in rows) / n,
        "writeback_mb": sum(r["mb_writeback"] for r in rows) / n,
        "latency_s": sum(lat) / n,
        "latency_p95_s": lat[min(n - 1, math.ceil(0.95 * n) - 1)],
    }


def run_grid(name, configs, workload):
    """configs: list of (label dict, SimConfig). Returns aggregated rows."""
    out = []
    for label, base in configs:
        per_seed = defaultdict(list)            # difficulty -> [metrics per seed]
        for seed in SEEDS:
            rows = simulate(replace(base, seed=seed), workload)
            for d in DIFFICULTIES + ("all",):
                sel = rows if d == "all" else [r for r in rows if r["difficulty"] == d]
                per_seed[d].append(_pooled(sel))
        for d, ms in per_seed.items():
            row = {"exp": name, **label, "difficulty": d}
            for k in METRICS:
                vals = [m[k] for m in ms]
                row[k] = statistics.mean(vals)
                row[k + "_std"] = statistics.stdev(vals) if len(vals) > 1 else 0.0
            out.append(row)
    path = OUT / f"{name}.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    return out


def e1_configs():
    cfgs = []
    for speeds, tag in ((None, "homogeneous"), (HETERO, "heterogeneous")):
        for p in ("k8s_rr", "k8s_lc", "random", "least_loaded", "locality", "load_locality"):
            cfgs.append(({"nodes_kind": tag, "placement": p, "lam": 4.0 if p == "load_locality" else ""},
                         replace(BASE, placement=p, lam=4.0, speeds=speeds)))
    for lam in (0.0, 1.0, 4.0, 16.0, 64.0):
        cfgs.append(({"nodes_kind": "homogeneous", "placement": "load_locality_sweep", "lam": lam},
                     replace(BASE, placement="load_locality", lam=lam)))
    return cfgs


def e2_configs():
    cfgs = []
    for p in ("k8s_rr", "k8s_lc"):
        for mode in ("direct", "edge_wt", "edge_wt_coop", "paracache"):
            cfgs.append(({"part": "design", "placement": p, "mode": mode, "capacity_mb": "inf", "eviction": ""},
                         replace(BASE, mode=mode, placement=p)))
    for cap in (math.inf, 100.0, 60.0, 40.0, 25.0):
        for mode in ("edge_wt_coop", "paracache"):
            for ev in ("lru", "dag"):
                cfgs.append(({"part": "capacity", "placement": "k8s_rr", "mode": mode,
                              "capacity_mb": "inf" if math.isinf(cap) else cap, "eviction": ev},
                             replace(BASE, mode=mode, capacity_mb=cap, eviction=ev)))
    return cfgs


def e3_configs():
    cfgs = []
    for link in ("independent", "shared"):
        for bw in (2.0, 5.0, 10.0, 20.0, 50.0):
            for mode in ("direct", "edge_wt", "edge_wt_coop", "paracache"):
                cfgs.append(({"client_link": link, "client_bw": bw, "mode": mode},
                             replace(BASE, mode=mode, client_bw=bw, client_link=link)))
    return cfgs


# ---------------------------------------------------------------- report

def _fmt(r, k, pct=False, nd=1):
    m, s = r[k], r[k + "_std"]
    if pct:
        return f"{100 * m:.1f}±{100 * s:.1f}"
    return f"{m:.{nd}f}±{s:.{nd}f}"


def _table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def summary(e1, e2, e3):
    md = ["# ParaCache simulation results", "",
          f"Seeds per configuration: {len(SEEDS)}. Values are mean±std across seeds; "
          "hit rates are pooled over all input-file accesses; MB are per request; "
          "latency is the execution phase (first dispatch to final outputs at the client), "
          "LLM planning time excluded.", ""]

    def pick(rows, d="all", **kw):
        return [r for r in rows if r["difficulty"] == d and all(str(r[k]) == str(v) for k, v in kw.items())]

    md += ["## E1 Placement (mode=paracache, 10 MiB/s, unbounded cache)", ""]
    for kind in ("homogeneous", "heterogeneous"):
        md += [f"### {kind} nodes", ""]
        rows = []
        for r in pick(e1, nodes_kind=kind):
            if r["placement"] == "load_locality_sweep":
                continue
            rows.append([r["placement"], _fmt(r, "local_hit", True), _fmt(r, "edge_hit", True),
                         _fmt(r, "lan_mb"), _fmt(r, "client_mb"), _fmt(r, "latency_s", nd=2),
                         _fmt(r, "latency_p95_s", nd=2)])
        md += [_table(["placement", "local hit %", "edge hit %", "LAN MB", "client MB", "latency s", "p95 s"], rows), ""]
    md += ["### lambda sweep of load_locality (homogeneous)", ""]
    rows = [[r["lam"], _fmt(r, "local_hit", True), _fmt(r, "lan_mb"), _fmt(r, "latency_s", nd=2),
             _fmt(r, "latency_p95_s", nd=2)] for r in pick(e1, placement="load_locality_sweep")]
    md += [_table(["lambda", "local hit %", "LAN MB", "latency s", "p95 s"], rows), ""]

    md += ["## E2 Cache designs (10 MiB/s, unbounded cache)", ""]
    for p in ("k8s_rr", "k8s_lc"):
        md += [f"### placement={p}", ""]
        rows = []
        for d in DIFFICULTIES + ("all",):
            for r in pick(e2, d=d, part="design", placement=p):
                rows.append([d, r["mode"], _fmt(r, "local_hit", True), _fmt(r, "edge_hit", True),
                             _fmt(r, "client_mb"), _fmt(r, "lan_mb"), _fmt(r, "latency_s", nd=2)])
        md += [_table(["difficulty", "mode", "local hit %", "edge hit %", "client MB", "LAN MB", "latency s"], rows), ""]
    md += ["### bounded per-node capacity (placement=k8s_rr)", ""]
    rows = []
    for d in ("hard", "expert", "all"):
        for r in pick(e2, d=d, part="capacity"):
            rows.append([d, r["mode"], r["capacity_mb"], r["eviction"], _fmt(r, "edge_hit", True),
                         _fmt(r, "local_hit", True), _fmt(r, "writeback_mb"), _fmt(r, "client_mb"),
                         _fmt(r, "latency_s", nd=2)])
    md += [_table(["difficulty", "mode", "capacity MB", "eviction", "edge hit %", "local hit %",
                   "writeback MB", "client MB", "latency s"], rows), ""]

    md += ["## E3 Client bandwidth (placement=k8s_rr, unbounded cache)", ""]
    for link in ("independent", "shared"):
        md += [f"### client_link={link}", ""]
        rows = []
        for d in ("easy", "hard", "expert", "all"):
            for bw in (2.0, 5.0, 10.0, 20.0, 50.0):
                rs = {r["mode"]: r for r in pick(e3, d=d, client_link=link, client_bw=bw)}
                base = rs["direct"]["latency_s"]
                rows.append([d, f"{bw:g}"] + [f"{rs[m]['latency_s']:.2f} ({base / rs[m]['latency_s']:.2f}x)"
                                              for m in ("direct", "edge_wt", "edge_wt_coop", "paracache")])
        md += [_table(["difficulty", "MiB/s", "direct", "edge_wt", "edge_wt_coop", "paracache"], rows), ""]
    (OUT / "summary.md").write_text("\n".join(md), encoding="utf-8")


def main():
    global BASE, OUT
    preset = sys.argv[1] if len(sys.argv) > 1 else "measured"
    BASE = SimConfig(**PRESETS[preset])
    OUT = HERE / ("out" if preset == "measured" else f"out_{preset}")
    OUT.mkdir(exist_ok=True)
    workload = load_workload(BASE)
    e1 = run_grid("e1_placement", e1_configs(), workload)
    e2 = run_grid("e2_cache", e2_configs(), workload)
    e3 = run_grid("e3_bandwidth", e3_configs(), workload)
    summary(e1, e2, e3)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
