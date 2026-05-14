#!/usr/bin/env python3
"""
resize_golden.py
3권 Ch13 — Resize Python Golden Model

C nearest_neighbor_resize()와 동일 로직으로 224→28 리사이즈 재현.

의존성: numpy, Pillow
사용법:
  python resize_golden.py --sim
  python resize_golden.py --input gray224.bin --compare resize_c.bin
"""
import argparse
import numpy as np
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

def nearest_neighbor_resize_c_equiv(src: np.ndarray,
                                     dst_w: int, dst_h: int) -> np.ndarray:
    """C nearest_neighbor_resize() Q8.8 고정소수점 동일 구현"""
    src_h, src_w = src.shape
    x_ratio = (src_w << 8) // dst_w
    y_ratio = (src_h << 8) // dst_h
    dst = np.zeros((dst_h, dst_w), dtype=src.dtype)
    for dy in range(dst_h):
        sy = min((dy * y_ratio) >> 8, src_h - 1)
        for dx in range(dst_w):
            sx = min((dx * x_ratio) >> 8, src_w - 1)
            dst[dy, dx] = src[sy, sx]
    return dst

def staged_resize(src: np.ndarray) -> np.ndarray:
    """3단계 파이프라인 (224→112→56→28)"""
    def step2(arr):
        h, w = arr.shape
        return arr[::2, ::2]
    s1 = step2(src)
    s2 = step2(s1)
    s3 = step2(s2)
    return s3

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',   default=None)
    parser.add_argument('--src_w',   type=int, default=224)
    parser.add_argument('--src_h',   type=int, default=224)
    parser.add_argument('--dst_w',   type=int, default=28)
    parser.add_argument('--dst_h',   type=int, default=28)
    parser.add_argument('--out_bin', default='resize28.bin')
    parser.add_argument('--out_png', default='resize28_x8.png')
    parser.add_argument('--compare', default=None)
    parser.add_argument('--sim',     action='store_true')
    args = parser.parse_args()

    if args.input and not args.sim:
        src = np.fromfile(args.input, dtype=np.int8).reshape(
              args.src_h, args.src_w)
        print(f"[INFO] 입력: {args.src_w}x{args.src_h}")
    else:
        print("[SIM] 더미 224x224 데이터 생성")
        x = np.tile(np.arange(224, dtype=np.float32), (224, 1))
        y = np.tile(np.arange(224, dtype=np.float32).reshape(-1,1), (1, 224))
        src = ((x + y) / (224+224) * 127).astype(np.int8)

    dst = nearest_neighbor_resize_c_equiv(src, args.dst_w, args.dst_h)
    staged = staged_resize(src)

    print(f"[NN]     결과: min={dst.min()} max={dst.max()} mean={dst.mean():.1f}")
    print(f"[Staged] 결과: min={staged.min()} max={staged.max()} mean={staged.mean():.1f}")

    nn_staged_diff = np.abs(dst.astype(np.int32) - staged.astype(np.int32))
    print(f"[CMP NN vs Staged] max={nn_staged_diff.max()} mean={nn_staged_diff.mean():.4f}")

    dst.tofile(args.out_bin)
    print(f"[OK] Binary 저장: {args.out_bin}")

    if HAS_PIL:
        scale = 8
        img = Image.fromarray(
            (dst.astype(np.int32)*2).clip(0,255).astype(np.uint8), 'L')
        img.resize((args.dst_w*scale, args.dst_h*scale),
                   Image.NEAREST).save(args.out_png)
        print(f"[OK] 시각화: {args.out_png}")

    if args.compare:
        raw = np.fromfile(args.compare, dtype=np.int8).reshape(
              args.dst_h, args.dst_w)
        diff = np.abs(dst.astype(np.int32) - raw.astype(np.int32))
        print(f"[CMP C vs Python] max={diff.max()} ±1이내={( diff<=1).mean()*100:.1f}%")

if __name__ == '__main__':
    main()
