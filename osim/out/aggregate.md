# Multi-seed aggregate (5 runs, seeds 42, 43, 44, 45, 46)

## Mean CPU average waiting time
```
FCFS     ######################       10.57
SJF      ################             7.40
SRTF     ##############               6.70  <- best
RR       ############################ 13.18
PRIORITY #####################        9.97
```

## Mean page faults (4 frames)
```
FIFO  ############################ 78.4
LRU   ##########################   71.8
CLOCK ###########################  76.2
OPT   #################            47.8  <- best
```

## Mean external fragmentation %
```
first ####################         48.5%
best  ##################           45.2%  <- best
worst ############################ 68.4%
```

## Mean disk head movement
```
FCFS   ############################ 1294
SSTF   #####                        253
SCAN   ######                       282
C-SCAN ########                     382
LOOK   #####                        250  <- best
C-LOOK #######                      334
```

## CPU policy wins (lowest avg wait)
```
FCFS                                  0
SJF      ###################          2
SRTF     ############################ 3  <- best
RR                                    0
PRIORITY                              0
```
