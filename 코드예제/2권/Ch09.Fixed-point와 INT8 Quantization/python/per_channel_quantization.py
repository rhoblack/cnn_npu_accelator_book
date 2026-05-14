"""
per_channel_quantization.py
CNN NPU 가속기 교재 — 2권 Ch09. Fixed-point와 INT8 Quantization

Per-tensor vs Per-channel Quantization 비교
- Scale Factor 계산 방식 비교
- 채널별 분포 편차에 따른 양자화 오차 차이 시각화
- RTL 구현 관점 비교

실행: python per_channel_quantization.py
"""

import numpy as np
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))
try:
    from fixed_point_utils import rtl_round, saturate_array
except ImportError:
    def rtl_round(x): return int(np.floor(x + 0.5))
    def saturate_array(a, bit_width=8, signed=True):
        lo = -(1 << (bit_width - 1)) if signed else 0
        hi = (1 << (bit_width - 1)) - 1 if signed else (1 << bit_width) - 1
        return np.clip(a, lo, hi)


# ──────────────────────────────────────────────────────────────────────────────
# Scale Factor 계산
# ──────────────────────────────────────────────────────────────────────────────

def compute_scale_symmetric(data: np.ndarray, bit_width: int = 8) -> float:
    """
    Symmetric Quantization Scale Factor.
    scale = (2^(bit_width-1) - 1) / max(|x|)
    """
    max_abs = float(np.max(np.abs(data)))
    if max_abs == 0.0:
        return 1.0
    return ((1 << (bit_width - 1)) - 1) / max_abs


def quantize_symmetric(x: np.ndarray, scale: float,
                        bit_width: int = 8) -> np.ndarray:
    """Symmetric INT8 양자화: q = saturate(rtl_round(x * scale))"""
    x_scaled  = x * scale
    x_rounded = np.array(
        [rtl_round(v) for v in x_scaled.flatten()],
        dtype=np.int32
    ).reshape(x_scaled.shape)
    return saturate_array(x_rounded, bit_width, signed=True).astype(np.int8)


def dequantize_symmetric(q: np.ndarray, scale: float) -> np.ndarray:
    """INT8 → float32 역양자화"""
    return q.astype(np.float32) / scale


# ──────────────────────────────────────────────────────────────────────────────
# Per-tensor Quantization
# ──────────────────────────────────────────────────────────────────────────────

def quantize_per_tensor(weights: np.ndarray,
                         bit_width: int = 8) -> tuple:
    """
    Per-tensor Quantization: 전체 Weight에 Scale 1개 적용.

    Parameters
    ----------
    weights   : (num_filters, C_in, H, W) float32
    bit_width : int

    Returns
    -------
    (q_weights, scale, w_reconstructed)
        q_weights       : int8 배열
        scale           : float (스칼라)
        w_reconstructed : float32 배열 (역양자화)
    """
    scale = compute_scale_symmetric(weights, bit_width)
    q     = quantize_symmetric(weights, scale, bit_width)
    w_rec = dequantize_symmetric(q, scale)
    return q, scale, w_rec


# ──────────────────────────────────────────────────────────────────────────────
# Per-channel Quantization
# ──────────────────────────────────────────────────────────────────────────────

def quantize_per_channel(weights: np.ndarray,
                          bit_width: int = 8) -> tuple:
    """
    Per-channel Quantization: 출력 채널(필터)별 Scale 적용.

    Parameters
    ----------
    weights   : (num_filters, C_in, H, W) float32
    bit_width : int

    Returns
    -------
    (q_weights, scales, w_reconstructed)
        q_weights       : int8 배열
        scales          : list[float], 필터 수만큼
        w_reconstructed : float32 배열
    """
    num_filters = weights.shape[0]
    q_weights   = np.zeros_like(weights, dtype=np.int8)
    w_rec       = np.zeros_like(weights, dtype=np.float32)
    scales      = []

    for k in range(num_filters):
        s            = compute_scale_symmetric(weights[k], bit_width)
        q_k          = quantize_symmetric(weights[k], s, bit_width)
        q_weights[k] = q_k
        w_rec[k]     = dequantize_symmetric(q_k, s)
        scales.append(s)

    return q_weights, scales, w_rec


# ──────────────────────────────────────────────────────────────────────────────
# 오차 통계 계산
# ──────────────────────────────────────────────────────────────────────────────

def error_stats(original: np.ndarray, reconstructed: np.ndarray,
                label: str = "") -> dict:
    """양자화 오차 통계 계산"""
    err = np.abs(original - reconstructed)
    stats = {
        'label':      label,
        'max_error':  float(err.max()),
        'mean_error': float(err.mean()),
        'snr_db':     _snr_db(original, original - reconstructed),
    }
    return stats


def _snr_db(signal: np.ndarray, noise: np.ndarray) -> float:
    sig_pow   = float(np.mean(signal ** 2))
    noise_pow = float(np.mean(noise  ** 2))
    if noise_pow == 0:
        return float('inf')
    return 10.0 * np.log10(sig_pow / noise_pow)


# ──────────────────────────────────────────────────────────────────────────────
# 비교 리포트 출력
# ──────────────────────────────────────────────────────────────────────────────

def print_comparison_report(weights: np.ndarray) -> None:
    """Per-tensor vs Per-channel 비교 리포트"""
    num_filters = weights.shape[0]

    print("=" * 65)
    print("  Per-tensor vs Per-channel Quantization 비교 리포트")
    print("=" * 65)

    # 필터별 max_abs 분포 출력
    print(f"\n[필터별 max_abs 분포]")
    for k in range(num_filters):
        max_abs = float(np.max(np.abs(weights[k])))
        bar = "#" * int(max_abs * 30)
        print(f"  필터 {k:2d}: {max_abs:.4f}  {bar}")

    # Per-tensor
    q_pt, scale_pt, w_rec_pt = quantize_per_tensor(weights)
    stats_pt_all = error_stats(weights, w_rec_pt, "Per-tensor (전체)")

    # Per-channel
    q_pc, scales_pc, w_rec_pc = quantize_per_channel(weights)
    stats_pc_all = error_stats(weights, w_rec_pc, "Per-channel (전체)")

    print(f"\n[Per-tensor]")
    print(f"  Scale:          {scale_pt:.4f} (단일 값)")
    print(f"  전체 최대 오차: {stats_pt_all['max_error']:.6f}")
    print(f"  전체 평균 오차: {stats_pt_all['mean_error']:.6f}")
    print(f"  SNR:            {stats_pt_all['snr_db']:.1f} dB")

    print(f"\n[Per-channel]")
    print(f"  Scale 범위:     {min(scales_pc):.4f} ~ {max(scales_pc):.4f}")
    print(f"  전체 최대 오차: {stats_pc_all['max_error']:.6f}")
    print(f"  전체 평균 오차: {stats_pc_all['mean_error']:.6f}")
    print(f"  SNR:            {stats_pc_all['snr_db']:.1f} dB")

    # 필터 그룹별 오차 비교
    half = num_filters // 2
    err_pt = np.abs(weights - w_rec_pt)
    err_pc = np.abs(weights - w_rec_pc)

    print(f"\n[필터 그룹별 평균 오차 비교]")
    print(f"  {'그룹':<20}  {'Per-tensor':>12}  {'Per-channel':>12}  {'개선율':>8}")
    print(f"  {'-'*58}")
    for g_start, g_end, g_label in [
        (0, half,         f"필터 0~{half-1} (소폭 분포)"),
        (half, num_filters, f"필터 {half}~{num_filters-1} (대폭 분포)"),
        (0, num_filters,   "전체"),
    ]:
        e_pt = float(err_pt[g_start:g_end].mean())
        e_pc = float(err_pc[g_start:g_end].mean())
        improve = (e_pt - e_pc) / e_pt * 100 if e_pt > 0 else 0.0
        print(f"  {g_label:<20}  {e_pt:>12.6f}  {e_pc:>12.6f}  {improve:>7.1f}%")

    print(f"\n[RTL 구현 복잡도 비교]")
    print(f"  Per-tensor: Scale 레지스터 1개, 단일 Re-quantization 로직")
    print(f"  Per-channel: Scale 레지스터 {num_filters}개, 채널 선택 MUX + {num_filters}개 Scale")
    print()


# ──────────────────────────────────────────────────────────────────────────────
# Per-channel RTL 의사코드 시뮬레이션
# ──────────────────────────────────────────────────────────────────────────────

def simulate_rtl_per_channel_requantize(acc_values: np.ndarray,
                                         scales_in: float,
                                         scales_w: list,
                                         shift: int = 14) -> np.ndarray:
    """
    Per-channel Re-quantization 시뮬레이션.

    실제 RTL에서:
        combined_scale[k] = scale_input * scale_weight[k]
        shift[k]          = round(log2(combined_scale[k]))
        out[k]            = saturate(round(acc[k] >> shift[k]))

    이 함수는 채널별로 다른 shift 값을 적용하는 과정을 시뮬레이션한다.

    Parameters
    ----------
    acc_values : (num_filters,) int32 Accumulator 결과
    scales_in  : float, 입력 Scale Factor
    scales_w   : list[float], 필터별 Weight Scale Factor
    shift      : int, 기준 shift (Per-tensor 기준)

    Returns
    -------
    np.ndarray  dtype=int8
    """
    num_filters = len(scales_w)
    results     = np.zeros(num_filters, dtype=np.int8)

    for k in range(num_filters):
        combined = scales_in * scales_w[k]
        shift_k  = max(0, int(np.round(np.log2(combined)))) if combined > 0 else shift
        rounded  = int(acc_values[k]) + (1 << max(0, shift_k - 1))
        shifted  = rounded >> shift_k
        results[k] = int(np.clip(shifted, -128, 127))

    return results


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    np.random.seed(7)

    # 채널별 분포가 다른 인위적 Weight 생성 (8필터, 1채널, 3×3)
    NUM_FILTERS = 8
    weights = np.zeros((NUM_FILTERS, 1, 3, 3), dtype=np.float32)
    weights[:NUM_FILTERS // 2] = np.random.randn(
        NUM_FILTERS // 2, 1, 3, 3) * 0.05   # ±0.15 범위
    weights[NUM_FILTERS // 2:] = np.random.randn(
        NUM_FILTERS // 2, 1, 3, 3) * 0.8    # ±2.4  범위

    print_comparison_report(weights)

    # Per-channel RTL 의사코드 시뮬레이션
    print("[Per-channel RTL Re-quantization 시뮬레이션]")
    scale_input = 127.0
    _, scales_w, _ = quantize_per_channel(weights)

    # 임의의 INT32 Accumulator 값 (각 필터 1개 출력)
    np.random.seed(1)
    acc_sim = np.random.randint(-50000, 50000, size=NUM_FILTERS, dtype=np.int32)

    out_int8 = simulate_rtl_per_channel_requantize(
        acc_sim, scale_input, scales_w)

    print(f"  Accumulator 값: {acc_sim}")
    print(f"  Per-channel  출력 INT8: {out_int8}")
    print()

    print("=" * 65)
    print("  per_channel_quantization.py 완료")
    print("=" * 65)
