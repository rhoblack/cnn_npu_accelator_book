#!/usr/bin/env python3
"""
conv_layer_golden.py
Conv Layer Python Golden Model

교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
섹션: 26.7 Multi-channel 검증, 26.8 Multiple Filter 검증

역할:
  INT8 Multi-channel + Multiple Filter 합성곱을 Python으로 정확히 구현하여
  RTL 시뮬레이션 결과와 비교할 기준값을 생성한다.

  RTL과의 비트 단위 일치를 위해 다음 동작을 RTL과 완전히 동일하게 구현:
  1. INT8 × INT8 → INT32 누산 (각 채널 Partial Sum)
  2. 채널 누산 후 INT16 Bias 가산
  3. ReLU (음수 → 0)
  4. Saturation Clipping (-128 ~ +127 → INT8)

사용법:
  python conv_layer_golden.py --scenario 1   # C_in=1, C_out=1
  python conv_layer_golden.py --scenario 2   # C_in=3, C_out=1
  python conv_layer_golden.py --scenario 3   # C_in=1, C_out=4
  python conv_layer_golden.py --scenario 4   # C_in=8, C_out=8
  python conv_layer_golden.py --custom C_IN 2 C_OUT 4 H 14 W 14 K 3
  python conv_layer_golden.py --compare output.hex golden.hex
"""

import argparse
import numpy as np
import struct
import os
import sys


# =============================================================================
# 핵심 함수: INT8 Multi-channel Conv Layer
# =============================================================================

def conv2d_int8(X: np.ndarray, W: np.ndarray, B: np.ndarray,
                stride: int = 1, pad: int = 1) -> np.ndarray:
    """
    INT8 Multi-channel 2D Convolution.

    Args:
        X: 입력 Feature Map, shape (C_in, H, W), dtype int8
        W: 필터, shape (C_out, C_in, K, K), dtype int8
        B: Bias, shape (C_out,), dtype int16
        stride: Stride (기본 1)
        pad: Zero Padding 크기 (기본 1)

    Returns:
        Y: 출력 Feature Map, shape (C_out, H_out, W_out), dtype int8
           ReLU + Saturation(-128~+127) 적용 후

    RTL 대응:
        - INT32 Partial Sum 누산 (psum_bram: 32비트)
        - Bias 가산 후 ReLU + Clipping
        - 최종 INT8 출력
    """
    assert X.dtype == np.int8,  f"X dtype must be int8, got {X.dtype}"
    assert W.dtype == np.int8,  f"W dtype must be int8, got {W.dtype}"
    assert B.dtype == np.int16, f"B dtype must be int16, got {B.dtype}"

    C_in, H, W_size = X.shape
    C_out, _, K, _ = W.shape
    assert W.shape == (C_out, C_in, K, K), \
        f"W shape mismatch: expected ({C_out},{C_in},{K},{K}), got {W.shape}"
    assert B.shape == (C_out,), \
        f"B shape mismatch: expected ({C_out},), got {B.shape}"

    H_out = (H + 2 * pad - K) // stride + 1
    W_out = (W_size + 2 * pad - K) // stride + 1

    # Zero Padding
    X_pad = np.pad(X, ((0, 0), (pad, pad), (pad, pad)),
                   mode='constant', constant_values=0)

    # Partial Sum 누산 (INT32)
    psum = np.zeros((C_out, H_out, W_out), dtype=np.int32)

    for k in range(C_out):
        for c in range(C_in):
            for h in range(H_out):
                for w in range(W_out):
                    window = X_pad[c,
                                   h * stride : h * stride + K,
                                   w * stride : w * stride + K]
                    # INT8 × INT8 → INT32 누산
                    partial = np.sum(
                        window.astype(np.int32) * W[k, c].astype(np.int32)
                    )
                    psum[k, h, w] += partial

        # Bias 가산 (INT32 + INT16 → INT32)
        psum[k] += int(B[k])

    # ReLU + Saturation → INT8
    psum = np.clip(psum, -128, 127)
    psum[psum < 0] = 0   # ReLU

    return psum.astype(np.int8)


def conv2d_int8_no_relu(X: np.ndarray, W: np.ndarray, B: np.ndarray,
                         stride: int = 1, pad: int = 1) -> np.ndarray:
    """ReLU 없이 Saturation만 적용한 버전 (디버깅용)."""
    assert X.dtype == np.int8
    assert W.dtype == np.int8
    assert B.dtype == np.int16

    C_in, H, W_size = X.shape
    C_out, _, K, _ = W.shape

    H_out = (H + 2 * pad - K) // stride + 1
    W_out = (W_size + 2 * pad - K) // stride + 1

    X_pad = np.pad(X, ((0, 0), (pad, pad), (pad, pad)), mode='constant')
    psum = np.zeros((C_out, H_out, W_out), dtype=np.int32)

    for k in range(C_out):
        for c in range(C_in):
            for h in range(H_out):
                for w in range(W_out):
                    window = X_pad[c,
                                   h * stride : h * stride + K,
                                   w * stride : w * stride + K]
                    psum[k, h, w] += int(np.sum(
                        window.astype(np.int32) * W[k, c].astype(np.int32)
                    ))
        psum[k] += int(B[k])

    return np.clip(psum, -128, 127).astype(np.int8)


# =============================================================================
# 시나리오 설정 함수들
# =============================================================================

def scenario1():
    """C_in=1, C_out=1, H=8, W=8, K=3 — Identity 필터"""
    C_in, C_out, H, W, K = 1, 1, 8, 8, 3
    rng = np.random.default_rng(42)
    X = rng.integers(-64, 64, size=(C_in, H, W), dtype=np.int8)
    # Identity 필터 (중앙만 1)
    wt = np.zeros((C_out, C_in, K, K), dtype=np.int8)
    wt[0, 0, 1, 1] = 1
    B = np.zeros(C_out, dtype=np.int16)
    print(f"[S1] C_in={C_in}, C_out={C_out}, H={H}, W={W}, K={K}")
    print(f"     필터: Identity (중앙=1)")
    return X, wt, B, 1, 1


def scenario2():
    """C_in=3, C_out=1, H=8, W=8, K=3 — RGB 합산 필터"""
    C_in, C_out, H, W, K = 3, 1, 8, 8, 3
    rng = np.random.default_rng(42)
    X = rng.integers(-64, 64, size=(C_in, H, W), dtype=np.int8)
    # 3채널 모두 Averaging 근사 필터
    wt = np.ones((C_out, C_in, K, K), dtype=np.int8)
    B = np.zeros(C_out, dtype=np.int16)
    print(f"[S2] C_in={C_in}, C_out={C_out}, H={H}, W={W}, K={K}")
    print(f"     필터: All-ones (채널 누산 검증)")
    return X, wt, B, 1, 1


def scenario3():
    """C_in=1, C_out=4, H=8, W=8, K=3 — 다중 출력 채널"""
    C_in, C_out, H, W, K = 1, 4, 8, 8, 3
    rng = np.random.default_rng(42)
    X = rng.integers(-32, 32, size=(C_in, H, W), dtype=np.int8)
    wt = np.zeros((C_out, C_in, K, K), dtype=np.int8)
    # 각 출력 채널마다 다른 패턴
    wt[0, 0, 0, 0] = 1   # 좌상단
    wt[1, 0, 1, 1] = 1   # 중앙
    wt[2, 0, 2, 2] = 1   # 우하단
    wt[3, 0, :, :] = 1   # 전체 합산
    B = np.array([0, 0, 0, 10], dtype=np.int16)
    print(f"[S3] C_in={C_in}, C_out={C_out}, H={H}, W={W}, K={K}")
    print(f"     필터: 4가지 다른 패턴 (출력 채널 독립성 검증)")
    return X, wt, B, 1, 1


def scenario4():
    """C_in=8, C_out=8, H=14, W=14, K=3 — MNIST 두 번째 레이어 수준"""
    C_in, C_out, H, W, K = 8, 8, 14, 14, 3
    rng = np.random.default_rng(42)
    X  = rng.integers(-32, 32, size=(C_in, H, W),      dtype=np.int8)
    wt = rng.integers(-16, 16, size=(C_out, C_in, K, K), dtype=np.int8)
    B  = rng.integers(-64, 64, size=(C_out,),           dtype=np.int16)
    print(f"[S4] C_in={C_in}, C_out={C_out}, H={H}, W={W}, K={K}")
    print(f"     필터: 랜덤 (전체 동작 검증)")
    return X, wt, B, 1, 1


# =============================================================================
# 파일 저장 / 로드 함수
# =============================================================================

def save_hex(arr: np.ndarray, filename: str, bits: int = 8):
    """numpy 배열을 HEX 파일로 저장 ($readmemh 포맷)."""
    flat = arr.flatten()
    with open(filename, 'w') as f:
        for val in flat:
            if bits == 8:
                f.write(f"{int(val) & 0xFF:02x}\n")
            elif bits == 16:
                f.write(f"{int(val) & 0xFFFF:04x}\n")
            elif bits == 32:
                f.write(f"{int(val) & 0xFFFFFFFF:08x}\n")
    print(f"  저장: {filename} ({len(flat)} entries, {bits}비트)")


def load_hex(filename: str, count: int, bits: int = 8) -> np.ndarray:
    """HEX 파일을 numpy 배열로 로드."""
    vals = []
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('//'):
                vals.append(int(line, 16))
    arr = np.array(vals[:count], dtype=np.int32)
    if bits == 8:
        # 부호 확장
        arr = np.where(arr > 127, arr - 256, arr).astype(np.int8)
    return arr


def compare_hex(rtl_file: str, golden_file: str, count: int) -> bool:
    """RTL 출력과 Golden 출력을 비교한다."""
    rtl    = load_hex(rtl_file,    count, bits=8)
    golden = load_hex(golden_file, count, bits=8)
    mismatch = np.where(rtl != golden)[0]
    if len(mismatch) == 0:
        print(f"[PASS] 모든 {count}개 픽셀 일치")
        return True
    else:
        print(f"[FAIL] {len(mismatch)}개 불일치:")
        for idx in mismatch[:10]:
            print(f"  idx={idx}: RTL={rtl[idx]}, Golden={golden[idx]}")
        return False


# =============================================================================
# 부분합 overflow 분석
# =============================================================================

def analyze_overflow(X: np.ndarray, W: np.ndarray, B: np.ndarray,
                     stride: int = 1, pad: int = 1):
    """
    Partial Sum의 최대/최소값을 분석하여 비트폭 충분 여부를 확인.
    교재 섹션 26.2.2 대응.
    """
    C_in, H, W_size = X.shape
    C_out, _, K, _ = W.shape
    H_out = (H + 2 * pad - K) // stride + 1
    W_out = (W_size + 2 * pad - K) // stride + 1
    X_pad = np.pad(X, ((0, 0), (pad, pad), (pad, pad)), mode='constant')

    max_psum = 0
    min_psum = 0
    for k in range(C_out):
        acc = np.zeros((H_out, W_out), dtype=np.int64)  # int64로 정확히 계산
        for c in range(C_in):
            for h in range(H_out):
                for w in range(W_out):
                    window = X_pad[c,
                                   h*stride:h*stride+K,
                                   w*stride:w*stride+K]
                    acc[h, w] += int(np.sum(
                        window.astype(np.int64) * W[k,c].astype(np.int64)
                    ))
        acc += int(B[k])
        max_psum = max(max_psum, int(acc.max()))
        min_psum = min(min_psum, int(acc.min()))

    bits_needed = max(
        (max_psum + 1).bit_length() + 1,
        (abs(min_psum) + 1).bit_length() + 1
    ) if (max_psum != 0 or min_psum != 0) else 1

    print(f"\n[Overflow 분석]")
    print(f"  Partial Sum 최대: {max_psum:+d}  ({max_psum.bit_length()+1} 비트 필요)")
    print(f"  Partial Sum 최소: {min_psum:+d}  ({abs(min_psum).bit_length()+1} 비트 필요)")
    print(f"  실제 필요 비트폭: {bits_needed} 비트")
    print(f"  INT32 범위: {-2**31} ~ {2**31-1} → {'충분' if bits_needed <= 32 else '부족!'}")


# =============================================================================
# 메인
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Conv Layer INT8 Python Golden Model (2권 Ch26)"
    )
    parser.add_argument('--scenario', type=int, choices=[1, 2, 3, 4],
                        default=1, help='검증 시나리오 번호 (1~4)')
    parser.add_argument('--no-relu', action='store_true',
                        help='ReLU를 적용하지 않음 (Saturation만)')
    parser.add_argument('--analyze', action='store_true',
                        help='Partial Sum Overflow 분석 출력')
    parser.add_argument('--compare', nargs=2, metavar=('RTL_HEX', 'GOLDEN_HEX'),
                        help='RTL과 Golden HEX 파일 비교')
    parser.add_argument('--outdir', default='.', help='출력 파일 저장 디렉터리')
    args = parser.parse_args()

    # 비교 모드
    if args.compare:
        rtl_hex, golden_hex = args.compare
        # count는 golden 파일 줄 수로 추정
        with open(golden_hex) as f:
            count = sum(1 for l in f if l.strip() and not l.startswith('//'))
        result = compare_hex(rtl_hex, golden_hex, count)
        sys.exit(0 if result else 1)

    os.makedirs(args.outdir, exist_ok=True)

    # 시나리오 선택
    scenarios = {1: scenario1, 2: scenario2, 3: scenario3, 4: scenario4}
    X, W, B, stride, pad = scenarios[args.scenario]()

    print(f"\n입력 Feature Map: shape={X.shape}, dtype={X.dtype}")
    print(f"Weight:           shape={W.shape}, dtype={W.dtype}")
    print(f"Bias:             shape={B.shape}, dtype={B.dtype}")
    print(f"stride={stride}, pad={pad}")

    # Overflow 분석
    if args.analyze:
        analyze_overflow(X, W, B, stride, pad)

    # Golden 계산
    if args.no_relu:
        Y = conv2d_int8_no_relu(X, W, B, stride, pad)
        print(f"\n[결과] ReLU 미적용, Saturation만 적용")
    else:
        Y = conv2d_int8(X, W, B, stride, pad)
        print(f"\n[결과] ReLU + Saturation 적용")

    print(f"출력 Feature Map: shape={Y.shape}, dtype={Y.dtype}")
    print(f"출력 통계: min={Y.min()}, max={Y.max()}, "
          f"nonzero={np.count_nonzero(Y)}/{Y.size}")

    # HEX 파일 저장
    prefix = os.path.join(args.outdir, f"scenario{args.scenario}")
    save_hex(X.astype(np.int8), f"{prefix}_fmap.hex",    bits=8)
    save_hex(W.astype(np.int8), f"{prefix}_weights.hex", bits=8)
    save_hex(B,                 f"{prefix}_bias.hex",    bits=16)
    save_hex(Y.astype(np.int8), f"{prefix}_golden.hex",  bits=8)

    # 결과 미리보기 (첫 번째 출력 채널, 첫 8행)
    print(f"\n출력 Feature Map Y[0] 미리보기 (첫 행):")
    print(Y[0, 0, :8])

    if Y.shape[0] > 1:
        print(f"출력 Feature Map Y[1] 미리보기 (첫 행):")
        print(Y[1, 0, :8])

    print(f"\n파일 저장 위치: {args.outdir}")


if __name__ == '__main__':
    main()
