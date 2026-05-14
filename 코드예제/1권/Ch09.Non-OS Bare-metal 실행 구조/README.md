# Ch09. Non-OS Bare-metal 실행 구조 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/baremetal_main.c` | 완성형 Bare-metal 메인 루프 (버튼 폴링, 필터 모드 전환, LED 표시) |
| `python/startup_sim.py` | Startup Code 동작 시뮬레이터 (BSS 클리어, Linker Script 배치, 스택 오버플로 검사) |

## 빌드 방법

### sw/baremetal_main.c (Vitis Bare-metal)

1. Vitis -> New Application Project (Standalone BSP)
2. `baremetal_main.c`를 프로젝트에 추가
3. `GPIO_PL_BASE` (0x41200000) 와 `FILTER_BASE` (0x43C00000)를 Vivado Address Editor에서 확인한 실제 주소로 수정
4. BSP 라이브러리: `xil_printf`, `xil_io`, `sleep`, `xparameters.h` (Standalone BSP 기본 포함)
5. Build -> Run (Zybo Z7-20 연결, UART 터미널 115200 baud)

### python/startup_sim.py

```powershell
cd python
python startup_sim.py
```

## 예상 UART 출력 (baremetal_main.c)

```
=== Bare-metal Video Filter Controller ===
BSP UART: XPAR_PS7_UART_1_BASEADDR = 0xE0001000
[GPIO] AXI GPIO 초기화 완료
[FILTER] 초기화 완료 (모드=PASS, 임계값=128)
[BOOT] 시스템 준비 완료. 버튼으로 필터 모드를 변경하세요.
  BTN0=PASS  BTN1=GRAY  BTN2=THRESH  BTN3=SOBEL

[FILTER] 모드 변경 -> GRAY
[FILTER] 모드 변경 -> SOBEL
```

## 예상 Python 출력 (startup_sim.py, 요약)

```
  Step 1: [Reset Vector        ] 분기 -> 0x00100000 (코드 시작)
  Step 3: [Stack Pointer Init  ] SP(SVC mode) = 0x00250000  (크기 128 KB)
  Step 5: [BSS Clear           ] 0x00150000 ~ 0x00160000  (64 KB -> 모두 0x00)
  Step 7: [bl main()           ] Cortex-A9 PC -> main() 진입

[시나리오 A] uint8_t local_buf[640*480*3] 지역 배열 선언 시
  경고: 지역 배열이 스택의 80% 이상 -> 오버플로 위험!
```

## 핵심 개념

| 개념 | 설명 |
|------|------|
| Non-OS Bare-metal | OS 없이 main()에서 직접 하드웨어를 제어하는 방식 |
| Startup Code | 리셋 후 main() 호출 전에 스택, BSS, MMU를 초기화하는 어셈블리 코드 |
| Polling | `while (!sr & TXEMPTY) {}` 패턴으로 상태 레지스터를 반복 읽기 |
| 에지 감지 | `new_press = btn & ~prev_btn` — 꾹 누름과 짧은 눌림 구분 |
| BSS 섹션 | 초기값 없는 전역 변수 영역; Startup Code가 0으로 초기화 보장 |
| 스택 오버플로 | 큰 배열을 지역 변수로 선언하면 위험; 전역 `static` 배열로 선언해야 함 |

## 관련 챕터

- Chapter 9: Non-OS Bare-metal 실행 구조
- Chapter 8: PS 내부 구성과 메모리 맵 (레지스터 직접 접근)
- Chapter 10: Vitis Bare-metal 프로젝트 생성 실습
- Chapter 11: Memory-mapped I/O 심화 (volatile 완전 정복)
