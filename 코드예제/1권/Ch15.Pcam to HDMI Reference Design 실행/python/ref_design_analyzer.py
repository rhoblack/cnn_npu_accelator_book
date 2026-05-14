#!/usr/bin/env python3
"""
ref_design_analyzer.py
Reference Design 구조 분석 도구
1권 Chapter 15 — Pcam to HDMI Reference Design 실행

기능:
  1) 프레임 버퍼 DDR 메모리 레이아웃 계산
  2) AXI VDMA 대역폭 요구사항 검증
  3) AXI HP 포트 버스 경합 분석

실행: python ref_design_analyzer.py
의존성: Python 3.8+, dataclasses (표준 라이브러리)
"""

from dataclasses import dataclass


# -- 비디오 포맷 정의 ----------------------------------------------------------
@dataclass
class VideoFormat:
    """비디오 포맷 파라미터."""
    name: str
    width: int
    height: int
    fps: int
    bytes_per_pixel: int = 3   # RGB888 기본

    @property
    def stride(self) -> int:
        """라인당 바이트 수 (bytes per line)."""
        return self.width * self.bytes_per_pixel

    @property
    def frame_size_bytes(self) -> int:
        """프레임 1장의 바이트 크기."""
        return self.stride * self.height

    @property
    def frame_size_mb(self) -> float:
        """프레임 1장의 MB 크기."""
        return self.frame_size_bytes / (1024 * 1024)

    @property
    def bandwidth_mbps(self) -> float:
        """단방향(읽기 또는 쓰기) 스트림 대역폭 (MB/s)."""
        return self.frame_size_bytes * self.fps / (1024 * 1024)


# -- 프레임 버퍼 레이아웃 계산 ------------------------------------------------
def print_frame_buffer_layout(fmt: VideoFormat,
                               num_frames: int = 3,
                               base_addr: int = 0x1A000000) -> None:
    """프레임 버퍼 DDR 메모리 배치를 출력한다."""
    total_mb = fmt.frame_size_mb * num_frames

    print(f"\n[Frame Buffer Layout]  {fmt.name}")
    print(f"  Resolution : {fmt.width} x {fmt.height}  @{fmt.fps}fps")
    print(f"  Stride     : {fmt.stride:,} bytes  ({fmt.stride/1024:.2f} KB/line)")
    print(f"  Frame size : {fmt.frame_size_bytes:,} bytes  ({fmt.frame_size_mb:.2f} MB)")
    print(f"  Buffers    : {num_frames}")
    print(f"  Total DDR  : {total_mb:.2f} MB")
    print()

    for i in range(num_frames):
        start = base_addr + i * fmt.frame_size_bytes
        end   = start + fmt.frame_size_bytes - 1
        print(f"  0x{start:08X} ~ 0x{end:08X}  Frame Buffer {i}  "
              f"({fmt.frame_size_mb:.2f} MB)")

    next_available = base_addr + num_frames * fmt.frame_size_bytes
    print(f"  0x{next_available:08X}               (next available)")


# -- VDMA 대역폭 분석 ---------------------------------------------------------
def analyze_vdma_bandwidth(fmt: VideoFormat, num_frames: int = 3) -> None:
    """VDMA S2MM + MM2S 총 대역폭을 AXI HP 포트 한계와 비교한다."""
    bw_write = fmt.bandwidth_mbps       # S2MM: 카메라 -> DDR
    bw_read  = fmt.bandwidth_mbps       # MM2S: DDR -> 디스플레이
    bw_total = bw_write + bw_read

    # Zybo Z7-20: AXI HP Port 이론 최대 (AXI3 @ 150MHz x 8 bytes = 1200 MB/s)
    HP_MAX_MBPS = 1200.0

    print(f"\n[VDMA Bandwidth Analysis]  {fmt.name}")
    print(f"  S2MM (camera -> DDR) : {bw_write:7.1f} MB/s")
    print(f"  MM2S (DDR -> display): {bw_read:7.1f} MB/s")
    print(f"  Total                : {bw_total:7.1f} MB/s")
    print(f"  AXI HP max           : {HP_MAX_MBPS:.0f} MB/s")
    util = bw_total / HP_MAX_MBPS * 100.0
    status = "OK" if util < 70.0 else "WARNING"
    print(f"  HP utilization       : {util:.1f}%  [{status}]")

    if util > 70.0:
        print("  -> HP Port 부하 높음. S2MM(HP0) + MM2S(HP1) 분리 배치 권장.")


# -- AXI 버스 경합 분석 -------------------------------------------------------
def analyze_axi_contention(fmt: VideoFormat) -> None:
    """
    S2MM과 MM2S가 동일 HP 포트를 공유할 때 실효 대역폭 감소를 추정한다.
    단순 50:50 분할 + AXI Interconnect 오버헤드 15% 가정.
    """
    bw_each = fmt.bandwidth_mbps
    # 50:50 분할 후 각 채널이 받는 실효 대역폭 (오버헤드 +15%)
    effective_per_ch = (bw_each * 2 / 2) / 1.15

    print(f"\n[AXI Bus Contention Analysis]  {fmt.name}")
    print(f"  S2MM 요구 대역폭  : {bw_each:.1f} MB/s")
    print(f"  MM2S 요구 대역폭  : {bw_each:.1f} MB/s")
    print(f"  HP 공유 시 실효BW : {effective_per_ch:.1f} MB/s/ch (추정, 15% 오버헤드)")

    if effective_per_ch < bw_each:
        deficit = bw_each - effective_per_ch
        print(f"  대역폭 부족 가능  : {deficit:.1f} MB/s -> 화면 깨짐 위험")
        print("  -> 해결: HP0(S2MM) + HP1(MM2S) 분리 배치 권장")
    else:
        print("  대역폭 여유 확인 -> 정상 동작 예상")


# -- 비디오 포맷 목록 ----------------------------------------------------------
FORMATS = [
    VideoFormat("VGA   480p 60Hz",  640,  480, 60),
    VideoFormat("720p       60Hz", 1280,  720, 60),
    VideoFormat("1080p      30Hz", 1920, 1080, 30),
    VideoFormat("1080p      60Hz", 1920, 1080, 60),
]

# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print(" Reference Design Memory & Bandwidth Analyzer")
    print(" Zybo Z7-20 / AXI VDMA / RGB888 Triple Buffer")
    print("=" * 60)

    for fmt in FORMATS:
        print_frame_buffer_layout(fmt, num_frames=3, base_addr=0x1A000000)
        analyze_vdma_bandwidth(fmt, num_frames=3)
        analyze_axi_contention(fmt)
        print("-" * 60)
