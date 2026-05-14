# int8_model.py — INT8 RTL-exact CNN Golden Model
# Chapter 28 - Python Golden Model 작성
# 2권 SystemVerilog CNN NPU 가속기 설계

import numpy as np

INT32_MAX =  2**31 - 1   #  2,147,483,647
INT32_MIN = -(2**31)     # -2,147,483,648
INT8_MAX  =  127
INT8_MIN  = -128


def clamp_int32(x):
    """
    INT32 범위로 클램프.
    Python int는 무한 정밀도이므로 명시적 클램프 필수.
    """
    return int(np.clip(int(x), INT32_MIN, INT32_MAX))


def clamp_int8(x):
    """INT8 범위로 클램프."""
    return int(np.clip(int(x), INT8_MIN, INT8_MAX))


def requantize(acc_int32, shift_bits):
    """
    INT32 누산 결과를 INT8로 Re-quantization.
    RTL의 Arithmetic Right Shift(>>) 방식 = Truncation(버림) 사용.

    Parameters
    ----------
    acc_int32  : int, INT32 누산값
    shift_bits : int, 오른쪽 시프트 비트 수

    Returns
    -------
    int, INT8 범위의 결과값
    """
    # Python의 >> 는 Arithmetic Right Shift (음수도 올바르게 처리)
    shifted = int(acc_int32) >> shift_bits
    return clamp_int8(shifted)


def conv2d_int8(input_fmap, weight_int8, bias_int32, shift_bits,
                padding=1, stride=1):
    """
    INT8 입력, INT8 Weight, INT32 Bias를 사용하는 RTL-exact Convolution.

    Parameters
    ----------
    input_fmap  : np.ndarray (C_in, H, W), dtype=np.int8
    weight_int8 : np.ndarray (C_out, C_in, kH, kW), dtype=np.int8
    bias_int32  : np.ndarray (C_out,), dtype=np.int32
    shift_bits  : int, Re-quantization 시프트 비트 수
    padding     : int
    stride      : int

    Returns
    -------
    conv_int32  : np.ndarray (C_out, H_out, W_out), dtype=np.int32
                  Conv 누산 결과 (ReLU/Re-quant 전, INT32)
    output_int8 : np.ndarray (C_out, H_out, W_out), dtype=np.int8
                  Re-quantization 후 INT8 결과
    """
    C_in, H, W = input_fmap.shape
    C_out, _, kH, kW = weight_int8.shape
    H_out = (H + 2 * padding - kH) // stride + 1
    W_out = (W + 2 * padding - kW) // stride + 1

    # Zero Padding (INT8 입력, Zero Point=0이므로 0으로 패딩)
    if padding > 0:
        pad_input = np.pad(
            input_fmap,
            ((0, 0), (padding, padding), (padding, padding)),
            mode='constant',
            constant_values=0
        ).astype(np.int32)
    else:
        pad_input = input_fmap.astype(np.int32)

    # 출력 배열 (int64 사용 → 누산 중 오버플로 방지, 최종 int32 클램프)
    conv_int32  = np.zeros((C_out, H_out, W_out), dtype=np.int64)
    output_int8 = np.zeros((C_out, H_out, W_out), dtype=np.int8)

    for co in range(C_out):
        for h in range(H_out):
            for w in range(W_out):
                # Bias 선초기화 (INT32)
                acc = int(bias_int32[co])
                h_start = h * stride
                w_start = w * stride
                for ci in range(C_in):
                    for kh in range(kH):
                        for kw in range(kW):
                            px = int(pad_input[ci, h_start + kh, w_start + kw])
                            wt = int(weight_int8[co, ci, kh, kw])
                            acc += px * wt   # INT8×INT8 → INT16, 누산 → INT32
                # INT32 범위 클램프 (RTL Overflow 처리 모방)
                acc = clamp_int32(acc)
                conv_int32[co, h, w] = acc
                # Re-quantization: INT32 → INT8
                output_int8[co, h, w] = requantize(acc, shift_bits)

    return conv_int32.astype(np.int32), output_int8


def relu_int8(x_int8):
    """
    INT8 ReLU: max(0, x)
    RTL과 동일한 비트 단위 동작.
    음수는 0, 양수는 그대로 통과.
    """
    return np.maximum(0, x_int8).astype(np.int8)


def max_pool2d_int8(x_int8, pool_h=2, pool_w=2, stride=2):
    """
    INT8 2×2 Max Pooling.
    INT8 Signed 비교 사용 (numpy int8의 max는 signed 최댓값 선택).

    Parameters
    ----------
    x_int8 : np.ndarray (C, H, W), dtype=np.int8
    pool_h : int
    pool_w : int
    stride : int

    Returns
    -------
    output : np.ndarray (C, H//stride, W//stride), dtype=np.int8
    """
    C, H, W = x_int8.shape
    H_out = H // stride
    W_out = W // stride
    output = np.zeros((C, H_out, W_out), dtype=np.int8)

    for c in range(C):
        for h in range(H_out):
            for w in range(W_out):
                window = x_int8[c,
                                h * stride : h * stride + pool_h,
                                w * stride : w * stride + pool_w]
                # int8 dtype 유지하여 signed 비교
                output[c, h, w] = np.max(window)

    return output


def cnn_int8_inference(input_int8, weight_int8, bias_int32, shift_bits,
                        padding=1, stride=1):
    """
    완전한 INT8 추론 파이프라인: Conv → ReLU → MaxPool

    Parameters
    ----------
    input_int8  : np.ndarray (C_in, H, W), dtype=np.int8
    weight_int8 : np.ndarray (C_out, C_in, kH, kW), dtype=np.int8
    bias_int32  : np.ndarray (C_out,), dtype=np.int32
    shift_bits  : int
    padding     : int
    stride      : int

    Returns
    -------
    conv_int32 : (C_out, H_out, W_out) np.int32  Conv 누산 결과 (ReLU 전)
    relu_out   : (C_out, H_out, W_out) np.int8   ReLU 출력
    pool_out   : (C_out, H_out//2, W_out//2) np.int8  MaxPool 출력
    """
    conv_int32, conv_int8_out = conv2d_int8(
        input_int8, weight_int8, bias_int32, shift_bits, padding, stride
    )
    relu_out = relu_int8(conv_int8_out)
    pool_out = max_pool2d_int8(relu_out)

    return conv_int32, relu_out, pool_out


def quantize_weight_per_channel(weight_float):
    """
    Float32 Weight를 채널별 Symmetric INT8 Quantization으로 변환.

    Parameters
    ----------
    weight_float : np.ndarray (C_out, C_in, kH, kW), dtype=np.float32

    Returns
    -------
    weight_int8 : np.ndarray (C_out, C_in, kH, kW), dtype=np.int8
    scale       : np.ndarray (C_out,), dtype=np.float32
    """
    C_out = weight_float.shape[0]
    scale = np.zeros(C_out, dtype=np.float32)
    weight_int8 = np.zeros_like(weight_float, dtype=np.int8)

    for co in range(C_out):
        w = weight_float[co]
        max_abs = max(abs(float(w.max())), abs(float(w.min())))
        if max_abs < 1e-8:
            scale[co] = 1.0
        else:
            scale[co] = max_abs / 127.0
        quantized = np.round(w / scale[co]).astype(np.int32)
        weight_int8[co] = np.clip(quantized, -128, 127).astype(np.int8)

    return weight_int8, scale


def quantize_bias(bias_float, scale_input, scale_weight):
    """
    Float32 Bias를 INT32로 양자화.

    Parameters
    ----------
    bias_float   : np.ndarray (C_out,), dtype=np.float32
    scale_input  : float, 입력 양자화 스케일
    scale_weight : np.ndarray (C_out,), dtype=np.float32

    Returns
    -------
    bias_int32 : np.ndarray (C_out,), dtype=np.int32
    """
    bias_scale = scale_input * scale_weight  # (C_out,)
    bias_int32 = np.round(bias_float / bias_scale).astype(np.int32)
    bias_int32 = np.clip(bias_int32, INT32_MIN, INT32_MAX).astype(np.int32)
    return bias_int32


# ============================================================
# 동작 확인 (직접 실행 시)
# ============================================================
if __name__ == "__main__":
    np.random.seed(0)

    # 28×28 Grayscale 입력 (INT8)
    input_fmap = np.random.randint(-128, 128, (1, 28, 28), dtype=np.int8)
    weight     = np.random.randint(-64, 64, (8, 1, 3, 3), dtype=np.int8)
    bias       = np.zeros(8, dtype=np.int32)
    shift_bits = 7  # Scale = 1/128

    conv_out, relu_out, pool_out = cnn_int8_inference(
        input_fmap, weight, bias, shift_bits
    )

    print(f"Conv 출력 (INT32) shape : {conv_out.shape}")
    print(f"  최솟값: {conv_out.min()}, 최댓값: {conv_out.max()}")
    print(f"ReLU 출력 (INT8) shape  : {relu_out.shape}")
    print(f"  최솟값: {relu_out.min()}, 최댓값: {relu_out.max()}")
    print(f"Pool 출력 (INT8) shape  : {pool_out.shape}")
    print(f"  최솟값: {pool_out.min()}, 최댓값: {pool_out.max()}")
    print("INT8 RTL-exact Golden Model 동작 확인 완료.")
