#!/usr/bin/env python3
"""osim - operating-system resource-management simulator (CLI + report generator).

Subcommands:
  cpu | memory | disk | deadlock   run one subsystem and print its section
  all                              run everything, write results.json + report.md
  aggregate FILES...               average many results.json files (multi-seed sweep)
"""
import argparse
import glob
import json
import os
import re
import sys

import osim_common as C
import osim_cpu
import osim_deadlock as D
import osim_disk
import osim_memory as M

# Silberschatz-style fixtures (textbook cases, so results can be cross-checked)
BANKER = {"avail": [3, 3, 2],
          "alloc": [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
          "max": [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]]}
DETECT = {"avail": [0, 0, 0],
          "alloc": [[0, 1, 0], [2, 0, 0], [3, 0, 3], [2, 1, 1], [0, 0, 2]],
          "request_ok": [[0, 0, 0], [2, 0, 2], [0, 0, 0], [1, 0, 0], [0, 0, 2]],
          "request_dead": [[0, 0, 0], [2, 0, 2], [0, 0, 1], [1, 0, 0], [0, 0, 2]]}
DEFAULT_FRAMES, PAGES, REF_LEN, MEM_SIZE, CYLINDERS = 4, 12, 200, 1024, 200


# ------------------------------------------------------------------ builders
def _norm(values):
    lo, hi, n = min(values), max(values), len(values)
    if hi == lo:
        return None
    return [(v - lo) / (hi - lo) for v in values]


def load_trace(path, limit):
    """Turn `ps -eo pid,ni,etimes,cputimes,rss` output into a CPU workload."""
    rows = []
    with open(path) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) >= 5 and all(re.fullmatch(r"-?\d+", x) for x in parts[:5]):
                rows.append([int(x) for x in parts[:5]])
    rows = rows[:limit]
    if len(rows) < 3:
        return None
    n = len(rows)
    rank = [i / (n - 1) for i in range(n)]
    # arrival from process age (older = earlier); burst from CPU time, else RSS proxy
    arr = _norm([-r[2] for r in rows]) or rank
    bur = _norm([r[3] for r in rows]) or _norm([r[4] for r in rows]) or rank
    return [{"pid": f"P{i + 1}", "name": f"pid{r[0]}",
             "arrival": round(20 * arr[i]), "burst": 2 + round(10 * bur[i]),
             "priority": 1 + round(4 * (r[1] + 20) / 39)} for i, r in enumerate(rows)]


def build_cpu(seed, n, quantum, trace):
    procs, source = None, "synthetic (seeded random)"
    if trace and os.path.exists(trace):
        procs = load_trace(trace, n)
        if procs:
            source = f"real host process snapshot ({os.path.basename(trace)})"
    if procs is None:
        procs = C.make_processes(n, seed)
    return {"source": source, "quantum": quantum, "processes": procs,
            "algorithms": osim_cpu.run_all(procs, quantum)}


def build_mem(seed):
    refs = C.make_reference_string(REF_LEN, PAGES, seed)
    sweep = M.sweep(refs, range(1, 9))
    events = M.make_events(seed)
    return {"reference": {"length": len(refs), "pages": PAGES, "default_frames": DEFAULT_FRAMES,
                          "head": refs[:24]},
            "sweep": sweep,
            "belady_generated": M.belady_anomalies(sweep["FIFO"]),
            "belady_classic": {f: M.fifo(M.BELADY_STRING, f) for f in (3, 4)},
            "allocation": {p: M.simulate_allocation(p, events, MEM_SIZE)
                           for p in ("first", "best", "worst")},
            "mem_size": MEM_SIZE}


def build_disk(seed, n=20):
    reqs = C.make_disk_requests(n, CYLINDERS, seed)
    head = (seed * 37) % CYLINDERS
    return {"head": head, "cylinders": CYLINDERS, "requests": reqs,
            "algorithms": osim_disk.run_all(reqs, head, CYLINDERS)}


def build_deadlock(seed):
    ok, seq, need = D.safety(BANKER["avail"], BANKER["alloc"], BANKER["max"])
    reqs = [(1, [1, 0, 2]), (4, [3, 3, 0]), (0, [0, 2, 0])]
    evals = []
    avail, alloc = list(BANKER["avail"]), [list(row) for row in BANKER["alloc"]]
    for pid, r in reqs:                      # requests arrive in order; grants change the state
        g, why, s = D.evaluate_request(pid, r, avail, alloc, BANKER["max"])
        evals.append({"pid": pid, "request": r, "granted": g, "reason": why, "sequence": s})
        if g:
            avail = [a - x for a, x in zip(avail, r)]
            alloc[pid] = [a + x for a, x in zip(alloc[pid], r)]
    return {"banker": dict(BANKER, safe=ok, sequence=seq, need=need), "requests": evals,
            "detect_ok": D.detect(DETECT["avail"], DETECT["alloc"], DETECT["request_ok"]),
            "detect_dead": D.detect(DETECT["avail"], DETECT["alloc"], DETECT["request_dead"]),
            "study": D.random_study(seed)}


def collect(a):
    host = None
    if a.host and os.path.exists(a.host):
        with open(a.host) as fh:
            host = json.load(fh)
    return {"meta": {"seed": a.seed, "processes": a.n, "quantum": a.quantum},
            "host": host,
            "cpu": build_cpu(a.seed, a.n, a.quantum, a.trace),
            "memory": build_mem(a.seed),
            "disk": build_disk(a.seed),
            "deadlock": build_deadlock(a.seed)}


# ------------------------------------------------------------------ rendering
def r_host(h):
    if not h:
        return []
    kb = lambda v: f"{int(v) / 1048576:.1f} GiB"
    return ["## Host snapshot (collected by Bash)", "",
            f"- Host: `{h.get('hostname', '?')}` · kernel `{h.get('kernel', '?')}`",
            f"- CPUs: {h.get('cpus', '?')} · page size: {h.get('page_size', '?')} B",
            f"- Memory: {kb(h.get('mem_total_kb', 0))} total, "
            f"{kb(h.get('mem_available_kb', 0))} available · load average: {h.get('load_avg', '?')}", ""]


def r_cpu(c):
    order = osim_cpu.POLICIES
    A = c["algorithms"]
    L = ["## 1. CPU scheduling", "",
         f"Workload: {c['source']} · Round-Robin quantum = {c['quantum']}", ""]
    L += C.table(["PID", "Arrival", "Burst", "Priority"],
                 [[p["pid"], p["arrival"], p["burst"], p["priority"]] for p in c["processes"]])
    L += ["", "**Policy comparison**", ""]
    L += C.table(["Policy", "Avg wait", "Avg turnaround", "Avg response", "CPU util %",
                  "Throughput", "Ctx switches"],
                 [[a, f"{A[a]['metrics']['avg_wait']:.2f}", f"{A[a]['metrics']['avg_turnaround']:.2f}",
                   f"{A[a]['metrics']['avg_response']:.2f}", f"{A[a]['metrics']['cpu_util']:.1f}",
                   f"{A[a]['metrics']['throughput']:.3f}", A[a]['metrics']['context_switches']]
                  for a in order])
    L += ["", "Average waiting time (shorter is better):", "```"]
    L += C.bars({a: A[a]["metrics"]["avg_wait"] for a in order}) + ["```", "",
          "Timelines (1 char = 1 time unit; digit/letter = process number, `.` = idle):", "```"]
    for a in order:
        tl = A[a]["timeline"]
        for i in range(0, len(tl), 70):
            L.append(f"{a if i == 0 else '':<9}{tl[i:i + 70]}")
    L += ["```", ""]
    return L


def r_mem(m):
    L = ["## 2. Memory management", "", "### 2a. Page replacement", ""]
    ref = m["reference"]
    L += [f"Reference string: {ref['length']} references over {ref['pages']} pages with phase "
          f"locality; first 24: `{' '.join(map(str, ref['head']))}`", ""]
    frames = sorted(int(f) for f in m["sweep"]["FIFO"])
    L += C.table(["Frames"] + list(m["sweep"]),
                 [[f] + [m["sweep"][a][str(f)] if str(f) in m["sweep"][a] else m["sweep"][a][f]
                         for a in m["sweep"]] for f in frames])
    df = ref["default_frames"]
    get = lambda a: m["sweep"][a].get(str(df), m["sweep"][a].get(df))
    L += ["", f"Page faults at {df} frames (fewer is better):", "```"]
    L += C.bars({a: get(a) for a in m["sweep"]}, fmt="{:.0f}") + ["```", ""]
    bc, bg = m["belady_classic"], m["belady_generated"]
    L.append(f"- Belady's anomaly (classic string 1,2,3,4,1,2,5,1,2,3,4,5): FIFO faults = "
             f"{bc.get('3', bc.get(3))} with 3 frames vs {bc.get('4', bc.get(4))} with 4 frames "
             f"-> more memory, *more* faults.")
    L.append("- On the generated workload FIFO anomalies: " +
             ("; ".join(f"{f}->{f + 1} frames: {a}->{b} faults" for f, a, b in bg) if bg
              else "none observed."))
    L += ["", f"### 2b. Contiguous allocation ({m['mem_size']} units, dynamic partitions)", ""]
    al = m["allocation"]
    L += C.table(["Policy", "Requests", "Failed", "Failed despite enough total free",
                  "Avg util %", "Avg ext. fragmentation %", "Final holes"],
                 [[p, v["requests"], v["failures"], v["fragmentation_failures"],
                   f"{v['avg_utilisation']:.1f}", f"{v['avg_fragmentation']:.1f}", v["final_holes"]]
                  for p, v in al.items()])
    L += ["", "External fragmentation (lower is better):", "```"]
    L += C.bars({p: v["avg_fragmentation"] for p, v in al.items()}, fmt="{:.1f}%") + ["```", ""]
    return L


def r_disk(d):
    A = d["algorithms"]
    L = ["## 3. Disk scheduling", "",
         f"{len(d['requests'])} requests on {d['cylinders']} cylinders, head starts at {d['head']} "
         f"moving up. Queue: `{' '.join(map(str, d['requests']))}`", ""]
    base = A["FCFS"]["movement"]
    L += C.table(["Algorithm", "Total head movement", "Avg seek / request", "vs FCFS"],
                 [[a, v["movement"], f"{v['avg_seek']:.1f}",
                   f"{C.pct_change(v['movement'], base):+.1f}%"] for a, v in A.items()])
    L += ["", "Total head movement (shorter is better):", "```"]
    L += C.bars({a: v["movement"] for a, v in A.items()}, fmt="{:.0f}") + ["```", ""]
    best = min(A, key=lambda a: A[a]["movement"])
    L += [f"Head path for best policy ({best}): `{' -> '.join(map(str, A[best]['path']))}`", ""]
    return L


def r_dead(d):
    b = d["banker"]
    L = ["## 4. Deadlock handling", "", "### 4a. Banker's algorithm (5 processes, 3 resource types)", ""]
    fmt = lambda row: " ".join(map(str, row))
    L += C.table(["Process", "Allocation", "Max", "Need"],
                 [[f"P{i}", fmt(b["alloc"][i]), fmt(b["max"][i]), fmt(b["need"][i])]
                  for i in range(len(b["alloc"]))])
    L += ["", f"Available = `{fmt(b['avail'])}` -> state is **{'SAFE' if b['safe'] else 'UNSAFE'}**"
          + (f", safe sequence: `{' -> '.join('P%d' % i for i in b['sequence'])}`" if b["safe"] else ""),
          "", "Resource requests:", ""]
    L += C.table(["Process", "Request", "Decision", "Reason"],
                 [[f"P{e['pid']}", fmt(e["request"]), "GRANT" if e["granted"] else "DENY", e["reason"]]
                  for e in d["requests"]])
    ok, dead = d["detect_ok"], d["detect_dead"]
    L += ["", "### 4b. Deadlock detection", "",
          f"- Scenario A: {'no deadlock' if not ok else 'deadlocked: ' + ', '.join('P%d' % i for i in ok)}",
          f"- Scenario B (P2 requests one more unit of resource C): "
          f"{'no deadlock' if not dead else 'DEADLOCK among ' + ', '.join('P%d' % i for i in dead)}",
          "", "### 4c. Safe-state probability vs allocation load (400 random systems per row)", "```"]
    L += C.bars({f"load {int(float(k) * 100)}%": v for k, v in d["study"].items()},
                fmt="{:.1f}% safe", best="max") + ["```", ""]
    return L


def findings(r):
    F = []
    A = r["cpu"]["algorithms"]
    mt = lambda a, k: A[a]["metrics"][k]
    bw = min(A, key=lambda a: mt(a, "avg_wait"))
    br = min(A, key=lambda a: mt(a, "avg_response"))
    F.append(f"**CPU:** {bw} gives the lowest average waiting time ({mt(bw, 'avg_wait'):.2f}) "
             f"versus {mt('FCFS', 'avg_wait'):.2f} for FCFS; {br} gives the best response "
             f"({mt(br, 'avg_response'):.2f}). RR needs {mt('RR', 'context_switches')} context "
             f"switches versus {mt('SJF', 'context_switches')} for SJF - the price of its fairness.")
    S, df = r["memory"]["sweep"], r["memory"]["reference"]["default_frames"]
    g = lambda a: S[a].get(str(df), S[a].get(df))
    F.append(f"**Paging ({df} frames):** OPT = {g('OPT')} faults is the theoretical floor; LRU = "
             f"{g('LRU')}, CLOCK = {g('CLOCK')}, FIFO = {g('FIFO')} "
             f"({C.pct_change(g('FIFO'), g('OPT')):+.0f}% vs OPT). CLOCK approximates LRU cheaply.")
    al = r["memory"]["allocation"]
    ba = min(al, key=lambda p: (al[p]["failures"], al[p]["avg_fragmentation"]))
    F.append(f"**Allocation:** {ba}-fit had the fewest failed requests ({al[ba]['failures']}); "
             f"external fragmentation averaged {al[ba]['avg_fragmentation']:.1f}%.")
    D_ = r["disk"]["algorithms"]
    bd = min(D_, key=lambda a: D_[a]["movement"])
    F.append(f"**Disk:** {bd} moved the head {D_[bd]['movement']} cylinders, "
             f"{-C.pct_change(D_[bd]['movement'], D_['FCFS']['movement']):.0f}% less than FCFS "
             f"({D_['FCFS']['movement']}). SSTF can starve distant requests; SCAN-family policies bound waiting.")
    dl, st = r["deadlock"], r["deadlock"]["study"]
    ks = sorted(st, key=float)
    F.append(f"**Deadlock:** the textbook state is safe via `"
             f"{' -> '.join('P%d' % i for i in dl['banker']['sequence'])}`; the unsafe request was "
             f"correctly denied. Random states go from {st[ks[0]]:.0f}% safe at light load to "
             f"{st[ks[-1]]:.0f}% at heavy load.")
    return F


def report(r):
    m = r["meta"]
    L = ["# Operating-System Resource-Management Simulation Report", "",
         f"Seed `{m['seed']}` · {m['processes']} processes · RR quantum {m['quantum']}", ""]
    L += r_host(r["host"])
    L += ["## Key findings", ""] + [f"- {f}" for f in findings(r)] + [""]
    return "\n".join(L + r_cpu(r["cpu"]) + r_mem(r["memory"]) + r_disk(r["disk"]) +
                     r_dead(r["deadlock"]))


# ------------------------------------------------------------------ aggregate
def aggregate(files):
    runs = [json.load(open(f)) for f in files]
    if not runs:
        return "no result files found"
    mean = lambda xs: sum(xs) / len(xs)
    L = [f"# Multi-seed aggregate ({len(runs)} runs, seeds "
         f"{', '.join(str(r['meta']['seed']) for r in runs)})", ""]
    cpu = {a: mean([r["cpu"]["algorithms"][a]["metrics"]["avg_wait"] for r in runs])
           for a in osim_cpu.POLICIES}
    L += ["## Mean CPU average waiting time", "```"] + C.bars(cpu) + ["```", ""]
    g = lambda r, a: r["memory"]["sweep"][a].get(str(DEFAULT_FRAMES), r["memory"]["sweep"][a].get(DEFAULT_FRAMES))
    mem = {a: mean([g(r, a) for r in runs]) for a in M.ALGORITHMS}
    L += [f"## Mean page faults ({DEFAULT_FRAMES} frames)", "```"] + C.bars(mem, fmt="{:.1f}") + ["```", ""]
    fr = {p: mean([r["memory"]["allocation"][p]["avg_fragmentation"] for r in runs])
          for p in ("first", "best", "worst")}
    L += ["## Mean external fragmentation %", "```"] + C.bars(fr, fmt="{:.1f}%") + ["```", ""]
    dk = {a: mean([r["disk"]["algorithms"][a]["movement"] for r in runs]) for a in osim_disk.ALGORITHMS}
    L += ["## Mean disk head movement", "```"] + C.bars(dk, fmt="{:.0f}") + ["```", ""]
    wins = {a: 0 for a in osim_cpu.POLICIES}
    for r in runs:
        wins[min(wins, key=lambda a: r["cpu"]["algorithms"][a]["metrics"]["avg_wait"])] += 1
    L += ["## CPU policy wins (lowest avg wait)", "```"] + C.bars(wins, fmt="{:.0f}", best="max") + ["```"]
    return "\n".join(L)


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("cpu", "memory", "disk", "deadlock", "all"):
        p = sub.add_parser(name)
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("-n", type=int, default=8, help="number of processes")
        p.add_argument("--quantum", type=int, default=3)
        p.add_argument("--host", help="host snapshot JSON written by run_osim.sh")
        p.add_argument("--trace", help="`ps` trace file to replay as the CPU workload")
        p.add_argument("--out", help="output directory (results.json, report.md)")
        p.add_argument("--quiet", action="store_true")
    ag = sub.add_parser("aggregate")
    ag.add_argument("files", nargs="+")
    a = ap.parse_args(argv)

    if a.cmd == "aggregate":
        files = sorted(f for pat in a.files for f in glob.glob(pat))
        print(aggregate(files))
        return 0
    res = collect(a)
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "results.json"), "w") as fh:
            json.dump(res, fh, indent=2)
        with open(os.path.join(a.out, "report.md"), "w") as fh:
            fh.write(report(res))
    if a.quiet:
        return 0
    if a.cmd == "all":
        print(report(res))
    else:
        fn = {"cpu": r_cpu, "memory": r_mem, "disk": r_disk, "deadlock": r_dead}[a.cmd]
        print("\n".join(fn(res[a.cmd])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
