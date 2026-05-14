# verification_report.py
# CNN NPU 검증 보고서 자동 생성 스크립트
# Chapter 27 - Verification Plan 작성
# 2권 SystemVerilog CNN NPU 가속기 설계

import datetime
import os


def generate_report(module_name, tc_results, tolerance=0, output_dir="."):
    """
    CNN NPU Verification Report 자동 생성 함수

    Parameters
    ----------
    module_name : str
        검증 대상 모듈 이름 (예: "MAC Unit", "Conv Core")
    tc_results : list of dict
        테스트 케이스 결과 목록. 각 딕셔너리는 다음 키를 포함:
            - id       : str  (TC ID, 예: "DTC-MAC-001")
            - desc     : str  (설명)
            - rtl_val  : int  (RTL 시뮬레이터 출력값)
            - golden_val: int (Python Golden Model 기대값)
    tolerance : int
        허용 오차 (0=bit-exact, 1=±1 LSB 허용)
    output_dir : str
        보고서 저장 디렉토리

    Returns
    -------
    overall : str
        "PASS" 또는 "FAIL"
    fail_list : list of dict
        실패한 테스트 케이스 목록
    """
    total = len(tc_results)
    pass_count = 0
    fail_list = []
    max_diff = 0
    diff_sum = 0

    for tc in tc_results:
        diff = abs(int(tc['rtl_val']) - int(tc['golden_val']))
        max_diff = max(max_diff, diff)
        diff_sum += diff
        if diff <= tolerance:
            tc['result'] = 'PASS'
            pass_count += 1
        else:
            tc['result'] = 'FAIL'
            fail_list.append(tc)

    fail_count = total - pass_count
    avg_diff = diff_sum / total if total > 0 else 0.0
    overall = 'PASS' if fail_count == 0 else 'FAIL'
    date_str = datetime.date.today().strftime('%Y-%m-%d')
    tol_str = 'bit-exact' if tolerance == 0 else f'±{tolerance} LSB'

    lines = []
    lines.append("=" * 55)
    lines.append("CNN NPU Verification Report")
    lines.append(f"모듈명   : {module_name}")
    lines.append(f"검증일   : {date_str}")
    lines.append(f"허용 오차: {tol_str}")
    lines.append("=" * 55)
    lines.append(f"{'TC ID':<14} {'설명':<28} {'결과'}")
    lines.append("-" * 55)
    for tc in tc_results:
        lines.append(f"{tc['id']:<14} {tc['desc']:<28} {tc['result']}")
    lines.append("=" * 55)
    lines.append(f"총 케이스: {total}  PASS: {pass_count}  FAIL: {fail_count}")
    lines.append(f"최대 오차: {max_diff} LSB   평균 오차: {avg_diff:.3f} LSB")
    lines.append(f"최종 결과: {overall}")
    lines.append("=" * 55)

    if fail_list:
        lines.append("\n[FAIL 케이스 상세]")
        for tc in fail_list:
            diff = abs(int(tc['rtl_val']) - int(tc['golden_val']))
            lines.append(
                f"  {tc['id']}: RTL={tc['rtl_val']} "
                f"Golden={tc['golden_val']} diff={diff}"
            )

    report_str = "\n".join(lines)
    print(report_str)

    # 보고서 파일 저장
    os.makedirs(output_dir, exist_ok=True)
    safe_name = module_name.replace(' ', '_').replace('/', '_')
    fname = os.path.join(output_dir, f"report_{safe_name}_{date_str}.txt")
    with open(fname, 'w', encoding='utf-8') as f:
        f.write(report_str)
    print(f"\n보고서 저장: {fname}")

    return overall, fail_list


def load_rtl_output(filepath):
    """
    RTL 시뮬레이터가 출력한 결과 파일을 읽어 정수 리스트로 반환.
    파일 형식: 한 줄에 하나의 16진수 값 (예: 0x00FF 또는 FF)
    """
    values = []
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('//'):
                values.append(int(line, 16))
    return values


def load_golden_output(filepath):
    """
    Python Golden Model이 저장한 기대값 파일을 읽어 정수 리스트로 반환.
    파일 형식: 한 줄에 하나의 10진수 정수
    """
    values = []
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                values.append(int(line))
    return values


def compare_outputs(rtl_values, golden_values, module_name, tolerance=0):
    """
    RTL 출력값과 Golden 기대값을 비교하여 보고서를 생성한다.
    """
    if len(rtl_values) != len(golden_values):
        print(f"[ERROR] 출력 개수 불일치: RTL={len(rtl_values)}, Golden={len(golden_values)}")
        return "FAIL", []

    tc_results = []
    for i, (rtl_v, golden_v) in enumerate(zip(rtl_values, golden_values)):
        tc_results.append({
            'id': f'OUT-{i:04d}',
            'desc': f'pixel[{i}]',
            'rtl_val': rtl_v,
            'golden_val': golden_v
        })

    return generate_report(module_name, tc_results, tolerance=tolerance)


# ============================================================
# 사용 예시 (직접 실행 시)
# ============================================================
if __name__ == "__main__":
    import numpy as np

    print("=" * 55)
    print("예시 1: MAC Unit bit-exact 검증 (20 케이스)")
    print("=" * 55)

    # MAC Unit 테스트 케이스 생성
    SEED = 42
    np.random.seed(SEED)
    print(f"Random seed: {SEED}")

    tc_results = []
    for i in range(20):
        a = np.random.randint(-128, 128, dtype=np.int8)
        b = np.random.randint(-128, 128, dtype=np.int8)
        golden = int(a) * int(b)
        # 실제 사용 시: RTL 시뮬레이터 결과 파일에서 읽어옴
        # 여기서는 golden 값을 RTL 결과로 사용 (100% PASS 예시)
        rtl = golden
        tc_results.append({
            'id': f'MAC-{i+1:03d}',
            'desc': f'a={int(a):4d}, b={int(b):4d}',
            'rtl_val': rtl,
            'golden_val': golden
        })

    result, fails = generate_report(
        "MAC Unit",
        tc_results,
        tolerance=0,
        output_dir="."
    )
    print(f"\n최종 결과: {result}")

    print()
    print("=" * 55)
    print("예시 2: ±1 LSB 오차 허용 검증 (Re-quantization)")
    print("=" * 55)

    # Re-quantization 테스트 케이스 (±1 허용)
    np.random.seed(123)
    tc_requant = []
    for i in range(10):
        golden = int(np.random.randint(-128, 128))
        # 반올림 오차 시뮬레이션: ±1 범위 내 랜덤 오차
        err = np.random.choice([-1, 0, 0, 1])  # 0이 더 많도록 가중치
        rtl = golden + int(err)
        tc_requant.append({
            'id': f'RQ-{i+1:03d}',
            'desc': f'golden={golden:4d}, err={err:+d}',
            'rtl_val': rtl,
            'golden_val': golden
        })

    result2, fails2 = generate_report(
        "Requantization",
        tc_requant,
        tolerance=1,
        output_dir="."
    )
    print(f"\n최종 결과: {result2}")
