"""
cnn_basics.py
CNN NPU 가속기 교재 — 2권 Ch06. CNN 기초

CNN 기초 개념 numpy 예제 코드
- 이미지 데이터 구조 (HWC/CHW)
- Pixel, Channel, Feature Map
- Kernel/Filter
- Convolution Layer (단순 구현)
- ReLU, Max Pooling
- MNIST CNN 추론 흐름 시뮬레이션

실행: python cnn_basics.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                 '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))

import numpy as np
try:
    from fixed_point_utils import rtl_round, saturate, saturate_array
except ImportError:
    # Ch05 유틸리티가 없을 경우 로컬 정의
    def rtl_round(x):
        return int(np.floor(x + 0.5))
    def saturate(x, bit_width=8, signed=True):
        lo = -(1 << (bit_width-1)) if signed else 0
        hi =  (1 << (bit_width-1))-1 if signed else (1 << bit_width)-1
        return max(lo, min(hi, x))
    def saturate_array(arr, bit_width=8, signed=True):
        lo = -(1 << (bit_width-1)) if signed else 0
        hi =  (1 << (bit_width-1))-1 if signed else (1 << bit_width)-1
        return np.clip(arr, lo, hi)


# ──────────────────────────────────────────────────────────────────────────────
# 6.1  이미지 데이터 구조
# ──────────────────────────────────────────────────────────────────────────────

def demo_image_layout():
    """HWC / CHW 레이아웃 비교 데모"""
    print("\n[6.1 이미지 데이터 구조]")

    # HWC (H=4, W=4, C=3)
    hwc = np.zeros((4, 4, 3), dtype=np.uint8)
    hwc[0, 0, 0] = 255   # R 채널 (0,0) 픽셀
    hwc[0, 0, 1] = 128   # G 채널 (0,0) 픽셀

    # CHW (C=3, H=4, W=4)
    chw = np.transpose(hwc, (2, 0, 1))  # HWC → CHW 변환

    print(f"  HWC shape : {hwc.shape}   (H=4, W=4, C=3)")
    print(f"  CHW shape : {chw.shape}   (C=3, H=4, W=4)")
    print(f"  HWC[0,0,:] (픽셀(0,0) RGB) = {hwc[0, 0, :]}")
    print(f"  CHW[:,0,0] (채널별 픽셀(0,0)) = {chw[:, 0, 0]}")

    # MNIST 입력 형태
    mnist = np.zeros((1, 28, 28), dtype=np.uint8)
    print(f"  MNIST CHW shape : {mnist.shape}  (C=1, H=28, W=28)")


# ──────────────────────────────────────────────────────────────────────────────
# 6.2  Pixel 비트 표현
# ──────────────────────────────────────────────────────────────────────────────

def demo_pixel_types():
    """픽셀 타입 및 INT8 변환 데모"""
    print("\n[6.2 Pixel 타입]")

    uint8_val  = np.uint8(200)
    int8_val   = np.int8(100)
    float_val  = np.float32(0.784)   # 200/255 ≈ 0.784

    print(f"  uint8  : {uint8_val}   (range 0~255)")
    print(f"  int8   : {int8_val}    (range -128~127)")
    print(f"  float32: {float_val:.4f}  (normalized 0~1)")

    # float → INT8 변환
    scale = 127.0
    int8_from_float = np.int8(saturate(rtl_round(float(float_val) * scale), 8))
    print(f"  float→INT8: {float_val:.4f} × {scale} → {int8_from_float}")


# ──────────────────────────────────────────────────────────────────────────────
# 6.5  Kernel / Filter
# ──────────────────────────────────────────────────────────────────────────────

def demo_kernel():
    """Kernel 형태 및 Sobel 예시"""
    print("\n[6.5 Kernel / Filter]")

    # Sobel 수평 에지 검출
    sobel_x = np.array([[-1,  0,  1],
                         [-2,  0,  2],
                         [-1,  0,  1]], dtype=np.float32)

    # MNIST Conv Weight 랜덤 초기화
    np.random.seed(42)
    conv_weight = np.random.randn(8, 1, 3, 3).astype(np.float32) * 0.1
    conv_bias   = np.zeros(8, dtype=np.float32)

    print(f"  Sobel-X kernel (3×3):")
    for row in sobel_x:
        print(f"    {row}")
    print(f"  Conv weight shape: {conv_weight.shape}")  # (8,1,3,3)
    print(f"  Conv bias   shape: {conv_bias.shape}")    # (8,)
    print(f"  총 Weight 수: {conv_weight.size}")        # 72


# ──────────────────────────────────────────────────────────────────────────────
# 6.6  Convolution (단순 numpy 구현, float)
# ──────────────────────────────────────────────────────────────────────────────

def conv2d_naive(input_map: np.ndarray,
                 weight:    np.ndarray,
                 bias:      np.ndarray,
                 stride:    int = 1,
                 padding:   int = 0) -> np.ndarray:
    """
    단순 2D Convolution (float, Multi-channel, Multi-filter).

    Parameters
    ----------
    input_map : (C_in, H_in, W_in)
    weight    : (C_out, C_in, K_h, K_w)
    bias      : (C_out,)
    stride    : int
    padding   : int

    Returns
    -------
    np.ndarray  (C_out, H_out, W_out)
    """
    C_in, H_in, W_in = input_map.shape
    C_out, _, K_h, K_w = weight.shape

    # Zero Padding
    if padding > 0:
        padded = np.pad(input_map,
                        ((0, 0), (padding, padding), (padding, padding)),
                        mode='constant', constant_values=0)
    else:
        padded = input_map

    H_out = (H_in + 2*padding - K_h) // stride + 1
    W_out = (W_in + 2*padding - K_w) // stride + 1

    output = np.zeros((C_out, H_out, W_out), dtype=np.float32)

    for c_out in range(C_out):
        for h in range(H_out):
            for w in range(W_out):
                h0 = h * stride
                w0 = w * stride
                region = padded[:, h0:h0+K_h, w0:w0+K_w]  # (C_in, K_h, K_w)
                output[c_out, h, w] = np.sum(region * weight[c_out]) + bias[c_out]

    return output


def demo_convolution():
    """3×3 Convolution 데모 (5×5 입력)"""
    print("\n[6.6 Convolution Layer]")

    # 5×5 Grayscale 입력 (순서 값으로 채움)
    x = np.arange(1, 26, dtype=np.float32).reshape(1, 5, 5)
    # Sobel-X Kernel
    w = np.array([[-1, 0, 1],
                  [-2, 0, 2],
                  [-1, 0, 1]], dtype=np.float32).reshape(1, 1, 3, 3)
    b = np.array([0.0])

    out = conv2d_naive(x, w, b, stride=1, padding=0)
    print(f"  입력 shape : {x.shape}")
    print(f"  Weight shape: {w.shape}")
    print(f"  출력 shape : {out.shape}")
    print(f"  출력 [0] (위치(0,0)~(2,2)):")
    print(out[0])


# ──────────────────────────────────────────────────────────────────────────────
# 6.7  ReLU
# ──────────────────────────────────────────────────────────────────────────────

def relu(x: np.ndarray) -> np.ndarray:
    """ReLU: max(0, x)"""
    return np.maximum(0, x)


def demo_relu():
    print("\n[6.7 ReLU]")
    x = np.array([-5, -1, 0, 3, 7], dtype=np.int32)
    y = relu(x)
    print(f"  입력: {x}")
    print(f"  ReLU: {y}")
    # INT8 ReLU 예시
    x8 = np.array([-128, -64, 0, 64, 127], dtype=np.int8)
    y8 = relu(x8.astype(np.int32)).astype(np.int8)
    print(f"  INT8 입력: {x8}")
    print(f"  INT8 ReLU: {y8}")


# ──────────────────────────────────────────────────────────────────────────────
# 6.8  Max Pooling
# ──────────────────────────────────────────────────────────────────────────────

def max_pool2d(x: np.ndarray, pool_size: int = 2, stride: int = 2) -> np.ndarray:
    """
    2D Max Pooling.

    Parameters
    ----------
    x         : (C, H, W)
    pool_size : int
    stride    : int

    Returns
    -------
    np.ndarray  (C, H_out, W_out)
    """
    C, H, W = x.shape
    H_out = (H - pool_size) // stride + 1
    W_out = (W - pool_size) // stride + 1
    out = np.zeros((C, H_out, W_out), dtype=x.dtype)
    for c in range(C):
        for i in range(H_out):
            for j in range(W_out):
                hs = i * stride
                ws = j * stride
                out[c, i, j] = np.max(x[c, hs:hs+pool_size, ws:ws+pool_size])
    return out


def demo_max_pooling():
    print("\n[6.8 Max Pooling]")
    x = np.array([[[ 1,  3,  2,  4],
                   [ 5,  7,  6,  8],
                   [ 1,  2,  3,  4],
                   [ 5,  6,  1,  2]]], dtype=np.int32)
    y = max_pool2d(x, pool_size=2, stride=2)
    print(f"  입력 shape : {x.shape}")
    print(f"  출력 shape : {y.shape}")
    print(f"  출력:")
    print(y[0])


# ──────────────────────────────────────────────────────────────────────────────
# 6.9  MNIST CNN 추론 흐름 시뮬레이션 (float 버전)
# ──────────────────────────────────────────────────────────────────────────────

def mnist_cnn_inference_float(input_image: np.ndarray,
                               conv_weight: np.ndarray,
                               conv_bias:   np.ndarray) -> np.ndarray:
    """
    MNIST CNN 추론 (float 버전, PL 담당 부분만).

    Parameters
    ----------
    input_image : (1, 28, 28) float32, 정규화된 입력
    conv_weight : (8, 1, 3, 3) float32
    conv_bias   : (8,) float32

    Returns
    -------
    np.ndarray  (8, 13, 13) float32 — Pooling 출력
    """
    # Step 1: Convolution
    conv_out = conv2d_naive(input_image, conv_weight, conv_bias,
                             stride=1, padding=0)  # (8, 26, 26)

    # Step 2: ReLU
    relu_out = relu(conv_out)                        # (8, 26, 26)

    # Step 3: Max Pooling 2×2
    pool_out = max_pool2d(relu_out, pool_size=2, stride=2)  # (8, 13, 13)

    return pool_out


def demo_mnist_inference():
    print("\n[6.9 MNIST CNN 추론 흐름 시뮬레이션]")

    np.random.seed(0)
    # 랜덤 입력 (0~1 범위 float)
    input_img   = np.random.rand(1, 28, 28).astype(np.float32)
    conv_weight = np.random.randn(8, 1, 3, 3).astype(np.float32) * 0.1
    conv_bias   = np.zeros(8, dtype=np.float32)

    pool_out = mnist_cnn_inference_float(input_img, conv_weight, conv_bias)

    print(f"  입력    : {input_img.shape}")
    print(f"  Conv 후 : (8, 26, 26)")
    print(f"  ReLU 후 : (8, 26, 26)")
    print(f"  Pool 후 : {pool_out.shape}")
    print(f"  출력 min/max: {pool_out.min():.4f} / {pool_out.max():.4f}")
    print(f"  출력 양수 비율: {(pool_out > 0).mean()*100:.1f}%")


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  CNN NPU 가속기 교재 — Ch06. CNN 기초")
    print("=" * 60)

    demo_image_layout()
    demo_pixel_types()
    demo_kernel()
    demo_convolution()
    demo_relu()
    demo_max_pooling()
    demo_mnist_inference()

    print("\n" + "=" * 60)
    print("  Ch06 데모 완료")
    print("=" * 60)
