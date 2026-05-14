"""
quantize_weights.py
===================
2권 Chapter 1 - Float32 Weight → INT8 변환 스크립트

용도:
  - train_mnist_cnn.py로 학습된 mnist_cnn.pth에서 Weight를 추출한다.
  - Symmetric Quantization으로 INT8 변환한다.
  - 변환된 Weight를 numpy .npy 파일로 저장한다.
  - INT8 모델의 추론 정확도를 float32 모델과 비교 검증한다.

Symmetric Quantization 공식:
  scale_w = max(|W|) / 127
  W_int8  = round(W / scale_w).clip(-128, 127)

  scale_x = max(|X|) / 127  (activation: calibration 데이터 기반)
  X_int8  = round(X / scale_x).clip(-128, 127)

실행 방법:
  python quantize_weights.py

사전 조건:
  mnist_cnn.pth 파일이 현재 디렉토리에 있어야 한다.

출력:
  conv_weight_int8.npy   (shape: [8, 1, 3, 3], dtype: int8)
  conv_bias_int32.npy    (shape: [8],           dtype: int32)
  fc_weight_int8.npy     (shape: [10, 1352],    dtype: int8)
  fc_bias_int32.npy      (shape: [10],           dtype: int32)
  quant_params.npy       (scale factors 딕셔너리)
"""

import numpy as np
import torch
from torchvision import datasets, transforms
from torch.utils.data import DataLoader

# train_mnist_cnn.py의 MnistCNN 클래스를 가져온다.
from train_mnist_cnn import MnistCNN


# ──────────────────────────────────────────────
# Quantization 유틸리티 함수
# ──────────────────────────────────────────────

def symmetric_quantize_weight(w_float, num_bits=8):
    """
    Float32 Weight를 Symmetric INT8로 변환한다.

    Args:
        w_float (np.ndarray): float32 Weight 배열
        num_bits (int): 양자화 비트 수 (기본값 8)

    Returns:
        w_int8 (np.ndarray): int8 Weight 배열
        scale (float): Scale Factor

    참고:
        Symmetric이므로 Zero Point = 0
        범위: [-127, 127] (INT8 최솟값 -128은 사용하지 않음)
    """
    max_val = np.max(np.abs(w_float))
    if max_val == 0:
        return np.zeros_like(w_float, dtype=np.int8), 1.0

    q_max = 2 ** (num_bits - 1) - 1  # 127
    scale = max_val / q_max

    w_int = np.round(w_float / scale).clip(-q_max, q_max)
    w_int8 = w_int.astype(np.int8)
    return w_int8, scale


def symmetric_quantize_bias(bias_float, scale_x, scale_w):
    """
    Bias를 INT32로 변환한다.

    Bias는 activation scale과 weight scale의 곱으로 양자화한다.
    bias_int32 = round(bias / (scale_x * scale_w))

    Args:
        bias_float (np.ndarray): float32 Bias 배열
        scale_x (float): Activation Scale Factor
        scale_w (float): Weight Scale Factor

    Returns:
        bias_int32 (np.ndarray): int32 Bias 배열
        scale_bias (float): Bias Scale Factor
    """
    scale_bias = scale_x * scale_w
    bias_int = np.round(bias_float / scale_bias).clip(
        -(2**31), 2**31 - 1
    )
    return bias_int.astype(np.int32), scale_bias


def compute_activation_scale(model, calibration_loader, device, num_bits=8):
    """
    Calibration 데이터로 각 레이어 입력 activation의 Scale Factor를 계산한다.

    Conv Layer 입력 (=모델 입력 이미지)의 max 절댓값을 구한다.
    픽셀값이 [0, 1] 범위이므로 max = 1.0 예상.

    Args:
        model: 학습된 MnistCNN 모델
        calibration_loader: 일부 학습 데이터 DataLoader
        device: 'cpu' or 'cuda'

    Returns:
        act_scales (dict): 레이어별 activation scale 딕셔너리
    """
    model.eval()
    max_input = 0.0  # Conv 입력(=모델 입력) max

    q_max = 2 ** (num_bits - 1) - 1  # 127

    with torch.no_grad():
        for images, _ in calibration_loader:
            images = images.to(device)
            max_val = images.abs().max().item()
            if max_val > max_input:
                max_input = max_val

    scale_input = max_input / q_max

    print(f"  Conv 입력 max 절댓값: {max_input:.6f}")
    print(f"  Conv 입력 Scale Factor: {scale_input:.6f}")

    return {"conv_input": scale_input}


def dequantize(q_val, scale):
    """INT8 값을 float32로 역변환한다."""
    return q_val.astype(np.float32) * scale


def run_float_inference(model, images_float, device):
    """Float32 모델 추론을 실행하고 예측 클래스를 반환한다."""
    model.eval()
    with torch.no_grad():
        logits = model(images_float.to(device))
        preds = logits.argmax(dim=1).cpu().numpy()
    return preds


def run_int8_inference(
    x_float, conv_w_f32, conv_b_f32, fc_w_f32, fc_b_f32,
    scale_x, scale_w_conv, scale_w_fc
):
    """
    INT8 Numpy 기반 추론 (Forward Pass).

    float32 입력을 INT8로 변환 → INT8 Conv → INT32 Accumulation
    → Re-quantization → ReLU → MaxPool → Flatten → INT8 FC → Argmax

    이 함수는 RTL 설계의 Python Golden Model 역할을 한다.

    Args:
        x_float: [1, 1, 28, 28] float32 입력 이미지

    Returns:
        pred: 예측 클래스 (int)
    """
    # ── Step 1: 입력 INT8 변환 ──────────────────────────
    x_int8 = np.round(x_float / scale_x).clip(-128, 127).astype(np.int8)

    # ── Step 2: Conv Weight INT8 변환 ──────────────────
    _, scale_w_c = symmetric_quantize_weight(conv_w_f32)
    conv_w_int8 = np.round(conv_w_f32 / scale_w_c).clip(-127, 127).astype(np.int8)

    # ── Step 3: Conv Bias INT32 변환 ───────────────────
    scale_bias_c = scale_x * scale_w_c
    conv_b_int32 = np.round(conv_b_f32 / scale_bias_c).astype(np.int32)

    # ── Step 4: INT8 Convolution (Numpy 수동 구현) ──────
    # 입력: [1, 28, 28] (채널 차원 제거 후)
    # 출력: [8, 26, 26]
    H, W = 28, 28
    KH, KW = 3, 3
    OH = H - KH + 1  # 26
    OW = W - KW + 1  # 26
    num_filters = 8

    x_2d = x_int8[0, 0]  # [28, 28] int8
    out_int32 = np.zeros((num_filters, OH, OW), dtype=np.int32)

    for f in range(num_filters):
        kern = conv_w_int8[f, 0]  # [3, 3] int8
        for i in range(OH):
            for j in range(OW):
                window = x_2d[i:i+KH, j:j+KW].astype(np.int32)
                kern32 = kern.astype(np.int32)
                out_int32[f, i, j] = np.sum(window * kern32) + conv_b_int32[f]

    # ── Step 5: Re-quantization (INT32 → INT8) ─────────
    # 출력 Scale Factor를 결정한다.
    # 교육 목적으로 단순화: ReLU 이후 최댓값 기준으로 재양자화
    out_float = out_int32.astype(np.float32) * (scale_x * scale_w_c)

    # ── Step 6: ReLU ───────────────────────────────────
    out_relu = np.maximum(out_float, 0)

    # ── Step 7: MaxPool 2x2 ────────────────────────────
    PH = OH // 2  # 13
    PW = OW // 2  # 13
    out_pool = np.zeros((num_filters, PH, PW), dtype=np.float32)
    for f in range(num_filters):
        for i in range(PH):
            for j in range(PW):
                patch = out_relu[f, i*2:i*2+2, j*2:j*2+2]
                out_pool[f, i, j] = np.max(patch)

    # ── Step 8: Flatten ────────────────────────────────
    flat = out_pool.flatten()  # [1352]

    # ── Step 9: FC Layer (float로 수행) ────────────────
    fc_out = fc_w_f32 @ flat + fc_b_f32  # [10]

    # ── Step 10: Argmax ────────────────────────────────
    return int(np.argmax(fc_out))


# ──────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────

def main():
    PTH_PATH = "mnist_cnn.pth"
    device = torch.device("cpu")  # Quantization은 CPU에서 수행

    print("=" * 60)
    print("INT8 Weight Quantization 시작")
    print("=" * 60)

    # ── 1. 모델 로드 ─────────────────────────────────────
    model = MnistCNN().to(device)
    try:
        model.load_state_dict(torch.load(PTH_PATH, map_location=device))
        print(f"모델 로드 성공: {PTH_PATH}")
    except FileNotFoundError:
        print(f"오류: {PTH_PATH} 파일이 없습니다.")
        print("train_mnist_cnn.py를 먼저 실행하세요.")
        return

    # ── 2. Float32 Weight 추출 ────────────────────────────
    conv_w_f32 = model.conv.weight.detach().cpu().numpy()  # [8, 1, 3, 3]
    conv_b_f32 = model.conv.bias.detach().cpu().numpy()    # [8]
    fc_w_f32   = model.fc.weight.detach().cpu().numpy()    # [10, 1352]
    fc_b_f32   = model.fc.bias.detach().cpu().numpy()      # [10]

    print(f"\nFloat32 Weight 추출 완료:")
    print(f"  conv.weight shape: {conv_w_f32.shape}, "
          f"min={conv_w_f32.min():.4f}, max={conv_w_f32.max():.4f}")
    print(f"  conv.bias  shape: {conv_b_f32.shape}")
    print(f"  fc.weight  shape: {fc_w_f32.shape}")
    print(f"  fc.bias    shape: {fc_b_f32.shape}")

    # ── 3. Calibration ────────────────────────────────────
    print("\nCalibration 데이터로 Activation Scale 계산 중...")
    transform = transforms.Compose([transforms.ToTensor()])
    calib_dataset = datasets.MNIST(
        root="./data", train=True, download=True, transform=transform
    )
    # 1000개 샘플만 사용
    calib_loader = DataLoader(calib_dataset, batch_size=1000, shuffle=True)

    act_scales = compute_activation_scale(model, calib_loader, device)
    scale_x = act_scales["conv_input"]

    # ── 4. Weight Quantization ───────────────────────────
    print("\nWeight Quantization 수행 중...")

    # Conv Weight INT8
    conv_w_int8, scale_w_conv = symmetric_quantize_weight(conv_w_f32)
    print(f"  Conv Weight Scale: {scale_w_conv:.6f}")
    print(f"  Conv Weight INT8 범위: [{conv_w_int8.min()}, {conv_w_int8.max()}]")

    # Conv Bias INT32
    conv_b_int32, scale_b_conv = symmetric_quantize_bias(conv_b_f32, scale_x, scale_w_conv)
    print(f"  Conv Bias Scale: {scale_b_conv:.8f}")
    print(f"  Conv Bias INT32 범위: [{conv_b_int32.min()}, {conv_b_int32.max()}]")

    # FC Weight INT8
    fc_w_int8, scale_w_fc = symmetric_quantize_weight(fc_w_f32)
    print(f"  FC Weight Scale: {scale_w_fc:.6f}")
    print(f"  FC Weight INT8 범위: [{fc_w_int8.min()}, {fc_w_int8.max()}]")

    # FC Bias INT32
    fc_b_int32, scale_b_fc = symmetric_quantize_bias(fc_b_f32, scale_x, scale_w_fc)
    print(f"  FC Bias Scale: {scale_b_fc:.8f}")

    # ── 5. 파일 저장 ──────────────────────────────────────
    print("\nINT8 Weight 파일 저장 중...")
    np.save("conv_weight_int8.npy", conv_w_int8)
    np.save("conv_bias_int32.npy",  conv_b_int32)
    np.save("fc_weight_int8.npy",   fc_w_int8)
    np.save("fc_bias_int32.npy",    fc_b_int32)

    quant_params = {
        "scale_x":       scale_x,
        "scale_w_conv":  scale_w_conv,
        "scale_b_conv":  scale_b_conv,
        "scale_w_fc":    scale_w_fc,
        "scale_b_fc":    scale_b_fc,
    }
    np.save("quant_params.npy", quant_params)

    print("  저장 완료:")
    print("    conv_weight_int8.npy")
    print("    conv_bias_int32.npy")
    print("    fc_weight_int8.npy")
    print("    fc_bias_int32.npy")
    print("    quant_params.npy")

    # ── 6. 정확도 비교 검증 ───────────────────────────────
    print("\n정확도 비교 검증 (Test Set 1000개)...")
    test_dataset = datasets.MNIST(
        root="./data", train=False, download=True, transform=transform
    )
    # 검증용 1000개만 사용
    test_subset = torch.utils.data.Subset(test_dataset, range(1000))
    test_loader = DataLoader(test_subset, batch_size=1, shuffle=False)

    float_correct = 0
    int8_correct  = 0
    total = 0

    for images, labels in test_loader:
        label = labels.item()

        # Float32 추론
        float_pred = run_float_inference(model, images, device)[0]
        if float_pred == label:
            float_correct += 1

        # INT8 추론
        x_np = images.numpy()  # [1, 1, 28, 28]
        int8_pred = run_int8_inference(
            x_np, conv_w_f32, conv_b_f32, fc_w_f32, fc_b_f32,
            scale_x, scale_w_conv, scale_w_fc
        )
        if int8_pred == label:
            int8_correct += 1

        total += 1

    float_acc = float_correct / total * 100
    int8_acc  = int8_correct  / total * 100
    diff = float_acc - int8_acc

    print(f"\n  Float32 정확도: {float_acc:.2f}%")
    print(f"  INT8 정확도:   {int8_acc:.2f}%")
    print(f"  정확도 차이:   {diff:.2f}%")

    if diff <= 1.0:
        print("  [PASS] 정확도 손실이 1% 이내입니다.")
    else:
        print("  [WARN] 정확도 손실이 1%를 초과합니다. "
              "Scale Factor를 재확인하세요.")

    print("\n다음 단계: generate_weight_files.py 를 실행하여")
    print("          .mem / .h 파일을 생성하세요.")


if __name__ == "__main__":
    main()
