# Ch28. PS에서 Bare-metal로 VDMA 제어하기 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/vdma_ctrl.h` | VDMA 초기화/정지 함수 선언 |
| `sw/vdma_ctrl.c` | `vdma_init()`, `vdma_stop()` 구현 |
| `sw/vdma_debug.h` | VDMA 디버그 유틸리티 함수 선언 |
| `sw/main.c` | 전체 초기화 + 메인 루프 (Pcam to HDMI) |

## 의존 파일 (다른 챕터에서 복사)

| 파일 | 출처 |
|------|------|
| `frame_buffer.h` / `frame_buffer.c` | Ch26 코드예제 |
| `vdma_regs.h` | Ch27 코드예제 |
| `vdma_debug.c` | Ch27 코드예제 |

## Vitis 프로젝트 파일 구성

```
src/
├── frame_buffer.h    (Ch26)
├── frame_buffer.c    (Ch26)
├── vdma_regs.h       (Ch27)
├── vdma_debug.h      (Ch28)
├── vdma_debug.c      (Ch27)
├── vdma_ctrl.h       (Ch28)
├── vdma_ctrl.c       (Ch28)
└── main.c            (Ch28)
```

## VDMA 초기화 순서

```
1. Soft Reset (VDMACR[2] = 1 → 자동 클리어 대기)
2. Circular Mode 설정 (VDMACR[1] = 1)
3. Frame Buffer 주소 설정 (START_ADDR[0..2] 레지스터)
4. Stride 설정 (FRMDLY_STRIDE = 0x0F00 for stride=3840)
5. HSIZE 설정 (3840 bytes/line)
6. Run bit 설정 (VDMACR = RS | Circular_Park = 0x03)
7. VSIZE 설정 (720) ← 전송 시작 트리거 (반드시 마지막)
8. Halted 비트 해제 확인
```

## Cache 처리 정책

| 상황 | 함수 |
|------|------|
| VDMA 초기화 전 (PS가 FB 영역에 접근했을 수 있음) | `Xil_DCacheFlushRange` |
| VDMA S2MM 완료 후 PS가 픽셀 데이터 읽을 때 | `Xil_DCacheInvalidateRange` |
| PS가 FB에 데이터 기록 후 VDMA MM2S가 읽을 때 | `Xil_DCacheFlushRange` |

## 빌드 및 실행

```
1. Vivado에서 XSA 파일 생성 (Ch27 실습 참고)
2. Vitis에서 Platform Project 생성 (XSA 임포트)
3. Application Project 생성 후 위 src/ 파일 복사
4. vdma_regs.h에서 VDMA_BASE_ADDR 확인
   (Address Editor에서 axi_vdma_0 기본 주소 확인 후 일치 여부 검증)
5. Build (Ctrl+B) → Launch on Hardware
6. UART 터미널 115200 baud 연결
```

## 예상 UART 출력

```
======================================
  1권 Part 6: VDMA Frame Buffer 실습
======================================

[FB] === Frame Buffer 주소 유효성 검사 ===
[FB] OK   : Frame0   0x10000000  (2.64 MB / frame)
[FB] OK   : Frame1   0x10300000  (2.64 MB / frame)
[FB] OK   : Frame2   0x10600000  (2.64 MB / frame)
[FB] 결과   : 모든 Frame Buffer 주소 유효. VDMA 초기화 진행.

[MAIN] 초기화 전 VDMA 상태:
[VDMA] MM2S SR = 0x00000001  Halted: YES !!!
[VDMA] S2MM SR = 0x00000001  Halted: YES !!!

[VDMA] ===== VDMA 초기화 시작 =====
[VDMA] MM2S 초기화 시작...
[VDMA]   MM2S Frame0 Addr = 0x10000000
[VDMA]   MM2S Frame1 Addr = 0x10300000
[VDMA]   MM2S Frame2 Addr = 0x10600000
[VDMA] MM2S 초기화 완료 (SR=0x00000002)
[VDMA] S2MM 초기화 시작...
[VDMA] S2MM 초기화 완료 (SR=0x00000002)
[VDMA] ===== VDMA 초기화 완료 =====

[MAIN] VDMA 동작 중 -- HDMI 모니터를 확인하세요
[STATUS] MM2S SR=0x00000002 (running)  S2MM SR=0x00000002 (running)
[STATUS] ...
```

## 흔한 오류와 진단

| 증상 | 가능한 원인 |
|------|-----------|
| Halted=1, DecErr=1 | Frame Buffer 주소가 DDR 범위 밖 (fb_init_check 실패) |
| Halted=1, SlvErr=1 | HP 포트 미연결 또는 AXI Interconnect 오류 |
| Halted=1 (오류 없음) | VSIZE 전에 Run bit 미설정, 또는 VSIZE를 트리거 전에 설정 |
| 화면 밀림 | HSIZE를 픽셀 수(1280)로 설정 (3840 바이트여야 함) |
| 색상 이상 | HSIZE 또는 RGB/BGR 채널 순서 오류 |

## 관련 챕터

- Chapter 26: DDR Frame Buffer 구조 (frame_buffer.h/c)
- Chapter 27: AXI VDMA 구조 (vdma_regs.h, vdma_debug.c)
- Chapter 28: PS에서 Bare-metal로 VDMA 제어하기 (이 챕터)
- Chapter 29: 1권 최종 프로젝트 (전체 시스템 통합)
