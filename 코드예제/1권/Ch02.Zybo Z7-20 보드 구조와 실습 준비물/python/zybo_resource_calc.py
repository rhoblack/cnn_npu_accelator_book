# zybo_resource_calc.py
# Zybo Z7-20 보드 리소스 및 메모리 계산기
# Python 3.8 이상, 외부 라이브러리 불필요

import math

# ============================================================
# 1. 보드 스펙 정의 (XC7Z020CLG400-1 기준)
# ============================================================
ZYBO_Z7_20 = {
    "chip":     "XC7Z020CLG400-1",
    "lut":      53_200,        # LUT6 단위
    "ff":      106_400,        # 플립플롭
    "bram_36k":    140,        # BRAM 36Kb 블록 수
    "dsp48e1":     220,        # DSP48E1 (18×25 곱셈기 내장)
    "ddr_mb":    1_024,        # DDR3L 메모리 용량 (MB)
    "ddr_bus_bit":  32,        # DDR 버스 폭 (비트)
    "ddr_speed_mhz": 533,      # DDR3L 클럭 주파수 (MHz)
    "ps_mhz":      667,        # ARM Cortex-A9 최대 클럭 (MHz)
    "pl_typical_mhz": 150,     # PL 영상처리 파이프라인 일반 클럭 (MHz)
    "hp_ports":      4,        # HP0~HP3 개수
}


def bram_capacity_bytes(board: dict) -> int:
    """BRAM 전체 용량을 바이트 단위로 반환한다."""
    # BRAM 36Kb = 36 × 1024 비트 = 36,864 비트 = 4,608 바이트
    bram_per_block_bytes = 36 * 1024 // 8
    return board["bram_36k"] * bram_per_block_bytes


def frame_buffer_size_bytes(width: int, height: int,
                             bytes_per_pixel: int = 2) -> int:
    """단일 프레임 버퍼 크기를 바이트 단위로 반환한다.
    기본 bytes_per_pixel=2 는 YUYV(YUV422) 포맷 기준.
    RGB888 은 3, Grayscale 은 1 사용.
    """
    return width * height * bytes_per_pixel


def max_frames_in_bram(board: dict, width: int, height: int,
                        bytes_per_pixel: int = 2) -> float:
    """BRAM 전체 용량으로 저장 가능한 프레임 수를 반환한다."""
    total_bram  = bram_capacity_bytes(board)
    frame_size  = frame_buffer_size_bytes(width, height, bytes_per_pixel)
    return total_bram / frame_size


def ddr_bandwidth_mbs(board: dict, efficiency: float = 0.70) -> dict:
    """DDR3L 이론/실효 대역폭을 계산한다.
    efficiency: 실효 비율 (일반적으로 0.65~0.75)
    """
    # DDR: 클럭당 2회 전송 (Double Data Rate) × 버스 폭(바이트)
    peak_mbs      = board["ddr_speed_mhz"] * 2 * (board["ddr_bus_bit"] // 8)
    effective_mbs = peak_mbs * efficiency
    return {
        "이론 최대 (MB/s)": peak_mbs,
        "실효치 (MB/s)":    round(effective_mbs),
    }


def max_mac_per_clock(board: dict) -> int:
    """DSP48E1을 모두 사용할 경우 클럭당 최대 MAC 수를 반환한다."""
    return board["dsp48e1"]


def max_mac_per_second(board: dict) -> float:
    """초당 최대 MAC 연산 수를 GMAC/s 단위로 반환한다."""
    mac_per_clock = max_mac_per_clock(board)
    return (mac_per_clock * board["pl_typical_mhz"] * 1e6) / 1e9  # GMAC/s


def line_buffer_brams(width: int, bytes_per_pixel: int = 3,
                       num_lines: int = 3) -> float:
    """
    3×3 컨볼루션 라인 버퍼에 필요한 BRAM 36Kb 블록 수를 반환한다.
    width:          수평 해상도 (픽셀)
    bytes_per_pixel: 픽셀당 바이트
    num_lines:       라인 버퍼 줄 수 (3×3 윈도우는 3줄 필요)
    """
    # 라인 하나의 크기 (바이트)
    line_bytes = width * bytes_per_pixel
    # 전체 라인 버퍼 크기 (바이트)
    total_bytes = line_bytes * num_lines
    # BRAM 36Kb = 4,608 바이트, 올림(ceil) 적용
    return math.ceil(total_bytes / (36 * 1024 // 8))


# ============================================================
# 2. 출력 보고서
# ============================================================
if __name__ == "__main__":
    board = ZYBO_Z7_20
    print("=" * 60)
    print("  Zybo Z7-20 리소스 계산 보고서")
    print("=" * 60)

    # 2-a. 기본 스펙
    print(f"\n[칩 기본 정보]")
    print(f"  칩: {board['chip']}")
    print(f"  LUT:            {board['lut']:>8,} 개")
    print(f"  Flip-Flop:      {board['ff']:>8,} 개")
    print(f"  BRAM 36Kb:      {board['bram_36k']:>8,} 블록")
    print(f"  DSP48E1:        {board['dsp48e1']:>8,} 개")

    # 2-b. BRAM 용량
    total_bram = bram_capacity_bytes(board)
    print(f"\n[BRAM 용량]")
    print(f"  전체: {total_bram:,} bytes "
          f"= {total_bram / 1024:.1f} KB "
          f"= {total_bram / 1024 / 1024:.2f} MB")

    # 2-c. 프레임 버퍼 분석
    resolutions = [(1920, 1080), (1280, 720), (640, 480)]
    print(f"\n[프레임 버퍼 분석 — YUYV(2 byte/pixel)]")
    for w, h in resolutions:
        fs = frame_buffer_size_bytes(w, h, bytes_per_pixel=2)
        fr = max_frames_in_bram(board, w, h, bytes_per_pixel=2)
        print(f"  {w}×{h}: 프레임 1개 = {fs/1024:.1f} KB  "
              f"→ BRAM에 담을 수 있는 프레임 수: {fr:.3f}  "
              f"({'가능' if fr >= 1 else 'BRAM 부족, DDR 필요'})")

    # 2-d. DDR3L 대역폭
    bw = ddr_bandwidth_mbs(board)
    print(f"\n[DDR3L 대역폭]")
    for k, v in bw.items():
        print(f"  {k}: {v:,} MB/s")

    # 2-e. MAC 성능
    print(f"\n[MAC 연산 성능 (PL @ {board['pl_typical_mhz']} MHz)]")
    print(f"  클럭당 최대 MAC:  {max_mac_per_clock(board)} 개 (DSP 전부 활용 시)")
    print(f"  초당 최대 MAC:    {max_mac_per_second(board):.2f} GMAC/s")
    print(f"  (참고: 실제 CNN 설계에서는 DSP 효율 50~70% 가정)")
    print(f"  → 실효 예상:      {max_mac_per_second(board) * 0.6:.2f} GMAC/s")

    # 2-f. 라인 버퍼 BRAM 분석 (보너스)
    print(f"\n[3×3 컨볼루션 라인 버퍼 BRAM 요구량]")
    for w, h in resolutions:
        lb = line_buffer_brams(w, bytes_per_pixel=3, num_lines=3)
        pct = lb / board['bram_36k'] * 100
        print(f"  {w}×{h} RGB888 3줄: {lb} BRAM 블록 ({pct:.1f}% / 140블록)")

    print("=" * 60)
