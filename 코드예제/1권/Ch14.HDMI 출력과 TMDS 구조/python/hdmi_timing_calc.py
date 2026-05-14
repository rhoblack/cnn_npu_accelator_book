#!/usr/bin/env python3
"""
hdmi_timing_calc.py
HDMI 비디오 타이밍 계산기 + TMDS 인코딩 시뮬레이터
1권 Chapter 14 — HDMI 출력과 TMDS 구조

기능:
  1) 표준 해상도별 Pixel Clock, H/V total, TMDS 비트레이트 계산
  2) TMDS 8b/10b 인코딩 원리 시뮬레이션 (1채널 기준, 단순화 버전)
  3) rgb2dvi용 MMCM 출력 클록 추천 값

실행: python hdmi_timing_calc.py
의존성: Python 3.8+, dataclasses (표준 라이브러리)
"""

from dataclasses import dataclass


# -- 비디오 타이밍 구조체 (CEA-861 표준) --------------------------------------
@dataclass
class VideoTiming:
    """단일 비디오 타이밍 파라미터 집합."""
    name: str
    h_active: int
    v_active: int
    fps: int
    h_fp: int    # Horizontal Front Porch (픽셀)
    h_sync: int  # Horizontal Sync Width (픽셀)
    h_bp: int    # Horizontal Back Porch (픽셀)
    v_fp: int    # Vertical Front Porch (라인)
    v_sync: int  # Vertical Sync Width (라인)
    v_bp: int    # Vertical Back Porch (라인)

    @property
    def h_total(self) -> int:
        """총 수평 픽셀 수 (블랭킹 포함)."""
        return self.h_active + self.h_fp + self.h_sync + self.h_bp

    @property
    def v_total(self) -> int:
        """총 수직 라인 수 (블랭킹 포함)."""
        return self.v_active + self.v_fp + self.v_sync + self.v_bp

    @property
    def pixel_clock_mhz(self) -> float:
        """픽셀 클록 (MHz) = H_total * V_total * fps."""
        return self.h_total * self.v_total * self.fps / 1e6

    @property
    def serial_clock_mhz(self) -> float:
        """rgb2dvi SerialClk = PixelClk * 5 (TMDS 직렬화 배수)."""
        return self.pixel_clock_mhz * 5.0

    @property
    def tmds_bps_per_channel(self) -> float:
        """TMDS 채널당 비트레이트 (Mbps) = PixelClk * 10 (8b/10b)."""
        return self.pixel_clock_mhz * 10.0


# -- CEA-861 표준 타이밍 테이블 -----------------------------------------------
TIMINGS = {
    "VGA 60Hz": VideoTiming(
        "640x480 60Hz", 640, 480, 60,
        h_fp=16,  h_sync=96,  h_bp=48,
        v_fp=10,  v_sync=2,   v_bp=33,
    ),
    "720p 60Hz": VideoTiming(
        "1280x720 60Hz", 1280, 720, 60,
        h_fp=110, h_sync=40,  h_bp=220,
        v_fp=5,   v_sync=5,   v_bp=20,
    ),
    "1080p 30Hz": VideoTiming(
        "1920x1080 30Hz", 1920, 1080, 30,
        h_fp=88,  h_sync=44,  h_bp=148,
        v_fp=4,   v_sync=5,   v_bp=36,
    ),
    "1080p 60Hz": VideoTiming(
        "1920x1080 60Hz", 1920, 1080, 60,
        h_fp=88,  h_sync=44,  h_bp=148,
        v_fp=4,   v_sync=5,   v_bp=36,
    ),
}


def print_timing_table() -> None:
    """비디오 타이밍 정보 테이블 출력."""
    print("\n[비디오 타이밍 테이블]")
    hdr = (f"{'해상도':<20} {'H_total':>8} {'V_total':>8} "
           f"{'PixelClk':>10} {'SerialClk':>11} {'TMDS/Ch':>10}")
    print(hdr)
    print("-" * 70)
    for key, t in TIMINGS.items():
        print(f"{t.name:<20} {t.h_total:>8} {t.v_total:>8} "
              f"{t.pixel_clock_mhz:>8.3f}MHz "
              f"{t.serial_clock_mhz:>9.3f}MHz "
              f"{t.tmds_bps_per_channel:>8.1f}Mbps")


def tmds_bandwidth_analysis(t: VideoTiming) -> None:
    """주어진 타이밍에 대한 TMDS 대역폭 상세 분석."""
    active_pixels = t.h_active * t.v_active * t.fps
    total_pixels  = t.h_total  * t.v_total  * t.fps
    blanking_pct  = (1 - active_pixels / total_pixels) * 100

    print(f"\n[{t.name} TMDS 분석]")
    print(f"  Active 픽셀/초   : {active_pixels:>12,}")
    print(f"  Total 픽셀/초    : {total_pixels:>12,}  (blanking {blanking_pct:.1f}%)")
    print(f"  Pixel Clock      : {t.pixel_clock_mhz:.3f} MHz")
    print(f"  SerialClk (x5)   : {t.serial_clock_mhz:.3f} MHz")
    print(f"  TMDS bit rate    : {t.tmds_bps_per_channel:.1f} Mbps/채널")
    print(f"  총 TMDS 대역폭   : {t.tmds_bps_per_channel * 3:.1f} Mbps  (3채널 R+G+B)")


def count_ones(val: int, bits: int = 8) -> int:
    """val의 하위 bits 비트에서 1의 개수를 반환한다."""
    return bin(val & ((1 << bits) - 1)).count('1')


def tmds_encode(data_byte: int) -> tuple:
    """
    TMDS 8b/10b 인코딩 시뮬레이션 (단순화 버전).

    실제 TMDS 인코딩의 DC 균형 누적 카운터 상태를 단순화하여
    교육 목적으로 구현했다. 실제 RGB2DVI IP의 동작과는 세부가 다를 수 있다.

    Parameters
    ----------
    data_byte : int
        인코딩할 8비트 데이터 (0~255)

    Returns
    -------
    (encoded_10bit : int, num_transitions : int)
    """
    # 1단계: q_m 계산 (XOR 또는 XNOR 방식 선택)
    q_m = [0] * 9
    q_m[0] = (data_byte >> 0) & 1

    ones = count_ones(data_byte)
    use_xnor = (ones > 4) or (ones == 4 and not (data_byte & 1))

    for i in range(1, 8):
        bit_i = (data_byte >> i) & 1
        if use_xnor:
            q_m[i] = q_m[i-1] ^ bit_i ^ 1   # XNOR
        else:
            q_m[i] = q_m[i-1] ^ bit_i        # XOR
    q_m[8] = 0 if use_xnor else 1

    # 2단계: DC 균형 (단순화: 1이 많으면 비트 반전)
    ones_in_qm = sum(q_m[:8])
    if ones_in_qm > 4:
        q_out = [(q_m[i] ^ 1) for i in range(8)] + [q_m[8], 1]
    else:
        q_out = q_m[:8] + [q_m[8], 0]

    # 비트 리스트를 정수로 변환
    encoded = sum(q_out[i] << i for i in range(10))

    # 전이(0->1, 1->0) 횟수 계산
    transitions = sum(1 for i in range(1, 10) if q_out[i] != q_out[i-1])

    return encoded, transitions


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 70)
    print("  HDMI 비디오 타이밍 계산기 + TMDS 인코딩 시뮬레이터")
    print("=" * 70)

    # 1) 타이밍 테이블
    print_timing_table()

    # 2) 상세 대역폭 분석
    tmds_bandwidth_analysis(TIMINGS["720p 60Hz"])
    tmds_bandwidth_analysis(TIMINGS["1080p 60Hz"])

    # 3) TMDS 8b/10b 인코딩 예시
    print("\n[TMDS 8b/10b 인코딩 예시]")
    test_bytes = [0x00, 0xFF, 0xAA, 0x55, 0x80, 0x7F]
    print(f"{'입력(8b)':>14} {'출력(10b)':>12} {'전이횟수':>8}")
    print("-" * 38)
    for b in test_bytes:
        enc, trans = tmds_encode(b)
        print(f"  0x{b:02X} ({b:08b}) -> {enc:010b}  전이={trans}")

    # 4) rgb2dvi MMCM 추천 설정
    print("\n[720p 60Hz -> rgb2dvi MMCM 설정 추천]")
    t720 = TIMINGS["720p 60Hz"]
    print(f"  PixelClk  (MMCM 출력 CLK0): {t720.pixel_clock_mhz:.3f} MHz")
    print(f"  SerialClk (MMCM 출력 CLK1): {t720.serial_clock_mhz:.3f} MHz")
    print(f"  CLK0 : CLK1 비율 = 1 : 5")
    print(f"  Vivado MMCM 설정: CLK0_DIVIDE = 5, CLK1_DIVIDE = 1 (또는 반대)")

    print("=" * 70)
