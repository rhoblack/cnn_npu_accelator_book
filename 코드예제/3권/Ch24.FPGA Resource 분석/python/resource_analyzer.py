#!/usr/bin/env python3
"""
resource_analyzer.py
Ch24. FPGA Resource 분석 — Vivado Utilization/Power Report 파싱 및 시각화

사용 방법:
  # Vivado CSV 요약 파일 분석
  python resource_analyzer.py reports/utilization_summary.csv

  # 샘플 데이터로 동작 확인
  python resource_analyzer.py sample
"""

import sys
import re
import csv
from dataclasses import dataclass
from typing import Optional

# matplotlib는 선택적 의존성 (없어도 텍스트 출력 가능)
try:
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


# ─── 데이터 구조 ─────────────────────────────────────────────
@dataclass
class ResourceEntry:
    name: str
    used: int
    available: int

    @property
    def pct(self) -> float:
        return 100.0 * self.used / self.available if self.available > 0 else 0.0

    @property
    def status(self) -> str:
        if self.pct > 80:
            return "CRITICAL"
        elif self.pct > 60:
            return "WARNING"
        elif self.pct > 40:
            return "CAUTION"
        return "OK"


# Zybo Z7-20 (Zynq XC7Z020) 리소스 스펙
ZYBO_Z7_20_SPEC = {
    "LUT":      13300,
    "LUTRAM":    6650,
    "FF":       26600,
    "BRAM36":     140,
    "BRAM18":     280,
    "DSP":        220,
    "IO":         200,
}

# CNN 가속기 구성별 예상 리소스 (교육용 참고값)
CNN_CONFIG_PRESETS = {
    "MAC_x4":  {"LUT": 2100, "FF": 1800, "BRAM36": 10, "DSP": 20,  "CNN_lat_us": 704},
    "MAC_x8":  {"LUT": 2890, "FF": 3540, "BRAM36": 14, "DSP": 40,  "CNN_lat_us": 352},
    "MAC_x16": {"LUT": 4200, "FF": 5800, "BRAM36": 14, "DSP": 80,  "CNN_lat_us": 180},
    "MAC_x32": {"LUT": 6800, "FF": 9200, "BRAM36": 14, "DSP": 160, "CNN_lat_us": 95},
}


# ─── CSV 파서 ────────────────────────────────────────────────
def load_from_csv(filepath: str) -> dict:
    resources = {}
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row['Resource']
            resources[name] = ResourceEntry(
                name=name,
                used=int(float(row['Used'])),
                available=int(float(row['Available']))
            )
    return resources


def load_sample_data() -> dict:
    """교육용 샘플 데이터 (MAC×8 기준)"""
    sample = {
        "LUT":    ResourceEntry("LUT",    5328, 13300),
        "LUTRAM": ResourceEntry("LUTRAM",  212,  6650),
        "FF":     ResourceEntry("FF",     7987, 26600),
        "BRAM36": ResourceEntry("BRAM36",   14,   140),
        "BRAM18": ResourceEntry("BRAM18",    3,   280),
        "DSP":    ResourceEntry("DSP",      40,   220),
        "IO":     ResourceEntry("IO",       29,   200),
    }
    return sample


# ─── 텍스트 분석 출력 ────────────────────────────────────────
def print_analysis(resources: dict):
    print("\n" + "=" * 65)
    print("  Zybo Z7-20 FPGA Resource Utilization Analysis")
    print("  Model: CNN Accelerator (MNIST 28x28, MAC×8)")
    print("=" * 65)
    print(f"\n{'Resource':<12} {'Used':>8} {'Avail':>8} {'%':>7}  {'Status':<10} {'Bar'}")
    print("-" * 65)

    for name, entry in resources.items():
        bar_len = int(entry.pct / 5)
        bar = '█' * bar_len + '░' * (20 - bar_len)
        status_icon = {"OK": "✓", "CAUTION": "△", "WARNING": "!", "CRITICAL": "✗"}.get(entry.status, "?")
        print(f"  {name:<10} {entry.used:>8,d} {entry.available:>8,d} {entry.pct:>6.1f}%  "
              f"{status_icon} {entry.status:<8} |{bar}|")

    print("-" * 65)
    print("\n[상태 기준]")
    print("  OK(<40%) | CAUTION(40-60%) | WARNING(60-80%) | CRITICAL(>80%)")

    # 권고 사항
    print("\n[권고 사항]")
    critical = [n for n, e in resources.items() if e.status == "CRITICAL"]
    warning  = [n for n, e in resources.items() if e.status == "WARNING"]
    if critical:
        print(f"  [!] CRITICAL 리소스: {', '.join(critical)}")
        for name in critical:
            _print_recommendation(name)
    if warning:
        print(f"  [△] WARNING 리소스: {', '.join(warning)}")
    if not critical and not warning:
        print("  [✓] 모든 리소스 안전 범위 내. 추가 기능 구현 가능.")


def _print_recommendation(name: str):
    recs = {
        "LUT": "  → DSP 매핑 확인 (use_dsp=yes), ILA 프로브 축소",
        "BRAM36": "  → Weight DDR 이전, 소형 버퍼 LUTRAM으로 대체",
        "DSP": "  → MAC 병렬도 감소, 시분할 처리 방식 검토",
        "FF": "  → 파이프라인 단계 축소, 레지스터 공유 검토",
    }
    if name in recs:
        print(recs[name])


# ─── MAC 병렬도 트레이드오프 분석 ───────────────────────────
def analyze_mac_tradeoff():
    """MAC 병렬도별 리소스 vs 성능 분석"""
    print("\n" + "=" * 65)
    print("  MAC 병렬도별 리소스 vs 성능 트레이드오프")
    print("=" * 65)
    print(f"\n{'Config':<12} {'LUT%':>7} {'DSP%':>7} {'BRAM36%':>9} "
          f"{'CNN Lat(us)':>12} {'이론FPS':>10}")
    print("-" * 65)

    for config, vals in CNN_CONFIG_PRESETS.items():
        lut_pct  = 100.0 * vals["LUT"] / ZYBO_Z7_20_SPEC["LUT"]
        dsp_pct  = 100.0 * vals["DSP"] / ZYBO_Z7_20_SPEC["DSP"]
        bram_pct = 100.0 * vals["BRAM36"] / ZYBO_Z7_20_SPEC["BRAM36"]
        lat = vals["CNN_lat_us"]
        fps = 1e6 / lat if lat > 0 else 0
        feasible = "OK" if dsp_pct < 90 and lut_pct < 80 else "MARGINAL"
        print(f"  {config:<12} {lut_pct:>6.1f}% {dsp_pct:>6.1f}% {bram_pct:>8.1f}% "
              f"{lat:>12.0f} {fps:>10.1f}  {feasible}")

    print("-" * 65)
    print("  (* VDMA 30fps 병목 → CNN FPS 향상이 실측 FPS에 미치는 영향 제한적)")


# ─── matplotlib 시각화 ───────────────────────────────────────
def plot_utilization(resources: dict, save_path: Optional[str] = None):
    if not HAS_MATPLOTLIB:
        print("[INFO] matplotlib 미설치. 텍스트 출력만 제공.")
        return

    names = list(resources.keys())
    pcts  = [resources[n].pct for n in names]
    colors = []
    for n in names:
        s = resources[n].status
        colors.append({'OK': '#4caf50', 'CAUTION': '#ffc107',
                       'WARNING': '#ff9800', 'CRITICAL': '#f44336'}.get(s, '#9e9e9e'))

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.barh(names, pcts, color=colors, edgecolor='white', linewidth=0.5)
    ax.axvline(x=80, color='red', linestyle='--', linewidth=1.5, label='80% Warning')
    ax.axvline(x=60, color='orange', linestyle=':', linewidth=1.2, label='60% Caution')

    for bar, pct in zip(bars, pcts):
        ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                f'{pct:.1f}%', va='center', fontsize=10)

    ax.set_xlim(0, 105)
    ax.set_xlabel('Utilization (%)', fontsize=12)
    ax.set_title('Zybo Z7-20 FPGA Resource Utilization\n(CNN Accelerator + VDMA + AXI DMA)',
                 fontsize=13)
    ax.legend(loc='lower right')
    ax.grid(axis='x', alpha=0.3)

    # 색상 범례
    patches = [
        mpatches.Patch(color='#4caf50', label='OK (<40%)'),
        mpatches.Patch(color='#ffc107', label='Caution (40-60%)'),
        mpatches.Patch(color='#ff9800', label='Warning (60-80%)'),
        mpatches.Patch(color='#f44336', label='Critical (>80%)'),
    ]
    ax.legend(handles=patches + ax.get_legend_handles_labels()[0][-2:], loc='lower right')

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f"[INFO] 그래프 저장: {save_path}")
    else:
        plt.show()


def plot_mac_tradeoff(save_path: Optional[str] = None):
    if not HAS_MATPLOTLIB:
        return

    configs = list(CNN_CONFIG_PRESETS.keys())
    mac_counts = [4, 8, 16, 32]
    dsp_pcts = [100*CNN_CONFIG_PRESETS[c]["DSP"]/ZYBO_Z7_20_SPEC["DSP"]
                for c in configs]
    lats = [CNN_CONFIG_PRESETS[c]["CNN_lat_us"] for c in configs]

    fig, ax1 = plt.subplots(figsize=(8, 5))
    ax2 = ax1.twinx()

    bars = ax1.bar(configs, dsp_pcts, color='steelblue', alpha=0.7, label='DSP Used (%)')
    ax2.plot(configs, lats, 'ro-', linewidth=2, markersize=8, label='CNN Latency (μs)')

    ax1.axhline(y=80, color='red', linestyle='--', linewidth=1, label='80% Warning')
    ax1.set_ylim(0, 110)
    ax1.set_xlabel('MAC Parallelism', fontsize=12)
    ax1.set_ylabel('DSP Utilization (%)', color='steelblue', fontsize=12)
    ax2.set_ylabel('CNN Latency (μs)', color='red', fontsize=12)
    ax1.set_title('MAC Parallelism: Resource vs Performance Tradeoff', fontsize=13)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper right')
    ax1.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f"[INFO] 트레이드오프 그래프 저장: {save_path}")
    else:
        plt.show()


# ─── 메인 ────────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2 or sys.argv[1] == 'sample':
        print("[INFO] 샘플 데이터로 분석 실행")
        resources = load_sample_data()
    else:
        try:
            resources = load_from_csv(sys.argv[1])
        except FileNotFoundError:
            print(f"[ERROR] 파일 없음: {sys.argv[1]}")
            print("[INFO] 샘플 데이터로 대체 실행")
            resources = load_sample_data()

    print_analysis(resources)
    analyze_mac_tradeoff()

    if HAS_MATPLOTLIB:
        plot_utilization(resources, save_path="utilization_chart.png")
        plot_mac_tradeoff(save_path="mac_tradeoff.png")
    else:
        print("\n[INFO] 그래프 생성 건너뜀 (pip install matplotlib으로 설치 가능)")


if __name__ == '__main__':
    main()
