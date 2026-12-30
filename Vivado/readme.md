# VIVADO 
# 1. Add and configure the processor

Add ZYNQ7 Processing System, then click Run Block Automation (tick Apply Board Preset if you have the PYNQ-Z2 board files).
Double-click it and set:
Clock Configuration: Input Frequency 50 MHz (unless the preset already set it), and FCLK_CLK0 100 MHz.
PS-PL Configuration: enable S AXI HP0 (under HP Slave AXI Interface). Keep M AXI GP0 enabled.
DDR Configuration: if you have no preset, Memory Part MT41K256M16 RE-125, 32-bit.

# 2. Add the other blocks

Add mm_tile (it will be named mm_tile_0).
Add two AXI SmartConnect blocks. Rename them smc_ctrl and smc_mem (right-click → Rename, or in the block's properties).
Add a Processor System Reset.

# 3. Set the port counts

smc_ctrl: Number of Slave Interfaces 1, Master Interfaces 1.
smc_mem: Number of Slave Interfaces 3, Master Interfaces 1.

# 4. Wire the AXI interfaces (drag one pin to another)

From	----> To
* processing_system7_0/M_AXI_GP0	---->smc_ctrl/S00_AXI
* smc_ctrl/M00_AXI ---->	mm_tile_0/s_axi_control
* mm_tile_0/m_axi_gmemA	----> smc_mem/S00_AXI
* mm_tile_0/m_axi_gmemB ---->	smc_mem/S01_AXI
* mm_tile_0/m_axi_gmemC ---->	smc_mem/S02_AXI
* smc_mem/M00_AXI	----> processing_system7_0/S_AXI_HP0

# 5. Wire clocks and resets (or let automation do it)

Easiest: click Run Connection Automation, tick All Automation, and click OK. It connects the clocks and resets, and you only need to check the result.
If you prefer to do it by hand:
FCLK_CLK0 goes to M_AXI_GP0_ACLK, S_AXI_HP0_ACLK, mm_tile_0/ap_clk, both SmartConnects' aclk, and the reset block's slowest_sync_clk.
FCLK_RESET0_N goes to the reset block's ext_reset_in.
peripheral_aresetn goes to mm_tile_0/ap_rst_n and both SmartConnects' aresetn.

# 6. Check before moving on

gmemA, gmemB and gmemC all go to smc_mem and nowhere else.
smc_ctrl connects only the PS M_AXI_GP0 and s_axi_control.
Press F6. There should be no errors.
Open the Address Editor and click Auto Assign Address. You want one network with the three gmem ports pointing to HP0_DDR_LOWOCM (0x0, 512M), and one with s_axi_control at 0x4000_0000 (64K).
