"""
kernel_bitwidth_table.py
CNN NPU 가속기 교재 — 2권 Ch10. Accumulator Bit Width 계산

Kernel 크기별 필요 Accumulator bit width 계산표
- K=1,3,5,7 × C_in=1,8,64,512 모든 조합
- DSP48E1 48비트 한계와의 여유도 포함
- INT32/INT48 적합성 표시

실행: python kernel_bitwidth_table.py
"""

import math


# ──────────────────────────────────────────────────────────────────────────────
# 핵심 계산 함수
# ──────────────────────────────────────────────────────────────────────────────

def calc_acc_info(k: int, c_in: int, data_w: int = 8) -> dict:
    """
    주어진 Kernel 크기와 입력 채널 수에서 Accumulator 비트폭 정보 계산.

    Parameters
    ----------
    k      : Kernel 크기 (단방향, 총 k×k)
    c_in   : 입력 채널 수
    data_w : 데이터 비트폭 (기본 8 = INT8)

    Returns
    -------
    dict
    """
    # INT8×INT8 최대 곱 = 2^(data_w-1) × 2^(data_w-1) = 2^(2*(data_w-1))
    max_product = (1 << (data_w - 1)) ** 2  # 16384 for INT8

    n_macs   = k * k * c_in
    max_acc  = max_product * n_macs

    # 부호 있는 정수 필요 비트
    bits_needed = math.ceil(math.log2(max_acc + 1)) + 1

    # INT32, INT48 적합성
    fits_int32 = max_acc <= (2**31 - 1)
    fits_int48 = max_acc <= (2**47 - 1)

    margin_int32 = (2**31 - 1) / max_acc
    margin_int48 = (2**47 - 1) / max_acc

    return {
        'k':            k,
        'c_in':         c_in,
        'n_macs':       n_macs,
        'max_acc':      max_acc,
        'bits_needed':  bits_needed,
        'fits_int32':   fits_int32,
        'fits_int48':   fits_int48,
        'margin_int32': margin_int32,
        'margin_int48': margin_int48,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 계산표 출력 함수
# ──────────────────────────────────────────────────────────────────────────────

def print_full_table(kernels: list, c_in_values: list, data_w: int = 8):
    """Kernel×C_in 조합 전체 계산표"""
    print("=" * 95)
    print(f"  Kernel 크기별 Accumulator 비트폭 계산표 (INT{data_w} 기준)")
    print("=" * 95)
    print(f"  {'K':>4}  {'C_in':>6}  {'MAC 횟수':>9}  {'최악 누산값':>18}  "
          f"{'필요 비트':>10}  {'INT32 여유':>12}  {'INT32':>6}  {'DSP48':>6}")
    print("  " + "-" * 88)

    for k in kernels:
        for c_in in c_in_values:
            info = calc_acc_info(k, c_in, data_w)

            int32_ok  = "OK   " if info['fits_int32'] else "FAIL "
            int48_ok  = "OK   " if info['fits_int48'] else "FAIL "

            # 여유도 표시
            if info['margin_int32'] > 1000:
                margin_str = f"{info['margin_int32']:>10,.0f}x"
            elif info['margin_int32'] > 1:
                margin_str = f"{info['margin_int32']:>10.1f}x"
            else:
                margin_str = f"   OVERFLOW "

            print(f"  {k:>4}  {c_in:>6}  {info['n_macs']:>9}  "
                  f"{info['max_acc']:>18,}  "
                  f"{info['bits_needed']:>9}bit  "
                  f"{margin_str}  "
                  f"{int32_ok}  {int48_ok}")

        print("  " + "-" * 88)


def print_overflow_boundary(data_w: int = 8):
    """INT32 Overflow가 발생하는 경계값 계산"""
    print("\n" + "=" * 60)
    print(f"  INT32 Overflow 경계 분석 (INT{data_w})")
    print("=" * 60)

    max_product = (1 << (data_w - 1)) ** 2  # 16384
    int32_max   = 2 ** 31 - 1

    # K²×C_in 의 최대 안전값
    max_safe_macs = int32_max // max_product
    print(f"\n  INT32 한계: {int32_max:,}")
    print(f"  최대 안전 MAC 횟수: {max_safe_macs:,} (K²×C_in ≤ {max_safe_macs:,})")
    print()

    kernels = [1, 3, 5, 7, 11]
    print(f"  {'Kernel':>8}  {'K²':>6}  {'최대 안전 C_in':>16}  {'비고'}")
    print("  " + "-" * 55)
    for k in kernels:
        k2 = k * k
        max_c_in = max_safe_macs // k2
        print(f"  {k}×{k}:   {k2:>6}  {max_c_in:>16,}  "
              f"{'(현실적 모델 범위 훨씬 초과)' if max_c_in > 10000 else ''}")


def print_dsp48e1_comparison(data_w: int = 8):
    """DSP48E1 P 레지스터(48비트) 기준 비교"""
    print("\n" + "=" * 60)
    print(f"  DSP48E1 P Register (48비트) 기준 여유도")
    print("=" * 60)

    max_product = (1 << (data_w - 1)) ** 2
    int48_max   = 2 ** 47 - 1

    kernels   = [3, 5, 7]
    c_in_vals = [1, 64, 512, 1024, 4096]

    print(f"\n  {'K':>4}  {'C_in':>6}  {'최악 누산':>18}  {'INT48 여유':>12}  {'적합'}")
    print("  " + "-" * 56)

    for k in kernels:
        for c_in in c_in_vals:
            max_acc = max_product * k * k * c_in
            if max_acc == 0:
                continue
            margin = int48_max / max_acc
            ok = "OK" if max_acc <= int48_max else "FAIL"
            print(f"  {k:>4}  {c_in:>6}  {max_acc:>18,}  {margin:>10.1f}x  {ok}")
        print()


def print_mnist_summary():
    """MNIST 교육용 모델 요약"""
    print("=" * 60)
    print("  MNIST 교육용 모델 비트폭 요약")
    print("=" * 60)

    rows = [
        ("단일 곱셈", "INT8 × INT8", 16384, 16, "logic signed [15:0]"),
        ("3×3 누산 (C_in=1)", "INT32", 147456, 19, "logic signed [31:0]"),
        ("3×3 누산 (C_in=8)", "INT32", 1179648, 22, "logic signed [31:0]"),
        ("Bias Add (INT32)", "INT32", 2147483647, 32, "logic signed [31:0]"),
        ("Re-quant 출력", "INT8", 127, 8, "logic signed [7:0]"),
    ]

    print(f"\n  {'신호':24}  {'타입':8}  {'최악 절댓값':>16}  {'비트':>6}  RTL 선언")
    print("  " + "-" * 80)
    for row in rows:
        sig, dtype, max_val, bits, rtl = row
        print(f"  {sig:24}  {dtype:8}  {max_val:>16,}  {bits:>5}bit  {rtl}")


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    KERNELS   = [1, 3, 5, 7]
    C_IN_VALS = [1, 3, 8, 16, 32, 64, 128, 256, 512]

    print_full_table(KERNELS, C_IN_VALS, data_w=8)
    print_overflow_boundary(data_w=8)
    print_dsp48e1_comparison(data_w=8)
    print_mnist_summary()

    print("\n" + "=" * 60)
    print("  핵심 결론")
    print("=" * 60)
    print("  1. 모든 현실적 CNN 모델에서 INT32 Accumulator는 충분하다.")
    print("  2. INT32 Overflow 조건: K²×C_in > 131,071")
    print("     이를 만족하는 모델은 존재하지 않는다. (K=3, C_in=14,564 이상)")
    print("  3. DSP48E1 내부 48비트는 INT32보다 16비트 여유가 더 있다.")
    print("  4. 교육용 모델(C_in=1, K=3): INT32 여유도 14,566배 — 완전 안전.")
