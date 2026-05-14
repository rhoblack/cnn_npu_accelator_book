#!/usr/bin/env python3
"""
memory_map_calc.py
3권 Ch05 — DDR 메모리 맵 계산 및 시각화 도구

기능:
  1. 각 버퍼의 크기, 주소, 정렬 상태 계산
  2. 주소 구간 겹침 여부 검사
  3. HP Port별 대역폭 예산 계산
  4. ASCII 메모리 맵 시각화

실행: python memory_map_calc.py
"""

from dataclasses import dataclass, field
from typing import List
import math


# ============================================================
# 데이터 클래스 정의
# ============================================================
@dataclass
class Buffer:
    name: str
    base: int
    size: int
    hp_port: str
    description: str

    @property
    def end(self) -> int:
        return self.base + self.size - 1

    @property
    def is_4kb_aligned(self) -> bool:
        return (self.base & 0xFFF) == 0

    @property
    def size_str(self) -> str:
        if self.size >= 1024 * 1024:
            return f"{self.size / (1024*1024):.1f} MB"
        elif self.size >= 1024:
            return f"{self.size / 1024:.1f} KB"
        else:
            return f"{self.size} bytes"


@dataclass
class BandwidthBudget:
    name: str
    hp_port: str
    read_mbps: float   # MB/s
    write_mbps: float  # MB/s

    @property
    def total_mbps(self) -> float:
        return self.read_mbps + self.write_mbps


# ============================================================
# 메모리 맵 정의
# ============================================================
def define_memory_map() -> List[Buffer]:
    """3권 Ch05 DDR 메모리 맵 정의"""
    return [
        Buffer(
            name="PS Code/Data/Stack",
            base=0x00000000,
            size=0x10000000,   # 256MB
            hp_port="PS (ACP/OCM)",
            description="ARM Cortex-A9 코드, 데이터, 스택, 힙"
        ),
        Buffer(
            name="VDMA Frame Buffer",
            base=0x10000000,
            size=0x00800000,   # 8MB
            hp_port="HP0",
            description="1280×720 RGB888 트리플 버퍼 (3×2.64MB)"
        ),
        Buffer(
            name="CNN Input Buffer",
            base=0x20000000,
            size=0x00001000,   # 4KB
            hp_port="HP2",
            description="MNIST 28×28 INT8 = 784 bytes"
        ),
        Buffer(
            name="CNN Weight Buffer",
            base=0x21000000,
            size=0x00100000,   # 1MB
            hp_port="HP2",
            description="Conv+FC 가중치 및 바이어스"
        ),
        Buffer(
            name="CNN Output Buffer",
            base=0x22000000,
            size=0x00010000,   # 64KB
            hp_port="HP2",
            description="Conv 출력(26×26×8 INT16) + FC 출력(10 INT32)"
        ),
        Buffer(
            name="HDMI Overlay Buffer",
            base=0x23000000,
            size=0x00400000,   # 4MB
            hp_port="HP0",
            description="1280×720 ARGB8888 오버레이"
        ),
    ]


# ============================================================
# 겹침 검사
# ============================================================
def check_overlaps(buffers: List[Buffer]) -> List[str]:
    """버퍼 간 주소 구간 겹침 검사"""
    errors = []
    for i in range(len(buffers)):
        for j in range(i + 1, len(buffers)):
            a, b = buffers[i], buffers[j]
            if a.base <= b.end and b.base <= a.end:
                errors.append(
                    f"겹침 발견: '{a.name}' [0x{a.base:08X}~0x{a.end:08X}] "
                    f"<-> '{b.name}' [0x{b.base:08X}~0x{b.end:08X}]"
                )
    return errors


# ============================================================
# 정렬 검사
# ============================================================
def check_alignment(buffers: List[Buffer]) -> List[str]:
    """4KB 경계 정렬 검사"""
    warnings = []
    for buf in buffers:
        if not buf.is_4kb_aligned:
            warnings.append(
                f"비정렬: '{buf.name}' @ 0x{buf.base:08X} "
                f"(4KB 경계에서 0x{buf.base & 0xFFF:03X} 오프셋)"
            )
    return warnings


# ============================================================
# 대역폭 계산
# ============================================================
def calculate_bandwidth() -> List[BandwidthBudget]:
    """HP Port별 대역폭 예산 계산"""
    fps = 30
    # HD 1280×720 RGB888
    frame_size_bytes = 1280 * 720 * 3   # 2,764,800

    budgets = [
        BandwidthBudget(
            name="VDMA S2MM (Pcam→DDR)",
            hp_port="HP0",
            read_mbps=0,
            write_mbps=(frame_size_bytes * fps) / (1024 * 1024)
        ),
        BandwidthBudget(
            name="VDMA MM2S (DDR→HDMI)",
            hp_port="HP0",
            read_mbps=(frame_size_bytes * fps) / (1024 * 1024),
            write_mbps=0
        ),
        BandwidthBudget(
            name="AXI DMA MM2S (CNN In)",
            hp_port="HP2",
            read_mbps=(784 * fps) / (1024 * 1024),
            write_mbps=0
        ),
        BandwidthBudget(
            name="AXI DMA S2MM (CNN Out)",
            hp_port="HP2",
            read_mbps=0,
            write_mbps=(10816 * fps) / (1024 * 1024)
        ),
    ]
    return budgets


# ============================================================
# ASCII 메모리 맵 시각화
# ============================================================
def print_ascii_memory_map(buffers: List[Buffer]) -> None:
    """터미널 ASCII 메모리 맵 출력"""
    DDR_TOTAL = 0x40000000   # 1GB

    print("\n" + "=" * 60)
    print("  DDR 1GB 메모리 맵 (Zybo Z7-20)")
    print("=" * 60)
    print(f"  {'범위':<30} {'크기':<10} {'HP Port'}")
    print("-" * 60)

    sorted_bufs = sorted(buffers, key=lambda b: b.base)
    prev_end = 0

    for buf in sorted_bufs:
        if buf.base > prev_end:
            gap = buf.base - prev_end
            print(f"  0x{prev_end:08X}~0x{buf.base-1:08X}  "
                  f"{'(여유 ' + _size_str(gap) + ')':<20}")
        align_mark = "" if buf.is_4kb_aligned else " [!비정렬]"
        print(f"  0x{buf.base:08X}~0x{buf.end:08X}  "
              f"{buf.size_str:<10} {buf.hp_port:<10} {buf.name}{align_mark}")
        prev_end = buf.end + 1

    if prev_end < DDR_TOTAL:
        gap = DDR_TOTAL - prev_end
        print(f"  0x{prev_end:08X}~0x{DDR_TOTAL-1:08X}  "
              f"(여유 {_size_str(gap)})")

    print("=" * 60)


def _size_str(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024*1024):.1f} MB"
    elif size >= 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} bytes"


# ============================================================
# 대역폭 보고서 출력
# ============================================================
def print_bandwidth_report(budgets: List[BandwidthBudget]) -> None:
    DDR_PEAK_MBPS = 3200.0  # DDR3-800 32-bit 이론값

    print("\n" + "=" * 60)
    print("  HP Port 대역폭 예산 (30fps 기준)")
    print("=" * 60)
    print(f"  {'이름':<30} {'HP':<5} {'읽기':>8} {'쓰기':>8} {'합계':>8}")
    print("-" * 60)

    hp_totals: dict = {}
    for b in budgets:
        print(f"  {b.name:<30} {b.hp_port:<5} "
              f"{b.read_mbps:>6.2f}M {b.write_mbps:>6.2f}M {b.total_mbps:>6.2f}M")
        hp_totals[b.hp_port] = hp_totals.get(b.hp_port, 0) + b.total_mbps

    print("-" * 60)
    total_all = sum(hp_totals.values())
    print(f"  {'전체 합계':<30} {'':5} {total_all:>22.2f} MB/s")
    print(f"  {'DDR 이론 대역폭':<30} {'All':5} {DDR_PEAK_MBPS:>22.0f} MB/s")
    print(f"  {'사용률':<30} {'':5} "
          f"{total_all / DDR_PEAK_MBPS * 100:>21.1f} %")
    print("=" * 60)

    print("\n  HP Port별 대역폭:")
    for hp, total in sorted(hp_totals.items()):
        bar_len = int(total / DDR_PEAK_MBPS * 40)
        bar = "█" * bar_len + "░" * (40 - bar_len)
        print(f"  {hp}: [{bar}] {total:.1f} MB/s ({total/DDR_PEAK_MBPS*100:.1f}%)")


# ============================================================
# 헤더 파일 생성
# ============================================================
def generate_header(buffers: List[Buffer], output_path: str) -> None:
    """memory_map.h C 헤더 파일 생성"""
    lines = [
        "/* AUTO-GENERATED by memory_map_calc.py — 수동 편집 금지 */",
        "#ifndef MEMORY_MAP_GEN_H",
        "#define MEMORY_MAP_GEN_H",
        "",
    ]
    for buf in sorted(buffers, key=lambda b: b.base):
        macro = buf.name.upper().replace(" ", "_").replace("/", "_")
        lines.append(f"/* {buf.description} */")
        lines.append(f"#define {macro}_BASE  0x{buf.base:08X}UL")
        lines.append(f"#define {macro}_SIZE  0x{buf.size:08X}UL")
        lines.append("")
    lines.append("#endif /* MEMORY_MAP_GEN_H */")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\n  [생성] {output_path}")


# ============================================================
# 메인
# ============================================================
def main():
    buffers = define_memory_map()

    # 겹침 검사
    overlaps = check_overlaps(buffers)
    alignment_warns = check_alignment(buffers)

    # 메모리 맵 시각화
    print_ascii_memory_map(buffers)

    # 대역폭 보고서
    budgets = calculate_bandwidth()
    print_bandwidth_report(budgets)

    # 검사 결과
    print("\n" + "=" * 60)
    print("  검증 결과")
    print("=" * 60)
    if overlaps:
        for err in overlaps:
            print(f"  [ERROR] {err}")
    else:
        print("  [OK] 모든 버퍼 주소 구간 겹침 없음")

    if alignment_warns:
        for w in alignment_warns:
            print(f"  [WARN] {w}")
    else:
        print("  [OK] 모든 버퍼 4KB 경계 정렬 확인")

    # 헤더 생성
    generate_header(buffers, "memory_map_generated.h")


if __name__ == "__main__":
    main()
