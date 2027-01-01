# VITIS 2026.1
* Top function: mm_tile
* Device name: xc7z020clg400-1

# RESULTS

## Resource utilization and timing

Target device: Zynq-7020 (xc7z020clg400-1), PYNQ-Z2. Kernel: `mm_tile` (INT8, 64x64 output tile, 64 MACs/clock).

| Resource | Device total | HLS estimate (Vitis HLS synthesis) | HLS util. | Implemented (Vivado, 100 MHz) | Vivado util. |
|---|---|---|---|---|---|
| LUT | 53,200 | 13,435 | 25.3% | 9,301 | 17.5% |
| FF | 106,400 | 7,111 | 6.7% | 10,617 | 10.0% |
| BRAM | 140 (36 Kb tiles) | 74 (18 Kb blocks, = 37 tiles) | 26.4% | 21 (36 Kb tiles) | 15.0% |
| DSP48 | 220 | 37 | 16.8% | 44 | 20.0% |
| URAM | 0 | 0 | - | 0 | - |

Notes:
- HLS figures are synthesis estimates for the `mm_tile` kernel only. Vivado figures are post-implementation for the whole design (kernel + AXI interconnects).
- HLS reports BRAM in 18 Kb blocks (74 of 280). Vivado reports 36 Kb tiles (21 of 140).

| Timing | Value |
|---|---|
| Target clock | 10 ns (100 MHz) |
| HLS estimated clock period | 7.30 ns (slack 2.70 ns, estimate) |
| Vivado worst negative slack (WNS) | +0.287 ns |
| Vivado worst hold slack (WHS) | +0.018 ns |
| Failed routes | 0 |
| Power (Vivado estimate) | 1.767 W |

| Performance of one kernel call (K = 512) | Value |
|---|---|
| HLS estimated latency | about 34,000 cycles (about 0.34 ms at 100 MHz) |
| HLS interval (dataflow) | 33,450 cycles |
| C/RTL co-simulation latency | 4,666 cycles (kt=1), 33,905 cycles (kt=8) |
| MACs per clock (compute stage) | about 62.7 of 64 peak |

| HLS stage | Latency (cycles) | BRAM | DSP | FF | LUT |
|---|---|---|---|---|---|
| load_rows (A) | about 4,100 | 0 | 0 | 955 | 998 |
| load_rows_1 (Bt) | about 4,100 | 0 | 0 | 854 | 942 |
| compute | 33,449 | 8 | 37 | 2,149 | 8,084 |
| write_c | about 4,100 | 0 | 0 | 191 | 148 |
| **mm_tile (top)** | **about 34,000** | **74** | **37** | **7,111** | **13,435** |
