Both files are same (Just in .py and .ipynb format)
# Opening Jupyter
## When Pynq connected to Wi-fi modem
In CMD, 'ping pynq' and the adress opens up, copy paste that address on to the browser
## When pynq connected to laptop/pc 
Each time you power on
1. Connect the Ethernet cable between the board and the laptop, and the micro-USB (PROG/UART) cable for power and the terminal.
2. Turn the board on and wait 1 to 2 minutes.
3. Open PuTTY (Serial, your COM port, 115200) and log in as xilinx / xilinx.
4. Run these
   -sudo pkill dhclient
   -sudo pkill dhcpcd
   -sudo ip addr flush dev eth0
   -sudo ip addr add 192.168.2.99/24 dev eth0
5. In the browser, open http://192.168.2.99:9090 (password xilinx).

# Final results


Setup: PYNQ-Z2 (Zynq-7020, Cortex-A9), 10 phone-photo image pairs, 256 keypoints per image, single ARM core, PL clock 100 MHz.

| Metric | ARM only (float32) | ARM + FPGA (INT8 engine) | Change |
|---|---|---|---|
| Mean time per pair | 14.78 s | 9.81 s | **1.51x faster** (1.33x to 1.57x per pair) |
| Linear layers (time per pair) | 9.50 s | 4.31 s | about 2.2x faster |
| RANSAC inliers (mean per pair) | 69.8 | 69.6 | -0.3% |
| Matches (mean per pair) | 89.4 | 89.9 | +0.6% |
| Identical matches to float | - | 95.6% | - |
| FPGA output vs software INT8 | - | bit-exact | - |

Notes:
- Accuracy is measured against the float32 model on the same pairs. No ground-truth camera poses were used.
- Baseline is NumPy float32 on the Cortex-A9. A tuned NEON INT8 baseline was not compared.
- Results are from 10 image pairs, so treat them as a trend.
