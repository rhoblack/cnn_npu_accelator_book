# Ch12. PS에서 PL 제어하기 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/part2_capstone.c` | Part 2 캡스톤: AXI GPIO + Custom 레지스터 + Start/Done + 로그 매크로 통합 |
| `python/start_done_sim.py` | Start/Done Handshake 검증 시뮬레이터 (PS-PL 협력 Python 모델링) |

## 빌드 방법

### sw/part2_capstone.c (Vitis Bare-metal)

1. Vivado Block Design에 다음 IP를 추가한다.
   - AXI GPIO 0: CH1=LED 4-bit(출력), CH2=BTN 4-bit(입력), Dual Channel 체크
   - AXI GPIO 1: CH1=SW 4-bit(입력)
   - Custom Filter IP (AXI4-Lite): Address Editor에서 0x43C00000 할당

2. XDC 파일에 핀 제약 추가 후 Bitstream 생성

3. Vitis -> New Application Project, XSA Import, `part2_capstone.c` 추가

4. BSP 의존성: `xgpio.h`, `xil_io.h`, `xtime_l.h`, `sleep.h`, `xparameters.h`

5. DEBUG 로그 활성화: Project Properties -> C/C++ Build -> Symbols -> `-DDEBUG_MODE`

6. Build -> Run (UART 터미널 115200 baud)

### python/start_done_sim.py

```powershell
cd python
python start_done_sim.py
```

## 예상 UART 출력 (part2_capstone.c)

```
[INFO]  === Part 2 Capstone: PS-PL 완전 제어 시스템 ===
[INFO]  CPU 클록: 666666687 Hz
[INFO]  Filter IP 버전: 0x00010000
[INFO]  초기화 완료. SW0/SW1=모드선택, BTN0=단일프레임, BTN1=임계값+16
[INFO]  모드: GRAY  임계값: 128
[INFO]  BTN0: 단일 프레임 처리 시작
[INFO]  단일 프레임 처리 완료
[INFO]  BTN1: 임계값 -> 144
```

## Start/Done 핸드셰이크 순서

```
PS                          PL FSM
 |                           |
 |  CTRL[8] = 1 (START)      |
 |-------------------------->|
 |                           |  IDLE -> PROCESSING
 |                           |  STATUS[1] = 1 (BUSY)
 |                           |  ... 처리 중 ...
 |                           |  STATUS[2] = 1 (DONE)
 |<--------------------------|
 |  STATUS[2] 감지 (DONE)    |
 |  CTRL[8] = 0 (클리어)     |
 |-------------------------->|
 |                           |  DONE_STATE -> IDLE
```

## 핵심 패턴

| 패턴 | 코드 위치 | 설명 |
|------|----------|------|
| RMW | `filter_set_mode()` | ENABLE 비트 보존하며 MODE만 변경 |
| Start/Done | `trigger_single_frame()` | START 세트 -> DONE 폴링 -> START 클리어 |
| Timeout | `trigger_single_frame()` | XTime 기반 ms 단위 타임아웃 |
| 에지 감지 | `pressed = btn & ~btn_prev` | 꾹 누름과 짧은 눌림 구분 |
| 로그 매크로 | `LOG_INFO/DEBUG/ERROR` | 빌드 타임에 `-DDEBUG_MODE`로 레벨 제어 |

## 관련 챕터

- Chapter 12: PS에서 PL 제어하기 (Part 2 캡스톤)
- Chapter 11: Memory-mapped I/O와 volatile (video_filter_drv.h 드라이버)
- Chapter 9: Non-OS Bare-metal 실행 구조 (baremetal_main.c 기본 구조)
- 2권 Chapter 1: CNN NPU 제어 소프트웨어 (Start/Done 패턴 확장)
