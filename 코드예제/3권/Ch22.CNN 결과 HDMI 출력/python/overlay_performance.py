"""
overlay_performance.py
Overlay 성능 모델 및 FPS 계산기
Ch22. CNN 결과 HDMI 출력

용도:
  - 각 Overlay 연산의 예상 처리 시간 계산
  - 전체 CNN 파이프라인 FPS 시뮬레이션
  - 최적화 효과 비교 (flush_region vs flush_full)
  - 화면 레이아웃 최종 시각화

의존성: numpy, Pillow, matplotlib
"""

import numpy as np
from PIL import Image
import math

# ── 상수 ─────────────────────────────────────────────────────
FB_W   = 1280
FB_H   = 720
FB_BPP = 4  # XRGB8888

# ARM Cortex-A9 성능 파라미터 (예상치)
CPU_FREQ_HZ    = 667_000_000   # 667 MHz
DCACHE_LINE_B  = 32            # D-Cache 라인 = 32바이트
DDR_BW_BPS     = 3_200_000_000 # DDR3 대역폭 3.2 GB/s
PIXEL_WRITE_NS = 5.0           # 픽셀 쓰기 1회 (캐시 히트 기준)
FLUSH_BW_BPS   = 1_600_000_000 # Cache Flush 대역폭 (약 1.6 GB/s)


# ── 처리 시간 모델 ────────────────────────────────────────────

def time_draw_box(w: int, h: int, thick: int = 2) -> float:
    """
    draw_box 처리 시간 추정 (us)
    4변의 픽셀 수 × PIXEL_WRITE_NS
    """
    perimeter_px = 2 * (w + h) * thick
    return perimeter_px * PIXEL_WRITE_NS / 1000  # → us


def time_fill_rect(w: int, h: int) -> float:
    """fill_rect 처리 시간 추정 (us)"""
    px = w * h
    return px * PIXEL_WRITE_NS / 1000


def time_font_draw_string(char_count: int, scale: int = 1) -> float:
    """
    font_draw_string 처리 시간 추정 (us)
    각 문자: FONT_W × FONT_H × scale² 픽셀 (평균 50% 비트 점등)
    """
    font_w, font_h = 8, 8
    px_per_char = font_w * font_h * scale * scale * 0.5  # 50% 점등
    total_px = char_count * px_per_char
    return total_px * PIXEL_WRITE_NS / 1000


def time_flush_full() -> float:
    """전체 Frame Buffer Cache Flush 시간 (us)"""
    fb_bytes = FB_W * FB_H * FB_BPP
    return fb_bytes / FLUSH_BW_BPS * 1_000_000


def time_flush_region(w: int, h: int) -> float:
    """특정 영역 Cache Flush 시간 (us)"""
    region_bytes = w * h * FB_BPP
    return region_bytes / FLUSH_BW_BPS * 1_000_000


def time_overlay_full(roi_w: int, roi_h: int) -> dict:
    """전체 Overlay 연산 시간 분해 (us)"""
    times = {
        "draw_roi_box":       time_draw_box(roi_w, roi_h, 2),
        "draw_class_label":   time_font_draw_string(14, 1),
        "draw_confidence_bar":time_fill_rect(80, 8),
        "draw_top3":          time_font_draw_string(30, 1),
        "draw_proc_time":     time_font_draw_string(25, 1),
        "draw_status_bar":    time_fill_rect(FB_W, 24),
        "flush_full":         time_flush_full(),
    }
    return times


def compare_flush_strategies(roi_w: int, roi_h: int) -> None:
    """Flush 전략 성능 비교"""
    print("\n=== Cache Flush 전략 비교 ===")

    full_us = time_flush_full()
    # 변경 영역: ROI 주변 + 레이블 + 상태 표시줄
    dynamic_regions = [
        ("ROI Box",        roi_w + 8, roi_h + 40),
        ("Top3 Panel",     130,       60),
        ("Proc Time Panel",130,       65),
        ("Status Bar",     FB_W,      24),
    ]

    region_total = sum(time_flush_region(w, h) for _, w, h in dynamic_regions)

    print(f"  전체 Flush:      {full_us:.0f} us ({FB_W}×{FB_H}×4 = {FB_W*FB_H*4/1024:.0f} KB)")
    print(f"  영역별 Flush:    {region_total:.0f} us")
    for name, w, h in dynamic_regions:
        t = time_flush_region(w, h)
        print(f"    {name:<22s}: {t:.0f} us  ({w}×{h}={w*h*4} bytes)")
    print(f"  절약:            {full_us - region_total:.0f} us  ({(full_us-region_total)/full_us*100:.1f}%)")


def fps_simulation() -> None:
    """FPS 시뮬레이션 — CNN 처리 시간에 따른 FPS 분석"""
    print("\n=== FPS 시뮬레이션 ===")
    print(f"  {'CNN(ms)':>8} {'DMA(ms)':>8} {'Overlay(ms)':>12} {'Total(ms)':>10} {'FPS':>6}")
    print("  " + "-"*50)

    roi_w, roi_h = 200, 200
    overlay_t = sum(time_overlay_full(roi_w, roi_h).values()) / 1000  # → ms

    cnn_times = [10, 15, 20, 28, 35, 40, 50]
    dma_ms = 8.0

    for cnn_ms in cnn_times:
        total_ms = cnn_ms + dma_ms + overlay_t
        fps = 1000.0 / total_ms
        print(f"  {cnn_ms:>8} {dma_ms:>8.1f} {overlay_t:>12.1f} {total_ms:>10.1f} {fps:>6.1f}")


def moving_average_sim() -> None:
    """FPS 이동 평균 시뮬레이션"""
    print("\n=== FPS 이동 평균 시뮬레이션 (alpha=0.1) ===")

    # 가상 프레임 간격 (ms) — 처음엔 안정적, 이후 CNN 처리 오래 걸림
    intervals_ms = ([40]*5) + ([60]*3) + ([40]*5)

    fps_ma = 0.0
    for i, dt in enumerate(intervals_ms):
        fps_inst = 1000.0 / dt
        if i == 0:
            fps_ma = fps_inst
        else:
            fps_ma = fps_ma * 0.9 + fps_inst * 0.1
        print(f"  Frame {i+1:2d}: dt={dt}ms  inst_fps={fps_inst:.1f}  "
              f"ma_fps={fps_ma:.2f}")


def visualize_final_screen() -> None:
    """최종 CNN Demo 화면 시각화 (PIL)"""
    print("\n=== 최종 화면 시각화 ===")
    w, h = FB_W // 2, FB_H // 2  # 축소 (640×360)
    img = Image.new("RGB", (w, h), (20, 50, 80))

    try:
        from PIL import ImageDraw, ImageFont
        draw = ImageDraw.Draw(img)

        # 배경 구분선
        draw.rectangle([0, h-16, w, h], fill=(16, 24, 32))

        # ROI 박스 (코너 마커)
        rx, ry, rw, rh = 200, 90, 150, 150
        arm = 25
        # 코너 마커
        for (x0, y0, x1, y1) in [
            (rx, ry, rx+arm, ry), (rx, ry, rx, ry+arm),
            (rx+rw-arm, ry, rx+rw, ry), (rx+rw, ry, rx+rw, ry+arm),
            (rx, ry+rh-arm, rx, ry+rh), (rx, ry+rh, rx+arm, ry+rh),
            (rx+rw-arm, ry+rh, rx+rw, ry+rh), (rx+rw, ry+rh-arm, rx+rw, ry+rh),
        ]:
            draw.line([(x0, y0), (x1, y1)], fill=(0, 255, 0), width=2)

        # 숫자 "7"
        draw.text((rx+65, ry+45), "7", fill=(255, 255, 255))

        # 클래스 레이블
        draw.rectangle([rx, ry+rh+2, rx+100, ry+rh+14], fill=(32, 32, 32))
        draw.text((rx+2, ry+rh+3), "Cls:7  Conf:98%", fill=(255, 255, 0))

        # Top-3 패널
        draw.rectangle([w-110, 50, w-5, 105], fill=(16, 24, 32), outline=(80, 80, 80))
        draw.text((w-108, 52), "Top-3:",      fill=(255, 255, 255))
        draw.text((w-108, 63), "1.7: 98%",   fill=(0, 255, 0))
        draw.text((w-108, 74), "2.1:  1%",   fill=(255, 255, 0))
        draw.text((w-108, 85), "3.4:  0%",   fill=(128, 128, 128))

        # 처리 시간
        draw.rectangle([w-110, 110, w-5, 165], fill=(16, 24, 32), outline=(80, 80, 80))
        draw.text((w-108, 112), "Processing:", fill=(255, 255, 255))
        draw.text((w-108, 123), "CNN:  28ms", fill=(0, 255, 255))
        draw.text((w-108, 134), "DMA:   8ms", fill=(0, 255, 255))
        draw.text((w-108, 145), "Total:40ms", fill=(255, 255, 0))

        # 상태 표시줄
        draw.text((4,  h-12), "FPS: 25", fill=(0, 255, 255))
        draw.text((70, h-12), "Lat: 40ms", fill=(0, 255, 255))
        draw.text((w//2-30, h-12), "MNIST Demo", fill=(128, 128, 128))
        draw.text((w-80, h-12), "STATUS: OK", fill=(0, 255, 0))

        img.save("test_final_screen.png")
        print("  저장: test_final_screen.png")

    except Exception as e:
        print(f"  시각화 실패: {e}")
        img.save("test_final_screen.png")


# ── 메인 ─────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Ch22. CNN 결과 HDMI 출력 — 성능 모델\n")

    # Overlay 연산 시간 분해
    roi_w, roi_h = 200, 200
    times = time_overlay_full(roi_w, roi_h)
    print("=== Overlay 연산 시간 분해 ===")
    total_us = 0
    for name, t in times.items():
        print(f"  {name:<28s}: {t:6.1f} us")
        total_us += t
    print(f"  {'합계':<28s}: {total_us:6.1f} us  ({total_us/1000:.1f} ms)")

    compare_flush_strategies(roi_w, roi_h)
    fps_simulation()
    moving_average_sim()
    visualize_final_screen()

    print("\n모든 분석 완료.")
