#!/usr/bin/env python3
"""
volatile_sim.py
volatile 키워드 유무에 따른 컴파일러 최적화 차이 시뮬레이터
1권 Chapter 11 — Memory-mapped I/O와 volatile

실제 컴파일러(GCC arm-none-eabi -O2)의 동작을 Python으로 모델링.
세 가지 시나리오를 시뮬레이션한다:
  1) volatile 없는 폴링: 컴파일러가 메모리 읽기를 캐싱 -> 무한 루프 위험
  2) volatile 있는 폴링: 매 반복마다 실제 레지스터 읽기 -> 올바른 동작
  3) RMW 패턴: Read-Modify-Write로 원하는 비트만 안전하게 변경

실행: python volatile_sim.py
의존성: Python 3.8+, 외부 라이브러리 없음
"""


class FakeHardwareReg:
    """외부(하드웨어)가 값을 바꾸는 MMIO 레지스터를 시뮬레이션한다."""

    def __init__(self, name: str, initial_val: int = 0):
        self.name  = name
        self.value = initial_val
        self._access_log: list = []   # (op, val, caller) 튜플 목록

    def read(self, caller: str = "") -> int:
        self._access_log.append(("READ", self.value, caller))
        return self.value

    def write(self, val: int, caller: str = "") -> None:
        self._access_log.append(("WRITE", val, caller))
        self.value = val

    def hw_update(self, val: int) -> None:
        """하드웨어가 자발적으로 값을 변경 (예: 프레임 완료 시 비트 세트)"""
        old = self.value
        self.value = val
        print(f"  [HW] {self.name}: 0x{old:08X} -> 0x{val:08X}  (하드웨어가 변경)")

    def print_log(self) -> None:
        print(f"\n  [{self.name}] 접근 로그 ({len(self._access_log)}회):")
        for op, val, caller in self._access_log:
            who = f"  ({caller})" if caller else ""
            print(f"    {op:<5}  0x{val:08X}{who}")


def scenario_no_volatile(reg: FakeHardwareReg) -> None:
    """
    시나리오 1: volatile 없는 폴링 시뮬레이션.

    -O2 컴파일러는 첫 번째 읽기 결과를 CPU 레지스터에 캐싱하고
    이후 루프에서 메모리 접근을 생략한다.
    그 결과 하드웨어가 레지스터를 변경해도 루프가 탈출하지 못한다.
    """
    print("\n[시나리오 1] volatile 없는 폴링  (-O2 최적화)")
    print("  C 코드: while (!((*status_reg) & 0x1)) {}")
    print("  컴파일러 동작: 첫 읽기 후 CPU 레지스터에 캐시 -> 이후 읽기 생략")
    print()

    # 컴파일러가 캐싱한 값 (최초 1회만 읽음)
    cached_value = reg.read("최초 1회 읽기 (컴파일러 캐시)")
    print(f"  캐시된 값: 0x{cached_value:08X}")

    loop_count = 0
    for iteration in range(6):
        # 하드웨어가 레지스터를 변경해도 컴파일러는 cached_value만 본다
        if iteration == 2:
            reg.hw_update(0x00000001)  # frame_active 비트 세트

        # 최적화 컴파일러는 cached_value를 사용 (실제 메모리 읽기 없음)
        if cached_value & 0x1:
            print(f"  폴링 탈출! (캐시된 값 기준, {iteration}번째 반복)")
            break

        loop_count += 1
    else:
        print(f"  경고: {loop_count}회 반복 후에도 탈출 못함!")
        print(f"  실제 레지스터값: 0x{reg.value:08X}  (frame_active={reg.value & 1})")
        print("  -> 하드웨어가 레지스터를 변경했지만 컴파일러가 인식하지 못함")
        print("  -> 실제 C 코드에서는 무한 루프 발생!")

    reg.print_log()


def scenario_with_volatile(reg: FakeHardwareReg) -> None:
    """
    시나리오 2: volatile 사용 폴링 시뮬레이션.

    volatile 키워드가 있으면 컴파일러가 최적화를 수행하지 않는다.
    매 반복마다 실제 메모리(하드웨어 레지스터)에서 값을 읽는다.
    """
    print("\n[시나리오 2] volatile 있는 폴링  (올바른 구현)")
    print("  C 코드: while (!(*(volatile uint32_t*)addr & 0x1)) {}")
    print("  컴파일러 동작: 매 반복마다 실제 레지스터 읽기 (최적화 금지)")
    print()

    reg.value = 0  # 초기값 리셋

    loop_count = 0
    while loop_count < 10:
        # volatile: 매번 실제 메모리에서 읽음
        current_val = reg.read(f"반복 {loop_count}")

        # 2번째 반복에서 하드웨어가 비트를 세트
        if loop_count == 2:
            reg.hw_update(0x00000001)

        if current_val & 0x1:
            print(f"  폴링 성공! {loop_count}번째 반복에서 frame_active 감지")
            break

        loop_count += 1
    else:
        print("  타임아웃 (최대 10회 반복 초과)")

    reg.print_log()


def scenario_rmw(reg: FakeHardwareReg) -> None:
    """
    시나리오 3: Read-Modify-Write 패턴 시뮬레이션.

    CTRL 레지스터에서 ENABLE 비트(4번)는 유지하면서
    MODE 비트[1:0]만 변경하는 올바른 방법을 보여준다.
    """
    print("\n[시나리오 3] Read-Modify-Write 패턴")
    print("  목표: ENABLE 비트(4번)는 유지하고 MODE 비트[1:0]만 변경")
    print()

    ENABLE_BIT = 1 << 4   # 비트 4 = 0x10
    MODE_MASK  = 0x3u if False else 0x3   # Python에서는 그냥 0x3

    # 초기 상태: ENABLE=1, MODE=0 (PASS)
    reg.write(ENABLE_BIT | 0, "초기화: ENABLE=1, MODE=PASS")
    print(f"  초기 CTRL = 0x{reg.value:08X}  ENABLE={( reg.value >> 4) & 1}  "
          f"MODE={reg.value & 3}")

    # 잘못된 방법: 단순 쓰기 -> ENABLE 비트 소실
    print("\n  [잘못된 방법] 단순 Write: Xil_Out32(base, new_mode)")
    old_ctrl = reg.value
    reg.write(0x2, "단순 Write: MODE=THRESH (ENABLE 소실!)")
    print(f"  ENABLE 비트: {(old_ctrl >> 4) & 1} -> {(reg.value >> 4) & 1}  (소실 발생!)")

    # 올바른 방법: RMW
    print("\n  [올바른 방법] Read-Modify-Write")
    reg.write(ENABLE_BIT | 0, "RMW 시작: 초기 상태 복원")
    ctrl = reg.read("1) Read")
    print(f"  읽은 값: 0x{ctrl:08X}  ENABLE={(ctrl >> 4) & 1}  MODE={ctrl & 3}")

    ctrl &= ~MODE_MASK          # 2) Clear: MODE 비트 클리어
    print(f"  Clear 후: 0x{ctrl:08X}")

    ctrl |= (2 & MODE_MASK)     # 3) Set: MODE=THRESH(2)
    print(f"  Set 후:   0x{ctrl:08X}")

    reg.write(ctrl, "4) Write")
    print(f"  최종 CTRL = 0x{ctrl:08X}  ENABLE={(ctrl >> 4) & 1}  MODE={ctrl & 3}  "
          f"(ENABLE 비트 보존됨!)")

    reg.print_log()


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("  volatile 및 RMW 패턴 동작 시뮬레이터")
    print("=" * 60)

    # 시나리오 1: volatile 없는 폴링
    status_reg1 = FakeHardwareReg("VF_STATUS", initial_val=0x00000000)
    scenario_no_volatile(status_reg1)

    # 시나리오 2: volatile 있는 폴링
    status_reg2 = FakeHardwareReg("VF_STATUS_2", initial_val=0x00000000)
    scenario_with_volatile(status_reg2)

    # 시나리오 3: RMW 패턴
    ctrl_reg = FakeHardwareReg("VF_CTRL", initial_val=0x00000000)
    scenario_rmw(ctrl_reg)

    print("\n" + "=" * 60)
    print("결론:")
    print("  1. volatile 없이 폴링 -> 컴파일러가 읽기를 생략 -> 무한 루프 위험")
    print("  2. volatile 사용 시 매 반복마다 실제 레지스터 읽기 -> 올바른 동작")
    print("  3. 단순 쓰기로 레지스터 일부 비트 변경 시 다른 비트가 소실됨")
    print("  4. RMW 패턴(Read->Clear->Set->Write)으로 원하는 비트만 안전하게 변경")
    print("=" * 60)
