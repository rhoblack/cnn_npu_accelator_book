# Ch29. 1권 최종 프로젝트 -- 코드 예제

## 파일 목록

| 파일 | Level | 설명 |
|------|-------|------|
| `rtl/integrated_filter_pipeline.sv` | Level 4 | 통합 필터 파이프라인 최상위 모듈 |
| `rtl/axi_ctrl_regs_v2.sv` | Level 4 | AXI4-Lite 제어 레지스터 블록 (7개 레지스터) |
| `tb/tb_video_filter_top.sv` | Level 2 | video_filter_top Self-checking Testbench |
| `tb/tb_sobel_fileio.sv` | Level 3 | Sobel File I/O Testbench (Python 골든 비교) |
| `sw/main_level1.c` | Level 1 | Pcam to HDMI 기본 출력 (OV5640 + VDMA) |
| `sw/filter_ctrl.c` | Level 2 | UART 키 입력 필터 제어 루프 |
| `sw/vdma_double_buf.c` | Level 4 | VDMA Double Buffering 초기화 |
| `python/golden_sobel.py` | Level 3 | Sobel 골든 모델 + 테스트 파일 생성 |

## 의존 모듈 (다른 챕터에서 복사)

| 파일 | 출처 | 설명 |
|------|------|------|
| `video_filter_top.sv` | Ch25 | 통합 필터 최상위 (Stage 1, 2에 사용) |
| `sobel_filter.sv` | Ch24 | Sobel Edge Detection (Stage 3에 사용) |
| `frame_buffer.h/c` | Ch26 | Frame Buffer 주소 상수 |
| `vdma_regs.h` | Ch27 | VDMA 레지스터 오프셋 |
| `vdma_debug.h/c` | Ch27 | VDMA 상태 덤프 유틸리티 |
| `vdma_ctrl.h/c` | Ch28 | VDMA 초기화/정지 함수 |

## Level별 구성 요약

### Level 1 - Pcam to HDMI 기본 출력
- Vivado Block Design: MIPI RX + VDMA + HDMI TX
- Vitis: main_level1.c (OV5640 I2C 초기화 + VDMA 단일 버퍼)
- 확인: UART 출력 + HDMI 모니터 영상

### Level 2 - 필터 On/Off PS 제어
- 추가 RTL: video_filter_top.sv + axi_ctrl_regs.sv (Ch25)
- Vitis: filter_ctrl.c (UART 키 입력으로 Bypass/Grayscale/Threshold/Invert)
- 시뮬레이션: tb_video_filter_top.sv

### Level 3 - Sobel Edge Detection
- 추가 RTL: sobel_filter.sv (Ch24)
- Python: `python golden_sobel.py` 실행 → input_pixels.txt, expected_sobel.txt 생성
- 시뮬레이션: tb_sobel_fileio.sv (File I/O 비교)

### Level 4 - 통합 영상처리 시스템
- RTL: integrated_filter_pipeline.sv + axi_ctrl_regs_v2.sv
- Vitis: vdma_double_buf.c (Double Buffering)
- AXI4-Lite 레지스터 맵: 7개 레지스터 (CTRL, STAGE1~3, THRESHOLD, BRIGHTNESS, STATUS)

## AXI4-Lite 레지스터 맵 (axi_ctrl_regs_v2)

| 오프셋 | 레지스터 | 비트 | 기능 |
|--------|---------|------|------|
| 0x00 | CTRL | [0] | 전체 필터 Enable |
| 0x04 | STAGE1 | [0] | Grayscale Enable |
| 0x08 | STAGE2 | [1:0] | 0=Bypass, 1=Brightness, 2=Threshold, 3=Invert |
| 0x0C | STAGE3 | [1:0] | 0=Bypass, 1=Blur, 2=Sobel, 3=Sharpen |
| 0x10 | THRESHOLD | [7:0] | Threshold 기준값 (0~255) |
| 0x14 | BRIGHTNESS | [7:0] | 밝기 조정값 (128=유지) |
| 0x18 | STATUS | [3:0] | 읽기 전용 (현재 Stage 상태) |

## 시뮬레이션 실행

### tb_video_filter_top.sv (Level 2)
```
1. Vivado에서 시뮬레이션 소스로 추가:
   - tb_video_filter_top.sv (Top)
   - video_filter_top.sv (Ch25)
2. Behavioral Simulation 실행
3. "*** ALL PASS ***" 출력 확인
```

### tb_sobel_fileio.sv (Level 3)
```
1. Python 골든 파일 생성:
   cd python
   python golden_sobel.py

2. 생성된 파일을 Vivado 시뮬레이션 디렉토리에 복사:
   <project>.sim/sim_1/behav/xsim/input_pixels.txt
   <project>.sim/sim_1/behav/xsim/expected_sobel.txt

3. Vivado에서 시뮬레이션 소스로 추가:
   - tb_sobel_fileio.sv (Top)
   - sobel_filter.sv (Ch24)

4. Behavioral Simulation 실행
5. "*** ALL PASS ***" 출력 확인
```

## Vitis Level 1 빌드 순서
```
1. Vivado에서 Level 1 Block Design 구성 후 XSA Export
2. Vitis에서 Platform Project 생성 (XSA 임포트)
3. Application Project 생성 후 main_level1.c를 src/에 추가
4. Build (Ctrl+B) → Launch on Hardware
5. UART 터미널 115200 baud 연결
6. "VDMA 초기화 완료" 메시지 확인
7. HDMI 모니터에 Pcam 영상 출력 확인
```

## 관련 챕터

- Chapter 22: RGB to Grayscale 설계
- Chapter 23: Threshold / Invert / Brightness 필터
- Chapter 24: 3x3 Sobel 영상 필터 설계
- Chapter 25: 영상 필터 통합 실습
- Chapter 26: DDR Frame Buffer 구조
- Chapter 27: AXI VDMA 구조
- Chapter 28: PS에서 Bare-metal로 VDMA 제어하기
- Chapter 29: 1권 최종 프로젝트 (이 챕터)
