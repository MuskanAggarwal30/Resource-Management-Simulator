"""Unit tests that check the simulators against well-known textbook results."""
import unittest

import osim_cpu
import osim_deadlock as D
import osim_disk
import osim_memory as M
import osim
import osim_common as C


class TestCPU(unittest.TestCase):
    PROCS = [{"pid": "P1", "arrival": 0, "burst": 24, "priority": 1},
             {"pid": "P2", "arrival": 0, "burst": 3, "priority": 2},
             {"pid": "P3", "arrival": 0, "burst": 3, "priority": 3}]

    def test_fcfs(self):
        self.assertAlmostEqual(osim_cpu.simulate(self.PROCS, "FCFS")["metrics"]["avg_wait"], 17.0)

    def test_sjf(self):
        self.assertAlmostEqual(osim_cpu.simulate(self.PROCS, "SJF")["metrics"]["avg_wait"], 3.0)

    def test_rr(self):
        m = osim_cpu.simulate(self.PROCS, "RR", 4)["metrics"]
        self.assertAlmostEqual(m["avg_wait"], 17 / 3)

    def test_invariants_random(self):
        procs = C.make_processes(10, 7)
        for pol in osim_cpu.POLICIES:
            r = osim_cpu.simulate(procs, pol, 3)
            for p in r["per_process"]:
                self.assertEqual(p["turnaround"], p["waiting"] + p["burst"])
                self.assertGreaterEqual(p["waiting"], 0)
            self.assertEqual(sum(1 for x in r["timeline"] if x != "."), sum(p["burst"] for p in procs))
        # SRTF is optimal for average waiting time
        w = {p: osim_cpu.simulate(procs, p)["metrics"]["avg_wait"] for p in osim_cpu.POLICIES}
        self.assertLessEqual(w["SRTF"], min(w.values()) + 1e-9)


class TestMemory(unittest.TestCase):
    LRU_STR = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]

    def test_textbook_faults(self):
        self.assertEqual((M.fifo(self.LRU_STR, 3), M.lru(self.LRU_STR, 3), M.opt(self.LRU_STR, 3)),
                         (15, 12, 9))

    def test_belady(self):
        self.assertEqual((M.fifo(M.BELADY_STRING, 3), M.fifo(M.BELADY_STRING, 4)), (9, 10))

    def test_opt_is_lower_bound(self):
        refs = C.make_reference_string(150, 10, 3)
        for f in range(1, 7):
            self.assertLessEqual(M.opt(refs, f), min(M.fifo(refs, f), M.lru(refs, f), M.clock(refs, f)))

    def test_allocation_runs(self):
        r = M.simulate_allocation("best", M.make_events(1), 1024)
        self.assertLessEqual(r["fragmentation_failures"], r["failures"])


class TestDisk(unittest.TestCase):
    REQ, HEAD = [98, 183, 37, 122, 14, 124, 65, 67], 53

    def test_textbook_movement(self):
        got = {a: osim_disk.schedule(a, self.REQ, self.HEAD, 200)["movement"] for a in osim_disk.ALGORITHMS}
        self.assertEqual(got, {"FCFS": 640, "SSTF": 236, "SCAN": 331, "C-SCAN": 382,
                               "LOOK": 299, "C-LOOK": 322})

    def test_direction_down(self):
        self.assertEqual(osim_disk.schedule("SCAN", self.REQ, self.HEAD, 200, "down")["movement"],
                         53 + 183)


class TestDeadlock(unittest.TestCase):
    def test_safe_sequence(self):
        ok, seq, _ = D.safety(osim.BANKER["avail"], osim.BANKER["alloc"], osim.BANKER["max"])
        self.assertTrue(ok)
        self.assertEqual(seq, [1, 3, 4, 0, 2])

    def test_requests(self):
        b = osim.BANKER
        self.assertTrue(D.evaluate_request(1, [1, 0, 2], b["avail"], b["alloc"], b["max"])[0])
        # apply P1's grant, then re-test (textbook sequence)
        avail = [2, 3, 0]
        alloc = [list(r) for r in b["alloc"]]
        alloc[1] = [3, 0, 2]
        self.assertFalse(D.evaluate_request(4, [3, 3, 0], avail, alloc, b["max"])[0])
        g, why, _ = D.evaluate_request(0, [0, 2, 0], avail, alloc, b["max"])
        self.assertFalse(g)
        self.assertIn("UNSAFE", why)

    def test_detection(self):
        d = osim.DETECT
        self.assertEqual(D.detect(d["avail"], d["alloc"], d["request_ok"]), [])
        self.assertEqual(D.detect(d["avail"], d["alloc"], d["request_dead"]), [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
