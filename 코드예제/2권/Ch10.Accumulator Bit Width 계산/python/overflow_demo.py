"""
overflow_demo.py
CNN NPU 가속기 교재 — 2권 Ch10. Accumulator Bit Width 계산

INT8×INT8 곱셈 오버플로우 데모
- INT8 직접 곱셈 오버플로우 확인
- INT16, INT32 정상 결과 비교
- 비트폭 계산 포함

실행: python overflow_demo.py
"""

import numpy as np
import math


def bits_needed_signed(value: int) -> int:
    """부호 있는 정수를 표현하는 데 필요한 최소 비트폭 계산"""
    if value == 0:
        return 2  # 부호 있는 0은 최소 2비트 (부호 비트 포함)
    abs_val = abs(value)
    # 양수 표현에 필요한 비트 + 부호 비트
    return math.ceil(math.log2(abs_val + 1)) + 1


def demo_int8_overflow():
    """INT8 곱셈 오버플로우 시연"""
    print("=" * 60)
    print("  INT8 × INT8 오버플로우 데모")
    print("=" * 60)

    cases = [
        (127,   127,  "최대 양수 × 양수"),
        (-128, -128,  "최대 음수 × 음수  ← 절댓값 최대"),
        (-128,  127,  "최대 음수 × 최대 양수"),
        (127,  -128,  "최대 양수 × 최대 음수"),
        (100,   100,  "일반 케이스"),
    ]

    print(f"\n{'a':>6}  {'b':>6}  {'정확한 결과':>12}  {'필요 비트':>10}  {'설명'}")
    print("-" * 72)

    for a, b, desc in cases:
        correct = int(a) * int(b)
        bits    = bits_needed_signed(correct)
        print(f"{a:>6}  {b:>6}  {correct:>12,}  {bits:>9}bit  {desc}")

    print(f"\n결론: INT8×INT8 결과를 저장하려면 최소 16비트가 필요하다.")
    print(f"     일반 공식: signed[n-1:0] × signed[m-1:0] → signed[n+m-1:0]")
    print(f"     8비트 × 8비트 = 16비트")


def demo_numpy_overflow():
    """numpy에서 INT8 오버플로우 vs INT16/INT32 정상 결과 비교"""
    print("\n" + "=" * 60)
    print("  numpy 타입별 곱셈 결과 비교")
    print("=" * 60)

    test_pairs = [
        (-128, -128),
        (-128,  127),
        (127,   127),
        (100,   100),
    ]

    for a_val, b_val in test_pairs:
        a8  = np.int8(a_val)
        b8  = np.int8(b_val)

        # INT8 직접 곱셈 — 오버플로우 발생
        # numpy는 기본적으로 래핑(wrap-around) 동작
        with np.errstate(over='ignore'):
            p_int8 = np.int8(int(a8) * int(b8))  # 강제 캐스팅으로 오버플로우 시뮬레이션

        p_int16 = np.int16(a8) * np.int16(b8)
        p_int32 = np.int32(a8) * np.int32(b8)

        correct = int(a_val) * int(b_val)

        overflow_flag = "(오버플로!)" if int(p_int8) != correct else "(정상)"

        print(f"\n  {a_val} × {b_val} = {correct:>8,}")
        print(f"    INT8  저장: {int(p_int8):>8}  {overflow_flag}")
        print(f"    INT16 저장: {int(p_int16):>8}  {'(정상)' if int(p_int16)==correct else '(오류)'}")
        print(f"    INT32 저장: {int(p_int32):>8}  {'(정상)' if int(p_int32)==correct else '(오류)'}")


def demo_2s_complement_overflow():
    """2의 보수에서 오버플로우가 발생하는 원리 설명"""
    print("\n" + "=" * 60)
    print("  2의 보수 오버플로우 원리")
    print("=" * 60)

    # INT16 최대값 이상을 저장하면 래핑
    print("\n  INT16 최대값: 32767 = 0x7FFF")
    print("  INT16 최소값: -32768 = 0x8000")
    print()

    # (-128) × (-128) = 16384를 INT16에 저장하면 정상
    val_16384 = 16384
    stored_int16 = np.int16(val_16384)
    print(f"  16384 → INT16 저장: {stored_int16}  (정상, 32767 이하)")

    # 9개 합산 = 147456 → INT16 오버플로우
    val_147456 = 147456
    stored_int16_overflow = np.int16(val_147456)
    stored_int32_ok       = np.int32(val_147456)

    print(f"\n  147456 → INT16 저장: {stored_int16_overflow}  (오버플로우! 래핑 발생)")
    print(f"  147456 → INT32 저장: {stored_int32_ok}  (정상)")
    print()
    print(f"  오버플로우 원리: 147456 = 0x00024000")
    print(f"                   INT16으로 하위 16비트만 저장: 0x4000 = 16384")
    print(f"                   최상위 비트 = 0 → 양수로 해석")
    print(f"                   (실제로는 147456을 16384로 오해)")

    # 16비트 자를 때 발생하는 일
    val_bin = bin(val_147456)
    val_hex = hex(val_147456)
    low_16  = val_147456 & 0xFFFF
    print(f"\n  147456 이진: {val_bin} ({val_hex})")
    print(f"  하위 16비트: {bin(low_16)} = {np.int16(low_16)}")


def demo_bitwidth_formula():
    """비트폭 계산 공식 검증"""
    print("\n" + "=" * 60)
    print("  비트폭 계산 공식 검증")
    print("=" * 60)

    print("\n  공식: signed[n-1:0] × signed[m-1:0] → signed[n+m-1:0]")
    print()

    data = [
        (8, 8,  "INT8  × INT8"),
        (8, 16, "INT8  × INT16"),
        (16, 16, "INT16 × INT16"),
        (8, 32, "INT8  × INT32"),
    ]

    for n, m, label in data:
        result_bits = n + m
        print(f"  {label}: {n}+{m} = {result_bits}비트 필요")

    print()
    print("  누산 비트폭 공식:")
    print("  K×K 누산 후 비트폭 = ceil(log2(2^(n-1) × K²)) + 1")
    print()

    for k in [1, 3, 5, 7]:
        max_single = 2 ** 14  # 16384 (INT8×INT8 최대)
        max_acc = max_single * k * k
        bits = math.ceil(math.log2(max_acc + 1)) + 1
        print(f"  K={k}: max={max_acc:>10,}  필요 비트={bits}bit")


if __name__ == "__main__":
    demo_int8_overflow()
    demo_numpy_overflow()
    demo_2s_complement_overflow()
    demo_bitwidth_formula()

    print("\n" + "=" * 60)
    print("  요약")
    print("=" * 60)
    print("  1. INT8×INT8 → INT16 (16비트 필요, n+m 법칙)")
    print("  2. 3×3 누산 → 19비트 필요 → INT32 사용")
    print("  3. INT8 오버플로우: 2의 보수 래핑으로 부호 반전")
    print("  4. DSP48E1은 내부 48비트이므로 INT32는 항상 안전")
