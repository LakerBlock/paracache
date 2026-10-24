"""Discrete-event simulator of the ParaCache edge execution path.

Replays FileAgentBench execution plans (eval/database/data/test_data_*.json) on a
simulated edge cluster, so placement, caching and bandwidth settings can be varied
without a Kubernetes deployment.

Modelled after the deployed code paths:
    - paracache:     outputs stay on the producing node and are registered in the
                     session file map; a consumer lazily pulls a missing input from
                     the latest holder (peer, over the LAN) or from the client;
                     only final outputs travel back to the client
                     (server_backend.prepare_file, user_backend.get_result_file).
    - direct:        no edge cache; every tool call uploads its inputs over the
                     client link and downloads its outputs back
                     (user_backend._handle_direct_request).
    - edge_wt:       generic edge cache without DAG knowledge: node-local cache,
                     every output written through to the client (origin), misses
                     served by the origin.
    - edge_wt_coop:  edge_wt plus cooperative lookup of peer caches.
The client link delay follows user_backend._simulate_transfer_delay
(size / bandwidth, bandwidth in MiB/s); `client_link="independent"` reproduces its
per-transfer sleep, `"shared"` serialises concurrent transfers on one link.
Sessions are deleted from every node when a request ends (end_session).
"""

from __future__ import annotations

import heapq
import json
import math
import random
from collections import Counter, OrderedDict, deque
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable, Dict, List, Optional

DATA_DIR = Path(__file__).resolve().parents[1] / "database" / "data"
DIFFICULTIES = ("easy", "medium", "hard", "expert")

# Sizes (MiB) of the benchmark input files, measured from the URLs in
# eval/database/input_files/create_files_scripts.
INPUT_SIZE_MB = {"pdf": 15513995, "jpg": 5554547, "jpeg": 5554547,
                 "png": 4767276, "mp3": 11650187, "mp4": 37912324}
INPUT_SIZE_MB = {k: v / 2**20 for k, v in INPUT_SIZE_MB.items()}
FILE_EXTS = {"pdf", "jpg", "jpeg", "png", "mp3", "mp4", "wav", "gif", "webp",
             "bmp", "tiff", "zip"}

# app_name of each benchmark tool (tools_db/enhanced_tool_info.json).
TOOL_APP = {
    "add_password": "pdf", "pdf_to_single_page": "pdf", "rotate_pdf": "pdf",
    "sanitize_pdf": "pdf", "scale_pages": "pdf", "split_pdf_by_sections": "pdf",
    "adjust_saturation": "image", "apply_artistic_filter": "image",
    "apply_copyright_protection": "image", "apply_skew": "image",
    "crop_to_aspect_ratio": "image", "detect_edges": "image",
    "enhance_contrast": "image", "resize_to_exact_dimensions": "image",
    "rotate_standard": "image", "update_exif_data": "image",
    "apply_reverb": "audio", "convert_channels": "audio", "edit_metadata": "audio",
    "generate_waveform": "audio", "trim_audio": "audio",
}
EXT_APP = {"pdf": "pdf", "jpg": "image", "jpeg": "image", "png": "image",
           "mp3": "audio", "wav": "audio", "mp4": "video"}


@dataclass
class SimConfig:
    mode: str = "paracache"            # paracache | direct | edge_wt | edge_wt_coop
    placement: str = "k8s_rr"          # k8s_rr | k8s_lc | random | least_loaded | locality | load_locality
    lam: float = 1.0                   # locality weight of load_locality
    nodes: int = 5
    slots: int = 4                     # concurrent tool executions per node
    speeds: Optional[List[float]] = None   # per-node speed factor, default homogeneous
    client_bw: float = 10.0            # MiB/s, simulation.bandwidth_mbps
    client_link: str = "independent"   # independent | shared
    client_rtt: float = 0.02
    lan_bw: float = 110.0              # MiB/s (1 GbE)
    lan_rtt: float = 0.002
    capacity_mb: float = math.inf      # per-node cache capacity
    eviction: str = "lru"              # lru | dag
    exec_order: str = "dag"            # dag | sequential
    batch_size: int = 10               # eval_config.max_parallel
    exec_cv: float = 0.3               # lognormal noise of tool execution time
    est_exec_s: float = 2.0            # mean execution time assumed by load_locality
    input_sizes: Optional[Dict[str, float]] = None   # MiB per extension, default INPUT_SIZE_MB
    # Assumed tool execution time per app: base seconds + seconds per input MiB.
    exec_model: Dict[str, List[float]] = field(default_factory=lambda: {
        "pdf": [0.8, 0.10], "image": [0.4, 0.20], "audio": [0.8, 0.25], "video": [2.0, 0.30]})
    # Assumed output/input size ratio per tool (default 1.0).
    out_factor: Dict[str, float] = field(default_factory=lambda: {
        "crop_to_aspect_ratio": 0.75, "resize_to_exact_dimensions": 0.5,
        "detect_edges": 0.6, "trim_audio": 0.5})
    seed: int = 0


# ---------------------------------------------------------------- workload

@dataclass
class TaskSpec:
    idx: int
    tool: str
    app: str
    inputs: List[str]
    outputs: List[str]
    deps: List[int]


@dataclass
class RequestSpec:
    uid: str
    difficulty: str
    tasks: List[TaskSpec]
    sizes: Dict[str, float]            # file -> MiB
    client_files: List[str]
    finals: List[str]


def _as_list(v):
    return v if isinstance(v, list) else [v]


def _ext(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _ext_mult(src: str, dst: str) -> float:
    if src == dst:
        return 1.0
    if (src, dst) == ("mp3", "wav"):
        return 10.0
    if (src, dst) == ("wav", "mp3"):
        return 0.1
    if src in ("jpg", "jpeg") and dst == "png":
        return 2.5
    if src == "png" and dst in ("jpg", "jpeg"):
        return 0.4
    return 1.0


def build_request(rec: dict, cfg: SimConfig) -> RequestSpec:
    client_files = list(dict.fromkeys(rec.get("required_input_file_names") or []))
    table = cfg.input_sizes or INPUT_SIZE_MB
    sizes = {f: table.get(_ext(f), 5.0) for f in client_files}
    producer: Dict[str, int] = {}
    tasks: List[TaskSpec] = []
    for i, step in enumerate(rec["execution_plan"]):
        refs = []
        for p in step["input_params"]:
            for v in _as_list(p["value"]):
                if isinstance(v, str) and _ext(v) in FILE_EXTS and (v in sizes):
                    refs.append(v)
        inputs = list(dict.fromkeys(refs))
        deps = sorted({producer[f] for f in inputs if f in producer})
        outputs = [o for o in _as_list(step["expected_output"]) if isinstance(o, str)]
        outputs = [o for o in dict.fromkeys(outputs) if o not in inputs]
        tool = step["tool_name"]
        app = TOOL_APP.get(tool) or EXT_APP.get(_ext(inputs[0]) if inputs else "", "image")
        total_in = sum(sizes[f] for f in inputs) or 1.0
        main_ext = _ext(inputs[0]) if inputs else ""
        for o in outputs:
            if tool == "generate_waveform":
                sizes[o] = 0.3
            else:
                sizes[o] = (total_in / max(len(outputs), 1)) * cfg.out_factor.get(tool, 1.0) \
                    * _ext_mult(main_ext, _ext(o))
            producer[o] = i
        tasks.append(TaskSpec(i, tool, app, inputs, outputs, deps))
    finals = [f for f in _as_list(rec.get("expected_output") or []) if isinstance(f, str) and f in producer]
    return RequestSpec(rec["uid"], rec["difficulty"], tasks, sizes, client_files, finals)


def load_workload(cfg: SimConfig, difficulties=DIFFICULTIES, per_difficulty: Optional[int] = None):
    reqs = []
    for d in difficulties:
        recs = json.loads((DATA_DIR / f"test_data_{d}.json").read_text(encoding="utf-8"))
        if per_difficulty:
            recs = recs[:per_difficulty]
        reqs += [build_request(r, cfg) for r in recs]
    return reqs


# ---------------------------------------------------------------- runtime state

class FileState:
    __slots__ = ("size", "holders", "at_client", "client_ready", "consumers", "final")

    def __init__(self, size, at_client, consumers, final):
        self.size = size
        self.holders: List[int] = []    # nodes with a complete copy, registration order
        self.at_client = at_client
        self.client_ready = 0.0
        self.consumers = consumers      # tasks that have not finished consuming it
        self.final = final

    def live(self):
        return self.consumers > 0 or (self.final and not self.at_client)


class Node:
    def __init__(self, nid, speed, slots):
        self.nid = nid
        self.speed = speed
        self.slots = slots
        self.running = 0
        self.queue: deque = deque()
        self.inflight_app: Counter = Counter()
        self.inflight = 0
        self.store: "OrderedDict[str, float]" = OrderedDict()   # key -> size, LRU order
        self.used = 0.0
        self.pins: Counter = Counter()
        self.fetching: Dict[str, List[Callable]] = {}


class TaskRun:
    __slots__ = ("spec", "req", "pending_deps", "node", "dispatched")

    def __init__(self, spec, req):
        self.spec = spec
        self.req = req
        self.pending_deps = len(spec.deps)
        self.node: Optional[Node] = None
        self.dispatched = False


class RequestRun:
    def __init__(self, spec: RequestSpec):
        self.spec = spec
        self.tasks = [TaskRun(t, self) for t in spec.tasks]
        self.children: Dict[int, List[int]] = {t.idx: [] for t in spec.tasks}
        for t in spec.tasks:
            for d in t.deps:
                self.children[d].append(t.idx)
        self.done_tasks = 0
        self.next_seq = 0
        self.start = 0.0
        self.m = Counter()

    def key(self, f):
        return f"{self.spec.uid}/{f}"


# ---------------------------------------------------------------- simulator

class Simulator:
    def __init__(self, cfg: SimConfig, workload: List[RequestSpec]):
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        speeds = cfg.speeds or [1.0] * cfg.nodes
        assert len(speeds) == cfg.nodes
        self.nodes = [Node(i, s, cfg.slots) for i, s in enumerate(speeds)]
        self.workload = workload
        self.now = 0.0
        self._heap = []
        self._seq = 0
        self.files: Dict[str, FileState] = {}
        self.link_free = {"up": 0.0, "down": 0.0}
        self.rr = Counter({app: self.rng.randrange(cfg.nodes) for app in ("pdf", "image", "audio", "video")})
        self.results: List[dict] = []
        self.batch_left = 0
        self.cursor = 0
        self.req_by_uid: Dict[str, RequestRun] = {}

    # -- event loop
    def at(self, t, fn, *args):
        self._seq += 1
        heapq.heappush(self._heap, (t, self._seq, fn, args))

    def run(self):
        self._start_batch()
        while self._heap:
            t, _, fn, args = heapq.heappop(self._heap)
            self.now = t
            fn(*args)
        return self.results

    # -- links
    def client_xfer(self, direction, size, earliest=0.0):
        start = max(self.now, earliest)
        dur = size / self.cfg.client_bw
        if self.cfg.client_link == "shared":
            start = max(start, self.link_free[direction])
            self.link_free[direction] = start + dur
        return start + dur + self.cfg.client_rtt

    def lan_xfer(self, size):
        return self.now + size / self.cfg.lan_bw + self.cfg.lan_rtt

    # -- batches / requests
    def _start_batch(self):
        if self.cursor >= len(self.workload):
            return
        batch = self.workload[self.cursor:self.cursor + self.cfg.batch_size]
        self.cursor += len(batch)
        self.batch_left = len(batch)
        for spec in batch:
            self._start_request(RequestRun(spec))

    def _start_request(self, req: RequestRun):
        req.start = self.now
        self.req_by_uid[req.spec.uid] = req
        spec = req.spec
        consumers = Counter(f for t in spec.tasks for f in t.inputs)
        finals = set(spec.finals)
        for f, size in spec.sizes.items():
            self.files[req.key(f)] = FileState(size, f in spec.client_files, consumers[f], f in finals)
        if self.cfg.exec_order == "sequential":
            self._dispatch_next_sequential(req)
        else:
            for t in req.tasks:
                if t.pending_deps == 0:
                    self._dispatch(t)

    def _dispatch_next_sequential(self, req):
        if req.next_seq < len(req.tasks):
            t = req.tasks[req.next_seq]
            req.next_seq += 1
            self._dispatch(t)

    # -- placement
    def _local_mb(self, node, task):
        return sum(self.files[task.req.key(f)].size for f in task.spec.inputs
                   if task.req.key(f) in node.store or task.req.key(f) in node.fetching)

    def _peer_mb(self, node, task):
        mb = 0.0
        for f in task.spec.inputs:
            k = task.req.key(f)
            if k in node.store or k in node.fetching:
                continue
            if any(h != node.nid for h in self.files[k].holders):
                mb += self.files[k].size
        return mb

    def _pick_min(self, keyfn):
        best = min(keyfn(n) for n in self.nodes)
        cands = [n for n in self.nodes if keyfn(n) == best]
        return self.rng.choice(cands)

    def _place(self, task: TaskRun) -> Node:
        p, app = self.cfg.placement, task.spec.app
        if p == "k8s_rr":
            n = self.nodes[self.rr[app] % len(self.nodes)]
            self.rr[app] += 1
            return n
        if p == "k8s_lc":
            return self._pick_min(lambda n: n.inflight_app[app])
        if p == "random":
            return self.rng.choice(self.nodes)
        if p == "least_loaded":
            return self._pick_min(lambda n: n.inflight / (n.slots * n.speed))
        if p == "locality":
            return self._pick_min(lambda n: (-round(self._local_mb(n, task), 6), n.inflight_app[app]))
        if p == "load_locality":
            def score(n):
                wait = n.inflight / n.slots * self.cfg.est_exec_s / n.speed
                return round(wait + self.cfg.lam * self._peer_mb(n, task) / self.cfg.lan_bw, 9)
            return self._pick_min(score)
        raise ValueError(p)

    # -- task lifecycle
    def _dispatch(self, task: TaskRun):
        task.dispatched = True
        node = self._place(task)
        task.node = node
        node.inflight += 1
        node.inflight_app[task.spec.app] += 1
        req, m = task.req, task.req.m
        inputs = task.spec.inputs
        if not inputs:
            self._enqueue_exec(task)
            return
        if self.cfg.mode == "direct":
            t_done = self.now
            for f in inputs:
                fs = self.files[req.key(f)]
                t_done = max(t_done, self.client_xfer("up", fs.size, fs.client_ready))
                m["acc"] += 1; m["acc_origin"] += 1; m["mb_up"] += fs.size
            self.at(t_done, self._enqueue_exec, task)
            return
        state = {"left": len(inputs)}

        def one_ready():
            state["left"] -= 1
            if state["left"] == 0:
                self._enqueue_exec(task)

        for f in inputs:
            self._acquire(task, node, req.key(f), one_ready)

    def _acquire(self, task, node: Node, key, cb):
        m = task.req.m
        fs = self.files[key]
        m["acc"] += 1
        if key in node.store:
            m["acc_local"] += 1
            node.store.move_to_end(key)
            node.pins[key] += 1
            cb()
            return
        if key in node.fetching:            # coalesced with an in-flight fetch ("cache-hit 2")
            m["acc_local"] += 1
            node.fetching[key].append(lambda: (node.pins.update([key]), cb()))
            return
        peers = [h for h in fs.holders if h != node.nid]
        if peers and self.cfg.mode in ("paracache", "edge_wt_coop"):
            m["acc_peer"] += 1
            m["mb_lan"] += fs.size
            t_done = self.lan_xfer(fs.size)
        else:
            assert fs.at_client, f"{key} unreachable"
            m["acc_origin"] += 1
            m["mb_up"] += fs.size
            t_done = self.client_xfer("up", fs.size, fs.client_ready)
        node.fetching[key] = [lambda: (node.pins.update([key]), cb())]
        self.at(t_done, self._fetched, task.req, node, key)

    def _fetched(self, req, node: Node, key):
        waiters = node.fetching.pop(key)
        if key not in self.files:          # session already cleaned
            return
        for w in waiters:
            w()
        self._insert(req, node, key)

    def _enqueue_exec(self, task):
        node = task.node
        if node.running < node.slots:
            self._start_exec(task)
        else:
            node.queue.append(task)

    def _start_exec(self, task):
        node = task.node
        node.running += 1
        a, b = self.cfg.exec_model[task.spec.app]
        in_mb = sum(self.files[task.req.key(f)].size for f in task.spec.inputs)
        sigma = math.sqrt(math.log(1 + self.cfg.exec_cv ** 2))
        noise = self.rng.lognormvariate(-sigma * sigma / 2, sigma)
        dur = (a + b * in_mb) * noise / node.speed
        task.req.m["exec_s"] += dur
        self.at(self.now + dur, self._finish_exec, task)

    def _finish_exec(self, task):
        node, req, m = task.node, task.req, task.req.m
        node.running -= 1
        if node.queue:
            self._start_exec(node.queue.popleft())
        mode = self.cfg.mode
        t_done = self.now
        for f in task.spec.outputs:
            key = req.key(f)
            fs = self.files[key]
            if mode == "direct":
                t_done = max(t_done, self.client_xfer("down", fs.size))
                fs.at_client = True
                m["mb_down"] += fs.size
                continue
            node.pins[key] += 1
            fs.holders.append(node.nid)
            self._insert(req, node, key)
            if mode in ("edge_wt", "edge_wt_coop"):
                t = self.client_xfer("down", fs.size)
                fs.at_client, fs.client_ready = True, t
                t_done = max(t_done, t)
                m["mb_down"] += fs.size
        if mode == "direct":
            for f in task.spec.outputs:
                self.files[req.key(f)].client_ready = t_done
        self.at(t_done, self._complete, task)

    def _complete(self, task):
        node, req = task.node, task.req
        node.inflight -= 1
        node.inflight_app[task.spec.app] -= 1
        for f in task.spec.inputs:
            key = req.key(f)
            self.files[key].consumers -= 1
            if self.cfg.mode != "direct":
                node.pins[key] -= 1
        if self.cfg.mode != "direct":
            for f in task.spec.outputs:
                node.pins[req.key(f)] -= 1
        self._evict_overflow(node)
        req.done_tasks += 1
        if self.cfg.exec_order == "sequential":
            self._dispatch_next_sequential(req)
        else:
            for c in req.children[task.spec.idx]:
                child = req.tasks[c]
                child.pending_deps -= 1
                if child.pending_deps == 0:
                    self._dispatch(child)
        if req.done_tasks == len(req.tasks):
            self._deliver(req)

    def _deliver(self, req: RequestRun):
        t_done = self.now
        for f in req.spec.finals:
            fs = self.files[req.key(f)]
            if fs.at_client:
                t_done = max(t_done, fs.client_ready)
                continue
            t_done = max(t_done, self.client_xfer("down", fs.size))
            fs.at_client = True
            req.m["mb_down"] += fs.size
        self.at(t_done, self._finish_request, req)

    def _finish_request(self, req: RequestRun):
        for f in req.spec.sizes:
            key = req.key(f)
            for n in self.nodes:
                if key in n.store:
                    n.used -= n.store.pop(key)
                n.pins.pop(key, None)
            del self.files[key]
        del self.req_by_uid[req.spec.uid]
        m = req.m
        self.results.append({
            "uid": req.spec.uid, "difficulty": req.spec.difficulty,
            "n_tasks": len(req.tasks), "latency_s": self.now - req.start,
            **{k: m[k] for k in ("acc", "acc_local", "acc_peer", "acc_origin", "mb_up",
                                 "mb_down", "mb_lan", "mb_writeback", "evictions",
                                 "overflow", "exec_s")},
        })
        self.batch_left -= 1
        if self.batch_left == 0:
            self._start_batch()

    # -- cache capacity
    def _insert(self, req, node: Node, key):
        fs = self.files[key]
        if key not in node.store:
            node.store[key] = fs.size
            node.used += fs.size
            if node.nid not in fs.holders:
                fs.holders.append(node.nid)
        node.store.move_to_end(key)
        self._evict_overflow(node, req)

    def _victim(self, node: Node):
        cands = [k for k in node.store if node.pins[k] <= 0]
        if not cands:
            return None
        if self.cfg.eviction == "lru":
            return cands[0]                              # OrderedDict is LRU-first
        order = {k: i for i, k in enumerate(node.store)}

        def prio(k):
            fs = self.files[k]
            if not fs.live():
                cls = 0
            elif fs.at_client or len(fs.holders) > 1:
                cls = 1
            else:
                cls = 2
            return (cls, fs.consumers, order[k])
        return min(cands, key=prio)

    def _evict_overflow(self, node: Node, req: Optional[RequestRun] = None):
        while node.used > self.cfg.capacity_mb + 1e-9:
            key = self._victim(node)
            if key is None:
                if req is not None:
                    req.m["overflow"] += 1
                return
            fs = self.files[key]
            owner = self.req_by_uid[key.split("/", 1)[0]]
            node.used -= node.store.pop(key)
            fs.holders.remove(node.nid)
            owner.m["evictions"] += 1
            if fs.live() and not fs.at_client and not fs.holders:
                t = self.client_xfer("down", fs.size)    # last copy of a live file: write back
                fs.at_client, fs.client_ready = True, t
                owner.m["mb_writeback"] += fs.size
                owner.m["mb_down"] += fs.size


def simulate(cfg: SimConfig, workload: Optional[List[RequestSpec]] = None) -> List[dict]:
    workload = workload if workload is not None else load_workload(cfg)
    rows = Simulator(cfg, workload).run()
    tag = {k: v for k, v in asdict(cfg).items() if k not in ("exec_model", "out_factor", "input_sizes")}
    tag["speeds"] = ",".join(f"{s:g}" for s in (cfg.speeds or [1.0] * cfg.nodes))
    return [{**tag, **r} for r in rows]
