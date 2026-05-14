# Ch20. AXI4-Stream Video Filter Testbench 설계 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `tb/tb_video_filter.sv` | Part 5 공용 AXI4-Stream Video Filter Testbench |

## Testbench 특징

- **Self-checking**: Grayscale 예상값과 DUT 출력을 자동 비교 (±1 허용 오차)
- **3단계 테스트**: Stall 없음 / Source TVALID Stall 20% / Sink TREADY Stall 30%
- **SVA Assertion**: TVALID=1, TREADY=0 구간에서 TDATA/TLAST/TUSER 안정성 자동 검증
- **타임아웃 감시**: 1ms 시뮬레이션 타임아웃 자동 종료

## 시뮬레이션 (Vivado)

### DUT 교체 방법

`tb_video_filter.sv`에서 u_dut 인스턴스 모듈명을 변경:

```systemverilog
// Ch21: video_passthrough
video_passthrough u_dut (...)

// Ch22: rgb_to_gray (기본값)
rgb_to_gray #(.IMG_WIDTH(IMG_WIDTH), .IMG_HEIGHT(IMG_HEIGHT)) u_dut (...)

// Ch23: video_threshold_filter
video_threshold_filter u_dut (...)

// Ch24: video_3x3_filter
video_3x3_filter u_dut (...)

// Ch25: video_filter_top
video_filter_top u_dut (...)
```

### 실행 절차

1. Vivado 시뮬레이션 전용 프로젝트 생성
2. 소스 파일 추가:
   - `tb/tb_video_filter.sv`
   - 테스트 대상 DUT RTL 파일 (Ch21~Ch25)
3. Simulation -> Set as Top (tb_video_filter 선택)
4. Run Behavioral Simulation -> Run All

### 예상 출력 (Pass 시)

```
[10 ns] Reset released.
=== Video Filter Testbench Start ===
  IMG: 8x8, DATA: 24-bit, Frames: 3
--- Test 1: No Stall ---
[20 ns] Sending frame 0 (8x8)
[820 ns] Frame 0 sent.
...
--- Test 2: Source TVALID Stall (20%) ---
...
--- Test 3: Sink TREADY Stall (30%) ---
...
===========================================
Simulation Complete
-------------------------------------------
  Total Pixels Checked : 576
  Total Errors         : 0
-------------------------------------------
  RESULT: *** PASS ***
===========================================
Frame Count -- Input: 9, Output: 9
```

## 파라미터 조정

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `IMG_WIDTH` | 8 | 테스트 프레임 가로 픽셀 수 |
| `IMG_HEIGHT` | 8 | 테스트 프레임 세로 픽셀 수 |
| `DATA_WIDTH` | 24 | TDATA 비트 폭 (RGB888=24, Grayscale=8) |
| `NUM_FRAMES` | 3 | 테스트할 프레임 수 |
| `TOLERANCE` | 1 | 픽셀 비교 허용 오차 (±N) |
| `RAND_SEED` | 42 | 랜덤 Stall 시드 (버그 재현 시 고정) |

## Testbench 구조

```
tb_video_filter
  ├── 클럭 생성 (100 MHz, CLK_PERIOD=10ns)
  ├── apply_reset 태스크 (Active-Low, 10클럭)
  ├── Source 측
  │   ├── axis_send_pixel (핸드셰이크 보장)
  │   ├── send_frame (2D 배열 -> AXI4-Stream)
  │   └── maybe_stall_src (TVALID 20% Stall)
  ├── Sink 측
  │   ├── maybe_stall_snk 백그라운드 (TREADY 30% Stall)
  │   └── recv_and_check_frame (수신 + 자동 비교)
  ├── SVA Assertions (프로토콜 위반 자동 감지)
  └── report_result (Pass/Fail 최종 판정)
```

## AXI4-Stream Stall 주입 원리

| Stall 유형 | 주입 위치 | 목적 |
|-----------|---------|------|
| Source Stall (TVALID=0) | Source -> DUT 입력 | 카메라 버벅임 모의 |
| Sink Stall (TREADY=0) | DUT -> Sink 출력 | VDMA Backpressure 모의 |

## 관련 챕터

- Chapter 18: AXI4-Stream Video 신호 (axis_video_checker 프로토콜 규칙)
- Chapter 20: AXI4-Stream Video Filter Testbench 설계 (이 챕터)
- Chapter 21: AXI4-Stream Video Filter 기본 구조 (video_passthrough)
- Chapter 22: RGB to Grayscale 설계 (rgb_to_gray -- 기본 DUT)
- Chapter 23~25: 각 필터를 이 Testbench에 연결하여 검증
