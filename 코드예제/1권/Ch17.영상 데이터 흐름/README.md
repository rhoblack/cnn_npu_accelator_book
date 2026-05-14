# Ch17. 영상 데이터 흐름 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/pixel_counter.sv` | AXI4-Stream Video 픽셀 위치 카운터 (TUSER/TLAST 기반) |
| `rtl/video_params_pkg.sv` | 영상 처리 공통 파라미터 패키지 (VGA/HD/FHD) |
| `tb/tb_pixel_counter.sv` | pixel_counter 모듈 Testbench (Backpressure 검증 포함) |
| `sw/video_config.h` | Bare-metal C 영상 파라미터 헤더 (해상도 선택 매크로) |
| `sw/video_info.c` | 영상 파라미터 UART 출력 함수 |
| `python/frame_bandwidth_calc.py` | 해상도별 프레임 크기 및 DDR 대역폭 계산기 |

## 시뮬레이션 (Vivado)

### tb_pixel_counter.sv 실행

1. Vivado 시뮬레이션 전용 프로젝트 생성
2. 소스 파일 추가: `rtl/pixel_counter.sv`, `tb/tb_pixel_counter.sv`
3. Simulation -> Run Behavioral Simulation -> Run All
4. Waveform 창에서 다음 신호 관찰:
   - `clk`, `rstn`
   - `tvalid`, `tready`, `tlast`, `tuser`
   - `px` (pixel_x), `py` (pixel_y)
   - `fs` (frame_start), `le` (line_end)

### 확인 포인트

- `TUSER[0]=1` 시 `pixel_y = 0` 리셋
- `TLAST=1` 시 `pixel_x = 0` 리셋 및 `pixel_y += 1`
- `TREADY=0` 구간에서 카운터 정지 (Backpressure 대응)
- 시뮬레이션 종료 시 `=== SIMULATION PASS ===` 출력

## 빌드 방법 (Vitis Bare-metal)

Vitis 프로젝트에 `video_config.h`, `video_info.c` 추가.

해상도 변경 시 `video_config.h`에서 하나만 활성화:
```c
/* #define VIDEO_VGA  */  /* 640x480  @ 60Hz */
#define   VIDEO_HD        /* 1280x720 @ 60Hz (기본) */
/* #define VIDEO_FHD  */  /* 1920x1080 @ 60Hz */
```

빌드 후 JTAG 다운로드 (UART 115200 baud).

## Python 계산기 실행

```powershell
cd python
python frame_bandwidth_calc.py
```

## 예상 Python 출력

```
======================================================================
 Frame Size & DDR Bandwidth Calculator
 Zybo Z7-20 / RGB888 / 60fps / DDR3 max 1600 MB/s
======================================================================

[케이스 1] VDMA S2MM + MM2S만 (CNN 추론 없음)
해상도      픽셀수     프레임(B)  프레임(MB) VDMA BW(MB/s)   합계 BW   여유율
------------------------------------------------------------------
VGA  480p      307,200      921,600       0.88          105.5      105.5    93.4% [OK]
HD   720p      921,600    2,764,800       2.64          316.4      316.4    80.2% [OK]
FHD 1080p    2,073,600    6,220,800       5.93          711.9      711.9    55.5% [OK]

[케이스 2] VDMA + CNN 추론 (200 MB/s 추가)
해상도      픽셀수     프레임(B)  프레임(MB) VDMA BW(MB/s)   합계 BW   여유율
------------------------------------------------------------------
VGA  480p      307,200      921,600       0.88          105.5      305.5    80.9% [OK]
HD   720p      921,600    2,764,800       2.64          316.4      516.4    67.7% [OK]
FHD 1080p    2,073,600    6,220,800       5.93          711.9      911.9    43.0% [OK]
```

## AXI4-Stream Video 신호 요약

| 신호 | 의미 |
|------|------|
| `TDATA[23:0]` | 픽셀 데이터 (R[23:16] G[15:8] B[7:0]) |
| `TVALID` | 현재 데이터가 유효한 픽셀 (Active Video 구간) |
| `TREADY` | 수신 측 준비 완료 (0이면 Backpressure) |
| `TLAST` | 현재 라인의 마지막 픽셀 (Line End) |
| `TUSER[0]` | 프레임의 첫 번째 픽셀 (Frame Start) |

## pixel_counter 포트 요약

| 포트 | 방향 | 설명 |
|------|------|------|
| `pixel_x` | output | 현재 픽셀의 열 번호 (0 ~ H_ACTIVE-1) |
| `pixel_y` | output | 현재 픽셀의 행 번호 (0 ~ V_ACTIVE-1) |
| `frame_start` | output | Frame Start 펄스 (1클럭) |
| `line_end` | output | Line End 펄스 (1클럭) |

## 관련 챕터

- Chapter 17: 영상 데이터 흐름 (이 챕터)
- Chapter 18: AXI4-Stream Video 신호 (상세 타이밍)
- Chapter 19: Video Stream 관찰과 ILA 디버깅
- Chapter 20~25: AXI4-Stream 비디오 필터 설계 (pixel_counter 활용)
