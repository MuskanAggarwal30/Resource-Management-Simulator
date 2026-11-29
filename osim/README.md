# osim - OS Resource-Management Simulator (Python + Bash)

Pure standard library (Python 3.8+, Bash 4+). No installs needed.

## Architecture

```
run_osim.sh  (Bash orchestration)
 |-- host snapshot  -> out/host.json  (+ optional live `ps` trace -> out/host_trace.txt)
 |-- unit tests     -> test_osim.py   (textbook values)
 |-- osim.py all    -> out/report.md, out/results.json
 |        |-- osim_cpu.py       FCFS, SJF, SRTF, Round Robin, Priority (preemptive)
 |        |-- osim_memory.py    FIFO/LRU/Clock/OPT paging, Belady anomaly,
 |        |                     first/best/worst-fit allocation + fragmentation
 |        |-- osim_disk.py      FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK
 |        |-- osim_deadlock.py  Banker's algorithm, request check, detection,
 |        |                     Monte-Carlo safe-state study
 |        `-- osim_common.py    seeded workloads, tables, text bar charts
 `-- sweep of N seeds -> osim.py aggregate -> out/aggregate.md
```

## Usage

```bash
./run_osim.sh                 # defaults: seed 42, 8 processes, quantum 3, 5-seed sweep
./run_osim.sh -s 7 -n 12 -q 4 # custom workload
./run_osim.sh -t              # replay the real host process table as the CPU workload
python3 osim.py cpu --seed 1  # one subsystem only (cpu|memory|disk|deadlock|all)
python3 -m unittest -v test_osim
```

## Metrics

| Subsystem | Metrics |
|-----------|---------|
| CPU | avg waiting / turnaround / response, utilisation, throughput, context switches, timelines |
| Paging | faults per frame count, gap to OPT, Belady's anomaly |
| Allocation | failed requests, failures caused by fragmentation, utilisation, external fragmentation |
| Disk | total head movement, avg seek, % vs FCFS, head path |
| Deadlock | safe sequence, grant/deny decisions, detected deadlocked set, % safe vs load |

## Notes

- Everything is deterministic for a given `--seed`.
- Lower priority number = higher priority.
- SCAN/C-SCAN travel to the disk ends; C-SCAN/C-LOOK count the return jump.
- Extending: add a policy to `osim_cpu.simulate`, a function to `osim_memory.ALGORITHMS`,
  or a name to `osim_disk.ALGORITHMS`; reports pick it up automatically.
