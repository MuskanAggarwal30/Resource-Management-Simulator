"""Shared helpers: seeded workload generators and plain-text/markdown rendering."""
import random


# ----------------------------------------------------------------- workloads
def make_processes(n, seed, max_arrival=20, max_burst=12, max_prio=5):
    rnd = random.Random(seed)
    return [{"pid": f"P{i + 1}",
             "arrival": rnd.randint(0, max_arrival),
             "burst": rnd.randint(2, max_burst),
             "priority": rnd.randint(1, max_prio)} for i in range(n)]


def make_reference_string(length, pages, seed, locality=0.8, window=4, phase=25):
    """Page references with phase-based locality (a moving working set)."""
    rnd = random.Random(seed + 1)
    refs, base = [], 0
    for i in range(length):
        if i % phase == 0:
            base = rnd.randrange(pages)
        if rnd.random() < locality:
            refs.append((base + rnd.randrange(window)) % pages)
        else:
            refs.append(rnd.randrange(pages))
    return refs


def make_disk_requests(n, cylinders, seed):
    rnd = random.Random(seed + 2)
    return [rnd.randrange(cylinders) for _ in range(n)]


# ----------------------------------------------------------------- rendering
def table(headers, rows):
    """Markdown table (also readable as plain text)."""
    rows = [[str(c) for c in r] for r in rows]
    widths = [max(len(str(h)), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    line = lambda cells: "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"
    out = [line([str(h) for h in headers]),
           "|" + "|".join("-" * (w + 2) for w in widths) + "|"]
    out += [line(r) for r in rows]
    return out


def bars(values, fmt="{:.2f}", best="min", width=28):
    """Horizontal bar chart lines for a {label: number} mapping."""
    if not values:
        return []
    vmax = max(values.values()) or 1
    target = (min if best == "min" else max)(values.values())
    lw = max(len(k) for k in values)
    lines = []
    for k, v in values.items():
        n = max(1, round(width * v / vmax)) if v > 0 else 0
        mark = "  <- best" if v == target else ""
        lines.append(f"{k:<{lw}} {'#' * n:<{width}} {fmt.format(v)}{mark}")
    return lines


def pct_change(new, base):
    return 0.0 if base == 0 else 100.0 * (new - base) / base
