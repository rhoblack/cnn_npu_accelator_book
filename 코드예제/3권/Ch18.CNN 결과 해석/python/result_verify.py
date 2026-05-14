"""
result_verify.py — CNN 결과 해석 검증
3권 Ch18. CNN 결과 해석

UART 로그에서 FPGA Score를 파싱해 Python Argmax와 비교한다.

사용법:
  python result_verify.py              # 내장 테스트
  python result_verify.py capture.txt  # UART 로그 검증
"""

import sys
import re
import numpy as np


# ============================================================
#  Argmax 및 Confidence
# ============================================================

def argmax(scores: list) -> int:
    return int(np.argmax(scores))


def confidence_approx(scores: list, best_idx: int) -> float:
    """비율 근사 Confidence (0~100%)"""
    positive = [s for s in scores if s > 0]
    total = sum(positive)
    if total <= 0 or scores[best_idx] <= 0:
        return 0.0
    return min(100.0, scores[best_idx] * 100.0 / total)


def confidence_margin(scores: list, best_idx: int) -> float:
    """Max-vs-2nd margin Confidence (0~100%)"""
    best = scores[best_idx]
    others = [s for i, s in enumerate(scores) if i != best_idx]
    second = max(others) if others else 0
    if best <= second or second < 0 or best <= 0:
        return 0.0
    return min(100.0, (best - second) * 100.0 / best)


# ============================================================
#  UART 로그 파싱
# ============================================================

def parse_uart_log(text: str) -> list:
    """
    [SCORES] C0:123 C1:-456 ... C9:789 형식 파싱
    반환: list of (frame_id, scores_list)
    """
    results = []
    frame_pat = re.compile(r'\[CNN\] frame=(\d+) class=(\d+) conf=(\d+)%')
    score_pat = re.compile(r'\[SCORES\](.+)')

    lines = text.splitlines()
    i = 0
    while i < len(lines):
        fm = frame_pat.search(lines[i])
        if fm:
            frame_id = int(fm.group(1))
            hw_class = int(fm.group(2))
            hw_conf  = int(fm.group(3))

            scores = []
            if i + 1 < len(lines):
                sm = score_pat.search(lines[i + 1])
                if sm:
                    parts = sm.group(1).split()
                    for p in parts:
                        m = re.match(r'C\d+:(-?\d+)', p)
                        if m:
                            scores.append(int(m.group(1)))

            if len(scores) == 10:
                results.append({
                    "frame_id": frame_id,
                    "hw_class": hw_class,
                    "hw_conf":  hw_conf,
                    "scores":   scores,
                })
        i += 1

    return results


def verify_from_log(text: str):
    results = parse_uart_log(text)
    if not results:
        print("[WARN] 파싱된 결과 없음")
        return

    print(f"=== {len(results)}개 프레임 검증 ===\n")
    ok_count = 0

    for r in results:
        scores   = r["scores"]
        hw_class = r["hw_class"]
        hw_conf  = r["hw_conf"]

        py_class = argmax(scores)
        py_conf  = confidence_approx(scores, py_class)

        match = hw_class == py_class
        if match:
            ok_count += 1

        status = "OK  " if match else "FAIL"
        print(f"  frame={r['frame_id']:4d} [{status}] "
              f"HW:class={hw_class} conf={hw_conf}% "
              f"PY:class={py_class} conf={py_conf:.0f}%")

    print(f"\n일치율: {ok_count}/{len(results)} "
          f"({ok_count * 100 // len(results)}%)")


# ============================================================
#  내장 테스트
# ============================================================

def run_selftest():
    print("=== CNN 결과 해석 내장 테스트 ===\n")

    # 테스트 케이스: 기대 정답, Score 배열
    test_cases = [
        (7, [-1234, 234, 567, 123, -890, 345, -234, 98765, 234, 567]),
        (0, [50000, 10000, 5000, 1000, 200, 300, 400, 100, 50, 20]),
        (3, [100, 200, 300, 9999, 150, 100, 50, 30, 20, 10]),
        (5, [0, 0, 100, 200, 300, 400, 300, 200, 100, 0]),
    ]

    for expected, scores in test_cases:
        pred = argmax(scores)
        conf_a = confidence_approx(scores, pred)
        conf_m = confidence_margin(scores, pred)

        ok = pred == expected
        print(f"  expected={expected} pred={pred} {'OK  ' if ok else 'FAIL'} "
              f"conf_approx={conf_a:.1f}% conf_margin={conf_m:.1f}%")
        assert ok, f"Argmax 불일치: {pred} != {expected}"

    print("\n모든 내장 테스트 PASS")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r") as f:
            text = f.read()
        verify_from_log(text)
    else:
        run_selftest()
