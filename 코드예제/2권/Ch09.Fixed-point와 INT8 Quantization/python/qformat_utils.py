"""
qformat_utils.py
CNN NPU 가속기 교재 — 2권 Ch09. Fixed-point와 INT8 Quantization

Q-format Fixed-point 유틸리티
- Qm.n 비트 해석 및 값 변환
- Fixed-point 덧셈/곱셈 비트폭 계산
- SNR 계산 (비트 수별 이론값)
- Float→INT8 정밀도 손실 세 가지 원인 정량화

실행: python qformat_utils.py
"""

import numpy as np
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))


# ──────────────────────────────────────────────────────────────────────────────
# Q-format 기본 변환
# ──────────────────────────────────────────────────────────────────────────────

def qformat_to_float(int_val: int, frac_bits: int) -> float:
    """
    Q-format 정수 값 → 실수 변환.

    Parameters
    ----------
    int_val   : int, Q-format 정수 값 (부호 있는 2의 보수)
    frac_bits : int, 소수부 비트 수 (n in Qm.n)

    Returns
    -------
    float

    Examples
    --------
    >>> qformat_to_float(108, 4)   # Q3.4: 0110_1100 = 108
    6.75
    >>> qformat_to_float(-112, 4)  # Q3.4 음수
    -7.0
    """
    return int_val / (1 << frac_bits)


def float_to_qformat(val: float, int_bits: int, frac_bits: int,
                      signed: bool = True) -> int:
    """
    실수 → Q-format 정수 변환 (Round-half-up + Saturation).

    Parameters
    ----------
    val       : float
    int_bits  : int, 정수부 비트 수 (m in Qm.n, 부호 비트 제외)
    frac_bits : int, 소수부 비트 수
    signed    : bool, 부호 여부

    Returns
    -------
    int  (부호 있는 Q-format 정수)
    """
    total_bits = (1 + int_bits + frac_bits) if signed else (int_bits + frac_bits)
    scale      = float(1 << frac_bits)
    scaled     = val * scale
    rounded    = int(np.floor(scaled + 0.5))  # round-half-up

    if signed:
        lo = -(1 << (total_bits - 1))
        hi =  (1 << (total_bits - 1)) - 1
    else:
        lo = 0
        hi = (1 << total_bits) - 1

    return max(lo, min(hi, rounded))


def qformat_range(int_bits: int, frac_bits: int,
                   signed: bool = True) -> tuple:
    """
    Qm.n 형식의 표현 가능 범위.

    Returns
    -------
    (min_val, max_val, resolution)
    """
    resolution = 1.0 / (1 << frac_bits)
    if signed:
        total_bits = 1 + int_bits + frac_bits
        lo = -(1 << (total_bits - 1)) * resolution
        hi = ((1 << (total_bits - 1)) - 1) * resolution
    else:
        total_bits = int_bits + frac_bits
        lo = 0.0
        hi = ((1 << total_bits) - 1) * resolution
    return lo, hi, resolution


def print_qformat_bit_weights(int_bits: int, frac_bits: int) -> None:
    """Qm.n 비트별 가중치 출력"""
    total  = 1 + int_bits + frac_bits
    print(f"\n[Q{int_bits}.{frac_bits} 비트별 가중치 ({total}비트, 부호 있는)]")
    print(f"  비트 위치:", end="  ")
    for i in range(total - 1, -1, -1):
        print(f"[{i:2d}]", end="  ")
    print()

    print(f"  가중치:    ", end="  ")
    for i in range(total - 1, -1, -1):
        if i == total - 1:
            weight = -(1 << int_bits)          # 부호 비트
            print(f"{weight:>4}", end="  ")
        elif i >= frac_bits:
            weight = 1 << (i - frac_bits)      # 정수부
            print(f"{weight:>4}", end="  ")
        else:
            denom = 1 << (frac_bits - i)       # 소수부
            print(f"1/{denom}", end=" ")
    print()

    lo, hi, res = qformat_range(int_bits, frac_bits)
    print(f"  범위: [{lo:.4f}, {hi:.4f}]  해상도: {res:.6f}")


# ──────────────────────────────────────────────────────────────────────────────
# Fixed-point 덧셈/곱셈 비트폭 계산
# ──────────────────────────────────────────────────────────────────────────────

def fixed_point_add_bits(bits_a: int, bits_b: int) -> int:
    """
    Fixed-point 덧셈 결과 비트폭.
    두 피연산자 중 큰 비트폭 + 1 (오버플로 방지).
    """
    return max(bits_a, bits_b) + 1


def fixed_point_mul_bits(bits_a: int, bits_b: int) -> int:
    """
    Fixed-point 곱셈 결과 비트폭.
    두 피연산자 비트폭의 합.
    """
    return bits_a + bits_b


def mac_accumulator_bits(mul_bits: int, n_macs: int) -> int:
    """
    n개 MAC 누산 결과의 최소 필요 비트폭.

    n개의 곱을 더하면 비트폭 증가: ceil(log2(n)) 비트 추가.
    """
    extra = int(np.ceil(np.log2(max(1, n_macs))))
    return mul_bits + extra


def print_bitwidth_analysis() -> None:
    """CNN INT8 MAC 비트폭 분석 출력"""
    print("\n[CNN INT8 MAC 비트폭 분석]")
    print(f"  {'연산':30}  {'비트폭':>8}  {'범위':>25}")
    print(f"  {'-' * 70}")

    # INT8 입력
    w_bits = 8
    x_bits = 8
    w_range = (-128, 127)
    x_range = (-128, 127)
    print(f"  {'INT8 Weight':30}  {w_bits:>8}  {str(w_range):>25}")
    print(f"  {'INT8 Input':30}  {x_bits:>8}  {str(x_range):>25}")

    # 곱셈
    mul_bits = fixed_point_mul_bits(w_bits, x_bits)
    mul_max  = 128 * 128
    mul_range = (-mul_max, mul_max)
    print(f"  {'INT8 × INT8 (곱셈)':30}  {mul_bits:>8}  {str(mul_range):>25}")

    # 3×3 Conv = 9 MAC 누산
    acc_bits_9 = mac_accumulator_bits(mul_bits, 9)
    acc_max_9  = mul_max * 9
    print(f"  {'9 MAC 누산 (3×3 Conv)':30}  {acc_bits_9:>8}  "
          f"  max={acc_max_9}")

    # INT32 Accumulator로 충분한지 확인
    int32_max = 2**31 - 1
    sufficient = acc_max_9 <= int32_max
    print(f"  {'INT32 Accumulator':30}  {'32':>8}  "
          f"  max={int32_max}  {'충분' if sufficient else '부족'}")

    print(f"\n  → INT8 × INT8 = 16bit → 9회 누산 ≤ 18bit → INT32로 충분")


# ──────────────────────────────────────────────────────────────────────────────
# SNR 이론값
# ──────────────────────────────────────────────────────────────────────────────

def theoretical_snr_db(n_bits: int) -> float:
    """
    균등 분포 신호의 이론적 SNR.
    SNR_dB = 6.02 × N + 1.76
    """
    return 6.02 * n_bits + 1.76


def print_snr_table() -> None:
    """비트폭별 이론 SNR 표"""
    print("\n[비트폭별 이론적 SNR]")
    print(f"  {'비트 수':>8}  {'SNR (dB)':>10}  {'평가':20}")
    print(f"  {'-' * 45}")
    evaluations = {
        4:  "낮음 (경량 모델 한계)",
        6:  "보통 (단순 분류 가능)",
        8:  "양호 (CNN 추론 충분)",
        12: "우수 (고품질)",
        16: "매우 우수 (float16 수준)",
        24: "거의 float32 수준",
        32: "float32 동등",
    }
    for n in [4, 6, 8, 10, 12, 16, 24, 32]:
        snr  = theoretical_snr_db(n)
        note = evaluations.get(n, "")
        print(f"  {n:>8}  {snr:>10.1f}  {note}")


# ──────────────────────────────────────────────────────────────────────────────
# Float→INT8 정밀도 손실 세 가지 원인 정량화
# ──────────────────────────────────────────────────────────────────────────────

def analyze_precision_loss(n_samples: int = 5000,
                            seed: int = 42) -> None:
    """
    Float→INT8 정밀도 손실 세 가지 원인 정량화.

    원인 1: Rounding 오차
    원인 2: Saturation 오차 (Calibration 범위 밖)
    원인 3: 범위 낭비 오차 (Symmetric + 편향 분포)
    """
    rng = np.random.default_rng(seed)

    print("\n[Float → INT8 정밀도 손실 분석]")

    # ── 원인 1: Rounding 오차 (이상적 조건) ──
    x_sym = rng.uniform(-1.0, 1.0, n_samples).astype(np.float32)
    scale_sym = 127.0 / float(np.max(np.abs(x_sym)))
    q_sym = np.clip(
        np.array([int(np.floor(v * scale_sym + 0.5)) for v in x_sym],
                  dtype=np.int32), -128, 127).astype(np.int8)
    x_rec_sym = q_sym.astype(np.float32) / scale_sym
    err1 = np.abs(x_sym - x_rec_sym)
    theoretical_max_err1 = 1.0 / (2.0 * scale_sym)

    print(f"\n  [원인 1] Rounding 오차")
    print(f"  데이터: [-1.0, +1.0] 균등 분포, Symmetric")
    print(f"  이론적 최대 오차:  {theoretical_max_err1:.6f} (= 0.5/Scale)")
    print(f"  실측 최대 오차:    {err1.max():.6f}")
    print(f"  실측 평균 오차:    {err1.mean():.6f}")

    # ── 원인 2: Saturation 오차 (Calibration 범위 편소) ──
    x_out = rng.uniform(-1.0, 1.0, n_samples).astype(np.float32)
    # Calibration을 0.9 범위로 제한 (실제 최댓값은 1.0)
    calib_max = 0.9
    scale_calib = 127.0 / calib_max
    q_calib = np.clip(
        np.array([int(np.floor(v * scale_calib + 0.5)) for v in x_out],
                  dtype=np.int32), -128, 127).astype(np.int8)
    x_rec_calib = q_calib.astype(np.float32) / scale_calib
    err2 = np.abs(x_out - x_rec_calib)
    sat_mask = np.abs(x_out) > calib_max

    print(f"\n  [원인 2] Saturation 오차")
    print(f"  Calibration 범위: [-{calib_max}, +{calib_max}] (실제: [-1, +1])")
    print(f"  포화된 샘플:       {sat_mask.sum()}개 / {n_samples}개")
    print(f"  포화 샘플 최대 오차: {err2[sat_mask].max():.6f}" if sat_mask.any()
          else "  포화 없음")
    print(f"  전체 최대 오차:    {err2.max():.6f}")

    # ── 원인 3: 범위 낭비 오차 (Symmetric + 양수 편향 분포) ──
    x_relu = rng.uniform(0.0, 1.0, n_samples).astype(np.float32)   # ReLU 후 분포

    # Symmetric
    scale_s = 127.0 / float(np.max(np.abs(x_relu)))
    q_s     = np.clip(
        np.array([int(np.floor(v * scale_s + 0.5)) for v in x_relu],
                  dtype=np.int32), -128, 127).astype(np.int8)
    x_rec_s = q_s.astype(np.float32) / scale_s

    # Asymmetric
    x_min, x_max = float(x_relu.min()), float(x_relu.max())
    scale_a = (x_max - x_min) / 255.0
    zp_a    = int(np.clip(int(np.floor(-x_min / scale_a + 0.5)) - 128,
                           -128, 127))
    q_a     = np.clip(
        np.array([int(np.floor(v / scale_a + 0.5)) + zp_a for v in x_relu],
                  dtype=np.int32), -128, 127).astype(np.int8)
    x_rec_a = (q_a.astype(np.float32) - zp_a) * scale_a

    err3_sym  = np.abs(x_relu - x_rec_s)
    err3_asym = np.abs(x_relu - x_rec_a)

    print(f"\n  [원인 3] 범위 낭비 오차 (ReLU 후 분포 [0, 1])")
    print(f"  Symmetric  LSB: {1.0/scale_s:.6f}  평균 오차: {err3_sym.mean():.6f}")
    print(f"  Asymmetric LSB: {scale_a:.6f}  평균 오차: {err3_asym.mean():.6f}")
    print(f"  → Asymmetric이 약 {err3_sym.mean()/err3_asym.mean():.1f}배 정확")


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 65)
    print("  CNN NPU 교재 — Ch09. Q-format 유틸리티")
    print("=" * 65)

    # Q-format 비트 가중치
    print_qformat_bit_weights(3, 4)   # Q3.4 (8비트)
    print_qformat_bit_weights(7, 0)   # Q7.0 = INT8
    print_qformat_bit_weights(0, 7)   # Q0.7

    # 변환 예제
    print("\n[Q3.4 변환 예제]")
    examples = [
        (0b01101100, "0110_1100 (+)"),
        (-112,       "1001_0000 (-)"),
        (0b01111111, "0111_1111 (최대)"),
        (-128,       "1000_0000 (최소)"),
    ]
    for raw, desc in examples:
        fval = qformat_to_float(raw, frac_bits=4)
        back = float_to_qformat(fval, int_bits=3, frac_bits=4)
        print(f"  {desc:<20}: int={raw:>5}  float={fval:>8.4f}  복원={back}")

    # 비트폭 분석
    print_bitwidth_analysis()

    # SNR 표
    print_snr_table()

    # 정밀도 손실 분석
    analyze_precision_loss()

    print("\n" + "=" * 65)
    print("  qformat_utils.py 완료")
    print("=" * 65)
