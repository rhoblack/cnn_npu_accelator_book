# build.tcl
# Vivado 2022.2 기준 — 명령줄 실행: vivado -mode tcl -source build.tcl
# 목적: Zybo Z7-20 기반 PS-only 프로젝트를 처음부터 생성하고 비트스트림까지 빌드
#
# 사용법 (Windows PowerShell):
#   vivado -mode tcl -source build.tcl -nojournal -nolog
#
# 빌드 완료 후:
#   - XSA 파일: project/ch03_hello_ps.xsa
#   - 비트스트림: project/ch03_hello_ps.runs/impl_1/design_1_wrapper.bit

# --- 0. 변수 설정 ------------------------------------------------------------
set project_name  "ch03_hello_ps"
set project_dir   "./project"
set bd_name       "design_1"
set target_part   "xc7z020clg400-1"
set target_board  "digilentinc.com:zybo-z7-20:part0:1.0"

# --- 1. 프로젝트 생성 ---------------------------------------------------------
create_project $project_name $project_dir \
    -part $target_part -force
set_property board_part $target_board [current_project]

# --- 2. IP Repository 추가 (사용자 IP 있을 경우 활성화) ----------------------
# set_property ip_repo_paths [list "../ip"] [current_project]
# update_ip_catalog

# --- 3. 블록 디자인 생성 -------------------------------------------------------
create_bd_design $bd_name
open_bd_design [get_bd_designs $bd_name]

# Board preset이 있는 Zynq PS 추가
set ps_cell [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 ps7_0]

# Zybo Z7-20 보드 preset 자동 적용
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
    -config {make_external "FIXED_IO, DDR" apply_board_preset "1" \
             Master "Disable" Slave "Disable" } \
    [get_bd_cells ps7_0]

# UART 활성화 확인 (Board preset에 의해 UART1이 이미 활성화됨)
validate_bd_design
save_bd_design
close_bd_design [get_bd_designs $bd_name]

# --- 4. HDL Wrapper 생성 ------------------------------------------------------
make_wrapper -files [get_files ${bd_name}.bd] -top
add_files -norecurse \
    "${project_dir}/${project_name}.srcs/sources_1/bd/${bd_name}/hdl/${bd_name}_wrapper.v"
set_property top ${bd_name}_wrapper [current_fileset]

# --- 5. Synthesis 실행 --------------------------------------------------------
launch_runs synth_1 -jobs 4
wait_on_run synth_1

# --- 6. Implementation 실행 ---------------------------------------------------
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

# --- 7. XSA export (Vitis 입력용) ----------------------------------------------
write_hw_platform -fixed -include_bit -force \
    -file "${project_dir}/${project_name}.xsa"

puts "===== BUILD COMPLETE ====="
puts "XSA: ${project_dir}/${project_name}.xsa"
puts "BIT: ${project_dir}/${project_name}.runs/impl_1/${bd_name}_wrapper.bit"
