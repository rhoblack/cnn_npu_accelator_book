#!/usr/bin/env python3
"""
roi_verify.py
3권 Ch11 — ROI 추출 Python 검증 도구

C 코드의 roi_center/roi_clip 결과를 Python으로 재현해
Bare-metal 코드의 좌표 계산이 올바른지 검증한다.

사용법:
  python roi_verify.py                    # 기본 테스트
  python roi_verify.py --image input.png  # 실제 이미지에 ROI 시각화
"""
import argparse
from dataclasses import dataclass
from typing import Tuple
try:
    import numpy as np
    from PIL import Image, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

FRAME_WIDTH  = 1280
FRAME_HEIGHT = 720

@dataclass
class ROI:
    x: int
    y: int
    width: int
    height: int

    def clip(self) -> 'ROI':
        """C roi_clip() 동일 로직"""
        x, y, w, h = self.x, self.y, self.width, self.height
        if x < 0:
            w += x; x = 0
        if y < 0:
            h += y; y = 0
        if x + w > FRAME_WIDTH:
            w = FRAME_WIDTH - x
        if y + h > FRAME_HEIGHT:
            h = FRAME_HEIGHT - y
        w = max(w, 1)
        h = max(h, 1)
        return ROI(x, y, w, h)

    def square_fit(self) -> 'ROI':
        sq = min(self.width, self.height)
        return ROI(
            self.x + (self.width  - sq) // 2,
            self.y + (self.height - sq) // 2,
            sq, sq
        )

def roi_center(roi_w: int, roi_h: int) -> ROI:
    """C roi_center() 동일 로직"""
    return ROI(
        (FRAME_WIDTH  - roi_w) // 2,
        (FRAME_HEIGHT - roi_h) // 2,
        roi_w, roi_h
    )

def test_center_roi():
    print("=== Center ROI 계산 테스트 ===")
    for size in [28, 64, 112, 224, 256]:
        r = roi_center(size, size)
        print(f"  {size:4d}x{size}: ({r.x:4d},{r.y:4d}) "
              f"→ end ({r.x+r.width-1:4d},{r.y+r.height-1:4d})")

def test_clip():
    print("\n=== 클리핑 테스트 ===")
    cases = [
        ROI(-10, -10, 50, 50),
        ROI(1270, 710, 50, 50),
        ROI(0, 0, 2000, 2000),
        ROI(528, 248, 224, 224),
    ]
    for r in cases:
        clipped = r.clip()
        print(f"  원본  : ({r.x:5d},{r.y:5d}) {r.width:5d}x{r.height:5d}")
        print(f"  클리핑: ({clipped.x:5d},{clipped.y:5d})"
              f" {clipped.width:5d}x{clipped.height:5d}")
        print()

def visualize_roi(img_path: str, out_path: str):
    """이미지에 다양한 ROI 박스 그리기"""
    if not HAS_PIL:
        print("[WARN] Pillow 미설치 — pip install Pillow")
        return
    try:
        img = Image.open(img_path).resize((FRAME_WIDTH, FRAME_HEIGHT))
    except Exception:
        # 더미 이미지 생성
        arr = np.random.randint(80, 180, (FRAME_HEIGHT, FRAME_WIDTH, 3),
                                dtype=np.uint8)
        img = Image.fromarray(arr)
        print(f"[INFO] 더미 이미지 생성 ({FRAME_WIDTH}x{FRAME_HEIGHT})")
    draw = ImageDraw.Draw(img)
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    sizes  = [224, 128, 64, 28]
    for size, color in zip(sizes, colors):
        r = roi_center(size, size)
        draw.rectangle(
            [r.x, r.y, r.x + r.width - 1, r.y + r.height - 1],
            outline=color, width=2
        )
        draw.text((r.x + 3, r.y + 3), f"{size}x{size}", fill=color)
    img.save(out_path)
    print(f"[OK] ROI 시각화 저장: {out_path}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', help='입력 이미지 경로')
    parser.add_argument('--out',   default='roi_visualization.png')
    args = parser.parse_args()
    test_center_roi()
    test_clip()
    if args.image or HAS_PIL:
        visualize_roi(args.image or '', args.out)

if __name__ == '__main__':
    main()
