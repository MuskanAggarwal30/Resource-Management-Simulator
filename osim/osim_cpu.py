"""CPU scheduling simulator: FCFS, SJF, SRTF, Round Robin, preemptive Priority.

Discrete-time (1 tick) engine so preemptive and non-preemptive policies share
one loop. Lower priority number = higher priority.
"""

POLICIES = ["FCFS", "SJF", "SRTF", "RR", "PRIORITY"]
SYMBOLS = "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _pkey(p):
    return (p["arrival"], int(p["pid"][1:]))


def simulate(procs, policy, quantum=3):
    P = [dict(p, rem=p["burst"], start=None, finish=None) for p in procs]
    pending = sorted(P, key=_pkey)
    ready, cur, used = [], None, 0
    t = t0 = pending[0]["arrival"] if pending else 0
    ticks, ctx, last, done, n = [], 0, None, 0, len(P)

    while done < n:
        while pending and pending[0]["arrival"] <= t:
            ready.append(pending.pop(0))

        if policy == "RR":
            if cur is not None and used >= quantum:      # quantum expired
                ready.append(cur)
                cur = None
            if cur is None and ready:
                cur, used = ready.pop(0), 0
        elif policy in ("FCFS", "SJF"):                    # non-preemptive
            if cur is None and ready:
                cur = ready[0] if policy == "FCFS" else min(
                    ready, key=lambda p: (p["burst"],) + _pkey(p))
                ready.remove(cur)
        else:                                              # SRTF / PRIORITY (preemptive)
            prev = cur
            if cur is not None:
                ready.append(cur)
                cur = None
            if ready:
                if policy == "SRTF":
                    key = lambda p: (p["rem"], p is not prev) + _pkey(p)
                else:
                    key = lambda p: (p["priority"], p is not prev) + _pkey(p)
                cur = min(ready, key=key)
                ready.remove(cur)

        if cur is None:                                    # idle tick
            ticks.append(None)
            t += 1
            continue
        if cur["start"] is None:
            cur["start"] = t
        if last is not None and last != cur["pid"]:
            ctx += 1
        last = cur["pid"]
        ticks.append(cur["pid"])
        cur["rem"] -= 1
        used += 1
        t += 1
        if cur["rem"] == 0:
            cur["finish"] = t
            done += 1
            cur = None

    span = t - t0
    busy = sum(1 for x in ticks if x)
    per = []
    for p in P:
        tat = p["finish"] - p["arrival"]
        per.append({"pid": p["pid"], "arrival": p["arrival"], "burst": p["burst"],
                    "priority": p["priority"], "start": p["start"], "finish": p["finish"],
                    "waiting": tat - p["burst"], "turnaround": tat,
                    "response": p["start"] - p["arrival"]})
    avg = lambda k: sum(x[k] for x in per) / n
    metrics = {"avg_wait": avg("waiting"), "avg_turnaround": avg("turnaround"),
               "avg_response": avg("response"), "cpu_util": 100.0 * busy / span,
               "throughput": n / span, "context_switches": ctx, "makespan": span}

    gantt, i = [], 0
    while i < len(ticks):
        j = i
        while j < len(ticks) and ticks[j] == ticks[i]:
            j += 1
        gantt.append([ticks[i] or "idle", t0 + i, t0 + j])
        i = j
    timeline = "".join("." if x is None else SYMBOLS[(int(x[1:]) - 1) % len(SYMBOLS)]
                       for x in ticks)
    return {"metrics": metrics, "per_process": per, "gantt": gantt,
            "timeline": timeline, "t0": t0}


def run_all(procs, quantum=3):
    return {pol: simulate(procs, pol, quantum) for pol in POLICIES}
