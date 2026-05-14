# bandwidth_calc.py
# Zybo Z7-20 영상처리 시스템 대역폭 계산기
# 이 챕터에서는 개념 이해용으로만 사용. 실행 환경: Python 3.8+

def calc_video_bandwidth(width: int, height: int, fps: int,
                         bytes_per_pixel: int = 3) -> dict:
    """
    영상처리 시스템의 대역폭 요구사항을 계산한다.

    Args:
        width:           수평 해상도 (픽셀)
        height:          수직 해상도 (픽셀)
        fps:             초당 프레임 수
        bytes_per_pixel: 픽셀당 바이트 (RGB888=3, YUV422=2, Grayscale=1)

    Returns:
        dict: 계산 결과 딕셔너리
    """
    pixels_per_frame   = width * height
    pixels_per_second  = pixels_per_frame * fps
    bytes_per_second   = pixels_per_second * bytes_per_pixel
    mbps               = bytes_per_second / 1e6         # MB/s
    gbps               = bytes_per_second * 8 / 1e9     # Gbps

    # DDR3L 이론 대역폭: 533MHz × 2(DDR) × 4byte(32-bit bus)
    ddr3_peak_mbps     = 533 * 2 * 4 * 1000            # KB/s → MB/s
    ddr3_effective_mbps= ddr3_peak_mbps * 0.70          # 실효 70% 가정

    # VDMA는 Write + Read 두 채널 → 2배
    vdma_total_mbps    = mbps * 2

    return {
        "해상도":               f"{width}x{height}@{fps}fps",
        "픽셀/초 (Mpixel/s)":   f"{pixels_per_second / 1e6:.1f}",
        "데이터 대역폭 (MB/s)": f"{mbps:.1f}",
        "데이터 대역폭 (Gbps)": f"{gbps:.2f}",
        "VDMA 합계 (MB/s)":     f"{vdma_total_mbps:.1f}",
        "DDR3 이론 최대 (MB/s)":f"{ddr3_peak_mbps:.0f}",
        "DDR3 실효치 (MB/s)":   f"{ddr3_effective_mbps:.0f}",
        "DDR3 여유 (MB/s)":     f"{ddr3_effective_mbps - vdma_total_mbps:.0f}",
        "대역폭 충족":          "OK" if ddr3_effective_mbps > vdma_total_mbps else "FAIL",
    }


def calc_cpu_pixel_throughput(cpu_mhz: int, ops_per_pixel: int) -> dict:
    """
    CPU가 픽셀당 주어진 연산 수로 처리할 수 있는 최대 픽셀/초를 계산한다.

    Args:
        cpu_mhz:        CPU 클럭 주파수 (MHz)
        ops_per_pixel:  픽셀당 필요한 연산 수 (단순 산술 기준)

    Returns:
        dict: 처리량 및 1080p@60fps 처리 가능 여부
    """
    max_pixels_per_sec = (cpu_mhz * 1e6) / ops_per_pixel
    target_1080p60     = 1920 * 1080 * 60           # ≈ 124.4 Mpixel/s

    return {
        "CPU":                  f"ARM Cortex-A9 @ {cpu_mhz} MHz",
        "픽셀당 연산 수":       ops_per_pixel,
        "최대 처리량 (Mpix/s)": f"{max_pixels_per_sec / 1e6:.1f}",
        "1080p@60fps 가능":     "OK" if max_pixels_per_sec >= target_1080p60 else "FAIL",
    }


if __name__ == "__main__":
    print("=" * 55)
    print("  Zybo Z7-20 영상처리 대역폭 계산기")
    print("=" * 55)

    # --- 1080p@60fps 분석 ---
    result = calc_video_bandwidth(1920, 1080, 60, bytes_per_pixel=3)
    print("\n[1080p@60fps RGB888 대역폭]")
    for k, v in result.items():
        print(f"  {k:30s}: {v}")

    # --- CPU 처리 한계 ---
    print("\n[CPU 픽셀 처리 한계 분석]")
    filters = {
        "RGB->Grayscale (5 ops)": 5,
        "Threshold      (2 ops)": 2,
        "Sobel Filter  (30 ops)": 30,
    }
    for name, ops in filters.items():
        r = calc_cpu_pixel_throughput(667, ops)
        print(f"\n  필터: {name}")
        for k, v in r.items():
            print(f"    {k:30s}: {v}")

    # --- 다양한 해상도 비교 ---
    print("\n[해상도별 대역폭 비교]")
    resolutions = [(640, 480, 60), (1280, 720, 60), (1920, 1080, 60)]
    for w, h, f in resolutions:
        r = calc_video_bandwidth(w, h, f)
        print(f"  {r['해상도']:20s} | {r['데이터 대역폭 (MB/s)']:>8s} MB/s"
              f" | DDR3 여유: {r['DDR3 여유 (MB/s)']:>8s} MB/s"
              f" | {r['대역폭 충족']}")
