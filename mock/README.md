# ParaCache Simulation Experiment Code and Results

This package collects the discrete-event simulation experiments for ParaCache. It contains the simulator, the experiment driver, 600 FileAgentBench reference plans, archived results for two parameter presets, and entry points for reproduction and verification. The results currently used in the paper are in `eval/sim/out_paper/`; the extracted traffic and bandwidth data are in `paper_results/`.

The simulation replays the reference plans to exercise tool dependencies, file acquisition, the execution queue, and result delivery, in order to study the effect of file transfer strategy and client bandwidth on the execution phase. Running it requires only the Python 3.10 or newer standard library; the plan files are included in the package, so it runs offline and needs no Kubernetes, LLM API, application service, or binary input files.

## 1. File Index

| Path | Contents |
|---|---|
| `eval/sim/paracache_sim.py` | Original discrete-event simulator, preserved byte for byte |
| `eval/sim/run_experiments.py` | Original E1/E2/E3 experiment driver and summarizer, preserved byte for byte |
| `eval/database/data/test_data_{easy,medium,hard,expert}.json` | 150 reference plans per difficulty, 600 in total |
| `eval/sim/out_paper/` | Three CSVs and `summary.md` under the paper parameter preset |
| `eval/sim/out/` | Three CSVs and `summary.md` under the preset configured from the sample file sizes |
| `paper_results/cache_comparison.csv` | All/Expert data corresponding to Table VII of the current paper, with unrounded values retained |
| `paper_results/bandwidth_speedup.csv` | Cooperative/ParaCache bandwidth data required by Table VIII of the current paper, plus speedup relative to No Backend |
| `reproduce.py` | Reproduces the experiments in a new directory and checks each item against the archived CSVs; runs the paper-related portion by default |
| `SOURCE_MANIFEST.json` | Source file paths, sizes, modification times, and SHA-256, plus the derivation rules for the derived tables |
| `verification/full_reproduction.json` | Reproduction and verification record produced at packaging time, for all experiment configurations under both presets |
| `SHA256SUMS.json` | SHA-256 list of the files in the package, excluding the list itself |

The historical parameter name in `out` is `measured`, which means the simulator used the sample file sizes recorded in the code. The execution times, cache behavior, and network results under that name are still produced by the simulator. Table numbers in this document follow `tsc_revised.tex` at packaging time, whose SHA-256 is recorded in the source file manifest.

## 2. Quick Reproduction

After unpacking, enter the package root directory and run:

```bash
python3 reproduce.py
```

This uses the `paper` preset by default: it runs the four file transfer strategies under fixed round-robin placement, plus the full bandwidth sweep for both the independent and shared client link. Output is written to a newly created `reproduced/paper-paper/`; each table is compared against the archived result immediately after it is generated. On success a `verification.json` is produced.

Reproduce all E1/E2/E3 configurations under both presets:

```bash
python3 reproduce.py --preset both --scope all --output reproduced/full-run-1
```

Reproduce only the configurations under the sample-file-size preset:

```bash
python3 reproduce.py --preset measured --scope all --output reproduced/measured-run-1
```

Specify a new output directory on subsequent runs, for example `reproduced/full-run-2`. The entry point refuses to use an existing path, and the archived CSVs stay untouched. The same configurations were fully reproduced in the packaging verification environment under Python 3.10.12; see `verification/full_reproduction.json` for the detailed record. The comparison tolerances are a relative `1e-9` and an absolute `1e-10`; across Python versions, the auxiliary random number implementation and floating-point details may affect the last few digits.

The original driver can also be run directly:

```bash
cd eval/sim
python3 run_experiments.py paper
```

The original program writes to and overwrites `out_paper/` in that directory. Use `reproduce.py` from the package root if you want to keep the archived results. Run without arguments, the original program uses the `measured` preset and writes to `out/`.

## 3. Workload and Common Settings

| Setting | Value or rule |
|---|---|
| Reference plans | 600; 150 each for Easy/Medium/Hard/Expert |
| Tool calls per plan | 2 / 4 / 6 / 8 |
| Final evaluation tools | 6 document, 10 image, 5 audio, 21 in total |
| Nodes and execution capacity | 5 nodes, 4 execution slots per node |
| Request arrival | 10 concurrent requests per batch; the next batch starts after the whole batch completes |
| Execution mode | Submitted in parallel once dependencies are ready; queued when a node has insufficient execution slots |
| Placement used for the paper results | `k8s_rr`, selecting a node round-robin by application type |
| Session management | Files are isolated per request and removed from all nodes when the request ends |
| Random seeds | `0, 1, 2, 3, 4` |
| Default client rate | 10 MiB/s |
| Client bandwidth sweep | 2, 5, 10, 20, 50 MiB/s |
| Fixed transfer latency terms, client / intra-cluster | 0.02 s / 0.002 s |
| Storage setting for the paper traffic and bandwidth results | No capacity limit |

The final benchmark plans use document, image, and audio tools. The video extensions and parameters in the code are generic support items; the 600 plans contain no video tool tasks.

### Two Presets

| Item | `paper` → `out_paper/` | `measured` → `out/` |
|---|---:|---:|
| PDF input size | 5.2 MiB | 15,513,995 bytes / 2^20 |
| JPEG input size | 21.3 MiB | 5,554,547 bytes / 2^20 |
| PNG input size | 21.1 MiB | 4,767,276 bytes / 2^20 |
| MP3 input size | 11.7 MiB | 11,650,187 bytes / 2^20 |
| Intra-cluster transfer rate | 1192 MiB/s, about 10 Gb/s | 110 MiB/s |

`paper` interprets the file size values listed in the paper as MiB. Some fields in the code and in the historical CSVs are named `_mb`, but the actual unit is MiB; the actual units of `client_bw` and `lan_bw` are both MiB/s. 1 MiB = 2^20 bytes.

### Tool Timing and Output Sizes

Execution time uses `(base time + time per MiB × input MiB) × random factor / node speed`:

| Tool type | Base time | Time per MiB of input |
|---|---:|---|
| Document | 0.8 s | 0.10 s/MiB |
| Image | 0.4 s | 0.20 s/MiB |
| Audio | 0.8 s | 0.25 s/MiB |

The random factor is a log-normal distribution with mean 1 and coefficient of variation 0.3. File sizes propagate from the input size and the per-tool ratios; multiple outputs split the total output size evenly by default. The ratios for crop, resize, edge detection, and audio trimming are 0.75, 0.5, 0.6, and 0.5 respectively; the waveform plot is fixed at 0.3 MiB. Extension conversion factors include MP3→WAV at 10, WAV→MP3 at 0.1, JPEG→PNG at 2.5, and PNG→JPEG at 0.4. See `build_request()`, `_ext_mult()`, and `SimConfig` for the complete rules.

The reference plans determine tool dependencies and the final delivered files; tool timing and output sizes use the model parameters above. The simulated latency covers the execution queue, processing, transfer, and final delivery. The LLM planning and analysis phases are not included in this timing.

## 4. Comparison Strategies and Link Model

| `mode` | Paper name | File transfer rule |
|---|---|---|
| `direct` | No Backend | Each call uploads its input from the client and downloads all outputs to the client |
| `edge_wt` | Write-through | Caches inputs and outputs locally, fetching from the client on a miss; all outputs are still returned to the client |
| `edge_wt_coop` | Cooperative | On top of Write-through, allows inputs to be fetched from other nodes; all outputs are still returned to the client |
| `paracache` | ParaCache | Fetches available inputs from the local or another node, keeps intermediate outputs in the cluster, and downloads only the final outputs specified by the plan once complete |

In `edge_wt` and `edge_wt_coop`, the current implementation treats completion of the output download as the condition for the tool call to complete. ParaCache can advance dependent tasks once an output is registered, and delivers the final files in the request completion phase. These completion timings are also part of the transfer strategy.

`independent`: each transfer computes its latency as `size / bandwidth + RTT` independently, and concurrent transfers are not constrained by a total client rate.

`shared`: all concurrent requests share one set of upload and download transfer resources; transmissions in the same direction are served serially in reservation order, and the two directions can proceed simultaneously. The fixed RTT is added to the transfer completion time and does not consume bandwidth service time for the next transmission.

Intra-cluster transfers use an independent `size / lan_bw + lan_rtt` latency. Traffic and latency conclusions are interpreted according to the selected link model.

## 5. Result Files and Paper Extractions

Each preset contains 85 rows for E1, 140 rows for E2, and 200 rows for E3, for 425 aggregate rows in total. Each row corresponds to one configuration and one difficulty group, with values already aggregated over the five seeds; `all` denotes all requests across the four difficulties.

| Result | Experiment content | Use in the current paper |
|---|---|---|
| `e1_placement.csv` | 17 configurations: placement strategies, homogeneous/heterogeneous speeds, and the λ sweep | Complete exploratory archive |
| `e2_cache.csv` | 28 configurations: transfer strategies and capacity settings | Table VII uses `part=design, placement=k8s_rr, capacity_mb=inf` |
| `e3_bandwidth.csv` | 40 configurations: 2 links × 5 bandwidths × 4 transfer strategies | Data source for Table VIII |
| `summary.md` | Readable tables generated by the original script | Quick browsing of all archived configurations |

The paper's traffic comparison selects `difficulty=all` or `expert` from `out_paper/e2_cache.csv`. The bandwidth speedup is computed as `direct.latency_s / target.latency_s` under the same `client_link`, `client_bw`, and `difficulty`; the computation uses full precision and rounding is applied only for presentation.

### Principal Values in the Current Paper

| Strategy | All hit rate (%) | All client MiB/request | Expert client MiB/request | All execution latency (s) |
|---|---:|---:|---:|---:|
| No Backend | 0.0 | 117.3 | 160.2 | 15.35 |
| Write-through | 12.3 | 110.4 | 149.4 | 15.03 |
| Cooperative | 64.2 | 80.8 | 102.0 | 13.37 |
| ParaCache | 64.2 | 44.2 | 43.9 | 11.44 |

The configuration above uses `paper`, 10 MiB/s, independent transfer latency, round-robin, and no capacity limit. ParaCache reduces client traffic relative to Cooperative by about 45.3% (All) and 57.0% (Expert).

| Link / strategy (All) | 2 MiB/s | 5 MiB/s | 10 MiB/s | 20 MiB/s | 50 MiB/s |
|---|---:|---:|---:|---:|---:|
| Independent / Cooperative | 1.32× | 1.23× | 1.15× | 1.09× | 1.04× |
| Independent / ParaCache | 1.94× | 1.58× | 1.34× | 1.19× | 1.08× |
| Shared / Cooperative | 1.32× | 1.31× | 1.28× | 1.24× | 1.12× |
| Shared / ParaCache | 3.10× | 2.79× | 2.38× | 1.85× | 1.25× |

All speedups above are relative to No Backend under the same condition.

## 6. Metrics and Aggregation Rules

| CSV field | Definition |
|---|---|
| `local_hit` | Input accesses served locally / all input accesses; requests on the same node that are merged into an in-flight fetch of the same file also count as local hits |
| `edge_hit` | Input accesses served locally or by another node / all input accesses |
| `client_mb` | Sum of client upload and download MiB per request, including write-back downloads that occur in the simulation |
| `lan_mb` | Intra-cluster transfer MiB per request |
| `writeback_mb` | MiB written back to the client per request because the last remaining cluster copy of a still-needed file was removed |
| `latency_s` | Mean execution-phase latency from the request's first submission to final file delivery |
| `latency_p95_s` | 95th percentile of request latency, indexed at `ceil(0.95 × N) - 1` |
| `*_std` | Sample standard deviation of the corresponding metric across the five seeds |

Each seed first aggregates hit rates by input access count, and averages traffic and latency by request count; the metrics are then averaged across the five seeds, together with their standard deviations. `latency_p95_s` computes P95 per seed first and then averages the five P95 values. Hit rates in the CSVs are on a 0–1 scale and are multiplied by 100 when displayed as percentages.

The denominator for cache hit rate includes input accesses only, while client traffic also includes output downloads. The same input hit rate can therefore correspond to different total client traffic. The five random seeds characterize the variation within this simulation model.

## 7. Interpretation of the Exploration Configurations

E1 retains `k8s_rr`, `k8s_lc`, `random`, `least_loaded`, `locality`, `load_locality`, and the λ sweep. Heterogeneous speed factors are `[1.6, 1.2, 1.0, 0.7, 0.5]`. These are simulated placement rules; names such as `k8s_rr` identify a rule and do not represent a sampled run trace of any Kubernetes deployment. The paper's current traffic and bandwidth analysis fixes placement to `k8s_rr`.

The E2 capacity exploration uses `inf / 100 / 60 / 40 / 25 MiB` per node and compares `lru` with `dag`. The capacity parameter denotes the target that triggers reclamation: files currently in use by a task or being fetched are protected, and when all candidate files are in use, the model allows the target capacity to be exceeded temporarily until files become reclaimable. Both protected files and temporary occupancy should be taken into account when interpreting these results; the two simulation tables in the current paper use `capacity_mb=inf`.

File fetching merges only concurrent requests for the same file on the same node. When multiple nodes fetch the same initial file for the first time simultaneously, multiple client uploads can result. The traffic statement "each initial input is uploaded only once" holds for executions that satisfy that condition; traffic in a general workflow accumulates from the actual upload and download events.

## 8. Provenance and Reproducibility

The original simulation code, reference plans, and historical results are preserved byte for byte inside the package. `paper_results/` is extracted from the archived CSVs following the rules in Section 5; `reproduce.py` is a run entry point added at packaging time, which calls the original simulation and summarization functions and writes reproduction output to a separate directory.

The two presets total 170 configurations, each with five seeds and 600 requests per seed. The full reproduction covers the 850 aggregate CSV rows and compares the original summary Markdown as well. The verification environment, time, number of comparisons, and source code digests are recorded in `verification/full_reproduction.json`.

These results describe the behavior of the reference plans under the given file sizes, tool timings, network, and storage settings. The paper labels them as simulation and keeps the statistical basis of execution-phase latency distinct from that of cluster end-to-end measurements.
