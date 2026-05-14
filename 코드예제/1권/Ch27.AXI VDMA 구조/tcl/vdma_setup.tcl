# vdma_setup.tcl
# Vivado Block Design에서 AXI VDMA IP 파라미터 설정 스크립트
# 1권 Chapter 27 -- AXI VDMA 구조
#
# 사용 방법:
#   Vivado Tcl Console에서:
#     source {d:/dev/path/tcl/vdma_setup.tcl}
#   또는 Block Design이 열린 상태에서 실행
#
# 전제 조건:
#   - Vivado 2022.2 이상
#   - Block Design이 열려 있어야 함
#   - axi_vdma_0 IP가 Block Design에 이미 추가되어 있어야 함
#     (미추가 시 아래 주석 처리된 create_bd_cell 명령 사용)

# --- AXI VDMA IP 생성 (Block Design에 없는 경우 주석 해제) ---
# create_bd_cell -type ip -vlnv xilinx.com:ip:axi_vdma:6.3 axi_vdma_0

# --- 1권 실습 권장 VDMA IP 설정 ---

# MM2S 채널 활성화 (DDR Read -> 디스플레이 출력)
set_property CONFIG.c_include_mm2s          {1} [get_bd_cells axi_vdma_0]

# S2MM 채널 활성화 (카메라 입력 -> DDR Write)
set_property CONFIG.c_include_s2mm          {1} [get_bd_cells axi_vdma_0]

# AXI4 데이터 버스 폭 (HP 포트 폭과 일치시킴: 64-bit)
# HP 포트가 128-bit 모드인 경우 128로 변경
set_property CONFIG.c_m_axi_mm2s_data_width {64} [get_bd_cells axi_vdma_0]
set_property CONFIG.c_m_axi_s2mm_data_width {64} [get_bd_cells axi_vdma_0]

# AXI4-Stream Video 데이터 폭 (RGB888 = 24-bit)
set_property CONFIG.c_m_axis_mm2s_tdata_width {24} [get_bd_cells axi_vdma_0]
set_property CONFIG.c_s_axis_s2mm_tdata_width  {24} [get_bd_cells axi_vdma_0]

# 최대 Frame Store 수 (Triple Buffering = 3)
# Double Buffering만 사용하는 경우 2로 변경
set_property CONFIG.c_num_fstores             {3} [get_bd_cells axi_vdma_0]

# Genlock 모드 비활성화 (단순 Circular Mode 사용)
# MM2S와 S2MM을 독립적으로 동작시킬 때 0 (None)
set_property CONFIG.c_mm2s_genlock_mode       {0} [get_bd_cells axi_vdma_0]
set_property CONFIG.c_s2mm_genlock_mode       {0} [get_bd_cells axi_vdma_0]

# Scatter-Gather 비활성화 (Direct Register 모드 사용)
# DRE(Data Realignment Engine): 비정렬 전송 지원 — 정렬 주소 사용 시 불필요
set_property CONFIG.c_include_mm2s_dre        {0} [get_bd_cells axi_vdma_0]
set_property CONFIG.c_include_s2mm_dre        {0} [get_bd_cells axi_vdma_0]

# TUSER 폭 (Frame 시작 신호 = 1-bit; SOF: Start Of Frame)
set_property CONFIG.c_m_axis_mm2s_tuser_bits  {1} [get_bd_cells axi_vdma_0]
set_property CONFIG.c_s_axis_s2mm_tuser_bits  {1} [get_bd_cells axi_vdma_0]

# --- 파라미터 확인 출력 ---
puts "=== AXI VDMA 설정 완료 ==="
puts "MM2S Data Width : [get_property CONFIG.c_m_axi_mm2s_data_width [get_bd_cells axi_vdma_0]]"
puts "S2MM Data Width : [get_property CONFIG.c_m_axi_s2mm_data_width [get_bd_cells axi_vdma_0]]"
puts "Stream Width    : [get_property CONFIG.c_m_axis_mm2s_tdata_width [get_bd_cells axi_vdma_0]] (MM2S) / [get_property CONFIG.c_s_axis_s2mm_tdata_width [get_bd_cells axi_vdma_0]] (S2MM)"
puts "Frame Stores    : [get_property CONFIG.c_num_fstores [get_bd_cells axi_vdma_0]]"
puts "================================="

# --- 현재 VDMA 전체 CONFIG 덤프 (디버그용, 필요 시 주석 해제) ---
# foreach prop [list_property [get_bd_cells axi_vdma_0]] {
#     if {[string match CONFIG.* $prop]} {
#         puts "$prop = [get_property $prop [get_bd_cells axi_vdma_0]]"
#     }
# }
