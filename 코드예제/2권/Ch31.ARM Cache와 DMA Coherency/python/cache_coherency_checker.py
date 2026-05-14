"""
cache_coherency_checker.py
Chapter 31 — Cache Coherency 문제 시뮬레이터 (Python 교육용)

실제 ARM 캐시를 시뮬레이션하여 Flush/Invalidate 누락 시
발생하는 데이터 불일치를 Python으로 시각화한다.

실행: python cache_coherency_checker.py
"""

import random
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CacheLine:
    """캐시 라인 시뮬레이터 (32바이트 단위)"""
    tag: Optional[int] = None  # DDR 주소의 캐시 라인 인덱스
    data: bytes = field(default_factory=lambda: bytes(32))
    dirty: bool = False        # Write-back: 캐시만 수정됨
    valid: bool = False        # 유효 상태


class ARM_DCache_Sim:
    """ARM Cortex-A9 D-Cache 간이 시뮬레이터 (Write-back)"""

    CACHE_LINE = 32    # 바이트
    CACHE_SETS = 4     # 간단화: 4개 캐시 라인

    def __init__(self, ddr_size: int = 4096):
        self.ddr = bytearray(ddr_size)
        self.cache = [CacheLine() for _ in range(self.CACHE_SETS)]
        self.stats = {"hits": 0, "misses": 0, "flushes": 0, "invalidates": 0}

    def _line_idx(self, addr: int) -> int:
        """주소를 캐시 라인 인덱스로 변환 (단순 직접 매핑)"""
        return (addr // self.CACHE_LINE) % self.CACHE_SETS

    def _line_tag(self, addr: int) -> int:
        return addr // self.CACHE_LINE

    def cpu_write(self, addr: int, data: bytes):
        """CPU의 메모리 쓰기 (Write-back 캐시)"""
        idx = self._line_idx(addr)
        tag = self._line_tag(addr)
        # 캐시에 쓰기 (Write-back: DDR에 즉시 반영 안 함)
        if self.cache[idx].valid and self.cache[idx].tag == tag:
            self.stats["hits"] += 1
        else:
            # 교체 전 더티 라인 처리
            if self.cache[idx].dirty:
                self._writeback(idx)
            self.stats["misses"] += 1
        # 캐시 라인 업데이트
        line_data = bytearray(self.CACHE_LINE)
        offset = addr % self.CACHE_LINE
        line_data[offset:offset + len(data)] = data
        self.cache[idx] = CacheLine(
            tag=tag, data=bytes(line_data), dirty=True, valid=True
        )
        print(f"[CPU WR] addr=0x{addr:04X} data={list(data)} → Cache[{idx}] (dirty)")

    def cpu_read(self, addr: int, length: int = 1) -> bytes:
        """CPU의 메모리 읽기"""
        idx = self._line_idx(addr)
        tag = self._line_tag(addr)
        if self.cache[idx].valid and self.cache[idx].tag == tag:
            self.stats["hits"] += 1
            offset = addr % self.CACHE_LINE
            print(f"[CPU RD] addr=0x{addr:04X} → Cache HIT [{idx}]")
            return bytes(self.cache[idx].data[offset:offset + length])
        else:
            self.stats["misses"] += 1
            # 캐시 미스: DDR에서 로드
            line_start = (addr // self.CACHE_LINE) * self.CACHE_LINE
            line_data = bytes(self.ddr[line_start:line_start + self.CACHE_LINE])
            self.cache[idx] = CacheLine(tag=tag, data=line_data, dirty=False, valid=True)
            offset = addr % self.CACHE_LINE
            print(f"[CPU RD] addr=0x{addr:04X} → Cache MISS, loaded from DDR")
            return bytes(self.cache[idx].data[offset:offset + length])

    def _writeback(self, idx: int):
        """더티 캐시 라인을 DDR에 기록"""
        tag = self.cache[idx].tag
        addr = tag * self.CACHE_LINE
        self.ddr[addr:addr + self.CACHE_LINE] = self.cache[idx].data
        self.cache[idx].dirty = False
        print(f"  [WB] Cache[{idx}] tag={tag} → DDR[0x{addr:04X}]")

    def cache_flush_range(self, addr: int, size: int):
        """Xil_DCacheFlushRange 시뮬레이션"""
        self.stats["flushes"] += 1
        print(f"[FLUSH] addr=0x{addr:04X} size={size}")
        for offset in range(0, size, self.CACHE_LINE):
            line_addr = addr + offset
            idx = self._line_idx(line_addr)
            tag = self._line_tag(line_addr)
            if self.cache[idx].valid and self.cache[idx].tag == tag and self.cache[idx].dirty:
                self._writeback(idx)
                print(f"  → Cache[{idx}] flushed to DDR[0x{line_addr:04X}]")

    def cache_invalidate_range(self, addr: int, size: int):
        """Xil_DCacheInvalidateRange 시뮬레이션"""
        self.stats["invalidates"] += 1
        print(f"[INVALIDATE] addr=0x{addr:04X} size={size}")
        for offset in range(0, size, self.CACHE_LINE):
            line_addr = addr + offset
            idx = self._line_idx(line_addr)
            tag = self._line_tag(line_addr)
            if self.cache[idx].valid and self.cache[idx].tag == tag:
                self.cache[idx].valid = False
                print(f"  → Cache[{idx}] invalidated")

    def dma_write_to_ddr(self, addr: int, data: bytes):
        """DMA S2MM: 캐시 무시하고 DDR에 직접 쓰기"""
        print(f"[DMA WR] DDR[0x{addr:04X}] ← {list(data[:8])}...")
        self.ddr[addr:addr + len(data)] = data

    def dma_read_from_ddr(self, addr: int, size: int) -> bytes:
        """DMA MM2S: 캐시 무시하고 DDR에서 직접 읽기"""
        data = bytes(self.ddr[addr:addr + size])
        print(f"[DMA RD] DDR[0x{addr:04X}] → {list(data[:8])}...")
        return data


def demo_without_cache_management():
    """Cache 관리 없이 DMA 전송 — 오류 발생 시나리오"""
    print("\n" + "="*60)
    print("시나리오 1: Cache 관리 누락 (버그 재현)")
    print("="*60)
    sim = ARM_DCache_Sim()
    INPUT_ADDR = 0x0000
    INPUT_SIZE = 32

    # CPU가 입력 데이터 작성 (캐시에만 존재)
    input_data = bytes([i * 3 + 1 for i in range(INPUT_SIZE)])
    sim.cpu_write(INPUT_ADDR, input_data)

    # Flush 없이 DMA가 DDR을 직접 읽음
    dma_got = sim.dma_read_from_ddr(INPUT_ADDR, INPUT_SIZE)
    print(f"\n예상값 (CPU가 쓴 값): {list(input_data[:8])}...")
    print(f"DMA가 읽은 값      : {list(dma_got[:8])}...")
    match = (input_data == dma_got)
    print(f"일치 여부: {'OK' if match else '*** MISMATCH - Cache Coherency 문제! ***'}")


def demo_with_cache_management():
    """올바른 Cache Flush/Invalidate 사용 시나리오"""
    print("\n" + "="*60)
    print("시나리오 2: 올바른 Cache 관리 (정상 동작)")
    print("="*60)
    sim = ARM_DCache_Sim()
    INPUT_ADDR  = 0x0000
    OUTPUT_ADDR = 0x0100
    INPUT_SIZE  = 32
    OUTPUT_SIZE = 32

    # CPU가 입력 데이터 작성 (캐시에)
    input_data = bytes([i * 3 + 1 for i in range(INPUT_SIZE)])
    sim.cpu_write(INPUT_ADDR, input_data)

    # [올바른 처리] DMA 전송 전 Cache Flush
    sim.cache_flush_range(INPUT_ADDR, INPUT_SIZE)

    # DMA MM2S: DDR에서 올바른 값 읽음
    dma_got = sim.dma_read_from_ddr(INPUT_ADDR, INPUT_SIZE)
    print(f"\n예상값             : {list(input_data[:8])}...")
    print(f"DMA가 읽은 값      : {list(dma_got[:8])}...")
    print(f"입력 전송: {'OK' if input_data == dma_got else 'FAIL'}")

    # DMA S2MM: CNN 결과를 DDR에 저장
    cnn_output = bytes([(v * 2 + 10) & 0xFF for v in dma_got])
    sim.dma_write_to_ddr(OUTPUT_ADDR, cnn_output)

    # 결과 읽기 전 Cache Invalidate 없이 읽으면?
    print("\n[Cache Invalidate 없이 CPU 읽기 시도]")
    stale = sim.cpu_read(OUTPUT_ADDR, 8)
    print(f"CNN 결과 (DDR 실제): {list(cnn_output[:8])}...")
    print(f"CPU 읽은 값 (캐시) : {list(stale)}...")

    # [올바른 처리] Cache Invalidate 후 읽기
    sim.cache_invalidate_range(OUTPUT_ADDR, OUTPUT_SIZE)
    correct = sim.cpu_read(OUTPUT_ADDR, 8)
    print(f"\n[Invalidate 후 CPU 읽기]")
    print(f"CNN 결과 (DDR 실제): {list(cnn_output[:8])}...")
    print(f"CPU 읽은 값 (DDR)  : {list(correct)}...")
    print(f"결과 일치: {'OK' if cnn_output[:8] == correct else 'FAIL'}")


if __name__ == "__main__":
    demo_without_cache_management()
    demo_with_cache_management()
    print("\n[결론] DMA 전송 전 Flush, 수신 후 Invalidate 필수!")
