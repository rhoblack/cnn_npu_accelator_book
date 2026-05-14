# constraints_timing.xdc
# Ch26. Timing Closure 실전 — XDC 작성과 Timing Report 분석
# 3권 통합 시스템 Timing Constraint 파일
#
# 대상 보드: Zybo Z7-20 (Zynq XC7Z020-1CLG400C)
# 설계: CNN Accelerator + VDMA + AXI DMA + HDMI Overlay
# 작성일: 2026-05-14
#
# 사용 방법:
#   Vivado 프로젝트 → Sources → Constraints → Add Files
#   이 파일을 추가한 후 Implementation 실행
#   구현 완료 후: report_timing_summary 로 검증

# =============================================================================
# 1. 기본 클럭 정의
# =============================================================================
# 주의: Block Design을 사용하는 경우 FCLK_CLK0은 자동 Constraint가 생성됨
# Block Design을 사용하지 않는 독립 합성 환경에서만 아래를 활성화

# create_clock -name FCLK_CLK0 -period 10.000 \
#              [get_pins processing_system7_0/FCLK_CLK0]

# =============================================================================
# 2. MMCM/PLL 파생 클럭 정의 (Pixel Clock)
# =============================================================================
# HDMI 1080p30 Pixel Clock: 148.5 MHz
# clk_wiz_0: Vivado Clock Wizard IP (실제 인스턴스 이름으로 수정)
# 주파수 계산: 100 MHz × (M=7) / (D=1) / (O=5) = 140 MHz (근사값, 실제는 PLL 결과)
# 정확한 값은 clk_wiz_0 IP 설정에서 확인

create_generated_clock \
    -name pixel_clk_148p5 \
    -source [get_pins {clk_wiz_0/inst/mmcme2_adv_inst/CLKIN1}] \
    -multiply_by 7 \
    -divide_by 5 \
    -master_clock FCLK_CLK0 \
    [get_pins {clk_wiz_0/inst/mmcme2_adv_inst/CLKOUT0}]

# BUFG를 거치는 경우 BUFG 출력에도 파생 클럭 정의
create_generated_clock \
    -name pixel_clk_buf \
    -source [get_pins {clk_wiz_0/inst/clkout1_buf/I}] \
    -master_clock pixel_clk_148p5 \
    [get_pins {clk_wiz_0/inst/clkout1_buf/O}]

# =============================================================================
# 3. 클럭 그룹 (비동기 관계 명시)
# =============================================================================
# FCLK0(100 MHz)와 pixel_clk(148.5 MHz)는 비동기 관계
# 이 설정으로 두 클럭 간 경로는 Timing 분석에서 제외됨
# 단, CDC 신호는 반드시 2-Flop Synchronizer로 보호해야 함

set_clock_groups \
    -name async_fclk_pixel \
    -asynchronous \
    -group [get_clocks {FCLK_CLK0}] \
    -group [get_clocks {pixel_clk_148p5 pixel_clk_buf}]

# =============================================================================
# 4. CDC 경로 set_max_delay (2-Flop Synchronizer 보호 경로)
# =============================================================================
# 아래 경로들은 Ch25에서 설계한 cdc_sync_1bit 또는 reset_sync 모듈로 보호됨
# -datapath_only: 클럭 스큐를 무시하고 데이터 경로만 제약
#
# 실제 FF 이름은 합성 후 report_cdc에서 확인하여 수정

# overlay_update_req: AXI(100MHz) → Pixel(148.5MHz) 동기화 1단 FF
set_max_delay \
    -datapath_only \
    10.000 \
    -from [get_cells {*overlay_update_req_reg*}] \
    -to [get_cells {*pixel_domain*overlay_sync_ff_reg[0]*}]

# frame_sync_out: Pixel(148.5MHz) → AXI(100MHz) 동기화 1단 FF
set_max_delay \
    -datapath_only \
    6.734 \
    -from [get_cells {*frame_sync_src_reg*}] \
    -to [get_cells {*axi_domain*frame_sync_ff_reg[0]*}]

# overlay_done: Pixel(148.5MHz) → AXI(100MHz)
set_max_delay \
    -datapath_only \
    6.734 \
    -from [get_cells {*overlay_done_src_reg*}] \
    -to [get_cells {*axi_domain*overlay_done_ff_reg[0]*}]

# =============================================================================
# 5. Reset 경로 (비동기 리셋 → 동기화 체인)
# =============================================================================
# PS에서 제공하는 ps_rst_n은 비동기 신호
# reset_sync 모듈이 동기화를 담당하므로 Timing 분석 제외

set_false_path \
    -from [get_pins {processing_system7_0/FCLK_RESET0_N}] \
    -to [all_registers]

# =============================================================================
# 6. 입출력 타이밍 제약 (선택사항 — HDMI 핀)
# =============================================================================
# HDMI TX 핀: Pixel Clock 기준 출력 타이밍
# 실제 HDMI 슬레이브 디바이스 스펙에 맞게 수정 필요
# (현재 값은 예시; 실제 TMDS 타이밍은 IP 내부에서 처리됨)

# set_output_delay -clock [get_clocks pixel_clk_buf] -max 2.0 \
#     [get_ports {hdmi_tx_clk_p hdmi_tx_clk_n}]
# set_output_delay -clock [get_clocks pixel_clk_buf] -min -1.0 \
#     [get_ports {hdmi_tx_clk_p hdmi_tx_clk_n}]

# =============================================================================
# 7. 디버그 ILA 관련 (ILA 사용 시 추가)
# =============================================================================
# ILA 프로브 신호에 대한 별도 Constraint는 불필요
# Vivado가 ILA IP를 삽입할 때 자동으로 처리

# =============================================================================
# 작성자 주의사항
# =============================================================================
# 1. 모든 인스턴스 이름(clk_wiz_0, processing_system7_0 등)은
#    실제 Block Design의 IP 이름과 일치해야 함
# 2. set_max_delay의 -to 경로의 FF 이름은 합성 후 report_cdc로 확인
# 3. WNS < 0이면 이 파일로 해결하려 하지 말고 RTL 수정(파이프라인 추가) 우선
# 4. 이 파일을 수정하면 반드시 Implementation을 재실행해야 함
