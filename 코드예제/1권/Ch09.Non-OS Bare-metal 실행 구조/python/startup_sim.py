#!/usr/bin/env python3
"""
startup_sim.py
Zynq Bare-metal Startup Code 동작 시뮬레이터
1권 Chapter 9 — Non-OS Bare-metal 실행 구조

실제 Startup Code(어셈블리)가 수행하는 메모리 초기화 과정을
Python으로 모델링하여 동작 원리를 가시화한다.

실행: python startup_sim.py
의존성: Python 3.8+, 외부 라이브러리 없음
"""

# -- 메모리 레이아웃 (Linker Script 값과 일치) ---------------------------------
LAYOUT = {
    "DDR_BASE"   : 0x0010_0000,   # ELF 로드 시작 (1 MB 오프셋)
    "TEXT_START" : 0x0010_0000,
    "TEXT_SIZE"  : 0x0004_0000,   # 256 KB (.text)
    "DATA_START" : 0x0014_0000,
    "DATA_SIZE"  : 0x0001_0000,   # 64 KB (.data)
    "BSS_START"  : 0x0015_0000,
    "BSS_SIZE"   : 0x0001_0000,   # 64 KB (.bss)
    "STACK_TOP"  : 0x0025_0000,   # 스택은 이 주소에서 아래 방향으로 자람
    "STACK_SIZE" : 0x0002_0000,   # 128 KB
    "HEAP_START" : 0x0027_0000,
    "HEAP_SIZE"  : 0x0004_0000,   # 256 KB
}


def startup_sequence(layout: dict, verbose: bool = True) -> dict:
    """
    Startup Code 실행 시뮬레이션.

    Returns
    -------
    dict: {"steps": list, "layout": dict}
    """
    steps = []

    def log(step: int, name: str, detail: str):
        if verbose:
            print(f"  Step {step}: [{name:<20s}] {detail}")
        steps.append({"step": step, "name": name, "detail": detail})

    print("=" * 60)
    print("  Startup Code 실행 시뮬레이션")
    print("=" * 60)

    # Step 1: 리셋 벡터 처리
    log(1, "Reset Vector",
        f"분기 -> 0x{layout['TEXT_START']:08X} (코드 시작)")

    # Step 2: 예외 벡터 테이블 설치
    vec_table_addr = layout["TEXT_START"]
    log(2, "Exception Vectors",
        f"0x{vec_table_addr:08X} ~ +0x20: IRQ/FIQ/Abort 핸들러 설치")

    # Step 3: 스택 포인터 초기화
    sp = layout["STACK_TOP"]
    log(3, "Stack Pointer Init",
        f"SP(SVC mode) = 0x{sp:08X}  "
        f"(크기 {layout['STACK_SIZE'] // 1024} KB)")

    # Step 4: MMU 및 캐시 설정
    log(4, "MMU Setup",
        "DDR -> Cacheable/Bufferable, Peripherals -> Device (non-cacheable)")

    # Step 5: BSS 섹션 0으로 초기화
    bss_s = layout["BSS_START"]
    bss_e = bss_s + layout["BSS_SIZE"]
    log(5, "BSS Clear",
        f"0x{bss_s:08X} ~ 0x{bss_e:08X}  "
        f"({layout['BSS_SIZE'] // 1024} KB -> 모두 0x00 으로 초기화)")

    # Step 6: .data 섹션 초기화 (JTAG 다운로드에서는 ELF 로더가 처리)
    data_s = layout["DATA_START"]
    data_e = data_s + layout["DATA_SIZE"]
    log(6, "Data Section",
        f"0x{data_s:08X} ~ 0x{data_e:08X}  "
        f"({layout['DATA_SIZE'] // 1024} KB, JTAG에서 ELF 로더가 직접 배치)")

    # Step 7: main() 호출
    log(7, "bl main()",
        f"Cortex-A9 PC -> main() 진입  (SP=0x{sp:08X})")

    print("=" * 60)
    return {"steps": steps, "layout": layout}


def linker_script_summary(layout: dict) -> None:
    """메모리 섹션 배치 요약 출력"""
    print("\n[Linker Script 메모리 배치 요약]")
    sections = [
        (".text",  "TEXT_START",  "TEXT_SIZE",  "코드 + 상수"),
        (".data",  "DATA_START",  "DATA_SIZE",  "초기값 있는 전역변수"),
        (".bss",   "BSS_START",   "BSS_SIZE",   "초기값 없는 전역변수 (0)"),
        ("Stack",  "STACK_TOP",   "STACK_SIZE", "지역변수, 복귀주소 (아래 방향)"),
        ("Heap",   "HEAP_START",  "HEAP_SIZE",  "malloc 동적 할당 영역"),
    ]
    total_used = 0
    for sec, start_k, size_k, desc in sections:
        s = layout[start_k]
        sz = layout[size_k]
        total_used += sz
        end = s + sz - 1
        print(f"  {sec:<8} 0x{s:08X} ~ 0x{end:08X}  "
              f"{sz // 1024:>4} KB  ({desc})")
    ddr_total_mb = 1024  # Zybo Z7-20: 1 GB DDR3
    print(f"\n  사용 합계: {total_used // 1024:,} KB / {ddr_total_mb} MB DDR")
    print(f"  남은 공간: {ddr_total_mb - total_used // 1024 // 1024:,} MB  "
          f"(Frame Buffer 등에 사용 가능)")


def stack_overflow_check(local_array_kb: int, stack_kb: int = 128) -> None:
    """
    지역 배열 크기와 스택 크기를 비교해 오버플로 위험을 경고한다.

    Parameters
    ----------
    local_array_kb : int
        지역 변수 배열의 크기 (KB)
    stack_kb : int
        Linker Script에 설정된 스택 크기 (KB)
    """
    print(f"\n[스택 오버플로 검사]")
    print(f"  스택 크기     : {stack_kb} KB")
    print(f"  지역 배열 크기: {local_array_kb} KB")
    if local_array_kb >= stack_kb * 0.8:
        print(f"  경고: 지역 배열이 스택의 80% 이상 -> 오버플로 위험!")
        print(f"  해결: 전역 배열(static uint8_t buf[...])로 변경하세요.")
    else:
        print(f"  여유: {stack_kb - local_array_kb} KB 남음 (안전)")


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    # 1) Startup Code 시뮬레이션
    result = startup_sequence(LAYOUT)

    # 2) Linker Script 메모리 배치 요약
    linker_script_summary(LAYOUT)

    # 3) 스택 오버플로 시나리오 확인
    stack_kb = LAYOUT["STACK_SIZE"] // 1024

    print("\n[시나리오 A] uint8_t local_buf[640*480*3] 지역 배열 선언 시")
    stack_overflow_check(
        local_array_kb=(640 * 480 * 3) // 1024,
        stack_kb=stack_kb
    )

    print("\n[시나리오 B] uint8_t local_buf[64] 지역 배열 선언 시")
    stack_overflow_check(local_array_kb=1, stack_kb=stack_kb)

    print("\n[시나리오 C] 1080p Frame Buffer: uint8_t fb[1920*1080*3]")
    print("  -> 전역 배열로 선언해야 합니다 (BSS 섹션 배치)")
    fb_kb = (1920 * 1080 * 3) // 1024
    print(f"  Frame Buffer 크기: {fb_kb:,} KB ({fb_kb / 1024:.1f} MB)")
