#!/usr/bin/env python3
"""
zynq_memmap.py
Zynq-7000 메모리 맵 조회 및 레지스터 주소 계산기
1권 Chapter 8 — PS 내부 구성과 메모리 맵

실행: python zynq_memmap.py
의존성: Python 3.8+, 외부 라이브러리 없음
"""

# -- Zynq-7000 주변장치 베이스 주소 테이블 ----------------------------------------
PERIPH_MAP = {
    "UART0"   : 0xE000_0000,
    "UART1"   : 0xE000_1000,
    "USB0"    : 0xE000_2000,
    "USB1"    : 0xE000_3000,
    "I2C0"    : 0xE000_4000,
    "I2C1"    : 0xE000_5000,
    "SPI0"    : 0xE000_6000,
    "SPI1"    : 0xE000_7000,
    "GPIO"    : 0xE000_A000,
    "GEM0"    : 0xE000_B000,
    "GEM1"    : 0xE000_C000,
    "TTC0"    : 0xF800_1000,
    "TTC1"    : 0xF800_2000,
    "SWDT"    : 0xF800_5000,
    "DDRC"    : 0xF800_6000,
    "SLCR"    : 0xF800_0000,
    "GIC_CPU" : 0xF8F0_0100,
    "GIC_DST" : 0xF8F0_1000,
    "SCU"     : 0xF8F0_0000,
}

# -- UART 레지스터 오프셋 테이블 --------------------------------------------------
UART_REGS = {
    "CR"      : 0x00,   # Control Register
    "MR"      : 0x04,   # Mode Register
    "IER"     : 0x08,   # Interrupt Enable
    "IDR"     : 0x0C,   # Interrupt Disable
    "IMR"     : 0x10,   # Interrupt Mask
    "ISR"     : 0x14,   # Interrupt Status
    "BAUDGEN" : 0x18,   # Baud Rate Generator
    "RXTOUT"  : 0x1C,   # RX Timeout
    "RXWM"    : 0x20,   # RX FIFO Watermark
    "MODEMCR" : 0x24,   # Modem Control
    "MODEMSR" : 0x28,   # Modem Status
    "SR"      : 0x2C,   # Status Register
    "FIFO"    : 0x30,   # TX/RX FIFO
    "BAUD_DIV": 0x34,   # Baud Rate Divider
}

# -- GPIO 레지스터 오프셋 테이블 --------------------------------------------------
GPIO_REGS = {
    "DATA_0"         : 0x040,
    "DATA_1"         : 0x044,
    "DATA_RO_0"      : 0x060,
    "DATA_RO_1"      : 0x064,
    "DIRM_0"         : 0x204,
    "OEN_0"          : 0x208,
    "INT_MASK_0"     : 0x210,
    "INT_EN_0"       : 0x214,
    "INT_DIS_0"      : 0x218,
    "INT_STAT_0"     : 0x21C,
    "INT_TYPE_0"     : 0x220,
    "INT_POLARITY_0" : 0x224,
}


def calc_addr(periph: str, reg: str = None, offset: int = None) -> dict:
    """
    주변장치 이름과 레지스터 이름(또는 직접 오프셋)으로 절대 주소 계산.

    Parameters
    ----------
    periph : str
        PERIPH_MAP 키 (예: "UART1", "GPIO")
    reg : str, optional
        레지스터 이름 (예: "SR", "DIRM_0")
    offset : int, optional
        직접 지정할 바이트 오프셋 (reg가 None일 때 사용)

    Returns
    -------
    dict with keys: periph, base, reg, offset, abs_addr, c_define
    """
    if periph not in PERIPH_MAP:
        return {"error": f"'{periph}' 는 테이블에 없는 주변장치입니다."}
    base = PERIPH_MAP[periph]

    if reg is not None:
        reg_map = UART_REGS if periph.startswith("UART") else GPIO_REGS
        if reg not in reg_map:
            return {"error": f"'{reg}' 는 {periph} 레지스터 테이블에 없습니다."}
        off = reg_map[reg]
    elif offset is not None:
        off = offset
    else:
        off = 0

    abs_addr = base + off
    return {
        "periph"   : periph,
        "base"     : f"0x{base:08X}",
        "reg"      : reg if reg else f"offset+{off:#06x}",
        "offset"   : f"0x{off:04X}",
        "abs_addr" : f"0x{abs_addr:08X}",
        "c_define" : (f"#define {periph}_{reg if reg else 'REG'}_ADDR"
                      f"  0x{abs_addr:08X}UL"),
    }


def check_overlap(addrs: list) -> None:
    """
    (name, base, size_kb) 목록을 받아 주소 겹침 여부를 확인한다.

    Parameters
    ----------
    addrs : list of (str, int, int)
        (영역 이름, 베이스 주소, 크기 KB) 튜플 목록
    """
    regions = [(n, b, b + sz * 1024 - 1) for n, b, sz in addrs]
    print("\n[주소 겹침 검사]")
    found_overlap = False
    for i in range(len(regions)):
        for j in range(i + 1, len(regions)):
            n1, s1, e1 = regions[i]
            n2, s2, e2 = regions[j]
            if s1 <= e2 and s2 <= e1:
                print(f"  OVERLAP: {n1} [0x{s1:08X}~0x{e1:08X}] "
                      f"<-> {n2} [0x{s2:08X}~0x{e2:08X}]")
                found_overlap = True
    if not found_overlap:
        print("  겹치는 영역 없음 (정상)")


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 58)
    print("  Zynq-7000 메모리 맵 계산기")
    print("=" * 58)

    # 1) 전체 주변장치 베이스 주소 목록 출력
    print("\n[PS 주변장치 베이스 주소 목록]")
    for name, addr in sorted(PERIPH_MAP.items(), key=lambda x: x[1]):
        print(f"  {name:<12} 0x{addr:08X}")

    # 2) 레지스터 절대 주소 계산 예시
    print("\n[레지스터 절대 주소 계산]")
    queries = [
        ("UART1", "SR",     None),
        ("UART1", "FIFO",   None),
        ("GPIO",  "DIRM_0", None),
        ("GPIO",  "OEN_0",  None),
        ("GPIO",  None,     0x060),   # DATA_RO_0 직접 오프셋
    ]
    for periph, reg, off in queries:
        r = calc_addr(periph, reg, off)
        if "error" in r:
            print(f"  오류: {r['error']}")
        else:
            print(f"  {r['periph']}.{r['reg']:<16} base={r['base']}  "
                  f"off={r['offset']}  -> {r['abs_addr']}")
            print(f"    {r['c_define']}")

    # 3) PL IP와 PS 주변장치 주소 겹침 검사
    print("\n[PL IP 주소 할당 예시 — 겹침 검사]")
    pl_ips = [
        ("VIDEO_FILTER", 0x43C0_0000, 4),    # 4 KB
        ("AXI_GPIO_PL",  0x41200000,  4),
        ("AXI_VDMA",     0x43000000,  64),   # 64 KB
        ("UART1_PS",     0xE000_1000, 4),    # PS 주변장치 (비교용)
    ]
    check_overlap(pl_ips)
    print("=" * 58)
