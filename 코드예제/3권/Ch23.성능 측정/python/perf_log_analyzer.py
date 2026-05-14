#!/usr/bin/env python3
"""
perf_log_analyzer.py
Ch23. 성능 측정 — UART 로그 파싱 및 성능 분석 Python 스크립트

사용 방법:
  # UART 로그 파일을 저장한 후
  python perf_log_analyzer.py uart_log.txt

  # 또는 파이프로 실시간 파싱
  python perf_log_analyzer.py -  (stdin에서 읽기)
"""

import sys
import re
import statistics
from dataclasses import dataclass, field
from typing import List, Optional


# ─── 데이터 구조 ─────────────────────────────────────────────
@dataclass
class FrameRecord:
    """한 프레임의 측정 데이터"""
    frame_id: int
    roi_us: float = 0.0
    dma_in_us: float = 0.0
    cnn_core_us: float = 0.0
    dma_out_us: float = 0.0
    overlay_us: float = 0.0
    total_us: float = 0.0

    @property
    def fps(self):
        return 1e6 / self.total_us if self.total_us > 0 else 0.0


@dataclass
class PerfReport:
    """전체 성능 보고서"""
    frames: List[FrameRecord] = field(default_factory=list)
    actual_fps: float = 0.0
    skipped_frames: int = 0
    vdma_fps: float = 0.0


# ─── UART 로그 파서 ──────────────────────────────────────────
class UartLogParser:
    """
    UART 출력에서 타이밍 데이터를 파싱한다.

    예상 로그 포맷 (perf_print_report() 출력):
      Frame Total      : avg=  647.3 us, min=  620.1 us, max=  980.5 us  (N=100)
      ROI+Preprocess   : avg=  180.2 us, ...
      ...
    """

    CHANNEL_PATTERNS = {
        'frame_total': re.compile(
            r'Frame Total\s*:\s*avg=\s*([\d.]+)\s*us.*min=\s*([\d.]+)\s*us.*max=\s*([\d.]+)\s*us.*N=(\d+)'),
        'roi': re.compile(
            r'ROI\+Preprocess\s*:\s*avg=\s*([\d.]+)\s*us.*min=\s*([\d.]+)\s*us.*max=\s*([\d.]+)\s*us.*N=(\d+)'),
        'dma_in': re.compile(
            r'DMA Input.*:\s*avg=\s*([\d.]+)\s*us.*min=\s*([\d.]+)\s*us.*max=\s*([\d.]+)\s*us.*N=(\d+)'),
        'cnn_core': re.compile(
            r'CNN Core\s*:\s*avg=\s*([\d.]+)\s*us.*min=\s*([\d.]+)\s*us.*max=\s*([\d.]+)\s*us.*N=(\d+)'),
        'dma_out': re.compile(
            r'DMA Output.*:\s*avg=\s*([\d.]+)\s*us.*min=\s*([\d.]+)\s*us.*max=\s*([\d.]+)\s*us.*N=(\d+)'),
        'overlay': re.compile(
            r'Overlay\s*:\s*avg=\s*([\d.]+)\s*us.*min=\s*([\d.]+)\s*us.*max=\s*([\d.]+)\s*us.*N=(\d+)'),
    }

    FPS_PATTERN = re.compile(r'Actual FPS\s*:\s*([\d.]+)\s*fps')
    SKIP_PATTERN = re.compile(r'Skipped\s*:\s*(\d+)')
    VDMA_PATTERN = re.compile(r'VDMA Frame Interval:\s*([\d.]+)\s*ms.*\(([\d.]+)\s*FPS\)')

    def parse(self, text: str) -> PerfReport:
        report = PerfReport()
        data = {}

        for key, pattern in self.CHANNEL_PATTERNS.items():
            m = pattern.search(text)
            if m:
                data[key] = {
                    'avg': float(m.group(1)),
                    'min': float(m.group(2)),
                    'max': float(m.group(3)),
                    'n': int(m.group(4))
                }

        m = self.FPS_PATTERN.search(text)
        if m:
            report.actual_fps = float(m.group(1))

        m = self.SKIP_PATTERN.search(text)
        if m:
            report.skipped_frames = int(m.group(1))

        m = self.VDMA_PATTERN.search(text)
        if m:
            report.vdma_fps = float(m.group(2))

        # FrameRecord 생성 (avg 기준 단일 레코드)
        rec = FrameRecord(frame_id=0)
        if 'roi'       in data: rec.roi_us      = data['roi']['avg']
        if 'dma_in'    in data: rec.dma_in_us   = data['dma_in']['avg']
        if 'cnn_core'  in data: rec.cnn_core_us = data['cnn_core']['avg']
        if 'dma_out'   in data: rec.dma_out_us  = data['dma_out']['avg']
        if 'overlay'   in data: rec.overlay_us  = data['overlay']['avg']
        if 'frame_total' in data:
            rec.total_us = data['frame_total']['avg']
        else:
            rec.total_us = (rec.roi_us + rec.dma_in_us + rec.cnn_core_us
                          + rec.dma_out_us + rec.overlay_us)
        report.frames = [rec]
        report._raw_data = data  # type: ignore
        return report


# ─── 성능 분석 ───────────────────────────────────────────────
class PerfAnalyzer:
    # MNIST 28×28 Conv1 이론 성능 기준
    TOTAL_MACS = 28 * 28 * 1 * 3 * 3 * 8  # 56448
    CNN_CLOCK_MHZ = 100.0
    PARALLEL_MACS = 8
    PIPELINE_STAGES = 5

    def analyze(self, report: PerfReport):
        if not report.frames:
            print("분석할 데이터가 없습니다.")
            return

        rec = report.frames[0]
        self._print_separator()
        self._print_latency_breakdown(rec, getattr(report, '_raw_data', {}))
        self._print_fps_analysis(rec, report)
        self._print_bottleneck_analysis(rec)
        self._print_theoretical_comparison(rec)
        self._print_separator()

    def _print_separator(self):
        print("=" * 60)

    def _print_latency_breakdown(self, rec: FrameRecord, raw: dict):
        print(f"\n{'항목':<22} {'평균(us)':>10}  {'비율(%)':>8}")
        print("-" * 44)
        items = [
            ("ROI+Preprocess", rec.roi_us),
            ("DMA Input(MM2S)", rec.dma_in_us),
            ("CNN Core", rec.cnn_core_us),
            ("DMA Output(S2MM)", rec.dma_out_us),
            ("Overlay", rec.overlay_us),
            ("TOTAL", rec.total_us),
        ]
        for name, val in items:
            pct = 100 * val / rec.total_us if rec.total_us > 0 else 0
            bar = "=" * int(pct / 5)
            if name == "TOTAL":
                print("-" * 44)
                print(f"  {'TOTAL':<20} {val:>10.1f}")
                print(f"  {'이론 FPS':>20} {rec.fps:>10.1f} fps")
            else:
                print(f"  {name:<20} {val:>10.1f}  {pct:>6.1f}%  {bar}")

        if raw:
            print("\n[min/max 상세]")
            for key in ['frame_total', 'roi', 'dma_in', 'cnn_core', 'dma_out', 'overlay']:
                if key in raw:
                    d = raw[key]
                    jitter = d['max'] - d['min']
                    print(f"  {key:<16}: min={d['min']:7.1f} max={d['max']:7.1f} "
                          f"jitter={jitter:7.1f} us")

    def _print_fps_analysis(self, rec: FrameRecord, report: PerfReport):
        print(f"\n[FPS 분석]")
        print(f"  이론 FPS (Latency 기반): {rec.fps:.2f} fps")
        if report.actual_fps > 0:
            print(f"  실측 FPS              : {report.actual_fps:.2f} fps")
            efficiency = 100 * report.actual_fps / rec.fps if rec.fps > 0 else 0
            print(f"  처리 효율             : {efficiency:.1f}%")
        if report.vdma_fps > 0:
            print(f"  VDMA 공급 FPS         : {report.vdma_fps:.2f} fps")
            if rec.fps > report.vdma_fps:
                print(f"  -> CNN이 VDMA보다 빠름 (VDMA가 병목)")
            else:
                print(f"  -> CNN이 VDMA보다 느림 (CNN이 병목)")
        if report.skipped_frames > 0:
            print(f"  건너뛴 프레임         : {report.skipped_frames} frames (주의!)")

    def _print_bottleneck_analysis(self, rec: FrameRecord):
        print(f"\n[병목 분석]")
        items = {
            "ROI+Preprocess": rec.roi_us,
            "DMA Input": rec.dma_in_us,
            "CNN Core": rec.cnn_core_us,
            "DMA Output": rec.dma_out_us,
            "Overlay": rec.overlay_us,
        }
        bottleneck = max(items, key=items.get)
        pct = 100 * items[bottleneck] / rec.total_us if rec.total_us > 0 else 0
        print(f"  최대 소요 구간: {bottleneck} ({items[bottleneck]:.1f} us, {pct:.1f}%)")
        print(f"  최적화 우선순위:")
        sorted_items = sorted(items.items(), key=lambda x: x[1], reverse=True)
        for rank, (name, val) in enumerate(sorted_items, 1):
            p = 100 * val / rec.total_us if rec.total_us > 0 else 0
            print(f"    {rank}. {name}: {val:.1f} us ({p:.1f}%)")

    def _print_theoretical_comparison(self, rec: FrameRecord):
        print(f"\n[이론 성능 비교]")
        # CNN Core 이론 최소 시간
        min_cnn_ns = (self.TOTAL_MACS / self.PARALLEL_MACS) * self.PIPELINE_STAGES \
                     * (1000.0 / self.CNN_CLOCK_MHZ)
        min_cnn_us = min_cnn_ns / 1000.0
        print(f"  CNN Core 이론 최소  : {min_cnn_us:.1f} us")
        print(f"  CNN Core 실측 평균  : {rec.cnn_core_us:.1f} us")
        if min_cnn_us > 0:
            eff = 100 * min_cnn_us / rec.cnn_core_us if rec.cnn_core_us > 0 else 0
            print(f"  CNN Core 효율       : {eff:.1f}% (이론대비)")
        # DMA 이론 최소 시간
        input_bytes = 784  # 28*28
        hp_bw_mbs = 480.0  # 실효 대역폭 (보수적 추정)
        min_dma_us = (input_bytes / (hp_bw_mbs * 1e6)) * 1e6
        print(f"  DMA Input 이론 최소 : {min_dma_us:.2f} us")
        print(f"  DMA Input 실측 평균 : {rec.dma_in_us:.1f} us")


# ─── 메인 ────────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2:
        print("사용법: python perf_log_analyzer.py <uart_log.txt>")
        print("       uart_log.txt 대신 - 를 사용하면 stdin에서 읽음")
        sys.exit(1)

    fname = sys.argv[1]
    if fname == '-':
        text = sys.stdin.read()
    else:
        try:
            with open(fname, 'r', encoding='utf-8') as f:
                text = f.read()
        except FileNotFoundError:
            # 샘플 데이터로 동작 확인
            print(f"[INFO] {fname} 파일 없음. 샘플 데이터로 분석합니다.\n")
            text = _sample_log()

    parser = UartLogParser()
    report = parser.parse(text)

    analyzer = PerfAnalyzer()
    print("=" * 60)
    print("  CNN Accelerator 성능 분석 보고서")
    print("=" * 60)
    analyzer.analyze(report)


def _sample_log():
    """테스트용 샘플 UART 로그"""
    return """
============================================
  CNN Accelerator Performance Report
  Model : MNIST 28x28, Conv1 (3x3 x8)
  Board : Zybo Z7-20
============================================
[Latency Breakdown]
  Frame Total      : avg=  647.3 us, min=  620.1 us, max=  980.5 us  (N=100)
  ROI+Preprocess   : avg=  180.2 us, min=  175.0 us, max=  220.0 us  (N=100)
  DMA Input(MM2S)  : avg=   12.5 us, min=   11.8 us, max=   18.2 us  (N=100)
  CNN Core         : avg=  352.0 us, min=  350.0 us, max=  360.0 us  (N=100)
  DMA Output(S2MM) : avg=    8.1 us, min=    7.9 us, max=   12.0 us  (N=100)
  Overlay          : avg=   94.5 us, min=   90.0 us, max=  120.0 us  (N=100)

[FPS]
  Theoretical FPS : 1545.34 fps  (1/avg_frame_lat)
  Actual FPS      : 29.87 fps

[Frames]
  Processed       : 299
  Skipped         : 0

[Throughput]
  CNN Core        : 1.685 MMAC/s
  Pixel/s         : 23.4 kpix/s
============================================

VDMA Frame Interval: 33.40 ms (29.9 FPS)
"""


if __name__ == '__main__':
    main()
