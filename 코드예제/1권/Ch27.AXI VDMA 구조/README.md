# Ch27. AXI VDMA 구조 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/vdma_regs.h` | VDMA 레지스터 오프셋 및 비트 마스크 헤더 |
| `sw/vdma_debug.c` | VDMA 상태 덤프 / Reset / Halted 대기 유틸리티 |
| `tcl/vdma_setup.tcl` | Vivado Block Design VDMA IP 파라미터 설정 스크립트 |

## AXI VDMA 레지스터 맵 (PG020 기준)

### MM2S 채널 (DDR Read → AXI4-Stream 출력)

| 오프셋 | 레지스터 | 설명 |
|--------|----------|------|
| 0x00 | MM2S_VDMACR | Control Register (RS, CircMode, Reset) |
| 0x04 | MM2S_VDMASR | Status Register (Halted, Idle, Error) |
| 0x50 | MM2S_VSIZE | Vertical Size (라인 수) — 쓰면 전송 시작 |
| 0x54 | MM2S_HSIZE | Horizontal Size (bytes/line) |
| 0x58 | MM2S_FRMDLY_STRIDE | Frame Delay[28:24] + Stride[15:0] |
| 0x5C + 4n | MM2S_START_ADDR(n) | Frame n 시작 주소 (n=0..2) |

### S2MM 채널 (AXI4-Stream 입력 → DDR Write)

| 오프셋 | 레지스터 | 설명 |
|--------|----------|------|
| 0x30 | S2MM_VDMACR | Control Register |
| 0x34 | S2MM_VDMASR | Status Register |
| 0xA0 | S2MM_VSIZE | Vertical Size — 쓰면 전송 시작 |
| 0xA4 | S2MM_HSIZE | Horizontal Size |
| 0xA8 | S2MM_FRMDLY_STRIDE | Frame Delay + Stride |
| 0xAC + 4n | S2MM_START_ADDR(n) | Frame n 시작 주소 |

## VDMA 초기화 순서 요약

```
1. vdma_soft_reset()        -- SW Reset 후 완료 대기
2. Frame 주소 레지스터 기록  -- START_ADDR(0..2) = FB_ADDR_*
3. FRMDLY_STRIDE 설정       -- MAKE_FRMDLY_STRIDE(0, 3840)
4. HSIZE 설정               -- 3840 (bytes/line)
5. CR 설정                  -- VDMACR_RS | VDMACR_Circular_Park | VDMACR_FRMCNT(3)
6. VSIZE 설정 (마지막)       -- 720 (전송 시작 트리거)
7. vdma_wait_halted_clear() -- Halted 비트 해제 확인
```

## 빌드 (Vitis Bare-metal)

```
1. vdma_regs.h, vdma_debug.c를 Vitis 프로젝트 src/ 에 복사
2. main.c에서:
   #include "vdma_regs.h"
   vdma_soft_reset(VDMA_BASE_ADDR, 0);   // MM2S
   vdma_soft_reset(VDMA_BASE_ADDR, 1);   // S2MM
   vdma_dump_status(VDMA_BASE_ADDR);
3. BSP xparameters.h에 XPAR_AXI_VDMA_0_BASEADDR가 자동 생성됨
   미생성 시 vdma_regs.h에서 VDMA_BASE_ADDR = 0x43000000UL 직접 지정
```

## Tcl 스크립트 사용법

```tcl
# Vivado Tcl Console에서 실행
source {d:/dev/.../tcl/vdma_setup.tcl}
```

Block Design에 `axi_vdma_0`이 추가된 상태에서 실행하면 1권 실습 권장 파라미터가 일괄 설정된다.

## 예상 UART 출력 (vdma_dump_status)

```
[VDMA] ===== VDMA 상태 덤프 (BASE=0x43000000) =====
[VDMA] MM2S CR = 0x00000003  Run=1  CircMode=1
[VDMA] MM2S HSIZE=3840  VSIZE=720  Stride=3840
[VDMA] MM2S Frame0 Addr = 0x10000000
[VDMA] MM2S Frame1 Addr = 0x10300000
[VDMA] MM2S Frame2 Addr = 0x10600000
[VDMA] MM2S SR = 0x00000002
  Halted      : no
  Idle        : yes (완료)
  VDMAIntErr  : ok
  VDMASlvErr  : ok
  VDMADecErr  : ok
  SOFEarlyErr : ok
  EOLEarlyErr : ok
  ErrIntr     : clear
  [OK] 채널 정상 동작 중
[VDMA] ---
...
[VDMA] ==========================================
```

## 관련 챕터

- Chapter 26: DDR Frame Buffer 구조 (FB_ADDR_* 상수 정의)
- Chapter 27: AXI VDMA 구조 (이 챕터)
- Chapter 28: PS에서 Bare-metal로 VDMA 제어하기 (전체 초기화 코드)
