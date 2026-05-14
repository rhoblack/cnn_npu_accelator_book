#!/usr/bin/env python3
"""
grayscale_golden.py
3권 Ch12 — Grayscale 변환 Python Golden Model

C grayscale_normalize_bt601()과 동일 알고리즘으로
BT.601 Grayscale + INT8 정규화를 Python에서 재현해 검증한다.

의존성: numpy, Pillow
  pip install numpy Pillow

사용법:
  python grayscale_golden.py                        # 더미 이미지로 자체 테스트
  python grayscale_golden.py --input roi_dump.png   # 실제 ROI 이미지 변환
  python grayscale_golden.py --input roi.png --compare gray_dump.bin  # C 코드 비교
"""
import argparse
import numpy as np
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

def grayscale_bt601_integer(rgb_arr: np.ndarray) -> np.ndarray:
    """
    C 코드 동일: gray = (77R + 150G + 29B) >> 8
    """
    r = rgb_arr[:, :, 0].astype(np.uint32)
    g = rgb_arr[:, :, 1].astype(np.uint32)
    b = rgb_arr[:, :, 2].astype(np.uint32)
    gray = (77 * r + 150 * g + 29 * b) >> 8
    return gray.astype(np.uint8)

def normalize_to_int8(gray_arr: np.ndarray) -> np.ndarray:
    """C 코드 동일: norm = gray >> 1 (0~127)"""
    return (gray_arr.astype(np.uint8) >> 1).astype(np.int8)

def compare_with_c_dump(c_dump_path: str,
                         expected_int8: np.ndarray) -> None:
    raw = np.fromfile(c_dump_path, dtype=np.uint8)
    h, w = expected_int8.shape
    if raw.size != h * w:
        print(f"[ERROR] 크기 불일치: dump={raw.size} expected={h*w}")
        return
    c_int8 = raw.reshape(h, w).astype(np.int8)
    diff = expected_int8.astype(np.int32) - c_int8.astype(np.int32)
    abs_diff = np.abs(diff)
    print(f"[CMP] 최대 오차: {abs_diff.max()}")
    print(f"[CMP] 평균 오차: {abs_diff.mean():.4f}")
    print(f"[CMP] ±1 이내 일치율: {(abs_diff <= 1).mean()*100:.1f}%")
    if abs_diff.max() <= 1:
        print("[OK] C 코드와 Python 결과 일치 (오차 ≤ 1 LSB)")
    else:
        print("[WARN] 오차 > 1 LSB 발생 — 가중치 확인 필요")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',   default=None)
    parser.add_argument('--out_gray', default='gray_result.png')
    parser.add_argument('--out_int8', default='gray_int8.bin')
    parser.add_argument('--compare', default=None)
    parser.add_argument('--sim',     action='store_true')
    args = parser.parse_args()

    if args.input and not args.sim:
        img = Image.open(args.input).convert('RGB')
        rgb_arr = np.array(img)
        print(f"[INFO] 입력: {args.input} {rgb_arr.shape[1]}x{rgb_arr.shape[0]}")
    else:
        print("[SIM] 더미 64x64 RGB 이미지 생성")
        rgb_arr = np.zeros((64, 64, 3), dtype=np.uint8)
        for y in range(64):
            for x in range(64):
                rgb_arr[y, x] = [x*4, y*4, 128]

    gray = grayscale_bt601_integer(rgb_arr)
    norm = normalize_to_int8(gray)

    print(f"[STAT] Gray: min={gray.min()} max={gray.max()} mean={gray.mean():.1f}")
    print(f"[STAT] INT8: min={norm.min()} max={norm.max()} mean={norm.mean():.1f}")

    if HAS_PIL:
        Image.fromarray(gray, 'L').save(args.out_gray)
        print(f"[OK] {args.out_gray} 저장")

    norm.tofile(args.out_int8)
    print(f"[OK] {args.out_int8} 저장 ({norm.size} bytes)")

    if args.compare:
        compare_with_c_dump(args.compare, norm)

if __name__ == '__main__':
    main()
