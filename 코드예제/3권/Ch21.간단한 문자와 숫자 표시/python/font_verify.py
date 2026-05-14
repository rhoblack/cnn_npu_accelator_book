"""
font_verify.py
8×8 Bitmap Font 검증 및 시각화
Ch21. 간단한 문자와 숫자 표시

용도:
  - font.c의 폰트 테이블 비트 패턴을 시각화
  - font_draw_char / font_draw_string 좌표 계산 검증
  - CNN 결과 Overlay 레이아웃 미리보기

의존성: numpy, Pillow (pip install numpy Pillow)
"""

import numpy as np
from PIL import Image
import os

# ── 상수 ─────────────────────────────────────────────────────
FB_W  = 1280
FB_H  = 720
FONT_W = 8
FONT_H = 8
CHAR_GAP = 1
LINE_GAP = 2

# 색상 (R, G, B)
COLOR_BLACK   = (0,   0,   0)
COLOR_WHITE   = (255, 255, 255)
COLOR_YELLOW  = (255, 255, 0)
COLOR_GREEN   = (0,   255, 0)
COLOR_CYAN    = (0,   255, 255)
COLOR_RED     = (255, 0,   0)

# ── 폰트 테이블 (font.c와 동일, 핵심 문자만 포함) ────────────
# ASCII 0x30~0x39: 숫자 0~9
FONT_DIGITS = {
    '0': [0x3E, 0x63, 0x73, 0x7B, 0x6F, 0x67, 0x3E, 0x00],
    '1': [0x0C, 0x0E, 0x0C, 0x0C, 0x0C, 0x0C, 0x3F, 0x00],
    '2': [0x1E, 0x33, 0x30, 0x1C, 0x06, 0x33, 0x3F, 0x00],
    '3': [0x1E, 0x33, 0x30, 0x1C, 0x30, 0x33, 0x1E, 0x00],
    '4': [0x38, 0x3C, 0x36, 0x33, 0x7F, 0x30, 0x78, 0x00],
    '5': [0x3F, 0x03, 0x1F, 0x30, 0x30, 0x33, 0x1E, 0x00],
    '6': [0x1C, 0x06, 0x03, 0x1F, 0x33, 0x33, 0x1E, 0x00],
    '7': [0x3F, 0x33, 0x30, 0x18, 0x0C, 0x0C, 0x0C, 0x00],
    '8': [0x1E, 0x33, 0x33, 0x1E, 0x33, 0x33, 0x1E, 0x00],
    '9': [0x1E, 0x33, 0x33, 0x3E, 0x30, 0x18, 0x0E, 0x00],
}

FONT_ALPHA = {
    'A': [0x0C, 0x1E, 0x33, 0x33, 0x3F, 0x33, 0x33, 0x00],
    'B': [0x3F, 0x66, 0x66, 0x3E, 0x66, 0x66, 0x3F, 0x00],
    'C': [0x3C, 0x66, 0x03, 0x03, 0x03, 0x66, 0x3C, 0x00],
    'F': [0x7F, 0x46, 0x16, 0x1E, 0x16, 0x06, 0x0F, 0x00],
    'L': [0x0F, 0x06, 0x06, 0x06, 0x46, 0x66, 0x7F, 0x00],
    'N': [0x63, 0x67, 0x6F, 0x7B, 0x73, 0x63, 0x63, 0x00],
    'O': [0x1C, 0x36, 0x63, 0x63, 0x63, 0x36, 0x1C, 0x00],
    'P': [0x3F, 0x66, 0x66, 0x3E, 0x06, 0x06, 0x0F, 0x00],
    'S': [0x1E, 0x33, 0x07, 0x0E, 0x38, 0x33, 0x1E, 0x00],
    ':': [0x00, 0x0C, 0x0C, 0x00, 0x00, 0x0C, 0x0C, 0x00],
    ' ': [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
    '%': [0x00, 0x63, 0x33, 0x18, 0x0C, 0x66, 0x63, 0x00],
}

FONT_TABLE = {**FONT_DIGITS, **FONT_ALPHA}


# ── 시뮬레이터 클래스 ────────────────────────────────────────

class FrameBuffer:
    """Frame Buffer 시뮬레이터"""
    def __init__(self, w: int = FB_W, h: int = FB_H):
        self.w   = w
        self.h   = h
        self.buf = np.zeros((h, w, 3), dtype=np.uint8)

    def pixel(self, x: int, y: int, color: tuple):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.buf[y, x] = color[:3]

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x); y0 = max(0, y)
        x1 = min(self.w, x+w); y1 = min(self.h, y+h)
        self.buf[y0:y1, x0:x1] = color[:3]

    def draw_box(self, x, y, w, h, color, thick=2):
        x1 = x + w - 1; y1 = y + h - 1
        for t in range(thick):
            for xi in range(x, x1+1):
                self.pixel(xi, y+t, color)
                self.pixel(xi, y1-t, color)
            for yi in range(y+thick, y1-thick+1):
                self.pixel(x+t, yi, color)
                self.pixel(x1-t, yi, color)

    def draw_char(self, x: int, y: int, ch: str,
                  fg: tuple, bg: tuple = None, scale: int = 1):
        """단일 문자 렌더링"""
        glyph = FONT_TABLE.get(ch)
        if glyph is None:
            glyph = FONT_TABLE.get('?', [0]*8)

        if bg:
            self.fill_rect(x, y, FONT_W*scale, FONT_H*scale, bg)

        for row in range(FONT_H):
            bits = glyph[row]
            for col in range(FONT_W):
                bit = (bits >> (FONT_W - 1 - col)) & 1
                if bit:
                    for sy in range(scale):
                        for sx in range(scale):
                            self.pixel(x + col*scale + sx,
                                       y + row*scale + sy,
                                       fg)

    def draw_string(self, x: int, y: int, s: str,
                    fg: tuple, bg: tuple = None, scale: int = 1):
        """문자열 렌더링"""
        cx = x
        for ch in s:
            self.draw_char(cx, y, ch, fg, bg, scale)
            cx += FONT_W * scale + CHAR_GAP

    def string_width(self, s: str, scale: int = 1) -> int:
        if not s: return 0
        return len(s) * (FONT_W * scale + CHAR_GAP) - CHAR_GAP

    def save(self, path: str):
        Image.fromarray(self.buf, 'RGB').save(path)
        print(f"  저장: {path}")


# ── 검증 테스트 ───────────────────────────────────────────────

def test_digit_rendering():
    """숫자 0~9 렌더링 검증"""
    print("=== 숫자 0~9 렌더링 테스트 ===")
    fb = FrameBuffer(360, 120)
    fb.fill_rect(0, 0, 360, 120, COLOR_BLACK)

    # scale=1
    for i, d in enumerate("0123456789"):
        fb.draw_char(5 + i*35, 10, d, COLOR_WHITE, None, 1)

    # scale=2
    for i, d in enumerate("0123456789"):
        fb.draw_char(5 + i*35, 30, d, COLOR_YELLOW, None, 2)

    # scale=3
    for i, d in enumerate("0123456789"):
        fb.draw_char(5 + i*35, 60, d, COLOR_GREEN, None, 3)

    fb.save("test_digits.png")
    print("  완료: test_digits.png")


def test_cnn_label():
    """CNN 결과 레이블 렌더링 검증"""
    print("\n=== CNN 결과 레이블 테스트 ===")
    fb = FrameBuffer(FB_W, FB_H)
    fb.fill_rect(0, 0, FB_W, FB_H, (20, 40, 80))  # 어두운 파랑 배경

    # ROI 박스
    roi_x, roi_y, roi_w, roi_h = 400, 200, 200, 200
    fb.draw_box(roi_x, roi_y, roi_w, roi_h, COLOR_GREEN, 3)

    # 클래스 레이블
    label = "Cls:7 Conf:98%"
    tw = fb.string_width(label, 1)
    fb.fill_rect(roi_x, roi_y + roi_h + 2, tw + 4, 10, (32, 32, 32))
    fb.draw_string(roi_x + 2, roi_y + roi_h + 3,
                   label, COLOR_YELLOW, None, 1)

    # 신뢰도 막대
    bar_x = roi_x
    bar_y = roi_y + roi_h + 16
    conf  = 0.982
    filled = int(conf * 80)
    fb.fill_rect(bar_x, bar_y, 80, 8, (64, 64, 64))
    fb.fill_rect(bar_x, bar_y, filled, 8, COLOR_GREEN)

    # 하단 상태 표시줄
    bar_bottom_y = FB_H - 24
    fb.fill_rect(0, bar_bottom_y, FB_W, 24, (16, 24, 32))
    fb.draw_string(10, bar_bottom_y + 4,
                   "FPS:25  Lat:40ms", COLOR_CYAN, None, 1)

    status_msg = "STATUS: OK"
    sw = fb.string_width(status_msg, 1)
    fb.draw_string(FB_W - sw - 10, bar_bottom_y + 4,
                   status_msg, COLOR_GREEN, None, 1)

    fb.save("test_cnn_label.png")
    print("  완료: test_cnn_label.png")


def test_font_bit_pattern():
    """폰트 비트 패턴 출력 (디버깅용)"""
    print("\n=== 폰트 비트 패턴 ===")
    for ch in "0123456789":
        glyph = FONT_TABLE[ch]
        print(f"  '{ch}':")
        for row in glyph:
            bits = ''.join('X' if (row >> (7-col)) & 1 else '.' for col in range(8))
            print(f"    {bits}  0x{row:02X}")


def test_coordinate_calc():
    """좌표 계산 검증"""
    print("\n=== 좌표 계산 검증 ===")

    # font_string_width 검증
    test_cases = [
        ("Cls:7 Conf:98%", 1, 14 * (8+1) - 1),
        ("FPS:25", 1, 6 * (8+1) - 1),
        ("A", 2, 8*2),
    ]
    for s, scale, expected in test_cases:
        w = FrameBuffer().string_width(s, scale)
        ok = "OK" if w == expected else f"FAIL(got {w}, expected {expected})"
        print(f"  string_width('{s}', scale={scale}) = {w}  {ok}")

    # 경계 정렬 계산
    msg = "Cls:7 Conf:98%"
    roi_x, roi_h = 400, 200
    roi_y = 200
    text_x = roi_x
    text_y = roi_y + roi_h + 2
    print(f"\n  ROI 아래 텍스트 위치: ({text_x}, {text_y})")

    center_x = (FB_W - FrameBuffer().string_width(msg, 1)) // 2
    print(f"  화면 중앙 텍스트 x: {center_x}")


if __name__ == "__main__":
    print("Ch21. 간단한 문자와 숫자 표시 — Python 검증\n")

    test_font_bit_pattern()
    test_coordinate_calc()
    test_digit_rendering()
    test_cnn_label()

    print("\n모든 테스트 완료.")
    print("생성 파일: test_digits.png, test_cnn_label.png")
