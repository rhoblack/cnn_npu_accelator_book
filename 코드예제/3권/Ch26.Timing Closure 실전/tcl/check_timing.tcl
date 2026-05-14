# check_timing.tcl
# Ch26. Timing Closure 실전
# 구현 완료 후 Timing 자동 검증 Tcl 스크립트
#
# 실행 방법:
#   Vivado Tcl 콘솔 (구현 완료 후):
#     source {D:/dev/AI/AI CNN 가속기 교재 만들기/코드예제/3권/Ch26.Timing Closure 실전/tcl/check_timing.tcl}

# ─── 설정 ─────────────────────────────────────────────────────
set OUTPUT_DIR    "./timing_reports"
set WNS_MIN_NS    1.0    ;# Slack 최소 마진 (ns) — 권장: 1.0 ns 이상
set WHS_MIN_NS    0.0    ;# Hold Slack 최소값 (ns) — 0 이상이어야 함

# ─── 출력 디렉터리 생성 ───────────────────────────────────────
if {![file exists $OUTPUT_DIR]} {
    file mkdir $OUTPUT_DIR
}

# ─── Timing Summary Report 생성 ──────────────────────────────
puts "\n[TIMING] Generating timing reports..."

report_timing_summary \
    -file "${OUTPUT_DIR}/timing_summary.rpt" \
    -warn_on_violation

report_timing \
    -from [all_registers] \
    -to [all_registers] \
    -max_paths 20 \
    -sort_by slack \
    -file "${OUTPUT_DIR}/critical_paths.rpt"

# ─── CDC Report 생성 ──────────────────────────────────────────
report_cdc \
    -file "${OUTPUT_DIR}/cdc_report.rpt" \
    -details

puts "[INFO] Reports saved to ${OUTPUT_DIR}"

# ─── Timing 수치 추출 ────────────────────────────────────────
# Timing Summary를 문자열로 읽어 파싱
set timing_str [report_timing_summary -return_string -quiet -no_header]

# WNS 추출
proc extract_timing_value {str keyword} {
    if {[regexp "${keyword}\\s+([-\\d.]+)\\s*ns" $str match val]} {
        return $val
    }
    return "N/A"
}

set wns [extract_timing_value $timing_str "WNS"]
set tns [extract_timing_value $timing_str "TNS"]
set whs [extract_timing_value $timing_str "WHS"]
set ths [extract_timing_value $timing_str "THS"]

# ─── 결과 출력 ────────────────────────────────────────────────
puts "\n================================================"
puts "  Timing Closure Verification Summary"
puts "================================================"
puts [format "  %-25s %10s  %s" "Metric" "Value" "Status"]
puts "  ─────────────────────────────────────────────"

# WNS 검사
if {$wns ne "N/A"} {
    set wns_status [expr {$wns >= $WNS_MIN_NS ? "PASS" : "FAIL"}]
    set wns_note [expr {$wns < 0 ? "(Violation!)" : \
                  ($wns < $WNS_MIN_NS ? "(Low margin)" : "(OK)")}]
    puts [format "  %-25s %10s ns  %s %s" \
        "WNS (Worst Neg Slack)" $wns $wns_status $wns_note]
} else {
    puts "  WNS: Could not extract from report"
}

# TNS 검사
if {$tns ne "N/A"} {
    set tns_status [expr {$tns == 0.0 ? "PASS" : "FAIL"}]
    puts [format "  %-25s %10s ns  %s" \
        "TNS (Total Neg Slack)" $tns $tns_status]
}

# WHS 검사
if {$whs ne "N/A"} {
    set whs_status [expr {$whs >= $WHS_MIN_NS ? "PASS" : "FAIL"}]
    puts [format "  %-25s %10s ns  %s" \
        "WHS (Worst Hold Slack)" $whs $whs_status]
}

puts "================================================"

# ─── 종합 판정 ────────────────────────────────────────────────
set overall_pass 1
if {$wns ne "N/A" && $wns < $WNS_MIN_NS} { set overall_pass 0 }
if {$tns ne "N/A" && $tns < 0} { set overall_pass 0 }
if {$whs ne "N/A" && $whs < $WHS_MIN_NS} { set overall_pass 0 }

if {$overall_pass} {
    puts "\n[RESULT] Timing Closure: PASSED"
    puts "  All timing constraints met with sufficient margin."
} else {
    puts "\n[RESULT] Timing Closure: FAILED"
    puts "  Action required:"
    if {$wns ne "N/A" && $wns < 0} {
        puts "    - Setup Violation: Add pipeline registers to critical path"
        puts "    - Check: report_timing -max_paths 5 -sort_by slack"
    }
    if {$whs ne "N/A" && $whs < 0} {
        puts "    - Hold Violation: Check CDC synchronizers, placement"
    }
    if {$wns ne "N/A" && $wns >= 0 && $wns < $WNS_MIN_NS} {
        puts "    - Low margin: Consider reducing clock frequency or adding pipeline"
    }
}

# ─── CDC 위반 확인 ────────────────────────────────────────────
puts "\n[CDC Check]"
set cdc_str [report_cdc -return_string -quiet]
if {[string match "*No CDC violations*" $cdc_str] ||
    [string match "*0 violations*" $cdc_str]} {
    puts "  CDC: No violations found. PASSED"
} else {
    puts "  CDC: Violations detected! Check ${OUTPUT_DIR}/cdc_report.rpt"
    puts "  Action: Add ASYNC_REG attribute to synchronizer FFs"
}

puts "\n[INFO] Full reports: ${OUTPUT_DIR}/"
