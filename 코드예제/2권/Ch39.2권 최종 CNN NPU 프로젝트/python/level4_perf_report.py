#!/usr/bin/env python3
"""
level4_perf_report.py
Level 4: Vivado Utilization Report 파싱 + 성능 분석 보고서 생성
의존성: numpy, re, os
"""

import re
import os
import sys
import argparse
import numpy as np

# =============================================================================
# 설정
# =============================================================================
CLK_FREQ_MHZ   = 100.0          # FCLK_CLK0
CLK_PERIOD_NS  = 1000.0 / CLK_FREQ_MHZ   # 10ns
IMG_H          = 28
IMG_W          = 28
NUM_FILTERS    = 8

# Zybo Z7-20 총 리소스
TOTAL_LUT      = 53200
TOTAL_FF       = 106400
TOTAL_BRAM36   = 140
TOTAL_DSP48    = 220

# =============================================================================
# Vivado Utilization Report 파싱
# =============================================================================
def parse_utilization_report(rpt_path):
    """
    Vivado Implementation Utilization Report (.rpt) 파싱
    예시 라인: | Slice LUTs*     |  8543 |     0 |   53200 |  16.06 |
    """
    resources = {
        'LUT':    0, 'FF': 0, 'BRAM36': 0, 'DSP48': 0, 'BUFG': 0
    }

    if not os.path.exists(rpt_path):
        print(f"[WARNING] Report file not found: {rpt_path}")
        print("          수동으로 수치를 입력하세요.")
        return resources

    patterns = {
        'LUT':   r'\|\s*Slice LUTs\*?\s*\|\s*(\d+)',
        'FF':    r'\|\s*Slice Registers\s*\|\s*(\d+)',
        'BRAM36':r'\|\s*Block RAM Tile\s*\|\s*(\d+)',
        'DSP48': r'\|\s*DSPs\s*\|\s*(\d+)',
        'BUFG':  r'\|\s*Bufgctrl\s*\|\s*(\d+)',
    }

    with open(rpt_path, 'r') as f:
        content = f.read()

    for key, pat in patterns.items():
        m = re.search(pat, content)
        if m:
            resources[key] = int(m.group(1))

    return resources

# =============================================================================
# 성능 계산
# =============================================================================
def calc_performance(clk_count, total_ns=None):
    """
    clk_count: ILA 또는 UART 로그에서 측정한 클럭 수
    total_ns:  UART XTime 기반 측정값 (선택)
    """
    conv_latency_us = clk_count * CLK_PERIOD_NS / 1000.0

    input_pixels = IMG_H * IMG_W
    throughput_mpps = input_pixels / conv_latency_us  # Mpixels/sec

    return {
        'clk_count':       clk_count,
        'conv_latency_us': conv_latency_us,
        'throughput_mpps': throughput_mpps,
        'total_latency_us': total_ns / 1000.0 if total_ns else None
    }

# =============================================================================
# 정확도 분석
# =============================================================================
def analyze_accuracy(golden_file, fpga_file=None):
    """Golden Model과 FPGA 출력 비교 분석"""
    if not os.path.exists(golden_file):
        print(f"[WARNING] Golden output not found: {golden_file}")
        return None

    golden = np.load(golden_file)

    if fpga_file and os.path.exists(fpga_file):
        fpga_out = np.load(fpga_file)
    else:
        print("  [INFO] FPGA output not found. Accuracy analysis skipped.")
        return None

    total = golden.size
    diff  = np.abs(golden.astype(np.int32) - fpga_out.astype(np.int32))

    return {
        'total':       total,
        'exact':       int(np.sum(diff == 0)),
        'lsb1':        int(np.sum(diff == 1)),
        'error':       int(np.sum(diff > 1)),
        'match_rate':  float(np.sum(diff <= 1)) / total * 100
    }

# =============================================================================
# 보고서 출력
# =============================================================================
def print_report(resources, perf, accuracy, student_info=None):
    """최종 보고서 출력"""
    name  = student_info.get('name',  '______') if student_info else '______'
    id_   = student_info.get('id',    '______') if student_info else '______'
    date  = student_info.get('date',  '______') if student_info else '______'

    print("\n" + "=" * 55)
    print("2권 최종 CNN NPU 프로젝트 보고서")
    print("=" * 55)
    print(f"학번: {id_:<12}  이름: {name:<10}  날짜: {date}")
    print()

    # Resource
    print("[Level 4-A] Resource Report")
    print(f"  {'리소스':<10} {'사용량':>8}  {'총 용량':>8}  {'사용률':>8}")
    print(f"  {'-'*40}")
    res_items = [
        ('LUT',    resources['LUT'],    TOTAL_LUT),
        ('FF',     resources['FF'],     TOTAL_FF),
        ('BRAM36', resources['BRAM36'], TOTAL_BRAM36),
        ('DSP48E1',resources['DSP48'],  TOTAL_DSP48),
    ]
    for name_r, used, total in res_items:
        pct = used / total * 100 if total > 0 else 0
        print(f"  {name_r:<10} {used:>8,}  {total:>8,}  {pct:>7.2f}%")
    print()

    # Performance
    print("[Level 4-B] Performance Report")
    if perf:
        print(f"  Conv 레이턴시:    {perf['conv_latency_us']:.2f} μs  ({perf['clk_count']} clk)")
        if perf['total_latency_us']:
            print(f"  전체 추론 시간:   {perf['total_latency_us']:.2f} μs  (DMA 포함)")
        print(f"  Throughput:       {perf['throughput_mpps']:.2f} Mpixels/sec")
        print(f"  Clock:            {CLK_FREQ_MHZ:.0f} MHz ({CLK_PERIOD_NS:.0f} ns/clk)")
    else:
        print("  [미입력] 클럭 수를 ILA 또는 UART 로그에서 측정 후 입력하세요.")
    print()

    # Accuracy
    print("[Level 4-C] 정확도 분석")
    if accuracy:
        print(f"  Total pixels:   {accuracy['total']:,}")
        print(f"  Exact match:    {accuracy['exact']:,}  ({accuracy['exact']/accuracy['total']*100:.2f}%)")
        print(f"  ±1 LSB match:   {accuracy['lsb1']:,}  ({accuracy['lsb1']/accuracy['total']*100:.2f}%)")
        print(f"  Error(>1 LSB):  {accuracy['error']:,}  ({accuracy['error']/accuracy['total']*100:.2f}%)")
        print(f"  Match rate:     {accuracy['match_rate']:.2f}%")
        verdict = "PASS" if accuracy['error'] == 0 else \
                  "ACCEPTABLE" if accuracy['match_rate'] >= 99.9 else "FAIL"
        print(f"  판정:           {verdict}")
    else:
        print("  [미측정] level3_compare.py 실행 결과를 입력하세요.")
    print()

    print("[종합 평가]")
    print("  Level 1 (시뮬레이션):    [ ] PASS  [ ] FAIL")
    print("  Level 2 (AXI4-Lite):     [ ] PASS  [ ] FAIL")
    print("  Level 3 (전체 데이터):   [ ] PASS  [ ] FAIL")
    print("  Level 4 (성능 분석):     [ ] PASS  [ ] FAIL")
    print("  전체 통과:               [ ] YES   [ ] NO")
    print("=" * 55)

# =============================================================================
# 메인
# =============================================================================
def main():
    parser = argparse.ArgumentParser(description='Level 4: 성능 분석 보고서')
    parser.add_argument('--report', default='utilization.rpt',
                        help='Vivado Utilization Report 경로')
    parser.add_argument('--clk', type=int, default=6288,
                        help='ILA 측정 클럭 수 (예: 6288)')
    parser.add_argument('--total-ns', type=float, default=None,
                        help='전체 추론 시간 (ns, UART XTime 기반)')
    parser.add_argument('--golden', default='level3_golden_output.npy',
                        help='Golden Model 출력 .npy 파일')
    parser.add_argument('--fpga', default='level3_fpga_output.npy',
                        help='FPGA 출력 .npy 파일')
    parser.add_argument('--name', default='홍길동', help='이름')
    parser.add_argument('--id',   default='20240001', help='학번')
    args = parser.parse_args()

    # Utilization Report 파싱
    print(f"[1] Utilization Report 파싱: {args.report}")
    resources = parse_utilization_report(args.report)
    print(f"  LUT={resources['LUT']:,}  FF={resources['FF']:,}  "
          f"BRAM36={resources['BRAM36']}  DSP48={resources['DSP48']}")

    # 성능 계산
    print(f"\n[2] 성능 계산: {args.clk} clk @ {CLK_FREQ_MHZ:.0f}MHz")
    perf = calc_performance(args.clk, args.total_ns)
    print(f"  Conv latency: {perf['conv_latency_us']:.2f} μs")
    print(f"  Throughput:   {perf['throughput_mpps']:.2f} Mpixels/sec")

    # 정확도 분석
    print(f"\n[3] 정확도 분석: {args.golden} vs {args.fpga}")
    accuracy = analyze_accuracy(args.golden, args.fpga)

    # 최종 보고서
    import datetime
    student_info = {
        'name': args.name,
        'id':   args.id,
        'date': datetime.date.today().isoformat()
    }
    print_report(resources, perf, accuracy, student_info)

    # 보고서 파일 저장
    report_file = f"report_{args.id}.txt"
    orig_stdout = sys.stdout
    with open(report_file, 'w', encoding='utf-8') as f:
        sys.stdout = f
        print_report(resources, perf, accuracy, student_info)
    sys.stdout = orig_stdout
    print(f"\n[SAVE] 보고서 저장: {report_file}")

if __name__ == "__main__":
    main()
