#!/usr/bin/env python3
"""
level1_verify.py
Level 1: Python Golden Model로 .mem 파일 생성 + RTL 시뮬레이션 결과 비교
의존성: numpy, torch (선택)
"""

import numpy as np
import os
import struct

# =============================================================================
# 설정
# =============================================================================
IMG_H        = 28
IMG_W        = 28
NUM_CHANNELS = 1
NUM_FILTERS  = 8
KER_SIZE     = 3
PADDING      = 'same'   # 'valid' or 'same'
POOL_SIZE    = 2
SCALE_SHIFT  = 8        # Re-quantization shift bits (RTL과 반드시 일치)

OUTPUT_DIR   = "./sim_files"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# =============================================================================
# 난수 시드 고정 (재현성)
# =============================================================================
np.random.seed(42)

# =============================================================================
# 테스트 데이터 생성 (실제 MNIST 이미지로 교체 가능)
# =============================================================================
def generate_test_data():
    """INT8 범위 (-128~127)의 테스트 입력 생성"""
    input_fm = np.random.randint(-64, 64, (IMG_H, IMG_W, NUM_CHANNELS), dtype=np.int8)
    weights  = np.random.randint(-32, 32,
               (NUM_FILTERS, NUM_CHANNELS, KER_SIZE, KER_SIZE), dtype=np.int8)
    biases   = np.random.randint(-256, 256, NUM_FILTERS, dtype=np.int32)
    return input_fm, weights, biases

# =============================================================================
# Python Golden Model: 2D Convolution (INT8 입력, INT8 가중치, INT32 누산)
# =============================================================================
def conv2d_golden(input_fm, weights, biases, padding='same'):
    """
    입력:  input_fm  shape = (H, W, C)       INT8
           weights   shape = (F, C, kH, kW)  INT8
           biases    shape = (F,)             INT32
    출력:  output    shape = (outH, outW, F)  INT32 (re-quant 전)
    """
    H, W, C = input_fm.shape
    F, _, kH, kW = weights.shape

    pad = 1 if padding == 'same' else 0
    outH = H if padding == 'same' else H - kH + 1
    outW = W if padding == 'same' else W - kW + 1

    # Zero-padding
    if pad > 0:
        padded = np.pad(input_fm, ((pad, pad), (pad, pad), (0, 0)),
                        mode='constant', constant_values=0)
    else:
        padded = input_fm.copy()

    output = np.zeros((outH, outW, F), dtype=np.int32)

    for f in range(F):
        for y in range(outH):
            for x in range(outW):
                acc = np.int32(biases[f])
                for c in range(C):
                    for ky in range(kH):
                        for kx in range(kW):
                            pixel = np.int32(padded[y + ky, x + kx, c])
                            wval  = np.int32(weights[f, c, ky, kx])
                            acc  += pixel * wval
                output[y, x, f] = acc

    return output  # INT32

# =============================================================================
# Re-quantization: INT32 → INT8 (shift + clip)
# =============================================================================
def requantize(acc_int32, shift=SCALE_SHIFT):
    """INT32 누산값을 shift하여 INT8로 변환"""
    out = acc_int32 >> shift
    # Saturation: INT8 범위 클리핑
    out = np.clip(out, -128, 127).astype(np.int8)
    return out

# =============================================================================
# ReLU
# =============================================================================
def relu(x):
    return np.maximum(0, x).astype(x.dtype)

# =============================================================================
# MaxPooling 2×2, stride=2
# =============================================================================
def maxpool2d(x, pool_size=2):
    """
    입력:  x shape = (H, W, F)  INT8
    출력:  y shape = (H//2, W//2, F) INT8
    """
    H, W, F = x.shape
    outH = H // pool_size
    outW = W // pool_size
    out = np.zeros((outH, outW, F), dtype=x.dtype)
    for f in range(F):
        for y in range(outH):
            for x_idx in range(outW):
                patch = x[y*2:y*2+2, x_idx*2:x_idx*2+2, f]
                out[y, x_idx, f] = np.max(patch)
    return out

# =============================================================================
# .mem 파일 저장 (hex 형식, $readmemh 호환)
# =============================================================================
def save_mem_int8(data_flat, filename):
    """INT8 배열을 hex .mem 파일로 저장"""
    with open(filename, 'w') as f:
        for val in data_flat:
            # INT8 → 2자리 hex (음수는 2의 보수 표현)
            f.write(f"{val & 0xFF:02X}\n")
    print(f"  Saved: {filename}  ({len(data_flat)} entries)")

def save_mem_int32(data_flat, filename):
    """INT32 배열을 hex .mem 파일로 저장"""
    with open(filename, 'w') as f:
        for val in data_flat:
            f.write(f"{val & 0xFFFFFFFF:08X}\n")
    print(f"  Saved: {filename}  ({len(data_flat)} entries)")

# =============================================================================
# RTL 출력 파일 읽기 (Testbench가 생성한 파일)
# =============================================================================
def load_rtl_output(filename):
    """RTL Testbench가 생성한 출력 .mem 파일 읽기"""
    data = []
    try:
        with open(filename, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('//'):
                    val = int(line, 16)
                    # 2의 보수 변환 (INT8)
                    if val > 127:
                        val -= 256
                    data.append(val)
        return np.array(data, dtype=np.int8)
    except FileNotFoundError:
        print(f"  [WARNING] RTL output file not found: {filename}")
        return None

# =============================================================================
# 비교 및 보고서 출력
# =============================================================================
def compare_results(golden, rtl_out):
    """
    golden:  numpy array INT8
    rtl_out: numpy array INT8
    """
    if rtl_out is None:
        print("  [INFO] RTL output not available. Golden model only mode.")
        return

    total   = golden.size
    diff    = np.abs(golden.astype(np.int32) - rtl_out.astype(np.int32))
    exact   = np.sum(diff == 0)
    lsb1    = np.sum(diff == 1)
    error   = np.sum(diff > 1)

    print("\n=== Level 1 비교 결과 ===")
    print(f"  Total pixels:   {total}")
    print(f"  Exact match:    {exact}  ({exact/total*100:.2f}%)")
    print(f"  ±1 LSB match:   {lsb1}  ({lsb1/total*100:.2f}%)")
    print(f"  Error (>±1LSB): {error}  ({error/total*100:.2f}%)")

    if error == 0:
        print("\n  [PASS] Level 1: bit-exact or ±1 LSB pass!")
    else:
        print(f"\n  [FAIL] Error count: {error}")
        # 첫 10개 오류 위치 출력
        err_idx = np.where(diff > 1)[0]
        for i, idx in enumerate(err_idx[:10]):
            print(f"    Error @ idx[{idx}]: golden={golden.flat[idx]:4d}  "
                  f"rtl={rtl_out.flat[idx]:4d}  diff={diff.flat[idx]}")

# =============================================================================
# 메인
# =============================================================================
def main():
    print("=== Level 1: Python Golden Model ===")
    print(f"  IMG: {IMG_H}×{IMG_W}, Filters: {NUM_FILTERS}, "
          f"Padding: {PADDING}, Scale shift: {SCALE_SHIFT}")

    # 1. 테스트 데이터 생성
    input_fm, weights, biases = generate_test_data()
    print(f"\n[DATA] Input FM:  {input_fm.shape}  dtype={input_fm.dtype}")
    print(f"[DATA] Weights:   {weights.shape}   dtype={weights.dtype}")
    print(f"[DATA] Biases:    {biases.shape}    dtype={biases.dtype}")

    # 2. Conv (INT32 누산)
    conv_out_int32 = conv2d_golden(input_fm, weights, biases, padding=PADDING)
    print(f"\n[CONV] Output INT32 shape: {conv_out_int32.shape}")
    print(f"  min={conv_out_int32.min()}  max={conv_out_int32.max()}")

    # 3. Re-quantization → INT8
    conv_out_int8 = requantize(conv_out_int32, shift=SCALE_SHIFT)
    print(f"[REQUANT] INT8 range: min={conv_out_int8.min()}  max={conv_out_int8.max()}")

    # 4. ReLU
    relu_out = relu(conv_out_int8)
    print(f"[RELU] Non-zero: {np.count_nonzero(relu_out)} / {relu_out.size}")

    # 5. MaxPooling
    pool_out = maxpool2d(relu_out, pool_size=POOL_SIZE)
    print(f"[POOL] Output shape: {pool_out.shape}  total={pool_out.size}")

    # 6. .mem 파일 저장
    print("\n[SAVE] Generating .mem files...")

    # 입력 Feature Map (채널 우선 순서로 펼치기)
    input_flat = input_fm.flatten()  # H×W×C → 1D
    save_mem_int8(input_flat, os.path.join(OUTPUT_DIR, "input_fm.mem"))

    # Weight (Filter×Channel×kH×kW 순서)
    weight_flat = weights.flatten()
    save_mem_int8(weight_flat, os.path.join(OUTPUT_DIR, "weight.mem"))

    # Bias (INT32)
    save_mem_int32(biases.flatten(), os.path.join(OUTPUT_DIR, "bias.mem"))

    # 기대 출력 (MaxPool 후, outH×outW×Filter 순서로 펼치기)
    expected_flat = pool_out.flatten()
    save_mem_int8(expected_flat, os.path.join(OUTPUT_DIR, "expected_out.mem"))

    print(f"\n[INFO] All .mem files saved to: {OUTPUT_DIR}/")
    print(f"  input_fm.mem:      {len(input_flat)} entries")
    print(f"  weight.mem:        {len(weight_flat)} entries")
    print(f"  bias.mem:          {len(biases)} entries")
    print(f"  expected_out.mem:  {len(expected_flat)} entries")

    # 7. RTL 시뮬레이션 결과 비교 (시뮬레이션 후 실행)
    rtl_output_file = os.path.join(OUTPUT_DIR, "rtl_output.mem")
    rtl_out = load_rtl_output(rtl_output_file)
    compare_results(expected_flat, rtl_out)

    print("\n[DONE] Level 1 Golden Model complete.")
    print("  다음 단계: Vivado에서 tb_conv_core_top.sv 시뮬레이션 실행")

if __name__ == "__main__":
    main()
