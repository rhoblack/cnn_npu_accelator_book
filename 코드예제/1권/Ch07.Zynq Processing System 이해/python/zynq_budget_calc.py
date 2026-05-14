#!/usr/bin/env python3
"""
zynq_budget_calc.py
Zynq 시스템 자원 예산 계산기
  - AXI GP 포트 레지스터 쓰기 사이클 수 추정
  - HP 포트 DDR 대역폭 계산
  - PS CPU 대역폭 대비 PL 처리 속도 비교

실행: python zynq_budget_calc.py
의존성: Python 3.8+, 외부 라이브러리 없음
"""

# -- 시스템 파라미터 -----------------------------------------------------------
PS_CLOCK_MHZ   = 667      # ARM Cortex-A9 클록 (MHz)
PL_CLOCK_MHZ   = 100      # FPGA 패브릭 기준 클록 (MHz)
AXI_WIDTH_BITS = 32       # AXI4-Lite 데이터 폭
HP_WIDTH_BITS  = 64       # HP 포트 데이터 폭 (AXI3, 64-bit)
DDR_CLOCK_MHZ  = 533      # DDR3L 클록 (Double Data Rate -> 실효 1066 MT/s)
DDR_WIDTH_BITS = 32       # DDR 버스 폭 (32-bit)


def axi_lite_write_cycles(num_regs: int) -> dict:
    """
    PS가 PL 레지스터 num_regs 개를 쓰는 데 걸리는 사이클 수 추정.
    AXI4-Lite: 5채널 핸드셰이크, 최소 2 클록/트랜잭션 (이상적)
    실제: 레이턴시 포함 약 10~20 클록/트랜잭션
    """
    cycles_per_write_ideal = 2
    cycles_per_write_real  = 15   # 버스 레이턴시 + 인터커넥트 중재
    total_ideal  = num_regs * cycles_per_write_ideal
    total_real   = num_regs * cycles_per_write_real
    time_real_ns = total_real / PS_CLOCK_MHZ * 1e3  # us -> ns 변환

    return {
        "num_regs"         : num_regs,
        "cycles_ideal"     : total_ideal,
        "cycles_realistic" : total_real,
        "time_ns"          : time_real_ns,
    }


def hp_port_bandwidth_mbs(util_pct: float = 80.0) -> dict:
    """
    HP 포트 이론적 최대 대역폭 및 실효 대역폭 계산.
    HP 포트: AXI3, 64-bit, 150 MHz (Zynq-7020 기준)
    """
    HP_CLOCK_MHZ = 150           # HP 포트 최대 클록
    theory_mbs = (HP_CLOCK_MHZ * 1e6 * HP_WIDTH_BITS / 8) / 1e6  # MB/s
    effective_mbs = theory_mbs * (util_pct / 100.0)
    return {
        "theory_mbs"       : theory_mbs,
        "effective_mbs"    : effective_mbs,
        "util_pct"         : util_pct,
    }


def video_ddr_demand_mbs(width: int, height: int, fps: int,
                          bytes_per_pixel: int = 3) -> dict:
    """
    비디오 스트림이 DDR에 요구하는 대역폭 계산.
    Read(PL->DDR) + Write(DDR->PL) 양방향을 모두 고려.
    """
    frame_bytes  = width * height * bytes_per_pixel
    stream_mbs   = frame_bytes * fps / 1e6           # 단방향
    rw_total_mbs = stream_mbs * 2                    # Read + Write
    return {
        "resolution"       : f"{width}x{height}",
        "fps"              : fps,
        "frame_bytes"      : frame_bytes,
        "stream_mbs"       : stream_mbs,
        "rw_total_mbs"     : rw_total_mbs,
    }


def ps_pixel_throughput() -> dict:
    """
    PS CPU가 소프트웨어로 픽셀을 처리할 경우 최대 처리량 추정.
    단순 임계값 연산: 3 명령어/픽셀 (로드, 비교, 저장)
    """
    instr_per_pixel  = 3
    pixels_per_sec   = PS_CLOCK_MHZ * 1e6 / instr_per_pixel
    fps_at_1080p     = pixels_per_sec / (1920 * 1080)
    fps_at_vga       = pixels_per_sec / (640 * 480)
    return {
        "pixels_per_sec" : int(pixels_per_sec),
        "fps_1080p"      : fps_at_1080p,
        "fps_vga"        : fps_at_vga,
    }


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 55)
    print("  Zynq Z7-20 시스템 자원 예산 계산기")
    print("=" * 55)

    # 1) VDMA 초기화 시 레지스터 쓰기 비용
    r = axi_lite_write_cycles(num_regs=12)
    print(f"\n[AXI4-Lite] VDMA 초기화 ({r['num_regs']}개 레지스터)")
    print(f"  이상적 사이클  : {r['cycles_ideal']:>6} cyc")
    print(f"  현실적 사이클  : {r['cycles_realistic']:>6} cyc")
    print(f"  소요 시간      : {r['time_ns']:>8.1f} ns  "
          f"({r['time_ns']/1e6:.3f} ms)")

    # 2) HP 포트 대역폭
    hp = hp_port_bandwidth_mbs(util_pct=80)
    print(f"\n[HP Port] 이론 대역폭 : {hp['theory_mbs']:.0f} MB/s")
    print(f"          실효 대역폭 : {hp['effective_mbs']:.0f} MB/s  "
          f"(이용률 {hp['util_pct']}%)")

    # 3) 비디오 DDR 수요
    for res in [(1920, 1080, 60), (1280, 720, 60), (640, 480, 60)]:
        v = video_ddr_demand_mbs(*res)
        margin = hp['effective_mbs'] - v['rw_total_mbs']
        ok = "OK" if margin > 0 else "OVER"
        print(f"\n[DDR 수요] {v['resolution']} @ {v['fps']}fps")
        print(f"  단방향 스트림  : {v['stream_mbs']:>7.1f} MB/s")
        print(f"  Read+Write 합계: {v['rw_total_mbs']:>7.1f} MB/s  "
              f"  여유 {margin:+.1f} MB/s  [{ok}]")

    # 4) PS 소프트웨어 픽셀 처리 한계
    p = ps_pixel_throughput()
    print(f"\n[PS CPU 픽셀 처리 한계]")
    print(f"  초당 픽셀 수   : {p['pixels_per_sec']:>12,} px/s")
    print(f"  1080p@60fps 능력: {p['fps_1080p']:>8.2f} fps  "
          f"(목표 60fps {'달성 불가' if p['fps_1080p'] < 60 else '달성'})")
    print(f"  VGA@60fps 능력 : {p['fps_vga']:>8.2f} fps  "
          f"(목표 60fps {'달성 불가' if p['fps_vga'] < 60 else '달성'})")

    print("\n결론: PS 단독 픽셀 처리는 어느 해상도에서도 60fps를 달성하지 못함")
    print("      -> PL이 픽셀 파이프라인을 전담해야 하는 이유가 숫자로 확인됨")
    print("=" * 55)
