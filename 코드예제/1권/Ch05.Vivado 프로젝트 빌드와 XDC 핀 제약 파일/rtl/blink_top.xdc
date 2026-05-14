# blink_top.xdc
# Zybo Z7-20 — blink_top.sv 핀 제약
# Vivado 2022.2 기준
# 사용 핀: 온보드 125MHz 클럭, BTN0(리셋), LED 4개

##------------------------------------------------------------------------------
## Clock: 125 MHz, 핀 K17, LVCMOS33, 8ns 주기
##------------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN K17 IOSTANDARD LVCMOS33 } [get_ports { sys_clk }];
create_clock -add -name sys_clk_pin -period 8.000 -waveform {0 4} [get_ports { sys_clk }];

##------------------------------------------------------------------------------
## Reset: 버튼 BTN0 (K18, active-low 동작을 위해 PULLUP 설정)
##------------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN K18 IOSTANDARD LVCMOS33 } [get_ports { rst_n }];
set_property PULLUP TRUE [get_ports { rst_n }];

##------------------------------------------------------------------------------
## LEDs (LVCMOS33, DRIVE 8mA, SLEW SLOW 권장)
##------------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN M14 IOSTANDARD LVCMOS33 } [get_ports { led[0] }];
set_property -dict { PACKAGE_PIN M15 IOSTANDARD LVCMOS33 } [get_ports { led[1] }];
set_property -dict { PACKAGE_PIN G14 IOSTANDARD LVCMOS33 } [get_ports { led[2] }];
set_property -dict { PACKAGE_PIN D18 IOSTANDARD LVCMOS33 } [get_ports { led[3] }];

# 출력 드라이브 강도 및 슬루율 (LED는 SLOW 충분)
set_property DRIVE 8     [get_ports { led[*] }];
set_property SLEW  SLOW  [get_ports { led[*] }];
