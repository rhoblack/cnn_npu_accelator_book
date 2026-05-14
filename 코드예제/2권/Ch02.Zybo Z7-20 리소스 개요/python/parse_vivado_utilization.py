"""
parse_vivado_utilization.py
============================
2권 Chapter 2 - Vivado 합성 Utilization 보고서 파서

용도:
  Vivado 합성 후 생성되는 utilization_synth.rpt 파일을 파싱하여
  LUT, FF, BRAM36, DSP48E1 사용량과 비율을 출력한다.

실행 방법:
  python parse_vivado_utilization.py utilization_synth.rpt

출력 예:
  ==============================
  Vivado Utilization 요약
  ==============================
  LUT      :   5,243 /  53,200 ( 9.9%)  [여유 충분]
  FF       :   7,891 / 106,400 ( 7.4%)  [여유 충분]
  BRAM36   :       6 /     140 ( 4.3%)  [여유 충분]
  DSP48E1  :       9 /     220 ( 4.1%)  [여유 충분]

참고:
  파일이 없으면 샘플 데이터로 동작하는 데모 모드가 실행된다.
"""

import re
import sys


# ──────────────────────────────────────────────
# Z7-20 총 리소스 (XC7Z020-1CLG400C 기준)
# ──────────────────────────────────────────────
ZYBO_Z7_20_RESOURCES = {
    "LUT":     53200,
    "FF":      106400,
    "BRAM36":  140,
    "DSP48E1": 220,
}


def parse_utilization_report(filepath):
    """
    Vivado utilization_synth.rpt 파일을 파싱한다.

    Vivado 보고서 형식 예:
      | LUT as Logic            |  5243 |  53200 |  9.86 |
      | Register as Flip Flop   |  7891 | 106400 |  7.42 |
      | Block RAM Tile          |     6 |    140 |  4.29 |
      | DSPs                    |     9 |    220 |  4.09 |

    Returns:
        dict: {'LUT': (used, total, pct), 'FF': ..., ...}
              파싱 실패 시 None 반환
    """
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:
        return None

    results = {}

    # LUT 파싱
    lut_match = re.search(
        r'\|\s*LUT as Logic\s*\|\s*(\d[\d,]*)\s*\|\s*(\d[\d,]*)', content
    )
    if lut_match:
        used  = int(lut_match.group(1).replace(",", ""))
        total = int(lut_match.group(2).replace(",", ""))
        results["LUT"] = (used, total, used / total * 100 if total else 0)

    # FF 파싱 (Register as Flip Flop)
    ff_match = re.search(
        r'\|\s*Register as Flip Flop\s*\|\s*(\d[\d,]*)\s*\|\s*(\d[\d,]*)', content
    )
    if ff_match:
        used  = int(ff_match.group(1).replace(",", ""))
        total = int(ff_match.group(2).replace(",", ""))
        results["FF"] = (used, total, used / total * 100 if total else 0)

    # BRAM36 파싱 (Block RAM Tile)
    bram_match = re.search(
        r'\|\s*Block RAM Tile\s*\|\s*(\d[\d,]*)\s*\|\s*(\d[\d,]*)', content
    )
    if bram_match:
        used  = int(bram_match.group(1).replace(",", ""))
        total = int(bram_match.group(2).replace(",", ""))
        results["BRAM36"] = (used, total, used / total * 100 if total else 0)

    # DSP48E1 파싱 (DSPs)
    dsp_match = re.search(
        r'\|\s*DSPs\s*\|\s*(\d[\d,]*)\s*\|\s*(\d[\d,]*)', content
    )
    if dsp_match:
        used  = int(dsp_match.group(1).replace(",", ""))
        total = int(dsp_match.group(2).replace(",", ""))
        results["DSP48E1"] = (used, total, used / total * 100 if total else 0)

    return results if results else None


def get_status_label(pct):
    """사용률에 따른 상태 레이블을 반환한다."""
    if pct < 50:
        return "[여유 충분]"
    elif pct < 80:
        return "[주의]"
    elif pct < 95:
        return "[경고: 여유 부족]"
    else:
        return "[위험: 거의 소진]"


def print_utilization(results):
    """리소스 사용량 요약을 출력한다."""
    print("=" * 60)
    print("Vivado Utilization 요약 (Z7-20 기준)")
    print("=" * 60)

    resource_order = ["LUT", "FF", "BRAM36", "DSP48E1"]
    for res in resource_order:
        if res in results:
            used, total, pct = results[res]
            status = get_status_label(pct)
            print(f"  {res:<10}: {used:>7,} / {total:>7,} ({pct:5.1f}%)  {status}")
        else:
            # 보고서에 없는 항목은 Z7-20 기본값으로 표시
            total = ZYBO_Z7_20_RESOURCES.get(res, 0)
            print(f"  {res:<10}: {'N/A':>7} / {total:>7,}  [보고서에서 미검출]")

    print("=" * 60)
    print()

    # BRAM과 DSP는 CNN 가속기 설계에서 핵심 자원이므로 주의 메시지 출력
    for res in ["BRAM36", "DSP48E1"]:
        if res in results:
            _, _, pct = results[res]
            if pct > 70:
                print(f"  [경고] {res} 사용률이 {pct:.1f}%입니다. CNN 가속기 확장 시 주의하세요.")


def demo_mode():
    """
    샘플 데이터로 출력을 시연한다.
    실제 Vivado 보고서 없이도 파서의 출력 형식을 확인할 수 있다.
    """
    print("데모 모드: 샘플 데이터를 사용합니다.")
    print("(실제 사용법: python parse_vivado_utilization.py utilization_synth.rpt)")
    print()

    # MNIST CNN 가속기 예상 사용량 (Ch02 기준)
    sample_results = {
        "LUT":     (5243,  53200,  5243 / 53200  * 100),
        "FF":      (7891,  106400, 7891 / 106400 * 100),
        "BRAM36":  (6,     140,    6    / 140     * 100),
        "DSP48E1": (9,     220,    9    / 220     * 100),
    }
    print_utilization(sample_results)

    # 시각적 막대 그래프 출력
    print("막대 그래프 시각화:")
    print("-" * 55)
    bar_width = 40
    for res, (used, total, pct) in sample_results.items():
        filled = int(pct / 100 * bar_width)
        bar = "#" * filled + "-" * (bar_width - filled)
        print(f"  {res:<10} [{bar}] {pct:5.1f}%")
    print("-" * 55)


def main():
    if len(sys.argv) < 2:
        demo_mode()
        return

    report_file = sys.argv[1]
    print(f"파일 파싱 중: {report_file}")

    results = parse_utilization_report(report_file)
    if results is None:
        print(f"오류: '{report_file}' 파일을 찾을 수 없거나 파싱에 실패했습니다.")
        print("Vivado에서 합성 후 다음 경로에 보고서가 생성됩니다:")
        print("  <project>/<project>.runs/synth_1/utilization_synth.rpt")
        return

    print_utilization(results)


if __name__ == "__main__":
    main()
