"""Memory management: page replacement (FIFO, LRU, OPT, Clock) and
contiguous dynamic allocation (first / best / worst fit) with fragmentation."""
import random

BELADY_STRING = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]


# ------------------------------------------------------------ page replacement
def fifo(refs, frames):
    mem, faults = [], 0
    for r in refs:
        if r in mem:
            continue
        faults += 1
        if len(mem) >= frames:
            mem.pop(0)
        mem.append(r)
    return faults


def lru(refs, frames):
    mem, faults = [], 0
    for r in refs:
        if r in mem:
            mem.remove(r)
            mem.append(r)
            continue
        faults += 1
        if len(mem) >= frames:
            mem.pop(0)
        mem.append(r)
    return faults


def opt(refs, frames):
    mem, faults = [], 0
    for i, r in enumerate(refs):
        if r in mem:
            continue
        faults += 1
        if len(mem) < frames:
            mem.append(r)
            continue

        def next_use(p):
            try:
                return refs.index(p, i + 1)
            except ValueError:
                return len(refs) + 1
        mem[mem.index(max(mem, key=next_use))] = r
    return faults


def clock(refs, frames):
    mem, bits, hand, faults = [], [], 0, 0
    for r in refs:
        if r in mem:
            bits[mem.index(r)] = 1
            continue
        faults += 1
        if len(mem) < frames:
            mem.append(r)
            bits.append(1)
            continue
        while bits[hand]:
            bits[hand] = 0
            hand = (hand + 1) % frames
        mem[hand], bits[hand] = r, 1
        hand = (hand + 1) % frames
    return faults


ALGORITHMS = {"FIFO": fifo, "LRU": lru, "CLOCK": clock, "OPT": opt}


def sweep(refs, frame_range):
    return {name: {f: fn(refs, f) for f in frame_range} for name, fn in ALGORITHMS.items()}


def belady_anomalies(curve):
    """Frame counts f where adding a frame (f -> f+1) *increased* faults."""
    fs = sorted(curve)
    return [(f, curve[f], curve[f + 1]) for f in fs[:-1] if curve[f + 1] > curve[f]]


# ------------------------------------------------------- contiguous allocation
def make_events(seed, steps=300):
    rnd = random.Random(seed + 3)
    return [(rnd.randint(8, 96), rnd.randint(4, 24)) for _ in range(steps)]


def _free(holes, start, size):
    holes.append([start, size])
    holes.sort()
    merged = [holes[0]]
    for s, z in holes[1:]:
        if merged[-1][0] + merged[-1][1] == s:
            merged[-1][1] += z
        else:
            merged.append([s, z])
    holes[:] = merged


def simulate_allocation(policy, events, mem_size=1024):
    holes, live = [[0, mem_size]], []
    fails = frag_fails = 0
    util, frag = [], []
    for step, (size, life) in enumerate(events):
        for item in [x for x in live if x[0] <= step]:
            live.remove(item)
            _free(holes, item[1], item[2])
        cands = [h for h in holes if h[1] >= size]
        if not cands:
            fails += 1
            if sum(h[1] for h in holes) >= size:   # enough total space, but scattered
                frag_fails += 1
        else:
            h = (cands[0] if policy == "first" else
                 min(cands, key=lambda x: x[1]) if policy == "best" else
                 max(cands, key=lambda x: x[1]))
            live.append((step + life, h[0], size))
            h[0] += size
            h[1] -= size
            if h[1] == 0:
                holes.remove(h)
        free = sum(h[1] for h in holes)
        util.append(100.0 * (mem_size - free) / mem_size)
        frag.append(0.0 if not holes or free == 0 else
                    100.0 * (1 - max(h[1] for h in holes) / free))
    return {"requests": len(events), "failures": fails, "fragmentation_failures": frag_fails,
            "avg_utilisation": sum(util) / len(util), "avg_fragmentation": sum(frag) / len(frag),
            "final_holes": len(holes)}
