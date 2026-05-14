"""
conv_handcalc_verify.py
CNN NPU 가속기 교재 — 2권 Ch07. 2D Convolution 손계산

손계산 결과 Python 검증 스크립트
- 7.1 기본 Convolution 검증
- 7.2 Padding 검증
- 7.3 Stride 검증
- 7.5 Bias Add 검증
- 7.6 ReLU 검증
- 7.7 Max Pooling 검증
- 7.8 Multi-channel(RGB) Conv 검증  ← 신규 추가
- 7.10 통합 손계산 검증 (구 7.8)
- MNIST 기준 모델 크기 추적 출력

실행: python conv_handcalc_verify.py

사용법 (다른 스크립트에서 임포트):
    from conv_handcalc_verify import conv2d, relu, max_pool2d, conv2d_multichannel
"""

import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))
try:
    from fixed_point_utils import saturate_array
except ImportError:
    def saturate_array(arr, bit_width=8, signed=True):
        lo = -(1 << (bit_width-1)) if signed else 0
        hi =  (1 << (bit_width-1))-1 if signed else (1 << bit_width)-1
        return np.clip(arr, lo, hi)


# ──────────────────────────────────────────────────────────────────────────────
# 공통 함수
# ──────────────────────────────────────────────────────────────────────────────

def conv2d(input_map: np.ndarray, kernel: np.ndarray,
           bias: float = 0.0, stride: int = 1, padding: int = 0) -> np.ndarray:
    """
    단일 채널 2D Convolution (float 또는 int, 손계산 검증용).

    Parameters
    ----------
    input_map : (H, W)        2D 입력
    kernel    : (K_h, K_w)   2D 커널
    bias      : float         바이어스
    stride    : int
    padding   : int

    Returns
    -------
    np.ndarray  (H_out, W_out)
    """
    H_in, W_in = input_map.shape
    K_h, K_w   = kernel.shape

    if padding > 0:
        inp = np.pad(input_map, padding, mode='constant', constant_values=0)
    else:
        inp = input_map.copy().astype(np.float64)

    H_out = (H_in + 2*padding - K_h) // stride + 1
    W_out = (W_in + 2*padding - K_w) // stride + 1
    out   = np.zeros((H_out, W_out), dtype=np.float64)

    for h in range(H_out):
        for w in range(W_out):
            region     = inp[h*stride:h*stride+K_h, w*stride:w*stride+K_w]
            out[h, w]  = np.sum(region * kernel) + bias

    return out


def relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(0.0, x)


def conv2d_multichannel(input_vol: np.ndarray, kernels: np.ndarray,
                        bias: float = 0.0, stride: int = 1,
                        padding: int = 0) -> np.ndarray:
    """
    Multi-channel 2D Convolution (단일 출력 채널).

    Parameters
    ----------
    input_vol : (C_in, H_in, W_in)   다채널 입력
    kernels   : (C_in, K_h, K_w)     채널별 Kernel
    bias      : float
    stride    : int
    padding   : int

    Returns
    -------
    out : (H_out, W_out)  채널별 Conv 합산 + Bias
    """
    C_in = input_vol.shape[0]
    acc = None
    for c in range(C_in):
        partial = conv2d(input_vol[c], kernels[c], bias=0.0,
                         stride=stride, padding=padding)
        acc = partial if acc is None else acc + partial
    return acc + bias


def max_pool2d(x: np.ndarray, pool: int = 2, stride: int = 2) -> np.ndarray:
    H, W = x.shape
    H_out = (H - pool) // stride + 1
    W_out = (W - pool) // stride + 1
    out = np.zeros((H_out, W_out), dtype=x.dtype)
    for i in range(H_out):
        for j in range(W_out):
            out[i, j] = np.max(x[i*stride:i*stride+pool, j*stride:j*stride+pool])
    return out


def print_matrix(label: str, mat: np.ndarray):
    print(f"  {label}:")
    for row in mat:
        print("   ", " ".join(f"{v:6.1f}" for v in row))


PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"


def check(label: str, actual: np.ndarray, expected: np.ndarray, tol: float = 0.0):
    ok = np.allclose(actual, expected, atol=tol)
    print(f"  [{PASS if ok else FAIL}] {label}")
    if not ok:
        print(f"    actual  : {actual}")
        print(f"    expected: {expected}")
    return ok


# ──────────────────────────────────────────────────────────────────────────────
# 7.1  기본 Convolution 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_1():
    print("\n[7.1 기본 3×3 Convolution 검증]")
    inp = np.arange(1, 17, dtype=np.float64).reshape(4, 4)
    ker = np.array([[ 1,  0, -1],
                    [ 2,  0, -2],
                    [ 1,  0, -1]], dtype=np.float64)

    out = conv2d(inp, ker, bias=0, stride=1, padding=0)
    print_matrix("입력 (4×4)", inp)
    print_matrix("Kernel Sobel-X", ker)
    print_matrix("출력 (2×2)", out)

    expected = np.array([[-8., -8.],
                         [-8., -8.]])
    check("Sobel-X on ramp input", out, expected)


# ──────────────────────────────────────────────────────────────────────────────
# 7.2  Padding 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_2():
    print("\n[7.2 Zero Padding 검증]")
    inp = np.arange(1, 17, dtype=np.float64).reshape(4, 4)
    ker = np.array([[0, 0, 0],
                    [0, 1, 0],
                    [0, 0, 0]], dtype=np.float64)  # 항등 커널

    # Padding=1 → 출력 크기 4×4 (same)
    out = conv2d(inp, ker, bias=0, stride=1, padding=1)
    print(f"  입력 shape   : {inp.shape}")
    print(f"  Padding=1 출력 shape: {out.shape}  (Same Padding)")
    check("항등 커널 + P=1 → 입력과 동일", out, inp)

    # Padding=0 → 출력 크기 2×2
    out_valid = conv2d(inp, ker, bias=0, stride=1, padding=0)
    print(f"  Padding=0 출력 shape: {out_valid.shape}  (Valid)")


# ──────────────────────────────────────────────────────────────────────────────
# 7.3  Stride 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_3():
    print("\n[7.3 Stride 검증]")
    inp = np.arange(1, 37, dtype=np.float64).reshape(6, 6)
    ker = np.ones((3, 3), dtype=np.float64)  # 합산 커널

    out_s1 = conv2d(inp, ker, stride=1)
    out_s2 = conv2d(inp, ker, stride=2)

    print(f"  Stride=1 출력 shape: {out_s1.shape}")
    print(f"  Stride=2 출력 shape: {out_s2.shape}")
    # Stride=2 출력은 Stride=1 출력에서 짝수 행·열만 취한 것과 같음
    check("Stride=2 vs Stride=1 서브샘플", out_s2, out_s1[::2, ::2])


# ──────────────────────────────────────────────────────────────────────────────
# 7.5  Bias Add 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_5():
    print("\n[7.5 Bias Add 검증]")
    inp = np.arange(1, 17, dtype=np.float64).reshape(4, 4)
    ker = np.array([[1, 0, -1],[2, 0, -2],[1, 0, -1]], dtype=np.float64)

    out_no_bias = conv2d(inp, ker, bias=0)
    out_bias3   = conv2d(inp, ker, bias=3)

    print_matrix("Bias=0 출력", out_no_bias)
    print_matrix("Bias=3 출력", out_bias3)
    check("Bias=3 적용", out_bias3, out_no_bias + 3.0)


# ──────────────────────────────────────────────────────────────────────────────
# 7.6  ReLU 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_6():
    print("\n[7.6 ReLU 검증]")
    x = np.array([[-8., -8.],
                  [-8., -8.]])
    y = relu(x)
    print_matrix("ReLU 전", x)
    print_matrix("ReLU 후", y)
    check("음수 → 0", y, np.zeros_like(x))

    x2 = np.array([[-3., 5.],
                   [ 2., -7.]])
    y2 = relu(x2)
    print_matrix("혼합 입력 ReLU", y2)
    check("혼합 입력 ReLU", y2, np.array([[0., 5.],[2., 0.]]))


# ──────────────────────────────────────────────────────────────────────────────
# 7.7  Max Pooling 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_7():
    print("\n[7.7 Max Pooling 검증]")
    x = np.array([[ 3, -1,  8,  2],
                  [ 5,  2, 12,  7],
                  [ 0,  4,  3,  8],
                  [ 1,  6,  2,  9]], dtype=np.float64)
    y = max_pool2d(x, pool=2, stride=2)
    print_matrix("입력 (4×4)", x)
    print_matrix("Max Pool 출력 (2×2)", y)
    expected = np.array([[5., 12.],
                         [6.,  9.]])
    check("Max Pooling 2×2 Stride=2", y, expected)


# ──────────────────────────────────────────────────────────────────────────────
# 7.8  Multi-channel(RGB) Convolution 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_8_multichannel():
    """7.8절 Multi-channel(C_in=3) Conv + Bias + ReLU 검증."""
    print("\n[7.8 Multi-channel RGB Convolution 검증]")

    # R / G / B 채널 2×2 입력
    r = np.array([[1., 2.], [3., 4.]])
    g = np.array([[5., 6.], [7., 8.]])
    b = np.array([[2., 1.], [4., 3.]])
    input_vol = np.stack([r, g, b], axis=0)   # (3, 2, 2)

    # 채널별 2×2 Kernel
    kr = np.array([[ 1.,  0.], [ 0., -1.]])
    kg = np.array([[ 0.,  1.], [-1.,  0.]])
    kb = np.array([[ 1.,  1.], [-1., -1.]])
    kernels = np.stack([kr, kg, kb], axis=0)  # (3, 2, 2)

    bias = 5.0

    # 채널별 부분합 검증
    r_conv = conv2d(r, kr, bias=0.0)   # 기대값: -3
    g_conv = conv2d(g, kg, bias=0.0)   # 기대값: -1
    b_conv = conv2d(b, kb, bias=0.0)   # 기대값: -4

    check("R 채널 Conv (= -3)", r_conv, np.array([[-3.]]))
    check("G 채널 Conv (= -1)", g_conv, np.array([[-1.]]))
    check("B 채널 Conv (= -4)", b_conv, np.array([[-4.]]))

    # 채널 합산 + Bias
    total = conv2d_multichannel(input_vol, kernels, bias=bias)
    check("채널 합산 + Bias=5 (= -3)", total, np.array([[-3.]]))

    # ReLU
    out = relu(total)
    check("ReLU 후 (= 0)", out, np.array([[0.]]))

    print(f"  R_conv={r_conv.flat[0]:.1f}, G_conv={g_conv.flat[0]:.1f},"
          f" B_conv={b_conv.flat[0]:.1f}, +Bias={bias} → {total.flat[0]:.1f}"
          f" → ReLU → {out.flat[0]:.1f}")


# ──────────────────────────────────────────────────────────────────────────────
# 7.10  통합 손계산 검증
# ──────────────────────────────────────────────────────────────────────────────

def verify_7_8():
    print("\n[7.8 통합 손계산 검증 — 5×5 입력]")

    inp = np.array([[0,1,2,1,0],
                    [1,3,5,3,1],
                    [2,5,8,5,2],
                    [1,3,5,3,1],
                    [0,1,2,1,0]], dtype=np.float64)

    ker = np.array([[ 0,-1, 0],
                    [-1, 5,-1],
                    [ 0,-1, 0]], dtype=np.float64)
    bias = 2.0

    # Step 1: Convolution
    conv_out = conv2d(inp, ker, bias=bias, stride=1, padding=0)
    print_matrix("Conv + Bias 출력 (3×3)", conv_out)

    # Step 2: ReLU
    relu_out = relu(conv_out)
    print_matrix("ReLU 후 (3×3)", relu_out)

    # 손계산 기대값 검증 (일부)
    # (0,0): 0×0+1×(-1)+2×0+1×(-1)+3×5+5×(-1)+2×0+5×(-1)+8×0 + 2
    #      = 0-1+0-1+15-5+0-5+0 + 2 = 5
    expected_00 = 5.0
    check("출력 (0,0) 손계산 일치", conv_out[:1, :1], np.array([[expected_00]]))

    # Max Pooling (3×3 → 불가, 2×2로 부분 검증)
    if conv_out.shape[0] >= 2:
        pool_out = max_pool2d(relu_out, pool=2, stride=2)
        print_matrix("Max Pool 후", pool_out)
        print(f"  Pool 출력 shape: {pool_out.shape}")


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  CNN NPU 가속기 교재 — Ch07. 2D Convolution 손계산 검증")
    print("=" * 60)

    verify_7_1()
    verify_7_2()
    verify_7_3()
    verify_7_5()
    verify_7_6()
    verify_7_7()
    verify_7_8_multichannel()
    verify_7_8()

    print("\n" + "=" * 60)
    print("  MNIST 기준 모델 Feature Map 크기 추적")
    print("=" * 60)
    stages = [
        ("입력",                    1, 28, 28),
        ("Conv(3×3, 8ch, P=0, S=1)", 8, 26, 26),
        ("ReLU",                    8, 26, 26),
        ("MaxPool(2×2, S=2)",        8, 13, 13),
    ]
    for name, ch, h, w in stages:
        print(f"  {name:<32s}: ({ch:2d}, {h:3d}, {w:3d})")
    print(f"  {'Flatten':<32s}: {8*13*13}  (= 8×13×13)")
    print(f"  {'FC 출력':<32s}: 10")

    print("\n" + "=" * 60)
    print("  Ch07 손계산 검증 완료")
    print("=" * 60)
