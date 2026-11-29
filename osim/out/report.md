# Operating-System Resource-Management Simulation Report

Seed `42` · 8 processes · RR quantum 3

## Host snapshot (collected by Bash)

- Host: `vm` · kernel `6.18.44-fc-v880`
- CPUs: 2 · page size: 4096 B
- Memory: 7.8 GiB total, 7.4 GiB available · load average: 0.28 0.06 0.02

## Key findings

- **CPU:** SRTF gives the lowest average waiting time (6.38) versus 13.12 for FCFS; SRTF gives the best response (4.12). RR needs 15 context switches versus 7 for SJF - the price of its fairness.
- **Paging (4 frames):** OPT = 45 faults is the theoretical floor; LRU = 62, CLOCK = 66, FIFO = 68 (+51% vs OPT). CLOCK approximates LRU cheaply.
- **Allocation:** best-fit had the fewest failed requests (11); external fragmentation averaged 44.1%.
- **Disk:** LOOK moved the head 240 cylinders, 80% less than FCFS (1211). SSTF can starve distant requests; SCAN-family policies bound waiting.
- **Deadlock:** the textbook state is safe via `P1 -> P3 -> P4 -> P0 -> P2`; the unsafe request was correctly denied. Random states go from 100% safe at light load to 38% at heavy load.

## 1. CPU scheduling

Workload: synthetic (seeded random) · Round-Robin quantum = 3

| PID | Arrival | Burst | Priority |
|-----|---------|-------|----------|
| P1  | 20      | 3     | 1        |
| P2  | 8       | 5     | 2        |
| P3  | 4       | 3     | 5        |
| P4  | 2       | 11    | 4        |
| P5  | 1       | 2     | 1        |
| P6  | 6       | 5     | 5        |
| P7  | 19      | 2     | 5        |
| P8  | 6       | 12    | 5        |

**Policy comparison**

| Policy   | Avg wait | Avg turnaround | Avg response | CPU util % | Throughput | Ctx switches |
|----------|----------|----------------|--------------|------------|------------|--------------|
| FCFS     | 13.12    | 18.50          | 13.12        | 100.0      | 0.186      | 7            |
| SJF      | 9.25     | 14.62          | 9.25         | 100.0      | 0.186      | 7            |
| SRTF     | 6.38     | 11.75          | 4.12         | 100.0      | 0.186      | 9            |
| RR       | 14.00    | 19.38          | 5.38         | 100.0      | 0.186      | 15           |
| PRIORITY | 11.25    | 16.62          | 10.25        | 100.0      | 0.186      | 9            |

Average waiting time (shorter is better):
```
FCFS     ##########################   13.12
SJF      ##################           9.25
SRTF     #############                6.38  <- best
RR       ############################ 14.00
PRIORITY ######################       11.25
```

Timelines (1 char = 1 time unit; digit/letter = process number, `.` = idle):
```
FCFS     5544444444444333666668888888888882222277111
SJF      5544444444444333666667711122222888888888888
SRTF     5543336666622222447711144444444888888888888
RR       5544433366688844422266888444771112288844888
PRIORITY 5544444222224444443111336666688888888888877
```

## 2. Memory management

### 2a. Page replacement

Reference string: 200 references over 12 pages with phase locality; first 24: `1 5 0 3 3 3 0 1 0 3 3 2 3 0 0 4 0 0 9 0 3 2 3 0`

| Frames | FIFO | LRU | CLOCK | OPT |
|--------|------|-----|-------|-----|
| 1      | 155  | 155 | 155   | 155 |
| 2      | 121  | 120 | 121   | 94  |
| 3      | 91   | 89  | 93    | 60  |
| 4      | 68   | 62  | 66    | 45  |
| 5      | 56   | 49  | 55    | 36  |
| 6      | 49   | 45  | 47    | 31  |
| 7      | 45   | 43  | 45    | 27  |
| 8      | 37   | 36  | 34    | 23  |

Page faults at 4 frames (fewer is better):
```
FIFO  ############################ 68
LRU   ##########################   62
CLOCK ###########################  66
OPT   ###################          45  <- best
```

- Belady's anomaly (classic string 1,2,3,4,1,2,5,1,2,3,4,5): FIFO faults = 9 with 3 frames vs 10 with 4 frames -> more memory, *more* faults.
- On the generated workload FIFO anomalies: none observed.

### 2b. Contiguous allocation (1024 units, dynamic partitions)

| Policy | Requests | Failed | Failed despite enough total free | Avg util % | Avg ext. fragmentation % | Final holes |
|--------|----------|--------|----------------------------------|------------|--------------------------|-------------|
| first  | 300      | 13     | 13                               | 67.6       | 45.7                     | 5           |
| best   | 300      | 11     | 11                               | 68.4       | 44.1                     | 6           |
| worst  | 300      | 21     | 21                               | 63.1       | 66.7                     | 4           |

External fragmentation (lower is better):
```
first ###################          45.7%
best  ###################          44.1%  <- best
worst ############################ 66.7%
```

## 3. Disk scheduling

20 requests on 200 cylinders, head starts at 154 moving up. Queue: `104 133 138 179 29 45 97 57 74 7 57 29 145 2 25 40 198 131 176 77`

| Algorithm | Total head movement | Avg seek / request | vs FCFS |
|-----------|---------------------|--------------------|---------|
| FCFS      | 1211                | 60.5               | +0.0%   |
| SSTF      | 348                 | 17.4               | -71.3%  |
| SCAN      | 242                 | 12.1               | -80.0%  |
| C-SCAN    | 389                 | 19.4               | -67.9%  |
| LOOK      | 240                 | 12.0               | -80.2%  |
| C-LOOK    | 383                 | 19.1               | -68.4%  |

Total head movement (shorter is better):
```
FCFS   ############################ 1211
SSTF   ########                     348
SCAN   ######                       242
C-SCAN #########                    389
LOOK   ######                       240  <- best
C-LOOK #########                    383
```

Head path for best policy (LOOK): `154 -> 176 -> 179 -> 198 -> 145 -> 138 -> 133 -> 131 -> 104 -> 97 -> 77 -> 74 -> 57 -> 57 -> 45 -> 40 -> 29 -> 29 -> 25 -> 7 -> 2`

## 4. Deadlock handling

### 4a. Banker's algorithm (5 processes, 3 resource types)

| Process | Allocation | Max   | Need  |
|---------|------------|-------|-------|
| P0      | 0 1 0      | 7 5 3 | 7 4 3 |
| P1      | 2 0 0      | 3 2 2 | 1 2 2 |
| P2      | 3 0 2      | 9 0 2 | 6 0 0 |
| P3      | 2 1 1      | 2 2 2 | 0 1 1 |
| P4      | 0 0 2      | 4 3 3 | 4 3 1 |

Available = `3 3 2` -> state is **SAFE**, safe sequence: `P1 -> P3 -> P4 -> P0 -> P2`

Resource requests:

| Process | Request | Decision | Reason                                        |
|---------|---------|----------|-----------------------------------------------|
| P1      | 1 0 2   | GRANT    | grant keeps the system in a safe state        |
| P4      | 3 3 0   | DENY     | resources not currently available (must wait) |
| P0      | 0 2 0   | DENY     | grant would lead to an UNSAFE state           |

### 4b. Deadlock detection

- Scenario A: no deadlock
- Scenario B (P2 requests one more unit of resource C): DEADLOCK among P1, P2, P3, P4

### 4c. Safe-state probability vs allocation load (400 random systems per row)
```
load 30% ############################ 100.0% safe  <- best
load 50% ############################ 100.0% safe  <- best
load 70% ##########################   92.5% safe
load 90% ###########                  38.5% safe
```
