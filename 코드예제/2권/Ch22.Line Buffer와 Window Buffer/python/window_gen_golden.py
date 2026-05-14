"""
window_gen_golden.py
슬라이딩 윈도우 기대값 생성기 — 2권 Chapter 22

기능:
  - H×W Feature Map을 입력으로 받아
  - 3×3 슬라이딩 윈도우(PAD=0 또는 PAD=1)로 모든 윈도우를 생성
  - RTL Testbench에서 사용할 .mem 파일 출력
  - 시각적 슬라이딩 윈도우 시뮬레이션 출력

사용법:
  python window_gen_golden.py             # 기본 5×5 테스트
  python window_gen_golden.py --w 28 --h 28 --pad 1  # MNIST 크기

의존성:
  pip install numpy
"""

import numpy as np
import argparse
import os
import sys


def sliding_window_golden(feature_map: np.ndarray, pad: int = 0) -> list:
    """
    3×3 슬라이딩 윈도우를 래스터 스캔 순서로 생성합니다.

    Args:
        feature_map: H×W INT8 Feature Map (numpy array)
        pad: 0=valid mode (border 제외), 1=same mode (zero padding)

    Returns:
        windows: 유효한 3×3 윈도우 목록 [(row, col, 3×3 array), ...]
    """
    H, W = feature_map.shape
    windows = []

    if pad == 1:
        # Zero Padding 적용: (H+2)×(W+2) 배열 생성
        padded = np.pad(feature_map, pad_width=1, mode='constant', constant_values=0)
        pad_H, pad_W = padded.shape
        # 래스터 스캔: 모든 (row, col) 위치
        for row in range(H):
            for col in range(W):
                win = padded[row:row+3, col:col+3].copy()
                windows.append((row, col, win))
    else:
        # Valid mode: border 제외
        for row in range(H - 2):
            for col in range(W - 2):
                win = feature_map[row:row+3, col:col+3].copy()
                # RTL에서 출력되는 row/col은 윈도우 우하단 (현재 픽셀 위치)
                rtl_row = row + 2
                rtl_col = col + 2
                windows.append((rtl_row, rtl_col, win))

    return windows


def print_window(row: int, col: int, win: np.ndarray, prefix: str = ""):
    """3×3 윈도우를 텍스트로 출력합니다."""
    print(f"{prefix}win[{row},{col}]:")
    for r in range(3):
        row_str = " ".join(f"{int(win[r, c]):4d}" for c in range(3))
        print(f"  {prefix}  [ {row_str} ]")


def save_mem_file(data: list, filepath: str, hex_width: int = 2):
    """
    .mem 파일 저장 (Vivado $readmemh 형식)

    Args:
        data: 정수 목록
        filepath: 저장 경로
        hex_width: 16진수 자릿수 (8비트=2, 32비트=8)
    """
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
    with open(filepath, 'w') as f:
        for val in data:
            # INT8 처리: 음수는 256을 더해 unsigned 변환
            uval = int(val) & 0xFF if hex_width == 2 else int(val) & 0xFFFFFFFF
            f.write(f"{uval:0{hex_width}X}\n")
    print(f"  저장됨: {filepath} ({len(data)} entries)")


def generate_tc1(out_dir: str):
    """TC1: 5×5 Feature Map, PAD=0"""
    print("\n=== TC1: 5×5 Feature Map, PAD=0 (valid mode) ===")
    H, W = 5, 5

    # 입력: 1 ~ 25 시퀀스
    fmap = np.arange(1, 26, dtype=np.int8).reshape(H, W)
    print(f"입력 Feature Map ({H}×{W}):")
    print(fmap)

    windows = sliding_window_golden(fmap, pad=0)
    print(f"\n유효 윈도우 수: {len(windows)} (기대: {(H-2)*(W-2)})")

    for row, col, win in windows:
        print_window(row, col, win)

    # .mem 파일 저장
    pixel_flat = fmap.flatten().tolist()
    save_mem_file(pixel_flat, os.path.join(out_dir, "tc1_input.mem"))

    expect_flat = []
    for _, _, win in windows:
        for r in range(3):
            for c in range(3):
                expect_flat.append(int(win[r, c]))
    save_mem_file(expect_flat, os.path.join(out_dir, "tc1_expect.mem"))

    return windows


def generate_tc2(out_dir: str, img_w: int = 28, img_h: int = 28):
    """TC2: IMG_W×IMG_H Feature Map, PAD=1 (MNIST 기본)"""
    print(f"\n=== TC2: {img_h}×{img_w} Feature Map, PAD=1 (same mode) ===")

    # MNIST 유사 패턴: 0 ~ (H*W-1) mod 256
    pixel_data = np.array([i % 256 for i in range(img_h * img_w)], dtype=np.int8)
    fmap = pixel_data.reshape(img_h, img_w)

    windows = sliding_window_golden(fmap, pad=1)
    expected_count = img_h * img_w
    print(f"유효 윈도우 수: {len(windows)} (기대: {expected_count})")

    # 처음 3개 및 마지막 3개 출력 (전체 출력은 너무 많음)
    print("\n첫 번째 윈도우 [0,0] (좌상단, 대부분 0으로 패딩):")
    print_window(windows[0][0], windows[0][1], windows[0][2])

    print(f"\n중간 윈도우 [{img_h//2},{img_w//2}]:")
    mid_idx = (img_h // 2) * img_w + (img_w // 2)
    if mid_idx < len(windows):
        print_window(windows[mid_idx][0], windows[mid_idx][1], windows[mid_idx][2])

    print(f"\n마지막 윈도우 [{img_h-1},{img_w-1}] (우하단, 대부분 0으로 패딩):")
    print_window(windows[-1][0], windows[-1][1], windows[-1][2])

    # .mem 파일 저장
    pixel_flat = fmap.flatten().tolist()
    save_mem_file(pixel_flat, os.path.join(out_dir, "tc2_input.mem"))

    expect_flat = []
    for _, _, win in windows:
        for r in range(3):
            for c in range(3):
                expect_flat.append(int(win[r, c]))
    save_mem_file(expect_flat, os.path.join(out_dir, "tc2_expect.mem"))

    return windows


def verify_win_valid_timing(img_w: int, img_h: int, pad: int):
    """
    win_valid 최초 타이밍 계산 및 검증

    Args:
        img_w: Feature Map 폭
        img_h: Feature Map 높이
        pad: 패딩 (0=valid, 1=same)
    """
    print(f"\n=== win_valid 타이밍 분석 (W={img_w}, H={img_h}, PAD={pad}) ===")

    if pad == 0:
        first_valid_pixel = 2 * img_w + 2
        total_valid = (img_h - 2) * (img_w - 2)
    else:
        # PAD=1: pixel_valid와 동시에 win_valid (첫 클럭부터)
        # 단, 파이프라인 지연 때문에 실제로는 2*W+2 이후
        first_valid_pixel = 2 * img_w + 2  # 파이프라인 지연 포함
        total_valid = img_h * img_w

    print(f"  첫 win_valid 픽셀 번호: {first_valid_pixel}")
    print(f"  Line Buffer 채워지는 클럭: 2 × {img_w} = {2*img_w}")
    print(f"  3번째 열 도달 추가 클럭: +2")
    print(f"  총 유효 윈도우 수: {total_valid}")
    print()
    print("  RTL 조건:")
    if pad == 0:
        print(f"    win_valid = pixel_valid && (row_cnt >= 2) && (col_cnt >= 2)")
    else:
        print(f"    win_valid = pixel_valid (PAD=1: border는 0으로 마스킹)")


def compare_with_rtl(windows_golden: list, rtl_output_file: str):
    """
    Python Golden 결과와 RTL 시뮬레이션 출력 비교

    Args:
        windows_golden: Golden windows [(row, col, 3×3 array)]
        rtl_output_file: RTL 출력 파일 경로 (.mem 형식)
    """
    print(f"\n=== RTL vs Golden 비교: {rtl_output_file} ===")

    if not os.path.exists(rtl_output_file):
        print(f"  파일 없음: {rtl_output_file}")
        print("  시뮬레이션 후 RTL 출력 파일을 생성하십시오.")
        return

    with open(rtl_output_file, 'r') as f:
        rtl_data = [int(line.strip(), 16) for line in f if line.strip()]

    golden_flat = []
    for _, _, win in windows_golden:
        for r in range(3):
            for c in range(3):
                val = int(win[r, c])
                golden_flat.append(val & 0xFF)  # unsigned 변환

    min_len = min(len(golden_flat), len(rtl_data))
    errors = 0

    for i in range(min_len):
        if golden_flat[i] != rtl_data[i]:
            win_idx = i // 9
            pixel_idx = i % 9
            r_pos = pixel_idx // 3
            c_pos = pixel_idx % 3
            print(f"  MISMATCH win[{win_idx}][{r_pos},{c_pos}]: "
                  f"golden={golden_flat[i]:02X}, rtl={rtl_data[i]:02X}")
            errors += 1
            if errors >= 10:
                print("  ... (10개 이상 오류, 출력 중단)")
                break

    if errors == 0:
        print(f"  PASS: {min_len}개 픽셀 모두 일치")
    else:
        print(f"  FAIL: {errors}개 불일치")


def main():
    parser = argparse.ArgumentParser(
        description="슬라이딩 윈도우 Golden Model 생성기 (Ch22)"
    )
    parser.add_argument("--w",   type=int, default=5,  help="Feature Map 폭 (기본 5)")
    parser.add_argument("--h",   type=int, default=5,  help="Feature Map 높이 (기본 5)")
    parser.add_argument("--pad", type=int, default=0,  help="패딩 (0=valid, 1=same)")
    parser.add_argument("--out", type=str, default=".", help="출력 디렉토리")
    parser.add_argument("--rtl", type=str, default="", help="RTL 출력 파일 (비교 시)")
    parser.add_argument("--all-tc", action="store_true", help="모든 TC 생성")
    args = parser.parse_args()

    print("=" * 50)
    print("  window_gen_golden.py — Ch22 슬라이딩 윈도우 기대값 생성기")
    print("=" * 50)

    os.makedirs(args.out, exist_ok=True)

    if args.all_tc:
        # TC1 + TC2 모두 생성
        win_tc1 = generate_tc1(args.out)
        win_tc2 = generate_tc2(args.out, img_w=28, img_h=28)
        verify_win_valid_timing(5, 5, pad=0)
        verify_win_valid_timing(28, 28, pad=1)
    else:
        # 사용자 지정 크기
        print(f"\n=== 사용자 정의: {args.h}×{args.w}, PAD={args.pad} ===")

        pixel_vals = np.arange(args.h * args.w, dtype=np.int8) % 127
        fmap = pixel_vals.reshape(args.h, args.w)
        print(f"Feature Map ({args.h}×{args.w}):")
        if args.h <= 8 and args.w <= 8:
            print(fmap)
        else:
            print("  (크기가 커서 생략)")

        windows = sliding_window_golden(fmap, pad=args.pad)

        if args.pad == 0:
            expected = (args.h - 2) * (args.w - 2)
        else:
            expected = args.h * args.w

        print(f"\n유효 윈도우 수: {len(windows)} (기대: {expected})")

        if len(windows) > 0 and args.h <= 8 and args.w <= 8:
            for row, col, win in windows:
                print_window(row, col, win)

        pixel_flat = fmap.flatten().tolist()
        save_mem_file(pixel_flat, os.path.join(args.out, "input.mem"))

        expect_flat = []
        for _, _, win in windows:
            for r in range(3):
                for c in range(3):
                    expect_flat.append(int(win[r, c]))
        save_mem_file(expect_flat, os.path.join(args.out, "expect.mem"))

        verify_win_valid_timing(args.w, args.h, args.pad)

        if args.rtl:
            compare_with_rtl(windows, args.rtl)

    print("\n완료.")


if __name__ == "__main__":
    main()
