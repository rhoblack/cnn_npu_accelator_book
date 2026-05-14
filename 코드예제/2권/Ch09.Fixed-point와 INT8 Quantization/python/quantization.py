"""
quantization.py
CNN NPU 가속기 교재 — 2권 Ch09. Fixed-point와 INT8 Quantization

INT8 양자화 전체 파이프라인
- Scale Factor 계산
- Quantization / Dequantization
- Saturation / Rounding 비교
- Symmetric vs Asymmetric
- 오차 분석

실행: python quantization.py
"""

import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))
try:
    from fixed_point_utils import rtl_round, saturate, saturate_array, compare_arrays
except ImportError:
    def rtl_round(x): return int(np.floor(x + 0.5))
    def saturate(x, bit_width=8, signed=True):
        lo = -(1<<(bit_width-1)) if signed else 0; hi = (1<<(bit_width-1))-1 if signed else (1<<bit_width)-1
        return max(lo, min(hi, x))
    def saturate_array(a, bit_width=8, signed=True):
        lo = -(1<<(bit_width-1)) if signed else 0; hi = (1<<(bit_width-1))-1 if signed else (1<<bit_width)-1
        return np.clip(a, lo, hi)
    def compare_arrays(a, b, tolerance=0):
        diff = np.abs(a.astype(np.int32)-b.astype(np.int32))
        return {'total':diff.size,'exact':int(np.sum(diff==0)),'mismatch':int(np.sum(diff>tolerance)),'max_diff':int(np.max(diff)),'pass':int(np.sum(diff>tolerance))==0}


# ──────────────────────────────────────────────────────────────────────────────
# 9.4  Scale Factor 계산
# ──────────────────────────────────────────────────────────────────────────────

def compute_scale_symmetric(data_float: np.ndarray,
                              bit_width:   int = 8) -> float:
    """
    Symmetric Quantization Scale Factor.

    scale = (2^(bit_width-1) - 1) / max(|x|)

    Parameters
    ----------
    data_float : numpy array
    bit_width  : int (기본 8 → INT8)

    Returns
    -------
    float
    """
    max_abs = float(np.max(np.abs(data_float)))
    if max_abs == 0.0:
        return 1.0
    n_levels = (1 << (bit_width - 1)) - 1  # 127 for INT8
    return n_levels / max_abs


def compute_scale_asymmetric(data_float: np.ndarray,
                               bit_width:   int = 8) -> tuple:
    """
    Asymmetric Quantization Scale Factor 및 Zero Point.

    scale = (max - min) / (2^bit_width - 1)
    zero_point = round(-min / scale) - 2^(bit_width-1)

    Returns
    -------
    (scale, zero_point)
    """
    x_min = float(np.min(data_float))
    x_max = float(np.max(data_float))
    q_min = -(1 << (bit_width - 1))        # -128
    q_max =  (1 << (bit_width - 1)) - 1    #  127
    scale = (x_max - x_min) / (q_max - q_min)
    if scale == 0.0:
        scale = 1e-8
    zero_point = int(rtl_round(-x_min / scale)) + q_min
    zero_point  = max(q_min, min(q_max, zero_point))
    return scale, zero_point


# ──────────────────────────────────────────────────────────────────────────────
# 9.5  Quantization
# ──────────────────────────────────────────────────────────────────────────────

def quantize_symmetric(x_float: np.ndarray,
                        scale:   float,
                        bit_width: int = 8) -> np.ndarray:
    """
    Symmetric INT8 양자화.

    q = saturate(rtl_round(x * scale), [-128, 127])

    Parameters
    ----------
    x_float   : numpy array (float)
    scale     : float
    bit_width : int

    Returns
    -------
    np.ndarray  dtype=int8
    """
    x_scaled  = x_float * scale
    x_rounded = np.array([rtl_round(v) for v in x_scaled.flatten()],
                          dtype=np.int32).reshape(x_scaled.shape)
    return saturate_array(x_rounded, bit_width, signed=True).astype(np.int8)


def quantize_asymmetric(x_float:    np.ndarray,
                         scale:      float,
                         zero_point: int,
                         bit_width:  int = 8) -> np.ndarray:
    """
    Asymmetric INT8 양자화.

    q = saturate(rtl_round(x / scale) + zero_point, ...)
    """
    x_scaled  = x_float / scale
    x_rounded = np.array([rtl_round(v) for v in x_scaled.flatten()],
                          dtype=np.int32).reshape(x_scaled.shape)
    q         = x_rounded + zero_point
    return saturate_array(q, bit_width, signed=True).astype(np.int8)


# ──────────────────────────────────────────────────────────────────────────────
# 9.6  Dequantization
# ──────────────────────────────────────────────────────────────────────────────

def dequantize_symmetric(q_int8: np.ndarray, scale: float) -> np.ndarray:
    """INT8 → Float (Symmetric Dequantization)"""
    return q_int8.astype(np.float32) / scale


def dequantize_asymmetric(q_int8:     np.ndarray,
                           scale:      float,
                           zero_point: int) -> np.ndarray:
    """INT8 → Float (Asymmetric Dequantization)"""
    return (q_int8.astype(np.float32) - zero_point) * scale


# ──────────────────────────────────────────────────────────────────────────────
# 9.7  Saturation 데모
# ──────────────────────────────────────────────────────────────────────────────

def demo_saturation():
    print("\n[9.7 Saturation 데모]")
    values = [-200, -129, -128, -127, 0, 127, 128, 200, 300]
    print(f"  {'원본 INT32':>12}  {'포화 INT8':>10}")
    for v in values:
        s = saturate(v, 8)
        print(f"  {v:>12d}  {s:>10d}")


# ──────────────────────────────────────────────────────────────────────────────
# 9.8  Rounding 방식 비교
# ──────────────────────────────────────────────────────────────────────────────

def demo_rounding():
    print("\n[9.8 Rounding 방식 비교]")
    test_vals = [0.4, 0.5, 1.5, 2.5, 3.5, -0.5, -1.5]
    print(f"  {'값':>8}  {'numpy.round':>12}  {'rtl_round':>10}  {'truncation':>12}")
    for v in test_vals:
        np_r  = float(np.round(v))
        rtl_r = float(rtl_round(v))
        trunc = float(int(v))
        diff  = " ← DIFF" if np_r != rtl_r else ""
        print(f"  {v:>8.2f}  {np_r:>12.1f}  {rtl_r:>10.1f}  {trunc:>12.1f}{diff}")


# ──────────────────────────────────────────────────────────────────────────────
# 양자화 오차 분석
# ──────────────────────────────────────────────────────────────────────────────

def analyze_quantization_error(n_samples: int = 1000,
                                 seed: int = 42,
                                 bit_width: int = 8) -> dict:
    """
    랜덤 float 데이터의 INT8 양자화 오차 통계.

    Returns
    -------
    dict  {'max_error', 'mean_error', 'snr_db'}
    """
    rng    = np.random.default_rng(seed)
    x_f    = rng.uniform(-1.0, 1.0, n_samples).astype(np.float32)
    scale  = compute_scale_symmetric(x_f, bit_width)
    q_int8 = quantize_symmetric(x_f, scale, bit_width)
    x_rec  = dequantize_symmetric(q_int8, scale)

    error      = np.abs(x_f - x_rec)
    max_err    = float(error.max())
    mean_err   = float(error.mean())
    signal_pow = float(np.mean(x_f**2))
    noise_pow  = float(np.mean((x_f - x_rec)**2))
    snr_db     = 10 * np.log10(signal_pow / noise_pow) if noise_pow > 0 else float('inf')

    return {
        'n_samples': n_samples,
        'bit_width': bit_width,
        'scale':     scale,
        'max_error': max_err,
        'mean_error': mean_err,
        'snr_db':    snr_db,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Symmetric vs Asymmetric 비교
# ──────────────────────────────────────────────────────────────────────────────

def compare_symmetric_asymmetric():
    print("\n[9.10 Symmetric vs Asymmetric Quantization 비교]")

    # ReLU 이후 출력: [0, max] 범위 (음수 없음)
    np.random.seed(0)
    x_relu_out = np.random.uniform(0, 5.0, 100).astype(np.float32)  # 양수만

    # Symmetric
    s_sym  = compute_scale_symmetric(x_relu_out)
    q_sym  = quantize_symmetric(x_relu_out, s_sym)
    x_sym  = dequantize_symmetric(q_sym, s_sym)
    err_sym = float(np.abs(x_relu_out - x_sym).mean())

    # Asymmetric
    s_asym, zp_asym = compute_scale_asymmetric(x_relu_out)
    q_asym = quantize_asymmetric(x_relu_out, s_asym, zp_asym)
    x_asym = dequantize_asymmetric(q_asym, s_asym, zp_asym)
    err_asym = float(np.abs(x_relu_out - x_asym).mean())

    print(f"  데이터 범위: [{x_relu_out.min():.2f}, {x_relu_out.max():.2f}]")
    print(f"  Symmetric   — scale={s_sym:.4f},  평균 오차={err_sym:.6f}")
    print(f"  Asymmetric  — scale={s_asym:.4f}, ZP={zp_asym}, 평균 오차={err_asym:.6f}")
    print(f"  → Asymmetric 오차가 {'적음' if err_asym < err_sym else '비슷'}")


# ──────────────────────────────────────────────────────────────────────────────
# 9.11  uint8 → INT8 변환 (카메라 입력)
# ──────────────────────────────────────────────────────────────────────────────

def uint8_to_int8_camera(pixel_uint8: np.ndarray,
                          zero_point: int = -128) -> np.ndarray:
    """
    카메라 uint8 픽셀 [0,255] → INT8 [-128,127] 변환.
    zero_point=-128: 0→-128, 128→0, 255→127
    """
    return (pixel_uint8.astype(np.int32) + zero_point).astype(np.int8)


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  CNN NPU 가속기 교재 — Ch09. Fixed-point와 INT8 Quantization")
    print("=" * 60)

    # Scale Factor
    print("\n[9.4 Scale Factor 계산]")
    data = np.array([0.1, 0.3, 0.7, 0.9, 1.0, -0.2, -0.5], dtype=np.float32)
    scale_sym = compute_scale_symmetric(data)
    scale_asym, zp_asym = compute_scale_asymmetric(data)
    print(f"  데이터 min={data.min():.2f}, max={data.max():.2f}")
    print(f"  Symmetric  scale = {scale_sym:.4f}")
    print(f"  Asymmetric scale = {scale_asym:.4f}, ZP = {zp_asym}")

    # Quantization
    print("\n[9.5 Quantization]")
    q = quantize_symmetric(data, scale_sym)
    print(f"  Float:  {data}")
    print(f"  INT8:   {q}")

    # Dequantization
    print("\n[9.6 Dequantization]")
    x_rec = dequantize_symmetric(q, scale_sym)
    err   = np.abs(data - x_rec)
    print(f"  복원:   {x_rec}")
    print(f"  오차:   {err}  (최대: {err.max():.6f})")

    demo_saturation()
    demo_rounding()

    # 오차 분석
    print("\n[양자화 오차 통계 (1000 샘플)]")
    stats = analyze_quantization_error()
    for k, v in stats.items():
        print(f"  {k}: {v:.6f}" if isinstance(v, float) else f"  {k}: {v}")

    compare_symmetric_asymmetric()

    # 카메라 입력 변환
    print("\n[9.11 카메라 uint8 → INT8 변환]")
    pixels = np.array([0, 64, 128, 192, 255], dtype=np.uint8)
    int8s  = uint8_to_int8_camera(pixels)
    print(f"  uint8: {pixels}")
    print(f"  INT8:  {int8s}")

    print("\n" + "=" * 60)
    print("  Ch09 완료")
    print("=" * 60)
