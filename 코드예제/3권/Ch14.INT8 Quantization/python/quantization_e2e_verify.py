#!/usr/bin/env python3
"""
quantization_e2e_verify.py
3권 Ch14 — End-to-End Quantization 검증

Pcam Frame Dump → Grayscale → Resize → Quantization 전체 파이프라인을
Python으로 재현해 Bare-metal C 코드 결과와 비교한다.

의존성: numpy, Pillow
  pip install numpy Pillow

사용법:
  python quantization_e2e_verify.py --sim
  python quantization_e2e_verify.py --frame_dump roi_224.png
  python quantization_e2e_verify.py --frame_dump roi_224.png --c_result cnn_c.bin
"""
import argparse
import numpy as np
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ─── 파이프라인 단계 함수 ──────────────────────────────────────────

def grayscale_bt601_int(rgb: np.ndarray) -> np.ndarray:
    r = rgb[:,:,0].astype(np.uint32)
    g = rgb[:,:,1].astype(np.uint32)
    b = rgb[:,:,2].astype(np.uint32)
    return ((77*r + 150*g + 29*b) >> 8).astype(np.uint8)

def normalize_int8(gray: np.ndarray) -> np.ndarray:
    return (gray.astype(np.uint8) >> 1).astype(np.int8)

def nn_resize_q88(src: np.ndarray, dw: int, dh: int) -> np.ndarray:
    sh, sw = src.shape
    xr = (sw << 8) // dw
    yr = (sh << 8) // dh
    dst = np.empty((dh, dw), dtype=src.dtype)
    for dy in range(dh):
        sy = min((dy * yr) >> 8, sh - 1)
        for dx in range(dw):
            sx = min((dx * xr) >> 8, sw - 1)
            dst[dy, dx] = src[sy, sx]
    return dst

def quantize_sat(arr: np.ndarray) -> np.ndarray:
    return np.clip(arr.astype(np.int32), -128, 127).astype(np.int8)

def run_full_pipeline(rgb_roi: np.ndarray) -> np.ndarray:
    """RGB 224×224 → INT8 28×28"""
    gray    = grayscale_bt601_int(rgb_roi)
    norm    = normalize_int8(gray)
    resized = nn_resize_q88(norm, 28, 28)
    return quantize_sat(resized)

# ─── 검증 ─────────────────────────────────────────────────────────

def compare_with_c(c_bin_path: str, py_result: np.ndarray) -> None:
    raw  = np.fromfile(c_bin_path, dtype=np.int8).flatten()[:784]
    diff = np.abs(py_result.flatten().astype(np.int32) - raw.astype(np.int32))
    print(f"[E2E] max_diff={diff.max()} mean_diff={diff.mean():.4f}"
          f" match±1={( diff<=1).mean()*100:.1f}%")
    if diff.max() <= 1:
        print("[OK] End-to-End C vs Python 일치 (오차 ≤ 1 LSB)")
    else:
        bad = np.argwhere(diff.reshape(28,28) > 1)
        print(f"[WARN] {len(bad)}개 픽셀 오차 > 1 LSB")
        for yx in bad[:8]:
            y, x = yx
            idx = y * 28 + x
            print(f"  idx={idx:3d} ({x:2d},{y:2d}) py={py_result.flatten()[idx]:4d}"
                  f" c={raw[idx]:4d} diff={diff[idx]}")

# ─── 메인 ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--frame_dump', default=None)
    parser.add_argument('--c_result',   default=None)
    parser.add_argument('--out_png',    default='cnn_input_x8.png')
    parser.add_argument('--out_bin',    default='cnn_input_py.bin')
    parser.add_argument('--sim',        action='store_true')
    args = parser.parse_args()

    if args.frame_dump and not args.sim:
        img = Image.open(args.frame_dump).convert('RGB')
        rgb_roi = np.array(img.resize((224, 224), Image.NEAREST))
        print(f"[INFO] 입력: {args.frame_dump}")
    else:
        print("[SIM] 더미 224×224 RGB 생성 (간단한 숫자 패턴)")
        rgb_roi = np.zeros((224, 224, 3), dtype=np.uint8)
        # 중앙에 밝은 직사각형 (숫자 형태 모사)
        rgb_roi[56:168, 90:134] = [200, 200, 200]
        rgb_roi[56:168, 90:100] = [230, 230, 230]
        rgb_roi[56:168, 124:134] = [230, 230, 230]

    result = run_full_pipeline(rgb_roi)
    nz = int(np.count_nonzero(result))
    print(f"[STAT] CNN Input 28×28: min={result.min()} max={result.max()}"
          f" mean={result.mean():.1f} nonzero={nz}/784")

    result.tofile(args.out_bin)
    print(f"[OK] Binary: {args.out_bin} (784 bytes)")

    if HAS_PIL:
        vis = (result.astype(np.int32)*2).clip(0,255).astype(np.uint8)
        Image.fromarray(vis.reshape(28,28), 'L')\
             .resize((224, 224), Image.NEAREST).save(args.out_png)
        print(f"[OK] 시각화(×8): {args.out_png}")

    if args.c_result:
        compare_with_c(args.c_result, result)

if __name__ == '__main__':
    main()
