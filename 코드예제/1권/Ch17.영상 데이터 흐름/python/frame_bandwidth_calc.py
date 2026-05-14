#!/usr/bin/env python3
"""
frame_bandwidth_calc.py
해상도별 프레임 크기 및 DDR 메모리 대역폭 계산기
1권 Chapter 17 -- 영상 데이터 흐름

기능:
  - 해상도별 픽셀 수, 프레임 크기(B/MB), DDR 대역폭 계산
  - 읽기(MM2S) + 쓰기(S2MM) 동시 대역폭 vs DDR 최대값 비교
  - CNN 추론 대역폭 추가 시 여유율 계산

실행: python frame_bandwidth_calc.py
의존성: Python 3.8+ (표준 라이브러리만 사용)
"""


def calc_frame_params(name: str, w: int, h: int,
                      fps: int = 60, bpp: int = 3,
                      ddr_max_mb: float = 1600.0,
                      cnn_bw_mb: float = 0.0) -> dict:
    """
    단일 해상도의 영상 파라미터를 계산하여 dict로 반환한다.

    Args:
        name      : 해상도 이름 (예: "HD 720p")
        w, h      : 가로 x 세로 픽셀 수
        fps       : 초당 프레임 수
        bpp       : 바이트/픽셀 (RGB888 = 3)
        ddr_max_mb: DDR 이론 최대 대역폭 (MB/s)
        cnn_bw_mb : CNN 추론에 필요한 추가 대역폭 (MB/s)
    """
    pixels     = w * h
    frame_b    = pixels * bpp
    frame_mb   = frame_b / (1024 ** 2)
    # VDMA: S2MM(쓰기) + MM2S(읽기) 동시 동작
    vdma_bw_b  = frame_b * fps * 2
    vdma_bw_mb = vdma_bw_b / (1024 ** 2)
    total_bw_mb = vdma_bw_mb + cnn_bw_mb
    margin_pct  = (ddr_max_mb - total_bw_mb) / ddr_max_mb * 100.0

    return {
        "name"       : name,
        "width"      : w,
        "height"     : h,
        "fps"        : fps,
        "pixels"     : pixels,
        "frame_b"    : frame_b,
        "frame_mb"   : frame_mb,
        "vdma_bw_mb" : vdma_bw_mb,
        "total_bw_mb": total_bw_mb,
        "margin_pct" : margin_pct,
    }


def print_table(results: list, cnn_bw_mb: float = 0.0) -> None:
    """계산 결과를 표 형식으로 출력한다."""
    hdr = (f"{'해상도':10s} {'픽셀수':>10s} {'프레임(B)':>12s} "
           f"{'프레임(MB)':>10s} {'VDMA BW(MB/s)':>14s} "
           f"{'합계 BW':>10s} {'여유율':>8s}")
    print(hdr)
    print("-" * len(hdr))

    for r in results:
        ok = "OK" if r["margin_pct"] > 0 else "OVER"
        print(f"{r['name']:10s} {r['pixels']:>10,} {r['frame_b']:>12,} "
              f"{r['frame_mb']:>10.2f} {r['vdma_bw_mb']:>14.1f} "
              f"{r['total_bw_mb']:>10.1f} {r['margin_pct']:>7.1f}% [{ok}]")


def main() -> None:
    print("=" * 70)
    print(" Frame Size & DDR Bandwidth Calculator")
    print(" Zybo Z7-20 / RGB888 / 60fps / DDR3 max 1600 MB/s")
    print("=" * 70)

    resolutions = [
        ("VGA  480p",  640,  480),
        ("HD   720p", 1280,  720),
        ("FHD 1080p", 1920, 1080),
    ]

    DDR_MAX = 1600.0   # MB/s (Zybo Z7-20 DDR3 이론 최대)

    # --- 케이스 1: VDMA만 (CNN 없음) ---
    print("\n[케이스 1] VDMA S2MM + MM2S만 (CNN 추론 없음)")
    results = [calc_frame_params(n, w, h, ddr_max_mb=DDR_MAX)
               for n, w, h in resolutions]
    print_table(results)

    # --- 케이스 2: VDMA + CNN 추론 200 MB/s ---
    CNN_BW = 200.0
    print(f"\n[케이스 2] VDMA + CNN 추론 ({CNN_BW:.0f} MB/s 추가)")
    results2 = [calc_frame_params(n, w, h, ddr_max_mb=DDR_MAX, cnn_bw_mb=CNN_BW)
                for n, w, h in resolutions]
    print_table(results2, cnn_bw_mb=CNN_BW)

    # --- AXI4-Stream 타이밍 정보 ---
    print("\n[AXI4-Stream 타이밍 (CEA-861 기준)]")
    timings = [
        ("VGA  480p",  640,  480,  800, 525, 25.175),
        ("HD   720p", 1280,  720, 1650, 750, 74.25),
        ("FHD 1080p", 1920, 1080, 2200, 1125, 148.5),
    ]
    print(f"{'해상도':10s} {'H Total':>8s} {'V Total':>8s} "
          f"{'Pclk(MHz)':>10s} {'라인주기(us)':>12s} {'프레임주기(ms)':>14s}")
    print("-" * 65)
    for name, h_act, v_act, h_tot, v_tot, pclk in timings:
        line_us   = h_tot / pclk           # 라인 주기 (us)
        frame_ms  = h_tot * v_tot / pclk / 1000.0  # 프레임 주기 (ms)
        print(f"{name:10s} {h_tot:>8d} {v_tot:>8d} "
              f"{pclk:>10.3f} {line_us:>12.2f} {frame_ms:>14.3f}")


if __name__ == "__main__":
    main()
