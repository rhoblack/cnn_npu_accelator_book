# Ch16. Pcam to HDMI 디버깅 체크리스트 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/debug_main.c` | 단계별 초기화 상태 머신 + XTime 타임스탬프 로그 |
| `python/debug_log_analyzer.py` | UART 로그 파일 파싱 및 단계별 소요 시간 분석 |

## 빌드 방법

### sw/ (Vitis Bare-metal)

Vitis 프로젝트에 다음 파일들을 모두 추가:
- `debug_main.c` (이 챕터)
- `vdma_ctrl.h`, `vdma_ctrl.c` (Ch15)
- `ov5640_drv.h`, `ov5640_drv.c` (Ch13)

BSP 의존성:
- `xgpiops.h` (PS GPIO 드라이버)
- `xiicps.h` (PS I2C 드라이버)
- `xaxivdma.h` (AXI VDMA 드라이버)
- `xtime_l.h` (타임스탬프 측정)

빌드 후 JTAG 다운로드 (UART 115200 baud, HDMI 모니터 연결 필요)

### python/debug_log_analyzer.py

```powershell
# 내장 샘플 로그로 실행 (파일 없음)
python debug_log_analyzer.py

# 실제 UART 로그 파일 분석
python debug_log_analyzer.py --log uart_log.txt
```

## 예상 UART 출력 (debug_main.c -- 정상 동작 시)

```
[=== Pcam to HDMI Debug Build ===]
Zybo Z7-20 | Vitis 2022.2 | Bare-metal Debug

[    0 ms][INFO ] Stage 1: GPIO
[    1 ms][INFO ] Stage 2: I2C
[   12 ms][INFO ] Stage 3: CAM_ID
[   15 ms][INFO ] OV5640 device ID = 0x5640  OK
[   15 ms][INFO ] Stage 4: CAM_REGS  (720p 60fps)
[  320 ms][INFO ] OV5640 register init done
[  321 ms][INFO ] Stage 5: VDMA_S2MM
[  324 ms][INFO ] VDMA S2MM init done  (1280x720, stride=3840, 3 bufs)
[  324 ms][INFO ] Stage 6: VDMA_MM2S
[  325 ms][INFO ] VDMA MM2S init done  (FrameDelay=1)
[  325 ms][INFO ] All stages complete -- video system running
```

## 예상 Python 분석 출력 (샘플 로그)

```
[INFO] No log file specified. Using built-in sample log.

============================================================
 UART Log Analysis Report
============================================================
  Total lines  : 14
  Parsed lines : 14
  Errors       : 0
  Warnings     : 0
  Init result  : SUCCESS

[Stage Timing]
  INIT_GPIO       abs=    0 ms  delta=    0 ms
  INIT_I2C        abs=    1 ms  delta=    1 ms
  CAM_ID          abs=   12 ms  delta=   11 ms
  CAM_REGS        abs=   15 ms  delta=    3 ms
  VDMA_S2MM       abs=  321 ms  delta=  306 ms
  VDMA_MM2S       abs=  324 ms  delta=    3 ms
  DONE            abs=  325 ms  delta=    1 ms
```

## InitStage 열거형 및 의미

| 값 | 이름 | 설명 |
|----|------|------|
| 0 | INIT_IDLE | 초기 상태 |
| 1 | INIT_GPIO | PS GPIO (MIO LED/BTN) 초기화 |
| 2 | INIT_I2C | XIicPs I2C 드라이버 초기화 |
| 3 | INIT_CAM_ID | OV5640 Chip ID 확인 (0x5640) |
| 4 | INIT_CAM_REGS | OV5640 720p 60fps 레지스터 설정 |
| 5 | INIT_VDMA_S2MM | VDMA S2MM (카메라 -> DDR) 초기화 |
| 6 | INIT_VDMA_MM2S | VDMA MM2S (DDR -> 디스플레이) 초기화 |
| 7 | INIT_DONE | 전체 초기화 완료 |
| 0xFF | INIT_FAIL | 초기화 실패 (LED 빠른 점멸) |

## 주요 디버깅 힌트

| 실패 단계 | 원인 | 조치 |
|-----------|------|------|
| INIT_I2C | BSP xiicps 미포함 | BSP 라이브러리 설정 확인 |
| INIT_CAM_ID | FPC 케이블 방향 오류 | 케이블 뒤집어 재삽입 |
| INIT_CAM_ID | I2C 주소 불일치 | 0x3C 고정 (SCCB 주소) |
| INIT_VDMA_S2MM | 프레임 버퍼 주소 충돌 | Linker Script와 0x1A000000 구간 확인 |
| INIT_VDMA_MM2S | VDMA IP 설정 불일치 | Block Design의 Frame Buffer 수 확인 |

## 관련 챕터

- Chapter 16: Pcam to HDMI 디버깅 체크리스트
- Chapter 13: OV5640 I2C 드라이버 (ov5640_drv.c)
- Chapter 15: AXI VDMA 초기화 (vdma_ctrl.c)
