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
# After this step, check figure "Address editor" , every setting should appear like that....

After that One thing to fix: the range shows 1G, but the PYNQ-Z2 has 512 MB.

Earlier it showed 512M. The range follows the DDR size in the PS settings, so the PS has gone back to the default DDR configuration (1 GB) since you rebuilt the design.
On the board, the PYNQ system already sets up its own DDR, so this won't stop it working. Still, the design should match the hardware.
Fix: double-click the Zynq block and open DDR Configuration. Set Memory Part to MT41K256M16 RE-125 and Effective DRAM Bus Width to 32 Bit. After that, the Address Editor range should read 512M (high address 0x1FFF_FFFF). If it doesn't update, click Auto Assign Address again.
Also recheck Clock Configuration while you're in there: input frequency 50 MHz, FCLK_CLK0 at 100 MHz.


Two details are not critical for you:

DDR clock (533.333 MHz): this is the Vivado default. The PYNQ-Z2 board preset uses about 525 MHz, as far as I remember. With a 50 MHz input clock you can set 525 here to match, but it makes no difference to your bitstream.
Training/Board Details (User Input): these are board-specific delay values. The preset fills them in. They matter only if you boot the board from a Vivado-generated PS setup. With PYNQ, the board's SD-card image already initializes the DDR at boot. Loading your .bit afterwards changes only the PL (FPGA fabric), so these values are not used.

You can leave everything else as it is. Click OK, then:

1.Check that the Address Editor now shows 512M for the three gmem ports.
2.In Clock Configuration, check that the input frequency is 50 and FCLK_CLK0 is 100.
3.Press F6 to validate the design.
4.Create the HDL wrapper (right-click design_1.bd → Create HDL Wrapper → Let Vivado manage).
5.Click Generate Bitstream.
