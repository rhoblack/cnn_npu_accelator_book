"""
saturation_rtl.py
CNN NPU 가속기 교재 — 2권 Ch09. Fixed-point와 INT8 Quantization

RTL Saturation 구현 패턴 A/B Python 검증
- 방식 A: 비교 후 MUX (직관적)
- 방식 B: 부호 비트 검사 (빠른 RTL 스타일)
- 두 방식의 동작 동일성 검증 (경계 케이스 포함)
- Rounding 방식(Round-half-up, Truncation) 비교

실행: python saturation_rtl.py
"""

import numpy as np
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))
try:
    from fixed_point_utils import rtl_round
except ImportError:
    def rtl_round(x): return int(np.floor(x + 0.5))


# ──────────────────────────────────────────────────────────────────────────────
# Saturation 방식 A — 비교 후 클램핑
# ──────────────────────────────────────────────────────────────────────────────

def saturate_method_a(val: int,
                       lo: int = -128,
                       hi: int = 127) -> int:
    """
    Saturation 방식 A: 비교 후 MUX.

    RTL 대응:
        always_comb begin
            if      (val > HI) out = HI;
            else if (val < LO) out = LO;
            else               out = val[7:0];
        end

    Parameters
    ----------
    val : int32 Accumulator 값
    lo  : 최솟값 (기본 -128)
    hi  : 최댓값 (기본 127)

    Returns
    -------
    int  (lo ~ hi 범위로 클램핑된 값)
    """
    if val > hi:
        return hi
    elif val < lo:
        return lo
    else:
        return val


# ──────────────────────────────────────────────────────────────────────────────
# Saturation 방식 B — 부호 비트 검사 (RTL 스타일)
# ──────────────────────────────────────────────────────────────────────────────

def saturate_method_b(val: int) -> int:
    """
    Saturation 방식 B: 부호 비트 검사 (INT32 → INT8).

    INT32 값을 INT8로 줄일 때:
    - 비트 [31:7]이 모두 0 → 양수 정상 범위
    - 비트 [31:7]이 모두 1 → 음수 정상 범위 (2의 보수)
    - 그 외 → 오버플로

    RTL 대응:
        assign upper     = val[31:7];
        assign ovf_pos   = ~val[31] & (|upper);
        assign ovf_neg   =  val[31] & (&(~upper));
        always_comb begin
            if      (ovf_pos) out = 8'sd127;
            else if (ovf_neg) out = -8'sd128;
            else              out = val[7:0];
        end

    Parameters
    ----------
    val : int  (Python int, INT32 범위로 해석)

    Returns
    -------
    int  (-128 ~ 127)
    """
    # Python int를 INT32 비트 패턴으로 변환
    val32 = int(np.int32(val))

    # 부호 비트 (bit 31)
    sign_bit = (val32 >> 31) & 1

    # 비트 [31:7] — 25비트
    upper = (val32 >> 7) & 0x1FFFFFF  # 25비트 마스크

    # 양수 정상: sign=0, upper=0 (비트[31:7] 모두 0)
    # 음수 정상: sign=1, upper=0x1FFFFFF (비트[31:7] 모두 1)
    all_zeros = (upper == 0)
    all_ones  = (upper == 0x1FFFFFF)

    if sign_bit == 0 and not all_zeros:
        return 127     # 양수 오버플로
    elif sign_bit == 1 and not all_ones:
        return -128    # 음수 오버플로
    else:
        # 정상 범위: 하위 8비트 추출 (부호 유지)
        raw = val32 & 0xFF
        return raw if raw < 128 else raw - 256


# ──────────────────────────────────────────────────────────────────────────────
# Rounding 방식 비교
# ──────────────────────────────────────────────────────────────────────────────

def truncate(x: float) -> int:
    """Truncation: 소수점 이하 버림 (RTL >> 연산)"""
    return int(x)   # Python int()는 음수도 0 방향으로 버림


def round_half_up(x: float) -> int:
    """Round-half-up: floor(x + 0.5)"""
    return int(np.floor(x + 0.5))


def round_half_to_even(x: float) -> int:
    """Round-half-to-even (Banker's Rounding): numpy.round 동작"""
    return int(np.round(x))


def rounding_comparison_table(test_vals: list) -> None:
    """Rounding 방식 비교표 출력"""
    print(f"\n[Rounding 방식 비교표]")
    print(f"  {'값':>8}  {'Truncation':>12}  {'Round-half-up':>14}  "
          f"{'Round-to-even':>14}  {'rtl_round':>10}")
    print(f"  {'-' * 68}")
    for v in test_vals:
        tr  = truncate(v)
        rhu = round_half_up(v)
        rte = round_half_to_even(v)
        rtl = rtl_round(v)
        diff_mark = " *" if rhu != rte else ""
        print(f"  {v:>8.2f}  {tr:>12d}  {rhu:>14d}  "
              f"{rte:>14d}  {rtl:>10d}{diff_mark}")
    print(f"  (* rtl_round과 numpy.round가 다른 케이스)")


# ──────────────────────────────────────────────────────────────────────────────
# Re-quantization 전체 파이프라인 (RTL 스타일)
# ──────────────────────────────────────────────────────────────────────────────

def requantize_int32_to_int8(acc: int, shift: int,
                              method: str = "round_half_up") -> int:
    """
    INT32 Accumulator → INT8 Re-quantization.

    단계:
      1. Rounding: acc + (1 << (shift-1))
      2. 산술 오른쪽 시프트: >> shift
      3. Saturation: [-128, 127]

    Parameters
    ----------
    acc    : int32 누산 값
    shift  : int, 오른쪽 시프트 양 (= log2(scale_in * scale_w))
    method : str, "round_half_up" | "truncation" | "round_to_even"

    Returns
    -------
    int  (-128 ~ 127)
    """
    if method == "round_half_up":
        half     = 1 << (shift - 1) if shift > 0 else 0
        rounded  = acc + half
    elif method == "truncation":
        rounded  = acc
    elif method == "round_to_even":
        # 소수점 아래 비트가 정확히 0.5인지 확인
        mask     = (1 << shift) - 1
        frac     = acc & mask
        half_val = 1 << (shift - 1) if shift > 0 else 0
        if frac == half_val:
            # 짝수 쪽으로
            int_part = acc >> shift
            rounded  = acc if (int_part & 1 == 0) else acc + (1 << shift)
        else:
            rounded = acc + half_val
    else:
        raise ValueError(f"알 수 없는 Rounding 방식: {method}")

    # 산술 오른쪽 시프트 (Python에서 음수도 올바르게 처리됨)
    shifted = rounded >> shift

    # Saturation
    return saturate_method_a(shifted)


def demo_requantize_comparison(acc_values: list, shift: int = 14) -> None:
    """세 가지 Rounding 방식으로 Re-quantization 비교"""
    print(f"\n[INT32 → INT8 Re-quantization 비교 (shift={shift})]")
    print(f"  {'acc':>12}  {'round-up':>10}  {'truncation':>12}  "
          f"{'round-even':>12}  {'차이':>8}")
    print(f"  {'-' * 62}")
    for acc in acc_values:
        r_up  = requantize_int32_to_int8(acc, shift, "round_half_up")
        r_tr  = requantize_int32_to_int8(acc, shift, "truncation")
        r_ev  = requantize_int32_to_int8(acc, shift, "round_to_even")
        diff  = "DIFF" if (r_up != r_tr or r_up != r_ev) else ""
        print(f"  {acc:>12d}  {r_up:>10d}  {r_tr:>12d}  "
              f"{r_ev:>12d}  {diff:>8}")


# ──────────────────────────────────────────────────────────────────────────────
# 방식 A vs 방식 B 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_saturation_methods(n_random: int = 10000,
                               seed: int = 42) -> bool:
    """
    Saturation 방식 A와 B가 동일한 결과를 내는지 검증.

    경계 케이스 + 랜덤 케이스 모두 테스트.
    """
    edge_cases = [
        -(2**31), -(2**31) + 1,
        -130, -129, -128, -127, -1, 0, 1,
        126, 127, 128, 129, 200, 1000,
        2**31 - 2, 2**31 - 1,
        # RTL에서 자주 발생하는 누산 결과 범위
        -16384, -16256, 16384,
    ]

    rng = np.random.default_rng(seed)
    random_cases = rng.integers(-(2**31), 2**31, size=n_random).tolist()
    all_cases = edge_cases + random_cases

    mismatch_list = []
    for v in all_cases:
        a = saturate_method_a(int(v))
        b = saturate_method_b(int(v))
        if a != b:
            mismatch_list.append((v, a, b))

    print(f"\n[Saturation 방식 A vs B 검증]")
    print(f"  총 케이스:   {len(all_cases)}개 "
          f"(경계 {len(edge_cases)}개 + 랜덤 {n_random}개)")

    if mismatch_list:
        print(f"  불일치:      {len(mismatch_list)}개")
        for v, a, b in mismatch_list[:10]:
            print(f"    val={v}, A={a}, B={b}")
        return False
    else:
        print(f"  불일치:      0개")
        print(f"  결과:        PASS — 두 방식이 동일한 결과를 생성합니다.")
        return True


# ──────────────────────────────────────────────────────────────────────────────
# 누적 Rounding 오차 분석
# ──────────────────────────────────────────────────────────────────────────────

def analyze_accumulated_rounding_bias(n_macs: int = 9,
                                       n_tests: int = 1000,
                                       shift: int = 14,
                                       seed: int = 0) -> None:
    """
    Rounding 방식에 따른 누적 편향(Bias) 분석.

    INT8 × INT8 MAC n개를 시뮬레이션하고
    각 Rounding 방식의 출력 편향을 측정한다.
    """
    rng = np.random.default_rng(seed)

    results_up   = []
    results_tr   = []
    ref_float    = []

    for _ in range(n_tests):
        # INT8 × INT8 n개 곱의 합산 (INT32 누산)
        a = rng.integers(-128, 128, size=n_macs, dtype=np.int8)
        b = rng.integers(-128, 128, size=n_macs, dtype=np.int8)
        acc = int(np.sum(a.astype(np.int32) * b.astype(np.int32)))

        # Float 기준 (이상적인 값)
        scale = float(2 ** shift)
        ref   = acc / scale
        ref_float.append(ref)

        # Round-half-up
        results_up.append(requantize_int32_to_int8(acc, shift, "round_half_up"))
        # Truncation
        results_tr.append(requantize_int32_to_int8(acc, shift, "truncation"))

    ref_arr  = np.array(ref_float,  dtype=np.float32)
    up_arr   = np.array(results_up, dtype=np.float32)
    tr_arr   = np.array(results_tr, dtype=np.float32)

    # 유효 범위(-128~127) 내 결과만 분석
    valid_mask = (ref_arr >= -128) & (ref_arr <= 127)
    ref_v  = ref_arr[valid_mask]
    up_v   = up_arr[valid_mask]
    tr_v   = tr_arr[valid_mask]

    print(f"\n[누적 Rounding 편향 분석 (MAC {n_macs}개, {n_tests}회 테스트)]")
    print(f"  방식           평균 오차    편향(mean error sign)")
    print(f"  {'Round-half-up':<15}  "
          f"{np.mean(np.abs(up_v - ref_v)):.5f}    "
          f"편향={np.mean(up_v - ref_v):+.5f}")
    print(f"  {'Truncation':<15}  "
          f"{np.mean(np.abs(tr_v - ref_v)):.5f}    "
          f"편향={np.mean(tr_v - ref_v):+.5f}")
    print(f"  → Truncation은 음수 방향 편향이 있어 CNN 출력이 작아지는 경향")


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 65)
    print("  CNN NPU 교재 — Ch09. RTL Saturation 패턴 A/B 검증")
    print("=" * 65)

    # Saturation 방식 A vs B 검증
    verify_saturation_methods()

    # Rounding 방식 비교표
    rounding_test_vals = [0.4, 0.5, 1.5, 2.5, 3.5, -0.5, -1.5, -2.5,
                          0.0, 1.0, 100.499, 100.500, -100.500]
    rounding_comparison_table(rounding_test_vals)

    # Re-quantization 비교 (shift=14 → 실수 스케일 2^14=16384)
    test_acc_values = [
        0, 8192, 16383, 16384, 16385,
        -8192, -16384, -16385,
        32767, -32768,
        100000, -100000,
        # 0.5 LSB 근처 값 (편향 테스트)
        8191, 8192, 8193,
    ]
    demo_requantize_comparison(test_acc_values, shift=14)

    # 누적 편향 분석
    analyze_accumulated_rounding_bias()

    print("\n" + "=" * 65)
    print("  saturation_rtl.py 완료")
    print("=" * 65)
