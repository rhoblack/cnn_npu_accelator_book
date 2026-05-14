"""
dma_timing_model.py — AXI DMA 전송 시간 모델 계산
3권 Ch16. AXI DMA로 CNN 입력 전송

사용법:
  python dma_timing_model.py
"""


def calc_dma_time(size_bytes: int, bus_width_bits: int, freq_mhz: float) -> dict:
    """
    AXI DMA 전송 시간 이론값 계산.

    Parameters
    ----------
    size_bytes    : 전송 데이터 크기 (바이트)
    bus_width_bits: AXI 버스 폭 (비트), HP 포트 기본값 64
    freq_mhz      : AXI 클럭 주파수 (MHz)

    Returns
    -------
    dict: 전송 정보 딕셔너리
    """
    bytes_per_cycle = bus_width_bits // 8
    total_cycles = (size_bytes + bytes_per_cycle - 1) // bytes_per_cycle
    freq_hz = freq_mhz * 1e6
    time_us = total_cycles / freq_hz * 1e6
    bandwidth_mb = (bytes_per_cycle * freq_hz) / 1e6

    return {
        "size_bytes": size_bytes,
        "bus_width_bits": bus_width_bits,
        "freq_mhz": freq_mhz,
        "bytes_per_cycle": bytes_per_cycle,
        "total_cycles": total_cycles,
        "time_us": time_us,
        "bandwidth_mbps": bandwidth_mb,
    }


def main():
    print("=" * 60)
    print("AXI DMA 전송 시간 모델 — 3권 Ch16")
    print("=" * 60)

    configs = [
        # (설명, 크기, 버스폭, 주파수)
        ("CNN Input (784 B, HP64, 100MHz)",  784,  64, 100.0),
        ("CNN Input aligned (832 B)",        832,  64, 100.0),
        ("CNN Output (40 B)",                 40,  64, 100.0),
        ("CNN Output aligned (64 B)",         64,  64, 100.0),
        ("MNIST batch 100 (78400 B)",      78400,  64, 100.0),
    ]

    for desc, size, bw, freq in configs:
        r = calc_dma_time(size, bw, freq)
        print(f"\n{desc}")
        print(f"  데이터 크기   : {r['size_bytes']} B")
        print(f"  버스 폭       : {r['bus_width_bits']} bit ({r['bytes_per_cycle']} B/cycle)")
        print(f"  클럭          : {r['freq_mhz']} MHz")
        print(f"  전송 사이클   : {r['total_cycles']} cycles")
        print(f"  전송 시간     : {r['time_us']:.4f} µs")
        print(f"  대역폭        : {r['bandwidth_mbps']:.1f} MB/s")

    print("\n" + "=" * 60)
    print("Cache 관리 비용 추정 (L1 32KB, 32B 라인 기준)")
    print("=" * 60)

    # Input Buffer Flush
    input_lines = (832 + 31) // 32  # 26 라인
    # 라인당 ~5 ns (L2 히트 시)
    flush_ns = input_lines * 5
    print(f"  Input Buffer Flush: {input_lines} 캐시 라인, ~{flush_ns} ns")

    # Output Buffer Invalidate
    output_lines = (64 + 31) // 32  # 2 라인
    inv_ns = output_lines * 5
    print(f"  Output Buffer Invalidate: {output_lines} 캐시 라인, ~{inv_ns} ns")

    total_cache_us = (flush_ns + inv_ns) / 1000.0
    print(f"  총 Cache 관리 시간: ~{total_cache_us:.3f} µs")
    print("\n  (실제 측정값은 캐시 히트율에 따라 달라질 수 있음)")


if __name__ == "__main__":
    main()
