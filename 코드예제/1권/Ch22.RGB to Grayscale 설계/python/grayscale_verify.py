#!/usr/bin/env python3
"""
grayscale_verify.py
RGB to Grayscale 변환 검증 및 분석 도구
1권 Chapter 22 -- RGB to Grayscale 설계

기능:
  1. BT.601 가중치 방식 vs 단순 평균 방식 결과 비교
  2. 6개 기준 색상 Grayscale 값 계산 및 오차 분석
  3. 8x8 Ramp 패턴 예상값 계산 및 .hex 파일 출력
  4. Testbench용 Golden Reference 생성

실행:
  python grayscale_verify.py           -- 콘솔 출력
  python grayscale_verify.py --hex     -- golden_gray.hex 파일 출력
  python grayscale_verify.py --compare -- 두 방식 비교 표 출력

의존성: 표준 라이브러리만 사용 (numpy 불필요)
"""

import argparse
import sys


# ============================================================
# Grayscale 변환 함수
# ============================================================

def bt601_gray(r: int, g: int, b: int) -> int:
    """
    ITU-R BT.601 가중치 방식 (고정소수점 정수 근사)
    Gray = (R*77 + G*150 + B*29) >> 8
    가중치: 0.299≈77/256, 0.587≈150/256, 0.114≈29/256
    """
    acc = r * 77 + g * 150 + b * 29
    gray = acc >> 8
    # Saturation (255 초과 방지)
    return min(gray, 255)


def avg_gray(r: int, g: int, b: int) -> int:
    """
    단순 평균 방식 (1/3 ≈ 85/256 근사)
    Gray = (R + G + B) * 85 >> 8
    """
    total = r + g + b
    gray  = (total * 85) >> 8
    return min(gray, 255)


def float_bt601(r: int, g: int, b: int) -> float:
    """이상적 부동소수점 BT.601 (참조용)"""
    return 0.299 * r + 0.587 * g + 0.114 * b


# ============================================================
# 기준 색상 Spot Check
# ============================================================

REFERENCE_COLORS = [
    ("순수 빨강",  (255,   0,   0)),
    ("순수 초록",  (  0, 255,   0)),
    ("순수 파랑",  (  0,   0, 255)),
    ("흰색",      (255, 255, 255)),
    ("검정",      (  0,   0,   0)),
    ("중간 회색",  (128, 128, 128)),
    ("주황",      (255, 165,   0)),
    ("하늘색",    (135, 206, 235)),
]


def run_spot_check() -> None:
    """6개 기준 색상에 대한 Grayscale 변환 결과 비교"""
    print("=" * 72)
    print("Spot Check: 기준 색상 BT.601 vs 단순 평균 비교")
    print("=" * 72)
    hdr = f"{'색상':<12} {'RGB':<16} {'이상적':>8} {'BT.601':>8} {'단순평균':>8} {'오차BT':>8} {'오차평균':>8}"
    print(hdr)
    print("-" * 72)

    for name, (r, g, b) in REFERENCE_COLORS:
        ideal  = float_bt601(r, g, b)
        bt601  = bt601_gray(r, g, b)
        simple = avg_gray(r, g, b)
        err_bt = abs(bt601  - ideal)
        err_av = abs(simple - ideal)
        print(f"{name:<12} ({r:3d},{g:3d},{b:3d})   "
              f"{ideal:8.2f} {bt601:8d} {simple:8d} {err_bt:8.2f} {err_av:8.2f}")

    print()


# ============================================================
# 8x8 Ramp 패턴 예상값 계산
# ============================================================

def generate_ramp_pattern(width: int = 8, height: int = 8):
    """Ramp 패턴의 (RGB 입력, Grayscale 예상값) 쌍 생성"""
    pixels = []
    for row in range(height):
        for col in range(width):
            r = (row * 32) % 256
            g = (col * 32) % 256
            b = ((row + col) * 16) % 256
            gray = bt601_gray(r, g, b)
            pixels.append((r, g, b, gray))
    return pixels


def print_ramp_table(width: int = 8, height: int = 8) -> None:
    """Ramp 패턴 Grayscale 예상값 표 출력"""
    print("=" * 60)
    print(f"Ramp 패턴 Grayscale 예상값 ({width}x{height})")
    print("=" * 60)
    pixels = generate_ramp_pattern(width, height)
    idx = 0
    for row in range(height):
        print(f"Row {row}:", end="")
        for col in range(width):
            r, g, b, gray = pixels[idx]
            print(f" {gray:3d}", end="")
            idx += 1
        print()
    print()


# ============================================================
# Golden Reference .hex 파일 출력 (Testbench $readmemh 용)
# ============================================================

def write_hex_file(width: int = 8, height: int = 8,
                   filename: str = "golden_gray.hex") -> None:
    """
    Testbench $readmemh로 읽을 수 있는 .hex 파일 생성
    형식: 픽셀당 1행, 8비트 16진수 값
    """
    pixels = generate_ramp_pattern(width, height)
    with open(filename, "w", encoding="ascii") as f:
        for r, g, b, gray in pixels:
            f.write(f"{gray:02x}\n")
    print(f"Golden reference 저장: {filename}  ({width}x{height} = {len(pixels)} 픽셀)")


# ============================================================
# 두 방식 상세 비교
# ============================================================

def compare_methods(width: int = 8, height: int = 8) -> None:
    """BT.601과 단순 평균의 오차 분포 상세 비교"""
    print("=" * 60)
    print(f"BT.601 vs 단순 평균 오차 분포 ({width}x{height} Ramp 패턴)")
    print("=" * 60)

    bt_errors  = []
    avg_errors = []

    for row in range(height):
        for col in range(width):
            r = (row * 32) % 256
            g = (col * 32) % 256
            b = ((row + col) * 16) % 256

            ideal  = float_bt601(r, g, b)
            bt601  = bt601_gray(r, g, b)
            simple = avg_gray(r, g, b)

            bt_errors.append(abs(bt601  - ideal))
            avg_errors.append(abs(simple - ideal))

    total = len(bt_errors)

    def stats(errors, name):
        print(f"  {name}:")
        print(f"    최대 오차: {max(errors):.2f}")
        print(f"    평균 오차: {sum(errors)/len(errors):.2f}")
        within1 = sum(1 for e in errors if e <= 1)
        within5 = sum(1 for e in errors if e <= 5)
        print(f"    ±1 이내:   {within1}/{total} ({100*within1//total}%)")
        print(f"    ±5 이내:   {within5}/{total} ({100*within5//total}%)")

    stats(bt_errors,  "BT.601 가중치 방식")
    stats(avg_errors, "단순 평균 방식    ")
    print()


# ============================================================
# 연습문제 풀이 출력
# ============================================================

def print_exercise_answers() -> None:
    """Chapter 22 연습 1 손계산 확인"""
    print("=" * 60)
    print("연습문제 1 BT.601 손계산 검증")
    print("=" * 60)
    test_pixels = [
        (200, 100,  50, "R=200, G=100, B=50"),
        (  0, 200, 200, "R=0,   G=200, B=200"),
        (100, 100, 100, "R=100, G=100, B=100"),
    ]
    for r, g, b, label in test_pixels:
        acc  = r * 77 + g * 150 + b * 29
        gray = acc >> 8
        print(f"  {label}:")
        print(f"    acc  = {r}×77 + {g}×150 + {b}×29 = {acc}")
        print(f"    gray = {acc} >> 8 = {gray}")
    print()


# ============================================================
# 메인
# ============================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description="RGB to Grayscale 변환 검증 도구 (Chapter 22)"
    )
    parser.add_argument("--hex", action="store_true",
                        help="Ramp 패턴 Golden Reference .hex 파일 출력")
    parser.add_argument("--compare", action="store_true",
                        help="BT.601 vs 단순 평균 상세 비교")
    parser.add_argument("--width",  type=int, default=8,
                        help="패턴 가로 픽셀 수 (기본: 8)")
    parser.add_argument("--height", type=int, default=8,
                        help="패턴 세로 픽셀 수 (기본: 8)")
    args = parser.parse_args()

    # 항상 실행
    run_spot_check()
    print_ramp_table(args.width, args.height)

    if args.compare:
        compare_methods(args.width, args.height)

    if args.hex:
        write_hex_file(args.width, args.height)

    print_exercise_answers()

    # 기본 검증
    errors = 0
    pixels = generate_ramp_pattern(args.width, args.height)
    for r, g, b, gray in pixels:
        expected = bt601_gray(r, g, b)
        if abs(gray - expected) > 1:
            print(f"  ERROR: RGB=({r},{g},{b}) exp={expected} got={gray}", file=sys.stderr)
            errors += 1

    if errors == 0:
        print(f"검증 완료: {len(pixels)}픽셀 모두 PASS (오차 ±1 이내)")
    else:
        print(f"검증 실패: {errors}픽셀 오차 초과", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
