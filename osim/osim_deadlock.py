"""Deadlock handling: Banker's algorithm (avoidance), request evaluation,
wait-for style deadlock detection, and a Monte-Carlo study of safe states."""
import random


def need_matrix(alloc, maxm):
    return [[m - a for m, a in zip(mr, ar)] for mr, ar in zip(maxm, alloc)]


def safety(avail, alloc, maxm):
    """Return (is_safe, safe_sequence, need_matrix)."""
    need = need_matrix(alloc, maxm)
    n, work = len(alloc), list(avail)
    finish, seq, progress = [False] * n, [], True
    while progress:
        progress = False
        for i in range(n):
            if not finish[i] and all(x <= w for x, w in zip(need[i], work)):
                work = [w + a for w, a in zip(work, alloc[i])]
                finish[i] = True
                seq.append(i)
                progress = True
    return all(finish), seq, need


def evaluate_request(pid, req, avail, alloc, maxm):
    """Resource-request algorithm. Returns (granted, reason, safe_sequence)."""
    need = need_matrix(alloc, maxm)
    if any(r > x for r, x in zip(req, need[pid])):
        return False, "exceeds declared maximum claim", []
    if any(r > a for r, a in zip(req, avail)):
        return False, "resources not currently available (must wait)", []
    new_avail = [a - r for a, r in zip(avail, req)]
    new_alloc = [list(row) for row in alloc]
    new_alloc[pid] = [a + r for a, r in zip(new_alloc[pid], req)]
    ok, seq, _ = safety(new_avail, new_alloc, maxm)
    if ok:
        return True, "grant keeps the system in a safe state", seq
    return False, "grant would lead to an UNSAFE state", []


def detect(avail, alloc, request):
    """Return indices of deadlocked processes (empty list = no deadlock)."""
    n, work = len(alloc), list(avail)
    finish = [all(a == 0 for a in alloc[i]) for i in range(n)]
    progress = True
    while progress:
        progress = False
        for i in range(n):
            if not finish[i] and all(r <= w for r, w in zip(request[i], work)):
                work = [w + a for w, a in zip(work, alloc[i])]
                finish[i] = True
                progress = True
    return [i for i in range(n) if not finish[i]]


def random_study(seed, trials=400, n=5, m=3, total=10, loads=(0.3, 0.5, 0.7, 0.9)):
    """% of random resource states that are safe as allocation load grows."""
    rnd = random.Random(seed + 4)
    out = {}
    for load in loads:
        safe = 0
        for _ in range(trials):
            alloc = [[0] * m for _ in range(n)]
            for j in range(m):
                for _u in range(round(load * total)):
                    alloc[rnd.randrange(n)][j] += 1
            maxm = [[max(rnd.randint(1, 6), alloc[i][j]) for j in range(m)] for i in range(n)]
            avail = [total - sum(alloc[i][j] for i in range(n)) for j in range(m)]
            safe += safety(avail, alloc, maxm)[0]
        out[str(load)] = 100.0 * safe / trials
    return out
