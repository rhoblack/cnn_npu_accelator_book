# float_model.py — Floating-point CNN Golden Model
# Chapter 28 - Python Golden Model 작성
# 2권 SystemVerilog CNN NPU 가속기 설계

import numpy as np


def conv2d_float(input_fmap, weight, bias, padding=1, stride=1):
    """
    Float32 2D Convolution.

    Parameters
    ----------
    input_fmap : np.ndarray (C_in, H, W), dtype=np.float32
    weight     : np.ndarray (C_out, C_in, kH, kW), dtype=np.float32
    bias       : np.ndarray (C_out,), dtype=np.float32
    padding    : int
    stride     : int

    Returns
    -------
    output : np.ndarray (C_out, H_out, W_out), dtype=np.float32
    """
    C_in, H, W = input_fmap.shape
    C_out, _, kH, kW = weight.shape
    H_out = (H + 2 * padding - kH) // stride + 1
    W_out = (W + 2 * padding - kW) // stride + 1

    # Zero Padding 적용
    if padding > 0:
        pad_input = np.pad(input_fmap,
                           ((0, 0), (padding, padding), (padding, padding)),
                           mode='constant', constant_values=0.0)
    else:
        pad_input = input_fmap.copy()

    output = np.zeros((C_out, H_out, W_out), dtype=np.float32)

    for co in range(C_out):
        for h in range(H_out):
            for w in range(W_out):
                h_start = h * stride
                w_start = w * stride
                window = pad_input[:, h_start:h_start+kH, w_start:w_start+kW]
                output[co, h, w] = float(np.sum(window * weight[co])) + float(bias[co])

    return output


def relu_float(x):
    """Float32 ReLU: max(0, x)"""
    return np.maximum(0.0, x).astype(np.float32)


def max_pool2d_float(x, pool_h=2, pool_w=2, stride=2):
    """
    Float32 2×2 Max Pooling.

    Parameters
    ----------
    x      : np.ndarray (C, H, W), dtype=np.float32
    pool_h : int, pooling 윈도우 높이
    pool_w : int, pooling 윈도우 너비
    stride : int

    Returns
    -------
    output : np.ndarray (C, H//stride, W//stride), dtype=np.float32
    """
    C, H, W = x.shape
    H_out = H // stride
    W_out = W // stride
    output = np.zeros((C, H_out, W_out), dtype=np.float32)

    for c in range(C):
        for h in range(H_out):
            for w in range(W_out):
                window = x[c,
                           h * stride : h * stride + pool_h,
                           w * stride : w * stride + pool_w]
                output[c, h, w] = float(np.max(window))

    return output


def cnn_float_inference(input_fmap, weight, bias, padding=1, stride=1):
    """
    완전한 Float 추론 파이프라인: Conv → ReLU → MaxPool

    Parameters
    ----------
    input_fmap : (C_in, H, W), dtype=np.float32
    weight     : (C_out, C_in, kH, kW), dtype=np.float32
    bias       : (C_out,), dtype=np.float32

    Returns
    -------
    conv_out : (C_out, H_out, W_out) Conv 출력 (ReLU 전)
    relu_out : (C_out, H_out, W_out) ReLU 출력
    pool_out : (C_out, H_out//2, W_out//2) MaxPool 출력
    """
    conv_out = conv2d_float(input_fmap, weight, bias, padding, stride)
    relu_out = relu_float(conv_out)
    pool_out = max_pool2d_float(relu_out)
    return conv_out, relu_out, pool_out


# ============================================================
# 동작 확인 (직접 실행 시)
# ============================================================
if __name__ == "__main__":
    np.random.seed(0)

    # 28×28 Grayscale float 입력
    input_fmap = np.random.randn(1, 28, 28).astype(np.float32)
    weight = np.random.randn(8, 1, 3, 3).astype(np.float32) * 0.1
    bias = np.zeros(8, dtype=np.float32)

    conv_out, relu_out, pool_out = cnn_float_inference(input_fmap, weight, bias)

    print(f"Conv 출력 shape: {conv_out.shape}, 범위: [{conv_out.min():.4f}, {conv_out.max():.4f}]")
    print(f"ReLU 출력 shape: {relu_out.shape}, 범위: [{relu_out.min():.4f}, {relu_out.max():.4f}]")
    print(f"Pool 출력 shape: {pool_out.shape}, 범위: [{pool_out.min():.4f}, {pool_out.max():.4f}]")
    print("Float Golden Model 동작 확인 완료.")
