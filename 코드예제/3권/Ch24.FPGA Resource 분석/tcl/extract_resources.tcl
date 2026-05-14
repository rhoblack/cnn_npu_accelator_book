# extract_resources.tcl
# Ch24. FPGA Resource 분석 — Vivado Tcl 스크립트
# 구현 완료 후 Utilization/Power Report를 자동 생성하고 임계값 체크
#
# 실행 방법:
#   Vivado Tcl 콘솔에서:
#     source {D:/dev/AI/AI CNN 가속기 교재 만들기/코드예제/3권/Ch24.FPGA Resource 분석/tcl/extract_resources.tcl}
#   또는 배치 모드:
#     vivado -mode batch -source extract_resources.tcl

# ─── 설정 ─────────────────────────────────────────────────────
set OUTPUT_DIR "./reports"
set LUT_WARN_PCT  80
set BRAM_WARN_PCT 80
set DSP_WARN_PCT  90

# ─── 출력 디렉터리 생성 ───────────────────────────────────────
if {![file exists $OUTPUT_DIR]} {
    file mkdir $OUTPUT_DIR
    puts "[INFO] Created output directory: $OUTPUT_DIR"
}

# ─── Utilization Report ───────────────────────────────────────
puts "\n[REPORT] Generating Utilization Reports..."

# 전체 계층 보고서
report_utilization \
    -file "${OUTPUT_DIR}/utilization_hierarchical.rpt" \
    -hierarchical \
    -hierarchical_depth 4

# 단순 요약 보고서
report_utilization \
    -file "${OUTPUT_DIR}/utilization_summary.rpt"

puts "[INFO] Utilization reports saved to ${OUTPUT_DIR}"

# ─── Power Report ─────────────────────────────────────────────
puts "\n[REPORT] Generating Power Report..."

# 토글 레이트 기본값 설정 (활동도 데이터 없을 때)
set_switching_activity -default_toggle_rate 0.25 -type register
set_switching_activity -default_toggle_rate 0.15 -type lut

report_power \
    -file "${OUTPUT_DIR}/power_report.rpt"

puts "[INFO] Power report saved to ${OUTPUT_DIR}/power_report.rpt"

# ─── 리소스 수치 추출 및 임계값 체크 ──────────────────────────
puts "\n[CHECK] Checking resource utilization thresholds..."

# 현재 구현의 리소스 수치 읽기
set lut_used  [get_property USED [get_primitive_cells -filter {REF_NAME =~ LUT*}]]
set ff_used   [get_property USED [get_primitive_cells -filter {REF_NAME =~ FD*}]]

# Vivado Tcl로 리소스 요약 가져오기
# (report_utilization -return_string 옵션 사용)
set util_str [report_utilization -return_string -quiet]

# 정규식으로 핵심 수치 추출
proc extract_utilization {report_str pattern} {
    if {[regexp $pattern $report_str match used avail]} {
        set pct [expr {100.0 * $used / $avail}]
        return [list $used $avail $pct]
    }
    return [list 0 1 0.0]
}

# LUT as Logic 추출
set lut_data [extract_utilization $util_str {LUT as Logic\s+\|\s+(\d+)\s+\|\s+(\d+)}]
set lut_used [lindex $lut_data 0]
set lut_avail [lindex $lut_data 1]
set lut_pct   [lindex $lut_data 2]

# BRAM36 추출
set bram_data [extract_utilization $util_str {RAMB36/FIFO\s+\|\s+(\d+)\s+\|\s+(\d+)}]
set bram_used [lindex $bram_data 0]
set bram_avail [lindex $bram_data 1]
set bram_pct  [lindex $bram_data 2]

# DSP 추출
set dsp_data [extract_utilization $util_str {DSP48E1\s+\|\s+(\d+)\s+\|\s+(\d+)}]
set dsp_used [lindex $dsp_data 0]
set dsp_avail [lindex $dsp_data 1]
set dsp_pct  [lindex $dsp_data 2]

# ─── 결과 출력 ────────────────────────────────────────────────
puts "\n================================================"
puts "  FPGA Resource Utilization Summary"
puts "================================================"
puts [format "  %-20s %6s / %-6s  (%5.1f%%)" \
    "LUT as Logic" $lut_used $lut_avail $lut_pct]
puts [format "  %-20s %6s / %-6s  (%5.1f%%)" \
    "BRAM36" $bram_used $bram_avail $bram_pct]
puts [format "  %-20s %6s / %-6s  (%5.1f%%)" \
    "DSP48E1" $dsp_used $dsp_avail $dsp_pct]
puts "================================================"

# ─── 임계값 경고 ─────────────────────────────────────────────
set warning_found 0

if {$lut_pct > $LUT_WARN_PCT} {
    puts "\n[WARNING] LUT usage ${lut_pct}% exceeds threshold ${LUT_WARN_PCT}%"
    puts "  -> Check: DSP mapping, ILA probe reduction"
    set warning_found 1
}

if {$bram_pct > $BRAM_WARN_PCT} {
    puts "\n[WARNING] BRAM usage ${bram_pct}% exceeds threshold ${BRAM_WARN_PCT}%"
    puts "  -> Check: Weight buffer DDR migration, LUTRAM replacement"
    set warning_found 1
}

if {$dsp_pct > $DSP_WARN_PCT} {
    puts "\n[WARNING] DSP usage ${dsp_pct}% exceeds threshold ${DSP_WARN_PCT}%"
    puts "  -> Check: MAC parallelism reduction"
    set warning_found 1
}

if {$warning_found == 0} {
    puts "\n[OK] All resources within safe limits."
}

# ─── CSV 파일 저장 (Python 분석용) ───────────────────────────
set csv_file "${OUTPUT_DIR}/utilization_summary.csv"
set fp [open $csv_file w]
puts $fp "Resource,Used,Available,Pct"
puts $fp "LUT,${lut_used},${lut_avail},${lut_pct}"
puts $fp "BRAM36,${bram_used},${bram_avail},${bram_pct}"
puts $fp "DSP,${dsp_used},${dsp_avail},${dsp_pct}"
close $fp
puts "\n[INFO] CSV summary saved: $csv_file"
puts "[INFO] Run: python resource_analyzer.py ${csv_file}"
