#!/usr/bin/env python3
"""
sobel_golden_gen.py
Sobel Edge Detection Golden Reference 생성 도구
1권 Chapter 24 -- 3x3 영상 필터 설계

기능:
  1. 8×8 수직선 패턴의 Sobel X/Y/Edge 계산
  2. Testbench용 Golden Reference .hex 파일 출력
  3. 여러 커널(Blur, Gaussian, Sharpen, Sobel)의 결과 비교

실행:
  python sobel_golden_gen.py                  -- 콘솔 출력
  python sobel_golden_gen.py --hex            -- .hex 파일 생성
  python sobel_golden_gen.py --pattern ramp   -- Ramp 패턴 사용

의존성:
  numpy, scipy (pip install numpy scipy)
  numpy/scipy 없을 시 순수 Python 구현으로 폴백
"""

import argparse
import sys
import os
from typing import List, Tuple


# ============================================================
# 순수 Python 3×3 컨볼루션 (numpy 없을 시 사용)
# ============================================================

def convolve2d_py(img: List[List[int]], kernel: List[List[float]],
                  pad_val: int = 0) -> List[List[float]]:
    """Zero Padding 3×3 컨볼루션 (순수 Python)"""
    H = len(img)
    W = len(img[0])
    result = [[0.0] * W for _ in range(H)]
    for r in range(H):
        for c in range(W):
            acc = 0.0
            for kr in range(3):
                for kc in range(3):
                    ir = r + kr - 1
                    ic = c + kc - 1
                    if 0 <= ir < H and 0 <= ic < W:
                        acc += img[ir][ic] * kernel[kr][kc]
                    else:
                        acc += pad_val * kernel[kr][kc]
            result[r][c] = acc
    return result


def clip_u8(val: float) -> int:
    return max(0, min(255, int(val)))


# ============================================================
# 커널 정의
# ============================================================

KERNEL_SOBEL_X = [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
KERNEL_SOBEL_Y = [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]
KERNEL_BLUR    = [[1/9]*3 for _ in range(3)]     # 1/9 근사
KERNEL_BLUR_1_8 = [[1/8]*3 for _ in range(3)]   # 1/8 근사 (HW 구현)
KERNEL_GAUSSIAN = [[1/16, 2/16, 1/16],
                   [2/16, 4/16, 2/16],
                   [1/16, 2/16, 1/16]]
KERNEL_SHARPEN = [[0, -1, 0], [-1, 5, -1], [0, -1, 0]]


# ============================================================
# 테스트 패턴 생성
# ============================================================

def make_pattern_vline(H: int = 8, W: int = 8) -> List[List[int]]:
    """좌반부 0, 우반부 128인 수직선 패턴"""
    img = [[0] * W for _ in range(H)]
    for r in range(H):
        for c in range(W):
            if c >= W // 2:
                img[r][c] = 128
    return img


def make_pattern_ramp(H: int = 8, W: int = 8) -> List[List[int]]:
    """행/열에 따라 증가하는 Ramp 패턴"""
    img = [[0] * W for _ in range(H)]
    for r in range(H):
        for c in range(W):
            img[r][c] = ((r * W + c) * 255 // (H * W - 1)) % 256
    return img


def make_pattern_checkerboard(H: int = 8, W: int = 8) -> List[List[int]]:
    """체스보드 패턴 (0/255 교대)"""
    img = [[0] * W for _ in range(H)]
    for r in range(H):
        for c in range(W):
            img[r][c] = 255 if (r + c) % 2 == 0 else 0
    return img


# ============================================================
# Sobel Edge Detection 계산
# ============================================================

def compute_sobel(img: List[List[int]]) -> Tuple[
        List[List[int]], List[List[int]], List[List[int]]]:
    """
    Sobel X, Sobel Y, Edge Magnitude 계산
    반환: (sobel_x_abs, sobel_y_abs, edge_mag)
    에지 크기: L1 근사 = |Gx| + |Gy|, Saturation Clipping 적용
    """
    gx_raw = convolve2d_py(img, KERNEL_SOBEL_X)
    gy_raw = convolve2d_py(img, KERNEL_SOBEL_Y)

    H = len(img)
    W = len(img[0])

    sx = [[0] * W for _ in range(H)]
    sy = [[0] * W for _ in range(H)]
    em = [[0] * W for _ in range(H)]

    for r in range(H):
        for c in range(W):
            agx = min(abs(int(gx_raw[r][c])), 255)
            agy = min(abs(int(gy_raw[r][c])), 255)
            sx[r][c] = agx
            sy[r][c] = agy
            em[r][c] = clip_u8(agx + agy)

    return sx, sy, em


def compute_blur(img: List[List[int]], use_1_8: bool = True) -> List[List[int]]:
    """Blur (1/8 근사 또는 1/9 정확)"""
    kern = KERNEL_BLUR_1_8 if use_1_8 else KERNEL_BLUR
    raw = convolve2d_py(img, kern)
    H, W = len(img), len(img[0])
    return [[clip_u8(raw[r][c]) for c in range(W)] for r in range(H)]


def compute_gaussian(img: List[List[int]]) -> List[List[int]]:
    """Gaussian Blur (1/16)"""
    raw = convolve2d_py(img, KERNEL_GAUSSIAN)
    H, W = len(img), len(img[0])
    return [[clip_u8(raw[r][c]) for c in range(W)] for r in range(H)]


def compute_sharpen(img: List[List[int]]) -> List[List[int]]:
    """Sharpen ([0 -1 0; -1 5 -1; 0 -1 0])"""
    raw = convolve2d_py(img, KERNEL_SHARPEN)
    H, W = len(img), len(img[0])
    return [[clip_u8(raw[r][c]) for c in range(W)] for r in range(H)]


# ============================================================
# 출력 함수
# ============================================================

def print_matrix(name: str, mat: List[List[int]]) -> None:
    print(f"\n{name}:")
    print("-" * (len(mat[0]) * 5 + 2))
    for row in mat:
        print("  " + "".join(f"{v:4d}" for v in row))


def write_hex(filename: str, mat: List[List[int]]) -> None:
    H = len(mat)
    W = len(mat[0])
    with open(filename, "w", encoding="ascii") as f:
        for r in range(H):
            for c in range(W):
                f.write(f"{mat[r][c]:02x}\n")
    print(f"  → {filename}  ({H}x{W} = {H*W} 픽셀)")


# ============================================================
# 메인
# ============================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sobel Filter Golden Reference 생성 (Chapter 24)"
    )
    parser.add_argument("--pattern", choices=["vline", "ramp", "chess"],
                        default="vline", help="테스트 패턴 (기본: vline)")
    parser.add_argument("--width",   type=int, default=8)
    parser.add_argument("--height",  type=int, default=8)
    parser.add_argument("--hex",     action="store_true",
                        help=".hex 파일 출력 (Testbench $readmemh 용)")
    args = parser.parse_args()

    # 패턴 생성
    W, H = args.width, args.height
    if args.pattern == "vline":
        img = make_pattern_vline(H, W)
        pat_name = "수직선 패턴 (좌=0, 우=128)"
    elif args.pattern == "ramp":
        img = make_pattern_ramp(H, W)
        pat_name = "Ramp 패턴"
    else:
        img = make_pattern_checkerboard(H, W)
        pat_name = "체스보드 패턴"

    print(f"{'=' * 60}")
    print(f"Sobel Filter Golden Reference: {pat_name} ({H}x{W})")
    print(f"{'=' * 60}")

    print_matrix("입력 이미지", img)

    # 각 필터 계산
    sx, sy, em = compute_sobel(img)
    blur_r  = compute_blur(img, use_1_8=True)
    gauss_r = compute_gaussian(img)
    sharp_r = compute_sharpen(img)

    print_matrix("Sobel X   (절댓값, Saturation)", sx)
    print_matrix("Sobel Y   (절댓값, Saturation)", sy)
    print_matrix("Edge Mag  (|Gx|+|Gy|, Saturation)", em)
    print_matrix("Blur      (1/8 근사)", blur_r)
    print_matrix("Gaussian  (1/16)", gauss_r)
    print_matrix("Sharpen   ([0,-1,0;-1,5,-1;0,-1,0])", sharp_r)

    # .hex 파일 출력
    if args.hex:
        print(f"\n{'=' * 40}")
        print("Golden Reference .hex 파일 생성:")
        write_hex(f"golden_sobel_x_{H}x{W}.hex",    sx)
        write_hex(f"golden_sobel_y_{H}x{W}.hex",    sy)
        write_hex(f"golden_edge_mag_{H}x{W}.hex",   em)
        write_hex(f"golden_blur_{H}x{W}.hex",       blur_r)
        write_hex(f"golden_gaussian_{H}x{W}.hex",   gauss_r)
        write_hex(f"golden_sharpen_{H}x{W}.hex",    sharp_r)

        # 입력 패턴도 저장
        write_hex(f"input_pattern_{H}x{W}.hex", img)

    # 수직선 패턴 분석
    if args.pattern == "vline":
        print(f"\n{'=' * 60}")
        print("수직선 경계 분석 (col=W/2-1 ~ W/2+1):")
        mid = W // 2
        for r in range(H):
            vals = [em[r][c] for c in range(max(0, mid-2), min(W, mid+2))]
            print(f"  Row{r}, col{mid-2}~{mid+1}: {vals}")

    print(f"\n{'=' * 60}")
    print("Testbench에서 사용 방법:")
    print("  logic [7:0] golden_edge [0:N-1];")
    print(f"  initial $readmemh(\"golden_edge_mag_{H}x{W}.hex\", golden_edge);")
    print("  // recv_and_check에서:")
    print("  exp_edge = golden_edge[row * W + col];")
    print("  actual   = m_tdata[7:0];")
    print("  if (|actual - exp_edge| > 2) $error(...);")


if __name__ == "__main__":
    main()
