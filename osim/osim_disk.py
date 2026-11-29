"""Disk-head scheduling: FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK.

Head movement includes travel to the disk ends (SCAN/C-SCAN) and the
return sweep of the circular variants.
"""

ALGORITHMS = ["FCFS", "SSTF", "SCAN", "C-SCAN", "LOOK", "C-LOOK"]


def _path_up(alg, reqs, head, cylinders):
    ups = sorted(r for r in reqs if r >= head)
    lows = [r for r in reqs if r < head]
    last = cylinders - 1
    if alg == "FCFS":
        return [head] + list(reqs)
    if alg == "SSTF":
        pending, pos, path = list(reqs), head, [head]
        while pending:
            nxt = min(pending, key=lambda r: abs(r - pos))
            pending.remove(nxt)
            path.append(nxt)
            pos = nxt
        return path
    if alg == "SCAN":
        return [head] + ups + [last] + sorted(lows, reverse=True)
    if alg == "C-SCAN":
        return [head] + ups + [last, 0] + sorted(lows)
    if alg == "LOOK":
        return [head] + ups + sorted(lows, reverse=True)
    if alg == "C-LOOK":
        return [head] + ups + sorted(lows)
    raise ValueError(alg)


def schedule(alg, reqs, head, cylinders=200, direction="up"):
    if direction == "down":                      # mirror, solve as "up", mirror back
        m = cylinders - 1
        path = [m - x for x in _path_up(alg, [m - r for r in reqs], m - head, cylinders)]
    else:
        path = _path_up(alg, reqs, head, cylinders)
    movement = sum(abs(a - b) for a, b in zip(path, path[1:]))
    return {"movement": movement, "avg_seek": movement / len(reqs) if reqs else 0.0,
            "path": path}


def run_all(reqs, head, cylinders=200, direction="up"):
    return {a: schedule(a, reqs, head, cylinders, direction) for a in ALGORITHMS}
