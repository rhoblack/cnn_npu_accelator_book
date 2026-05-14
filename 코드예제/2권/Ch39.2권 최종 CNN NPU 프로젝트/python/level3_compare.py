#!/usr/bin/env python3
"""
level3_compare.py
Level 3: FPGA UART 출력 수신 + Python Golden Model과 자동 비교
의존성: numpy, pyserial
설치: pip install pyserial numpy
"""

import numpy as np
import serial
import time
import sys
import os
import argparse

# =============================================================================
# 설정
# =============================================================================
UART_PORT    = 'COM3'       # Windows: COMx, Linux: /dev/ttyUSBx
UART_BAUD    = 115200
RECV_TIMEOUT = 30           # 수신 타임아웃 (초)

IMG_H        = 28
IMG_W        = 28
NUM_CHANNELS = 1
NUM_FILTERS  = 8
POOL_OUT_H   = 14           # MaxPool 후 (same padding 기준)
POOL_OUT_W   = 14
SCALE_SHIFT  = 8

OUTPUT_SIZE  = POOL_OUT_H * POOL_OUT_W * NUM_FILTERS  # 1568 bytes

# =============================================================================
# UART 수신 (FPGA에서 Conv 출력 바이너리 데이터 수신)
# =============================================================================
def recv_fpga_output(port=UART_PORT, baud=UART_BAUD, size=OUTPUT_SIZE):
    """FPGA UART에서 바이너리 출력 데이터 수신"""
    print(f"[UART] Connecting to {port} @ {baud}...")
    try:
        ser = serial.Serial(port, baud, timeout=RECV_TIMEOUT)
    except serial.SerialException as e:
        print(f"[ERROR] Cannot open serial port: {e}")
        return None

    print(f"[UART] Waiting for FPGA output ({size} bytes)...")
    raw = ser.read(size)
    ser.close()

    if len(raw) < size:
        print(f"[WARNING] Received {len(raw)} bytes, expected {size}")
        return None

    # INT8 변환 (부호 있는 바이트)
    data = np.frombuffer(raw, dtype=np.int8)
    print(f"[UART] Received {len(data)} bytes. range=[{data.min()}, {data.max()}]")
    return data.reshape(POOL_OUT_H, POOL_OUT_W, NUM_FILTERS)

# =============================================================================
# Python Golden Model (level1_verify.py에서 가져옴)
# =============================================================================
def conv2d_golden(input_fm, weights, biases, padding='same'):
    H, W, C = input_fm.shape
    F, _, kH, kW = weights.shape
    pad  = 1 if padding == 'same' else 0
    outH = H if padding == 'same' else H - kH + 1
    outW = W if padding == 'same' else W - kW + 1

    padded = np.pad(input_fm, ((pad, pad), (pad, pad), (0, 0)),
                    mode='constant', constant_values=0) if pad > 0 else input_fm.copy()

    output = np.zeros((outH, outW, F), dtype=np.int32)
    for f in range(F):
        for y in range(outH):
            for x in range(outW):
                acc = np.int32(biases[f])
                for c in range(C):
                    for ky in range(kH):
                        for kx in range(kW):
                            acc += np.int32(padded[y+ky, x+kx, c]) * np.int32(weights[f,c,ky,kx])
                output[y, x, f] = acc
    return output

def requantize(acc, shift=SCALE_SHIFT):
    return np.clip(acc >> shift, -128, 127).astype(np.int8)

def relu(x):
    return np.maximum(0, x).astype(x.dtype)

def maxpool2d(x, ps=2):
    H, W, F = x.shape
    out = np.zeros((H//ps, W//ps, F), dtype=x.dtype)
    for f in range(F):
        for y in range(H//ps):
            for xi in range(W//ps):
                out[y, xi, f] = np.max(x[y*ps:y*ps+ps, xi*ps:xi*ps+ps, f])
    return out

# =============================================================================
# 비교 분석
# =============================================================================
def compare_conv_output(golden_flat, fpga_flat):
    """픽셀 단위 비교 및 통계"""
    total   = golden_flat.size
    diff    = np.abs(golden_flat.astype(np.int32) - fpga_flat.astype(np.int32))
    exact   = int(np.sum(diff == 0))
    lsb1    = int(np.sum(diff == 1))
    error   = int(np.sum(diff > 1))

    print("\n=== Level 3: Conv 출력 비교 결과 ===")
    print(f"  Total:        {total} pixels")
    print(f"  Exact match:  {exact:5d}  ({exact/total*100:6.2f}%)")
    print(f"  ±1 LSB:       {lsb1:5d}  ({lsb1/total*100:6.2f}%)")
    print(f"  Error(>1LSB): {error:5d}  ({error/total*100:6.2f}%)")

    match_rate = (exact + lsb1) / total * 100
    print(f"\n  Match rate (bit-exact + ±1 LSB): {match_rate:.2f}%")

    if error == 0:
        print("  [PASS] Level 3: Conv output matches Golden Model!")
    elif match_rate >= 99.9:
        print(f"  [WARN] {error} errors found but match rate >= 99.9% — acceptable")
    else:
        print(f"  [FAIL] Match rate {match_rate:.2f}% < 99.9% threshold")

    # 오류 위치 상세 출력 (최대 10개)
    if error > 0:
        err_idx = np.where(diff.flatten() > 1)[0]
        print(f"\n  First {min(10, error)} error locations:")
        for idx in err_idx[:10]:
            f_idx  = idx % NUM_FILTERS
            xy_idx = idx // NUM_FILTERS
            y_idx  = xy_idx // POOL_OUT_W
            x_idx  = xy_idx % POOL_OUT_W
            print(f"    [{y_idx:2d},{x_idx:2d},f{f_idx}] golden={golden_flat[idx]:4d} "
                  f"fpga={fpga_flat[idx]:4d} diff={diff.flatten()[idx]}")

    return match_rate

# =============================================================================
# 테스트 이미지 파일에서 로드
# =============================================================================
def load_test_vector(input_file, weight_file, bias_file):
    """저장된 테스트 벡터 파일 로드 (.mem 형식 또는 .npy 형식)"""
    if input_file.endswith('.npy'):
        input_fm = np.load(input_file)
        weights  = np.load(weight_file)
        biases   = np.load(bias_file)
    else:
        # .mem 파일 (hex)
        input_flat = []
        with open(input_file) as f:
            for line in f:
                v = int(line.strip(), 16)
                input_flat.append(v if v <= 127 else v - 256)
        input_fm = np.array(input_flat, dtype=np.int8).reshape(IMG_H, IMG_W, NUM_CHANNELS)

        weight_flat = []
        with open(weight_file) as f:
            for line in f:
                v = int(line.strip(), 16)
                weight_flat.append(v if v <= 127 else v - 256)
        weights = np.array(weight_flat, dtype=np.int8).reshape(
                  NUM_FILTERS, NUM_CHANNELS, 3, 3)

        bias_flat = []
        with open(bias_file) as f:
            for line in f:
                v = int(line.strip(), 16)
                bias_flat.append(v if v <= 0x7FFFFFFF else v - 0x100000000)
        biases = np.array(bias_flat, dtype=np.int32)

    return input_fm, weights, biases

# =============================================================================
# 메인
# =============================================================================
def main():
    parser = argparse.ArgumentParser(description='Level 3: FPGA vs Golden Model 비교')
    parser.add_argument('--port',   default=UART_PORT,    help='UART 포트 (예: COM3)')
    parser.add_argument('--input',  default='sim_files/input_fm.mem',  help='입력 .mem 파일')
    parser.add_argument('--weight', default='sim_files/weight.mem',    help='가중치 .mem 파일')
    parser.add_argument('--bias',   default='sim_files/bias.mem',      help='바이어스 .mem 파일')
    parser.add_argument('--no-uart', action='store_true',
                        help='UART 없이 expected_out.mem 파일로 비교')
    args = parser.parse_args()

    print("=== Level 3: FPGA 출력 검증 ===\n")

    # Golden Model 계산
    print("[GOLDEN] 테스트 벡터 로드 중...")
    input_fm, weights, biases = load_test_vector(args.input, args.weight, args.bias)

    print("[GOLDEN] Convolution 계산 중...")
    conv_out = conv2d_golden(input_fm, weights, biases, padding='same')
    reqant   = requantize(conv_out, SCALE_SHIFT)
    relu_out = relu(reqant)
    pool_out = maxpool2d(relu_out)

    golden_flat = pool_out.flatten()
    print(f"[GOLDEN] Done. Shape: {pool_out.shape}  Size: {golden_flat.size} pixels")

    # FPGA 출력 수신 또는 파일 로드
    if args.no_uart:
        rtl_file = 'sim_files/expected_out.mem'
        print(f"\n[INFO] --no-uart mode: loading from {rtl_file}")
        fpga_flat = []
        with open(rtl_file) as f:
            for line in f:
                v = int(line.strip(), 16)
                fpga_flat.append(v if v <= 127 else v - 256)
        fpga_flat = np.array(fpga_flat, dtype=np.int8)
    else:
        fpga_out = recv_fpga_output(port=args.port)
        if fpga_out is None:
            print("[ERROR] FPGA 출력 수신 실패.")
            sys.exit(1)
        fpga_flat = fpga_out.flatten()

    # 비교
    match_rate = compare_conv_output(golden_flat, fpga_flat)

    # 결과 저장
    np.save('level3_golden_output.npy', golden_flat)
    if not args.no_uart:
        np.save('level3_fpga_output.npy', fpga_flat)

    print(f"\n[DONE] Level 3 검증 완료. Match rate: {match_rate:.2f}%")
    sys.exit(0 if match_rate >= 99.9 else 1)

if __name__ == "__main__":
    main()
