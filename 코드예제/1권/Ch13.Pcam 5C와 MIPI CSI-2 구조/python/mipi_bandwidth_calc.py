#!/usr/bin/env python3
"""
mipi_bandwidth_calc.py
MIPI CSI-2 대역폭 계산기
1권 Chapter 13 — Pcam 5C와 MIPI CSI-2 구조

OV5640의 해상도, 프레임율, 픽셀 포맷, Lane 수 조합에서
아래 항목을 계산한다:
  - 필요 픽셀 데이터 대역폭 (Mbps)
  - 프로토콜 오버헤드 포함 총 요구 대역폭
  - Lane당 요구 비트레이트 (Mbps)
  - D-PHY 클록 주파수 (MHz, DDR)
  - Zynq-7000 실용 한계(1 Gbps/Lane) 초과 여부

추가 기능:
  - YUV422 -> RGB888 변환 공식 검증

실행: python mipi_bandwidth_calc.py
의존성: Python 3.8+, 외부 라이브러리 없음
"""

# -- 픽셀 포맷 정보 -----------------------------------------------------------
PIXEL_FORMATS = {
    "RAW8"   : {"bits_per_pixel": 8,  "dt": 0x2A},
    "RAW10"  : {"bits_per_pixel": 10, "dt": 0x2B},
    "YUV422" : {"bits_per_pixel": 16, "dt": 0x1E},   # YUYV: 8+8 = 16 bits/pixel
    "RGB888" : {"bits_per_pixel": 24, "dt": 0x24},
    "RGB565" : {"bits_per_pixel": 16, "dt": 0x22},
}

# -- D-PHY 파라미터 -----------------------------------------------------------
# 프로토콜 오버헤드 (헤더, 패딩, blanking 포함) 약 20%
DPHY_OVERHEAD_FACTOR = 1.20
# Zynq-7000 MIPI RX 실용 한계 (Gbps/Lane)
DPHY_MAX_GBPS_PER_LANE = 1.0


def calc_mipi_bandwidth(
    width: int, height: int, fps: int,
    fmt: str, lanes: int,
    overhead: float = DPHY_OVERHEAD_FACTOR,
) -> dict:
    """
    MIPI CSI-2 대역폭 요구량을 계산한다.

    Parameters
    ----------
    width, height : int
        출력 해상도 (픽셀)
    fps : int
        초당 프레임 수
    fmt : str
        픽셀 포맷 ("RAW8", "RAW10", "YUV422", "RGB888", "RGB565")
    lanes : int
        사용하는 D-PHY 데이터 Lane 수 (1 또는 2)
    overhead : float
        프로토콜 오버헤드 배수 (기본 1.20 = 20%)

    Returns
    -------
    dict with keys: resolution, fps, format, bpp, lanes,
                    pixel_bw_mbps, required_mbps, lane_bw_mbps,
                    dphy_clk_mhz, feasible
    """
    if fmt not in PIXEL_FORMATS:
        return {"error": f"알 수 없는 포맷: {fmt}. 가능한 포맷: {list(PIXEL_FORMATS)}"}

    bpp = PIXEL_FORMATS[fmt]["bits_per_pixel"]

    # 순수 이미지 데이터 대역폭
    pixel_bw_mbps = (width * height * bpp * fps) / 1e6

    # 프로토콜 오버헤드 포함
    required_mbps = pixel_bw_mbps * overhead

    # Lane당 요구 비트레이트
    lane_bw_mbps = required_mbps / lanes

    # D-PHY DDR 클록 주파수 (비트레이트 = 2 * 클록, DDR)
    dphy_clk_mhz = lane_bw_mbps / 2.0

    # Zynq-7000 실용 한계 초과 여부
    feasible = (lane_bw_mbps / 1000.0) <= DPHY_MAX_GBPS_PER_LANE

    return {
        "resolution"    : f"{width}x{height}",
        "fps"           : fps,
        "format"        : fmt,
        "bpp"           : bpp,
        "lanes"         : lanes,
        "pixel_bw_mbps" : pixel_bw_mbps,
        "required_mbps" : required_mbps,
        "lane_bw_mbps"  : lane_bw_mbps,
        "dphy_clk_mhz"  : dphy_clk_mhz,
        "feasible"      : feasible,
    }


def yuv422_to_rgb888(Y: int, Cb: int, Cr: int) -> tuple:
    """
    YUV422(BT.601) -> RGB888 변환 (클리핑 포함).

    OV5640 YUV422 출력을 HDMI RGB888로 변환할 때 사용하는 공식.
    PL의 color space converter IP와 동일한 계수를 사용한다.

    Parameters
    ----------
    Y : int   [0, 255]
    Cb : int  [0, 255]
    Cr : int  [0, 255]

    Returns
    -------
    (R, G, B) : tuple of int, each in [0, 255]
    """
    def clamp(v: float) -> int:
        return max(0, min(255, int(v + 0.5)))

    R = clamp(Y + 1.402  * (Cr - 128))
    G = clamp(Y - 0.3441 * (Cb - 128) - 0.7141 * (Cr - 128))
    B = clamp(Y + 1.772  * (Cb - 128))
    return R, G, B


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 65)
    print("  MIPI CSI-2 대역폭 계산기 (OV5640 / Pcam 5C)")
    print("=" * 65)

    # 1) 다양한 모드 대역폭 비교
    modes = [
        (640,  480,  60, "YUV422", 1),   # VGA 1-lane
        (1280, 720,  60, "YUV422", 2),   # 720p 2-lane
        (1920, 1080, 30, "YUV422", 2),   # 1080p30 2-lane
        (1920, 1080, 60, "YUV422", 2),   # 1080p60 2-lane
        (1280, 720,  60, "RAW10",  2),   # 720p RAW10 2-lane
    ]

    print(f"\n{'해상도':<14} {'FPS':>4} {'포맷':<8} {'Lane':>4} "
          f"{'픽셀BW':>10} {'Lane BW':>10} {'DPHY CLK':>10} {'가능여부':>8}")
    print("-" * 65)
    for w, h, f, fmt, l in modes:
        r = calc_mipi_bandwidth(w, h, f, fmt, l)
        if "error" in r:
            print(f"  오류: {r['error']}")
            continue
        ok = "OK" if r["feasible"] else "OVER"
        print(f"{r['resolution']:<14} {r['fps']:>4} {r['format']:<8} "
              f"{r['lanes']:>4} {r['pixel_bw_mbps']:>8.0f}Mbps "
              f"{r['lane_bw_mbps']:>8.0f}Mbps "
              f"{r['dphy_clk_mhz']:>8.0f}MHz "
              f"{ok:>8}")

    # 2) YUV422 -> RGB888 변환 예시
    print("\n[YUV422 -> RGB888 변환 예시]")
    yuv_samples = [
        (128, 128, 128, "중간 회색"),
        (76,  85,  255, "순수 빨강 근사"),
        (149, 44,  21,  "순수 초록 근사"),
        (29,  255, 107, "순수 파랑 근사"),
    ]
    for Y, Cb, Cr, label in yuv_samples:
        R, G, B = yuv422_to_rgb888(Y, Cb, Cr)
        print(f"  YUV({Y:3},{Cb:3},{Cr:3}) -> RGB({R:3},{G:3},{B:3})  [{label}]")

    # 3) 1280x720 60fps YUV422 상세 분석
    print("\n[상세 분석: 1280x720 60fps YUV422 2-lane]")
    r = calc_mipi_bandwidth(1280, 720, 60, "YUV422", 2)
    print(f"  픽셀 데이터 대역폭   : {r['pixel_bw_mbps']:.1f} Mbps")
    print(f"  프로토콜 오버헤드 20%: +{r['pixel_bw_mbps'] * 0.20:.1f} Mbps")
    print(f"  총 요구 대역폭       : {r['required_mbps']:.1f} Mbps")
    print(f"  Lane당 비트레이트    : {r['lane_bw_mbps']:.1f} Mbps")
    print(f"  D-PHY 클록 주파수    : {r['dphy_clk_mhz']:.1f} MHz (DDR)")
    print(f"  Zynq-7000 한계 1Gbps/Lane: "
          f"{'충분' if r['feasible'] else '초과'}")

    print("=" * 65)
