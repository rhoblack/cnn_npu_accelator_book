#!/usr/bin/env python3
"""
conv_core_golden.py
3×3 Convolution Core Python Golden Model — 2권 Chapter 23

기능:
  1. 무작위 8×8 INT8 Feature Map 생성 (또는 사용자 지정)
  2. 무작위 3×3 INT8 Weight 생성
  3. 무작위 INT32 Bias 생성
  4. Python으로 3×3 Convolution 계산 (경계 2행 2열 제외 → 6×6 출력)
  5. SHIFT_BITS 우측 시프트 후 INT8 Saturation
  6. 입력/기대출력 파일 생성 (Testbench File I/O용)
  7. RTL 출력 파일(rtl_output.txt)과 비교하여 Pass/Fail 출력

사용법:
  # Golden 파일 생성
  python conv_core_golden.py --generate

  # RTL 시뮬레이션 결과와 비교
  python conv_core_golden.py --compare --rtl rtl_output.txt

  # 두 작업 동시 실행
  python conv_core_golden.py --generate --compare --rtl rtl_output.txt

출력 파일:
  input_pixels.txt    : 이미지 픽셀 (8×8 = 64개, 십진수 정수)
  weights.txt         : 가중치 (9개, 십진수 정수)
  bias.txt            : Bias (1개, 십진수 정수)
  expected_output.txt : 기대 출력 (6×6 = 36개, 십진수 정수)
"""

import argparse
import numpy as np
import os
import sys


# =============================================================================
# 설정 상수
# =============================================================================
IMG_H      = 8          # 입력 이미지 높이
IMG_W      = 8          # 입력 이미지 폭
KERNEL_H   = 3          # 커널 크기 (높이)
KERNEL_W   = 3          # 커널 크기 (폭)
SHIFT_BITS = 8          # Re-quantization 시프트량 (RTL SHIFT_BITS와 일치해야 함)
RANDOM_SEED = 42        # 재현 가능성을 위한 시드

# 출력 크기 (zero padding 없는 경우)
OUT_H = IMG_H - KERNEL_H + 1   # = 6
OUT_W = IMG_W - KERNEL_W + 1   # = 6


# =============================================================================
# 유틸리티 함수
# =============================================================================
def clip_int8(value: int) -> int:
    """INT32 값을 INT8 범위 [-128, +127]로 Saturation."""
    return max(-128, min(127, value))


def arithmetic_right_shift(value: int, shift: int, bit_width: int = 32) -> int:
    """부호 있는 정수의 산술 우측 시프트 (RTL >>> 연산과 동일)."""
    # Python의 >> 연산자는 이미 산술 우측 시프트를 수행함
    # 단, 32비트 제한을 명시적으로 적용
    mask = (1 << bit_width) - 1
    if value & (1 << (bit_width - 1)):
        # 음수: 부호 비트 1이면 상위 비트 1로 채움
        value = value | ~mask  # 32비트 표현
    result = value >> shift
    return result


def conv2d_int8_golden(
    feature_map: np.ndarray,
    kernel: np.ndarray,
    bias: int,
    shift_bits: int
) -> np.ndarray:
    """
    3×3 Convolution Golden 계산.

    Args:
        feature_map: (H, W) INT8 ndarray
        kernel: (3, 3) INT8 ndarray
        bias: INT32 스칼라
        shift_bits: Re-quantization 우측 시프트량

    Returns:
        output: (H-2, W-2) INT8 ndarray (경계 제외)
    """
    H, W = feature_map.shape
    out_h = H - 2
    out_w = W - 2
    output = np.zeros((out_h, out_w), dtype=np.int8)

    for r in range(out_h):
        for c in range(out_w):
            # 3×3 윈도우 추출 (행 r에서 r+2, 열 c에서 c+2)
            window = feature_map[r:r+3, c:c+3].astype(np.int32)
            kern   = kernel.astype(np.int32)

            # 9개 곱셈 합산 (INT32)
            mac_sum = int(np.sum(window * kern))

            # Bias 덧셈
            mac_bias = mac_sum + bias

            # Re-quantization: 산술 우측 시프트
            shifted = arithmetic_right_shift(mac_bias, shift_bits)

            # INT8 Saturation
            output[r, c] = clip_int8(shifted)

    return output


def generate_test_vectors(output_dir: str = ".") -> dict:
    """
    무작위 테스트 벡터 생성 및 파일 저장.

    Returns:
        dict: {
            'pixels': ndarray,
            'kernel': ndarray,
            'bias': int,
            'expected': ndarray
        }
    """
    rng = np.random.default_rng(RANDOM_SEED)

    # 8×8 INT8 Feature Map 생성
    pixels = rng.integers(-128, 128, size=(IMG_H, IMG_W), dtype=np.int8)

    # 3×3 INT8 Weight 생성 (작은 값으로 오버플로 위험 감소)
    kernel = rng.integers(-16, 16, size=(KERNEL_H, KERNEL_W), dtype=np.int8)

    # INT32 Bias 생성 (작은 값)
    bias = int(rng.integers(-256, 256))

    # Golden 출력 계산
    expected = conv2d_int8_golden(pixels, kernel, bias, SHIFT_BITS)

    # -------------------------------------------------------------------------
    # 파일 저장
    # -------------------------------------------------------------------------
    os.makedirs(output_dir, exist_ok=True)

    # input_pixels.txt
    pixels_path = os.path.join(output_dir, "input_pixels.txt")
    with open(pixels_path, "w") as f:
        for val in pixels.flatten():
            f.write(f"{int(val)}\n")
    print(f"[Golden] Saved: {pixels_path} ({IMG_H*IMG_W} pixels)")

    # weights.txt (행 우선 순서: [0,0],[0,1],[0,2],[1,0],...,[2,2])
    weights_path = os.path.join(output_dir, "weights.txt")
    with open(weights_path, "w") as f:
        for val in kernel.flatten():
            f.write(f"{int(val)}\n")
    print(f"[Golden] Saved: {weights_path} (9 weights)")

    # bias.txt
    bias_path = os.path.join(output_dir, "bias.txt")
    with open(bias_path, "w") as f:
        f.write(f"{bias}\n")
    print(f"[Golden] Saved: {bias_path} (bias={bias})")

    # expected_output.txt
    expected_path = os.path.join(output_dir, "expected_output.txt")
    with open(expected_path, "w") as f:
        for val in expected.flatten():
            f.write(f"{int(val)}\n")
    print(f"[Golden] Saved: {expected_path} ({OUT_H*OUT_W} expected outputs)")

    # -------------------------------------------------------------------------
    # 디버그 출력
    # -------------------------------------------------------------------------
    print("\n[Golden] Feature Map (8×8):")
    print(pixels)
    print(f"\n[Golden] Kernel (3×3):")
    print(kernel)
    print(f"\n[Golden] Bias: {bias}")
    print(f"\n[Golden] Expected Output (6×6):")
    print(expected)

    return {
        "pixels":   pixels,
        "kernel":   kernel,
        "bias":     bias,
        "expected": expected,
    }


def compare_with_rtl(expected: np.ndarray, rtl_file: str) -> bool:
    """
    RTL 시뮬레이션 출력 파일과 Golden 기대값 비교.

    Args:
        expected: Golden 기대값 ndarray (OUT_H × OUT_W)
        rtl_file: RTL 출력 파일 경로 (각 줄: 십진수 정수)

    Returns:
        bool: 모두 일치하면 True
    """
    if not os.path.exists(rtl_file):
        print(f"[Compare] ERROR: RTL output file not found: {rtl_file}")
        return False

    with open(rtl_file, "r") as f:
        lines = [l.strip() for l in f if l.strip()]

    rtl_values = []
    for line in lines:
        try:
            rtl_values.append(int(line))
        except ValueError:
            print(f"[Compare] WARNING: Non-numeric line skipped: '{line}'")

    expected_flat = expected.flatten().tolist()
    n_exp = len(expected_flat)
    n_rtl = len(rtl_values)

    print(f"\n[Compare] Expected outputs: {n_exp}, RTL outputs: {n_rtl}")

    if n_rtl != n_exp:
        print(f"[Compare] [FAIL] Output count mismatch: expected {n_exp}, got {n_rtl}")
        return False

    fail_list = []
    for i, (exp, got) in enumerate(zip(expected_flat, rtl_values)):
        if exp != got:
            fail_list.append((i, exp, got))

    if not fail_list:
        print(f"[Compare] [PASS] All {n_exp} outputs match the RTL simulation.")
        return True
    else:
        print(f"[Compare] [FAIL] {len(fail_list)} mismatches:")
        for idx, exp, got in fail_list[:10]:  # 최대 10개 출력
            r_pos = idx // OUT_W
            c_pos = idx  % OUT_W
            print(f"  pixel[{idx}] (row={r_pos}, col={c_pos}): "
                  f"expected={exp}, got={got}")
        if len(fail_list) > 10:
            print(f"  ... and {len(fail_list)-10} more failures")
        return False


def print_mac_trace(pixels: np.ndarray, kernel: np.ndarray,
                    bias: int, row: int = 0, col: int = 0):
    """
    특정 위치 (row, col)에서의 MAC 연산 상세 trace 출력.
    디버깅 목적.
    """
    print(f"\n[Trace] MAC at output position (row={row}, col={col}):")
    window = pixels[row:row+3, col:col+3].astype(np.int32)
    kern   = kernel.astype(np.int32)

    total = 0
    for r in range(3):
        for c in range(3):
            i = r * 3 + c
            prod = int(window[r, c]) * int(kern[r, c])
            print(f"  win[{i}]={int(window[r,c]):4d} * wt[{i}]={int(kern[r,c]):4d} "
                  f"= {prod:6d}")
            total += prod

    print(f"  MAC sum     = {total}")
    print(f"  + bias({bias}) = {total + bias}")
    shifted = arithmetic_right_shift(total + bias, SHIFT_BITS)
    print(f"  >>> {SHIFT_BITS}      = {shifted}")
    saturated = clip_int8(shifted)
    print(f"  Saturate    = {saturated}")
    print(f"  Expected[0] = {saturated}")


# =============================================================================
# 메인
# =============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="conv_core_3x3 Python Golden Model"
    )
    parser.add_argument("--generate", action="store_true",
                        help="테스트 벡터 파일 생성")
    parser.add_argument("--compare", action="store_true",
                        help="RTL 출력과 비교")
    parser.add_argument("--rtl", default="rtl_output.txt",
                        help="RTL 출력 파일 경로 (기본: rtl_output.txt)")
    parser.add_argument("--outdir", default=".",
                        help="출력 파일 저장 디렉터리 (기본: 현재 디렉터리)")
    parser.add_argument("--trace", action="store_true",
                        help="첫 번째 출력 픽셀의 MAC 연산 상세 trace 출력")
    args = parser.parse_args()

    if not args.generate and not args.compare:
        # 기본 동작: 생성 + trace
        args.generate = True
        args.trace = True

    result = None

    if args.generate:
        print("=" * 60)
        print("[Golden] Generating test vectors...")
        print("=" * 60)
        result = generate_test_vectors(output_dir=args.outdir)
        if args.trace and result:
            print_mac_trace(result["pixels"], result["kernel"],
                            result["bias"], row=0, col=0)

    if args.compare:
        print("\n" + "=" * 60)
        print("[Compare] Comparing with RTL output...")
        print("=" * 60)

        if result is None:
            # generate 없이 compare만 실행 시: expected 파일에서 로드
            expected_path = os.path.join(args.outdir, "expected_output.txt")
            if not os.path.exists(expected_path):
                print(f"[Compare] ERROR: {expected_path} not found. "
                      f"Run --generate first.")
                sys.exit(1)
            with open(expected_path, "r") as f:
                vals = [int(l.strip()) for l in f if l.strip()]
            expected_arr = np.array(vals, dtype=np.int8).reshape(OUT_H, OUT_W)
        else:
            expected_arr = result["expected"]

        rtl_path = os.path.join(args.outdir, args.rtl)
        success = compare_with_rtl(expected_arr, rtl_path)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

# =============================================================================
# End of conv_core_golden.py
# =============================================================================
