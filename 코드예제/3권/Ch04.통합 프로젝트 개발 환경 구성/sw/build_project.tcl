# build_project.tcl
# ------------------
# 3권 Chapter 4 — 통합 Vivado 프로젝트 빌드 자동화 스크립트
#
# 사용법:
#   vivado -mode batch -source build_project.tcl
#
# 전제 조건:
#   - ip_repo/cnn_accelerator_v1_0/ 폴더가 존재해야 함
#   - bd/create_bd.tcl 파일이 존재해야 함 (Block Design 재생성 스크립트)
#   - constraints/zybo_z7.xdc 파일이 존재해야 함
#
# 생성되는 파일:
#   vivado/integration.xpr      - Vivado 프로젝트
#   vivado/integration.runs/    - 합성/구현 결과
#   bitstream/integration.bit   - Bitstream

# ============================================================
# 1. 프로젝트 설정
# ============================================================

set PROJECT_NAME "integration"
set PROJECT_DIR  "./vivado"
set DEVICE       "xc7z020clg400-1"
set IP_REPO_DIR  "./ip_repo"
set BD_TCL       "./bd/create_bd.tcl"
set XDC_FILE     "./constraints/zybo_z7.xdc"
set BIT_DIR      "./bitstream"

# ============================================================
# 2. 프로젝트 생성
# ============================================================

puts "INFO: 프로젝트 생성 시작"
create_project $PROJECT_NAME $PROJECT_DIR -part $DEVICE -force

# IP Repository 설정
set_property ip_repo_paths $IP_REPO_DIR [current_project]
update_ip_catalog

# ============================================================
# 3. RTL 소스 추가
# ============================================================

# CNN Accelerator RTL (IP로 패키징된 경우 이 단계는 불필요)
# add_files -norecurse [glob ./rtl/*.sv]

# ============================================================
# 4. Block Design 생성
# ============================================================

puts "INFO: Block Design 생성 중..."
if {[file exists $BD_TCL]} {
    source $BD_TCL
} else {
    puts "WARNING: $BD_TCL 파일이 없습니다."
    puts "         Vivado GUI에서 수동으로 Block Design을 생성하세요."
    # 최소 Block Design 생성 (PS만 포함)
    create_bd_design "integration_bd"
    create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0
    apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
        -config {make_external "FIXED_IO, DDR" apply_board_preset "1"} \
        [get_bd_cells processing_system7_0]
    save_bd_design
}

# ============================================================
# 5. HDL Wrapper 생성
# ============================================================

puts "INFO: HDL Wrapper 생성"
set bd_files [get_files *.bd]
if {[llength $bd_files] > 0} {
    generate_target all [lindex $bd_files 0]
    make_wrapper -files [lindex $bd_files 0] -top
    add_files -norecurse [glob $PROJECT_DIR/${PROJECT_NAME}.srcs/sources_1/bd/*/hdl/*_wrapper.v]
    set_property top [glob -tail -nocomplain $PROJECT_DIR/${PROJECT_NAME}.srcs/sources_1/bd/*/hdl/*_wrapper.v] [current_fileset]
} else {
    puts "WARNING: Block Design 파일을 찾을 수 없습니다."
}

# ============================================================
# 6. 제약 파일 추가
# ============================================================

if {[file exists $XDC_FILE]} {
    add_files -fileset [get_filesets constrs_1] -norecurse $XDC_FILE
    puts "INFO: XDC 파일 추가: $XDC_FILE"
} else {
    puts "WARNING: XDC 파일이 없습니다: $XDC_FILE"
}

# ============================================================
# 7. 합성 실행
# ============================================================

puts "INFO: 합성 시작..."
launch_runs synth_1 -jobs 4
wait_on_run synth_1

set synth_progress [get_property PROGRESS [get_runs synth_1]]
set synth_status   [get_property STATUS   [get_runs synth_1]]
puts "INFO: 합성 완료 - Progress: $synth_progress, Status: $synth_status"

if {$synth_progress != "100%"} {
    puts "ERROR: 합성 실패!"
    exit 1
}

# 합성 경고 확인
open_run synth_1 -name synth_1
set critical_warnings [get_msg_config -count -severity {CRITICAL WARNING}]
puts "INFO: Critical Warning 수: $critical_warnings"
if {$critical_warnings > 0} {
    puts "WARNING: Critical Warning이 있습니다. 확인이 필요합니다."
    # exit 1  # 강제 종료 옵션 (필요 시 주석 해제)
}

# ============================================================
# 8. 구현 및 Bitstream 생성
# ============================================================

puts "INFO: 구현 및 Bitstream 생성 시작..."
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

set impl_progress [get_property PROGRESS [get_runs impl_1]]
puts "INFO: 구현 완료 - Progress: $impl_progress"

if {$impl_progress != "100%"} {
    puts "ERROR: 구현 실패!"
    exit 1
}

# Timing 확인
open_run impl_1 -name impl_1
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
puts "INFO: Worst Negative Slack (WNS) = $wns ns"
if {$wns < 0} {
    puts "WARNING: Timing Violation 발생! WNS = $wns ns"
    puts "         Part 6의 Timing Closure 방법을 참고하세요."
} else {
    puts "INFO: Timing Closure 달성!"
}

# ============================================================
# 9. Bitstream 복사
# ============================================================

file mkdir $BIT_DIR
set bit_file [glob -nocomplain $PROJECT_DIR/${PROJECT_NAME}.runs/impl_1/*.bit]
if {[llength $bit_file] > 0} {
    file copy -force [lindex $bit_file 0] $BIT_DIR/integration.bit
    puts "INFO: Bitstream 저장: $BIT_DIR/integration.bit"
} else {
    puts "WARNING: Bitstream 파일을 찾을 수 없습니다."
}

puts "INFO: 빌드 완료!"
puts "INFO: Bitstream 경로: $BIT_DIR/integration.bit"
