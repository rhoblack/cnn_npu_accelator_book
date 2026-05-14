"""
compare_results.py — FPGA 추론 결과 vs Python Golden Model 비교
Ch29 Level 2

사용법:
    1. UART 터미널 출력을 'uart_log.txt'로 저장
    2. python compare_results.py uart_log.txt golden_preds.txt test_labels.txt
"""

import sys
import re

def parse_uart_log(filepath):
    """UART 로그에서 예측값 파싱"""
    preds = []
    pattern = re.compile(r'\[IMG\s+(\d+)\] Pred=(\d+) True=(\d+)')
    with open(filepath) as f:
        for line in f:
            m = pattern.search(line)
            if m:
                preds.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return preds

def main():
    if len(sys.argv) < 4:
        print("Usage: compare_results.py uart_log.txt golden_preds.txt test_labels.txt")
        sys.exit(1)

    uart_log   = sys.argv[1]
    golden_f   = sys.argv[2]
    labels_f   = sys.argv[3]

    fpga_data = parse_uart_log(uart_log)
    with open(golden_f) as f:
        golden = list(map(int, f.read().split()))
    with open(labels_f) as f:
        labels = list(map(int, f.read().split()))

    n = len(fpga_data)
    print(f"=== Level 2 Result Comparison ({n} images) ===\n")
    print(f"{'IMG':>4} {'FPGA':>5} {'Golden':>7} {'True':>5} {'F==G':>6} {'F==T':>6}")
    print("-" * 40)

    fpga_eq_golden = 0
    fpga_correct   = 0
    for idx, fpga_pred, true_label in fpga_data:
        g = golden[idx] if idx < len(golden) else -1
        t = labels[idx] if idx < len(labels) else -1
        fg  = 'OK' if fpga_pred == g else 'DIFF'
        ft  = 'OK' if fpga_pred == t else 'FAIL'
        print(f"{idx:>4} {fpga_pred:>5} {g:>7} {t:>5} {fg:>6} {ft:>6}")
        if fpga_pred == g: fpga_eq_golden += 1
        if fpga_pred == t: fpga_correct   += 1

    print("-" * 40)
    print(f"FPGA vs Golden: {fpga_eq_golden}/{n} ({100*fpga_eq_golden/n:.1f}%)")
    print(f"FPGA Accuracy:  {fpga_correct}/{n}  ({100*fpga_correct/n:.1f}%)")

    if fpga_eq_golden >= int(n * 0.9):
        print("\n[PASS] Level 2 검증 합격 (FPGA ≡ Golden >= 90%)")
    else:
        print("\n[FAIL] Level 2 검증 불합격 — RTL 또는 Quantization 오류 확인 필요")

if __name__ == '__main__':
    main()
