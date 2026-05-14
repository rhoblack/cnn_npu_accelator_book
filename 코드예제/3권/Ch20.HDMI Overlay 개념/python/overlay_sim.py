"""
overlay_sim.py
HDMI Overlay 동작 Python 시뮬레이터
Zybo Z7-20 Bare-metal overlay.c 로직을 Python으로 검증

용도:
  - draw_box, draw_pixel 좌표 계산 검증
  - Frame Buffer 주소 계산 검증
  - Double Buffer 타이밍 시뮬레이션
  - PNG로 Overlay 결과 시각화

의존성: numpy, Pillow (pip install numpy Pillow)
"""

import numpy as np
from PIL import Image, ImageDraw
import os

# ── 상수 ─────────────────────────────────────────────────────
FB_WIDTH  = 1280
FB_HEIGHT = 720
FB_BPP    = 4          # XRGB8888
FB_BASE   = 0x10000000

# 색상 (R, G, B) 튜플
COLOR_BLACK   = (0,   0,   0)
COLOR_WHITE   = (255, 255, 255)
COLOR_RED     = (255, 0,   0)
COLOR_GREEN   = (0,   255, 0)
COLOR_BLUE    = (0,   0,   255)
COLOR_YELLOW  = (255, 255, 0)
COLOR_CYAN    = (0,   255, 255)
COLOR_MAGENTA = (255, 0,   255)
COLOR_ORANGE  = (255, 128, 0)


# ── 주소 계산 함수 ────────────────────────────────────────────

def pixel_address(x: int, y: int) -> int:
    """픽셀 (x, y)의 Frame Buffer 물리 주소 반환"""
    return FB_BASE + (y * FB_WIDTH + x) * FB_BPP


def address_to_xy(addr: int) -> tuple:
    """물리 주소를 (x, y) 좌표로 역산"""
    offset = (addr - FB_BASE) // FB_BPP
    y = offset // FB_WIDTH
    x = offset % FB_WIDTH
    return (x, y)


def verify_address_calc():
    """주소 계산 단위 테스트"""
    tests = [
        ((0,   0),   FB_BASE),
        ((1,   0),   FB_BASE + 4),
        ((0,   1),   FB_BASE + FB_WIDTH * 4),
        ((300, 200), FB_BASE + (200 * FB_WIDTH + 300) * 4),
        ((FB_WIDTH-1, FB_HEIGHT-1),
         FB_BASE + (FB_WIDTH * FB_HEIGHT - 1) * 4),
    ]
    print("=== 주소 계산 검증 ===")
    all_pass = True
    for (x, y), expected in tests:
        result = pixel_address(x, y)
        status = "PASS" if result == expected else "FAIL"
        if status == "FAIL":
            all_pass = False
        print(f"  pixel({x:4d},{y:3d}) → 0x{result:08X}  {status}")
        if status == "FAIL":
            print(f"    expected: 0x{expected:08X}")
    print(f"결과: {'ALL PASS' if all_pass else 'FAIL 있음'}")
    return all_pass


# ── Overlay 시뮬레이터 클래스 ────────────────────────────────

class OverlaySim:
    """
    overlay.c의 동작을 Python으로 시뮬레이션
    PIL Image를 Frame Buffer로 사용
    """

    def __init__(self, width: int = FB_WIDTH, height: int = FB_HEIGHT):
        self.width  = width
        self.height = height
        # Frame Buffer를 numpy 배열로 표현 (H, W, 3) RGB
        self.fb = np.zeros((height, width, 3), dtype=np.uint8)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def draw_pixel(self, x: int, y: int, color: tuple):
        """단일 픽셀 쓰기"""
        if self.in_bounds(x, y):
            self.fb[y, x] = color[:3]

    def draw_hline(self, x0: int, x1: int, y: int,
                   color: tuple, thick: int = 1):
        """수평 선분 (두께 지원)"""
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = max(0, x0)
        x1 = min(self.width - 1, x1)
        for t in range(thick):
            cy = y + t
            if 0 <= cy < self.height:
                self.fb[cy, x0:x1+1] = color[:3]

    def draw_vline(self, x: int, y0: int, y1: int,
                   color: tuple, thick: int = 1):
        """수직 선분 (두께 지원)"""
        if y0 > y1:
            y0, y1 = y1, y0
        y0 = max(0, y0)
        y1 = min(self.height - 1, y1)
        for t in range(thick):
            cx = x + t
            if 0 <= cx < self.width:
                self.fb[y0:y1+1, cx] = color[:3]

    def draw_box(self, x: int, y: int, w: int, h: int,
                 color: tuple, thick: int = 2):
        """사각형 테두리 그리기 (overlay.c draw_box 동일 로직)"""
        x1 = x + w - 1
        y1 = y + h - 1
        # 상단 변
        self.draw_hline(x, x1, y, color, thick)
        # 하단 변
        self.draw_hline(x, x1, y1 - (thick - 1), color, thick)
        # 좌측 변 (상하단과 겹치지 않게)
        self.draw_vline(x, y + thick, y1 - thick, color, thick)
        # 우측 변
        self.draw_vline(x1 - (thick - 1), y + thick, y1 - thick, color, thick)

    def fill_rect(self, x: int, y: int, w: int, h: int, color: tuple):
        """사각형 채우기"""
        x_st  = max(0, x)
        y_st  = max(0, y)
        x_end = min(self.width,  x + w)
        y_end = min(self.height, y + h)
        self.fb[y_st:y_end, x_st:x_end] = color[:3]

    def clear_region(self, x: int, y: int, w: int, h: int):
        """영역 지우기"""
        self.fill_rect(x, y, w, h, COLOR_BLACK)

    def fill_stripes(self):
        """디버깅용 줄무늬 패턴"""
        colors = [COLOR_RED, COLOR_GREEN, COLOR_BLUE,
                  COLOR_YELLOW, COLOR_CYAN, COLOR_MAGENTA]
        for y in range(self.height):
            self.fb[y, :] = colors[(y // 60) % 6]

    def fill_solid(self, color: tuple):
        """단색 채우기"""
        self.fb[:, :] = color[:3]

    def to_image(self) -> Image.Image:
        """numpy 배열을 PIL Image로 변환"""
        return Image.fromarray(self.fb, 'RGB')

    def save(self, path: str):
        """PNG로 저장"""
        img = self.to_image()
        img.save(path)
        print(f"  저장: {path}")


# ── 검증 테스트 ───────────────────────────────────────────────

def test_draw_box():
    """draw_box 테스트: ROI 박스 시뮬레이션"""
    print("\n=== draw_box 테스트 ===")
    sim = OverlaySim(FB_WIDTH, FB_HEIGHT)

    # 배경: 어두운 파랑 (카메라 영상 시뮬레이션)
    sim.fill_solid((20, 40, 80))

    # ROI 박스: 초록, 두께 3
    roi_x, roi_y, roi_w, roi_h = 400, 200, 200, 200
    sim.draw_box(roi_x, roi_y, roi_w, roi_h, COLOR_GREEN, thick=3)
    print(f"  ROI 박스: ({roi_x},{roi_y}) {roi_w}×{roi_h} 초록 두께3")

    # 두 번째 박스: 노랑, 두께 2
    sim.draw_box(100, 100, 100, 80, COLOR_YELLOW, thick=2)
    print(f"  박스2: (100,100) 100×80 노랑 두께2")

    # 빨강 박스 (오류 상태 시뮬레이션)
    sim.draw_box(700, 300, 150, 120, COLOR_RED, thick=2)
    print(f"  오류 박스: (700,300) 150×120 빨강 두께2")

    # 하단 상태 표시줄
    sim.fill_rect(0, FB_HEIGHT - 30, FB_WIDTH, 30, (0, 0, 50))
    print(f"  하단 상태줄: 어두운 파랑 배경")

    sim.save("test_draw_box.png")
    print("  draw_box 테스트 완료")


def test_address_boundary():
    """경계 픽셀 주소 계산 검증"""
    print("\n=== 경계 픽셀 주소 검증 ===")
    cases = [
        ("좌상단",  0,         0),
        ("우상단",  FB_WIDTH-1, 0),
        ("좌하단",  0,         FB_HEIGHT-1),
        ("우하단",  FB_WIDTH-1, FB_HEIGHT-1),
        ("중앙",   FB_WIDTH//2, FB_HEIGHT//2),
    ]
    for name, x, y in cases:
        addr   = pixel_address(x, y)
        rx, ry = address_to_xy(addr)
        ok = "OK" if (rx == x and ry == y) else "FAIL"
        print(f"  {name:6s} ({x:4d},{y:3d}) → 0x{addr:08X} → ({rx},{ry}) {ok}")


def test_double_buffer_sim():
    """Double Buffer 타이밍 시뮬레이션"""
    print("\n=== Double Buffer 시뮬레이션 ===")
    buf = [OverlaySim(FB_WIDTH, FB_HEIGHT) for _ in range(2)]
    active = 0  # VDMA가 읽는 버퍼 인덱스

    for frame in range(3):
        work = 1 - active  # PS가 쓰는 버퍼 인덱스
        # PS: work 버퍼에 Overlay 그리기
        buf[work].fill_solid((20, 40, 80))
        roi_x = 400 + frame * 50
        buf[work].draw_box(roi_x, 200, 200, 200, COLOR_GREEN, 3)
        print(f"  Frame {frame}: PS → Buf{work} 쓰기 완료"
              f"  (VDMA는 Buf{active} 읽는 중)")
        # 버퍼 스왑
        active = work
        print(f"  Frame {frame}: 버퍼 스왑 → VDMA Buf{active} 출력")

    print("  Double Buffer 시뮬레이션 완료")


def test_cache_flush_range():
    """Cache Flush 범위 계산 검증"""
    print("\n=== Cache Flush 범위 계산 ===")
    # 전체 Frame Buffer Flush
    full_size = FB_WIDTH * FB_HEIGHT * FB_BPP
    print(f"  전체 Flush: base=0x{FB_BASE:08X}, size={full_size:,} bytes"
          f" ({full_size/1024/1024:.1f} MB)")

    # ROI 박스 영역만 Flush
    roi_x, roi_y, roi_w, roi_h = 400, 200, 200, 200
    region_addr = pixel_address(roi_x, roi_y)
    # 각 행 Flush 크기
    row_bytes = roi_w * FB_BPP
    print(f"  ROI 영역 행별 Flush: addr=0x{region_addr:08X}, "
          f"row_bytes={row_bytes}, rows={roi_h}")
    print(f"  총 Flush: {row_bytes * roi_h:,} bytes (전체의 "
          f"{row_bytes*roi_h/full_size*100:.1f}%)")


# ── 메인 ─────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Ch20. HDMI Overlay 개념 — Python 시뮬레이터\n")

    # 주소 계산 검증
    verify_address_calc()
    test_address_boundary()

    # Overlay 그래픽 테스트
    test_draw_box()

    # Double Buffer 시뮬레이션
    test_double_buffer_sim()

    # Cache Flush 범위 계산
    test_cache_flush_range()

    print("\n모든 테스트 완료.")
    print("생성된 파일: test_draw_box.png (현재 디렉토리)")
