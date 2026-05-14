#!/usr/bin/env python3
"""
start_done_sim.py
Start/Done Handshake 동작 검증 시뮬레이터
1권 Chapter 12 — PS에서 PL 제어하기

PS(C 코드)와 PL(FSM)의 협력 과정을 Python 멀티스레딩으로 모델링한다.
실제 하드웨어 없이 핸드셰이크 프로토콜의 정확성을 검증한다.

두 가지 시나리오를 실행한다:
  1) 정상: 처리 완료 전에 타임아웃 발생하지 않음
  2) 타임아웃: 처리 시간이 타임아웃을 초과

실행: python start_done_sim.py
의존성: Python 3.8+, threading (표준 라이브러리)
"""

import time
import threading


class SharedRegisters:
    """
    PS(ARM)과 PL(FPGA FSM)이 공유하는 MMIO 레지스터를 시뮬레이션한다.
    실제 하드웨어에서는 AXI4-Lite 버스를 통해 양쪽이 같은 메모리를 접근한다.
    Python에서는 threading.Lock으로 데이터 경쟁을 방지한다.
    """
    def __init__(self):
        self.CTRL   = 0x00000010   # ENABLE=1, MODE=PASS(0), START=0
        self.STATUS = 0x00000000   # frame_active=0, busy=0, done=0
        self.lock   = threading.Lock()

    def read_ctrl(self) -> int:
        with self.lock:
            return self.CTRL

    def write_ctrl(self, v: int) -> None:
        with self.lock:
            self.CTRL = v

    def read_status(self) -> int:
        with self.lock:
            return self.STATUS

    def write_status(self, v: int) -> None:
        with self.lock:
            self.STATUS = v


# -- 비트 상수 ----------------------------------------------------------------
CTRL_START = 1 << 8   # CTRL 레지스터 비트 8
STAT_DONE  = 1 << 2   # STATUS 레지스터 비트 2
STAT_BUSY  = 1 << 1   # STATUS 레지스터 비트 1


def pl_fsm(regs: SharedRegisters, proc_time_ms: int = 80) -> None:
    """
    PL FSM(상태 머신) 동작 시뮬레이션 (별도 스레드에서 실행).

    상태 전이:
      IDLE -> (START 감지) -> PROCESSING -> (처리 완료) -> DONE_STATE
      DONE_STATE -> (START 클리어 감지) -> IDLE

    Parameters
    ----------
    regs : SharedRegisters
        PS와 공유하는 레지스터 객체
    proc_time_ms : int
        프레임 처리에 걸리는 시간 (ms)
    """
    state = "IDLE"
    print(f"  [PL FSM] 시작  초기 상태: {state}")

    while True:
        ctrl = regs.read_ctrl()

        if state == "IDLE":
            if ctrl & CTRL_START:
                state = "PROCESSING"
                regs.write_status(STAT_BUSY)   # BUSY=1, DONE=0
                print(f"  [PL FSM] IDLE -> PROCESSING  "
                      f"(처리 시간 예상: {proc_time_ms} ms)")
                time.sleep(proc_time_ms / 1000.0)

                regs.write_status(STAT_DONE)   # DONE=1, BUSY=0
                state = "DONE_STATE"
                print(f"  [PL FSM] PROCESSING -> DONE_STATE  (DONE 비트 세트)")

        elif state == "DONE_STATE":
            if not (ctrl & CTRL_START):        # PS가 START 클리어
                regs.write_status(0)           # 모든 상태 비트 클리어
                state = "IDLE"
                print(f"  [PL FSM] DONE_STATE -> IDLE  (START 클리어 감지)")
                break                          # 시뮬레이션 종료

        time.sleep(0.001)  # 1 ms 폴링 주기


def ps_controller(regs: SharedRegisters, timeout_ms: int = 1000) -> dict:
    """
    PS의 Start/Done Handshake 시뮬레이션 (메인 스레드에서 실행).

    프로토콜:
      1) 파라미터 설정 완료 확인
      2) START 비트 세트
      3) DONE 비트 폴링 (타임아웃 포함)
      4) START 비트 클리어

    Parameters
    ----------
    regs : SharedRegisters
        PL과 공유하는 레지스터 객체
    timeout_ms : int
        DONE 대기 타임아웃 (ms)

    Returns
    -------
    dict: {'success': bool, 'elapsed_ms': float}
    """
    print(f"  [PS] 파라미터 설정 완료")
    print(f"  [PS] START 비트 세트")

    ctrl = regs.read_ctrl() | CTRL_START
    regs.write_ctrl(ctrl)

    t_start = time.perf_counter()

    # DONE 폴링 + Timeout
    while not (regs.read_status() & STAT_DONE):
        elapsed = (time.perf_counter() - t_start) * 1000.0
        if elapsed > timeout_ms:
            print(f"  [PS] DONE 타임아웃 ({timeout_ms} ms)!")
            # START 클리어 (PL이 불확정 상태에 빠지지 않도록)
            ctrl = regs.read_ctrl() & ~CTRL_START
            regs.write_ctrl(ctrl)
            return {"success": False, "elapsed_ms": elapsed}
        time.sleep(0.001)

    elapsed_ms = (time.perf_counter() - t_start) * 1000.0
    print(f"  [PS] DONE 감지!  소요: {elapsed_ms:.1f} ms")

    # START 클리어 — PL FSM이 DONE_STATE에서 IDLE로 복귀
    ctrl = regs.read_ctrl() & ~CTRL_START
    regs.write_ctrl(ctrl)
    print(f"  [PS] START 클리어 -> 핸드셰이크 완료")

    return {"success": True, "elapsed_ms": elapsed_ms}


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 55)
    print("  Start/Done Handshake 시뮬레이터")
    print("=" * 55)

    scenarios = [
        (80,  1000, "정상 (80ms 처리, 1000ms 타임아웃)"),
        (200,  100, "타임아웃 (200ms 처리, 100ms 타임아웃)"),
    ]

    for proc_ms, timeout_ms, label in scenarios:
        print(f"\n[시나리오] {label}")
        regs = SharedRegisters()

        # PL FSM을 별도 스레드에서 실행 (daemon=True: 메인 스레드 종료 시 자동 종료)
        pl_thread = threading.Thread(
            target=pl_fsm, args=(regs, proc_ms), daemon=True
        )
        pl_thread.start()

        result = ps_controller(regs, timeout_ms)

        pl_thread.join(timeout=2.0)

        status = "성공" if result["success"] else "실패(타임아웃)"
        print(f"  결과: {status}  소요: {result['elapsed_ms']:.1f} ms")

    print("\n" + "=" * 55)
    print("핵심 교훈:")
    print("  - START 세트 후 DONE 폴링 -> START 클리어 순서를 반드시 지켜야 함")
    print("  - Timeout이 없으면 PL 고장 시 PS가 무한 대기에 빠짐")
    print("  - START 클리어 없이 루프 재시작 시 PL FSM이 DONE_STATE에 잠김")
    print("=" * 55)
