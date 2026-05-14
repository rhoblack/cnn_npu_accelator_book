# blink_top_v2.xdc
# Zybo Z7-20 — blink_top_v2.sv (마퀴 패턴) 핀 제약
# Vivado 2022.2 기준

##------------------------------------------------------------------------------
## Clock: 125 MHz, 핀 K17
##------------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN K17 IOSTANDARD LVCMOS33 } [get_ports { sys_clk }];
create_clock -add -name sys_clk_pin -period 8.000 -waveform {0 4} [get_ports { sys_clk }];

##------------------------------------------------------------------------------
## Buttons
##------------------------------------------------------------------------------
# BTN0: 리셋 (active-low, PULLUP)
set_property -dict { PACKAGE_PIN K18 IOSTANDARD LVCMOS33 } [get_ports { rst_n }];
set_property PULLUP TRUE [get_ports { rst_n }];

# BTN1: 방향 전환 (active-high)
set_property -dict { PACKAGE_PIN P16 IOSTANDARD LVCMOS33 } [get_ports { dir_btn }];

##------------------------------------------------------------------------------
## LEDs
##------------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN M14 IOSTANDARD LVCMOS33 } [get_ports { led[0] }];
set_property -dict { PACKAGE_PIN M15 IOSTANDARD LVCMOS33 } [get_ports { led[1] }];
set_property -dict { PACKAGE_PIN G14 IOSTANDARD LVCMOS33 } [get_ports { led[2] }];
set_property -dict { PACKAGE_PIN D18 IOSTANDARD LVCMOS33 } [get_ports { led[3] }];

set_property DRIVE 8    [get_ports { led[*] }];
set_property SLEW  SLOW [get_ports { led[*] }];
