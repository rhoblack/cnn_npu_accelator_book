"""
resource_report_parser.py — Level 4 Vivado Resource Report 파싱
Ch32

사용법:
    python resource_report_parser.py level4_utilization.rpt
"""

import sys
import re

def parse_utilization_report(filepath):
    """Vivado report_utilization 출력 파싱"""
    results = {}
    try:
        with open(filepath) as f:
            content = f.read()
    except FileNotFoundError:
        print(f"File not found: {filepath}")
        print("Run in Vivado Tcl: report_utilization -file level4_utilization.rpt")
        return {}

    # LUT
    m = re.search(r'Slice LUTs\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)', content)
    if m: results['LUT'] = (int(m.group(1)), int(m.group(2)))

    # FF
    m = re.search(r'Slice Registers\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)', content)
    if m: results['FF'] = (int(m.group(1)), int(m.group(2)))

    # BRAM
    m = re.search(r'Block RAM Tile\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)', content)
    if m: results['BRAM'] = (int(m.group(1)), int(m.group(2)))

    # DSP
    m = re.search(r'DSPs\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)', content)
    if m: results['DSP'] = (int(m.group(1)), int(m.group(2)))

    return results

def main():
    if len(sys.argv) < 2:
        rpt_file = 'level4_utilization.rpt'
    else:
        rpt_file = sys.argv[1]

    print(f"=== Level 4 Resource Report: {rpt_file} ===\n")
    res = parse_utilization_report(rpt_file)

    if not res:
        # 더미 데이터로 표 생성 (파일 없을 때)
        res = {
            'LUT':  (8300,  53200),
            'FF':   (10200, 106400),
            'BRAM': (14,    140),
            'DSP':  (64,    220),
        }
        print("(Using estimated values — actual report not found)\n")

    print(f"{'Resource':<10} {'Used':>8} {'Available':>12} {'Utilization':>14}")
    print("-" * 50)
    for name, (used, avail) in res.items():
        pct = 100.0 * used / avail if avail else 0
        bar = '█' * int(pct / 5) + '░' * (20 - int(pct / 5))
        print(f"{name:<10} {used:>8} {avail:>12} {pct:>12.1f}%  {bar}")

    print("\nLevel 4 Resource Summary:")
    if 'LUT' in res:
        used, avail = res['LUT']
        status = 'OK' if used / avail < 0.5 else 'WARNING'
        print(f"  LUT Utilization: {100*used/avail:.1f}% [{status}]")
    if 'DSP' in res:
        used, avail = res['DSP']
        status = 'OK' if used / avail < 0.5 else 'WARNING'
        print(f"  DSP Utilization: {100*used/avail:.1f}% [{status}]")

if __name__ == '__main__':
    main()
