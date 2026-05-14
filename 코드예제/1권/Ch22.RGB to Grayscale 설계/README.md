# Ch22. RGB to Grayscale 설계 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/rgb_to_gray.sv` | BT.601 가중치 방식 Grayscale 필터 (메인 DUT) |
| `rtl/rgb_to_gray_avg.sv` | 단순 평균 방식 Grayscale 필터 (실습 1 비교용) |
| `tb/tb_rgb_to_gray.sv` | Self-checking Testbench (Spot Check + Ramp 패턴) |
| `python/grayscale_verify.py` | BT.601 vs 단순 평균 비교, Golden Reference 생성 |

## Grayscale 변환 공식

### BT.601 가중치 방식 (권장)

```
Gray = (R×77 + G×150 + B×29) >> 8
     ≈ R×0.299 + G×0.587 + B×0.114
```

가중치 합: 77+150+29 = 256 → 흰색(255,255,255) → Gray=255 (정확)

### 기준 색상 예상값

| 입력 (R,G,B) | BT.601 Gray | 단순 평균 Gray |
|-------------|------------|--------------|
| (255, 0, 0) 빨강 | 76 | 85 |
| (0, 255, 0) 초록 | 149 | 85 |
| (0, 0, 255) 파랑 | 28 | 85 |
| (255,255,255) 흰색 | 255 | 255 |
| (0, 0, 0) 검정 | 0 | 0 |
| (128,128,128) 회색 | 128 | 128 |

## 시뮬레이션 (Vivado)

### 파일 추가 순서

1. Vivado 시뮬레이션 프로젝트 생성
2. 소스 파일 추가:
   - `rtl/rgb_to_gray.sv` (DUT)
   - `tb/tb_rgb_to_gray.sv`
3. Simulation -> Set as Top (`tb_rgb_to_gray` 선택)
4. Run Behavioral Simulation -> Run All

### DUT 교체 (단순 평균 방식 비교)

`tb_rgb_to_gray.sv`에서 인스턴스 모듈명 변경:

```systemverilog
// BT.601 가중치 방식 (기본)
rgb_to_gray #(...) u_dut (...)

// 단순 평균 방식 (실습 1 단계 A)
rgb_to_gray_avg #(...) u_dut (...)
```

### Ch20 Testbench와 연결

`tb_video_filter.sv`의 DUT를 `rgb_to_gray`로 설정 (기본값):

```systemverilog
rgb_to_gray #(
    .IMG_WIDTH  (IMG_WIDTH),
    .IMG_HEIGHT (IMG_HEIGHT)
) u_dut (
    .aclk           (clk),
    .aresetn        (aresetn),
    .filter_enable  (1'b1),
    .s_axis_tdata   (s_tdata),
    .s_axis_tvalid  (s_tvalid),
    .s_axis_tready  (s_tready),
    .s_axis_tlast   (s_tlast),
    .s_axis_tuser   (s_tuser),
    .m_axis_tdata   (m_tdata),
    .m_axis_tvalid  (m_tvalid),
    .m_axis_tready  (m_tready),
    .m_axis_tlast   (m_tlast),
    .m_axis_tuser   (m_tuser)
);
```

### 예상 출력 (Pass 시)

```
[10 ns] Reset released.
=== RGB to Grayscale Testbench Start ===
  IMG: 8x8, DATA: 24-bit, Tolerance: ±1
--- Spot Check: 6 Reference Colors ---
  Spot[0]: RGB=0xff0000  exp=76  act=76  OK
  Spot[1]: RGB=0x00ff00  exp=149 act=149 OK
  Spot[2]: RGB=0x0000ff  exp=28  act=28  OK
  Spot[3]: RGB=0xffffff  exp=255 act=255 OK
  Spot[4]: RGB=0x000000  exp=0   act=0   OK
  Spot[5]: RGB=0x808080  exp=128 act=128 OK
--- Test 1: Ramp Pattern, No Stall ---
  Pixels checked: 64, Errors: 0
--- Test 2: Ramp Pattern, Sink Stall 30% ---
  Pixels checked: 64, Errors: 0
--- filter_enable Toggle Test ---
  Bypass mode:    0xa0b0c0 -> 0xa0b0c0  OK
  Grayscale mode: 0xa0b0c0 -> Gray=163  OK
===========================================
Simulation Complete
-------------------------------------------
  Total Pixels Checked : 128
  Total Errors         : 0
-------------------------------------------
  RESULT: *** PASS ***
===========================================
```

## Python 스크립트 실행

### 기본 실행 (콘솔 출력)

```bash
python python/grayscale_verify.py
```

### BT.601 vs 단순 평균 상세 비교

```bash
python python/grayscale_verify.py --compare
```

### Testbench용 Golden Reference .hex 파일 생성

```bash
python python/grayscale_verify.py --hex
# → golden_gray.hex 파일 생성
```

Testbench에서 $readmemh로 읽기:

```systemverilog
logic [7:0] golden [0:63];  // 8×8
initial $readmemh("golden_gray.hex", golden);
```

### 출력 예시

```
Spot Check: 기준 색상 BT.601 vs 단순 평균 비교
색상           RGB              이상적    BT.601   단순평균     오차BT    오차평균
순수 빨강  (255,  0,  0)     76.24      76       85       0.24      8.76
순수 초록  (  0,255,  0)    149.87     149       85       0.87     64.87
순수 파랑  (  0,  0,255)     29.07      28       85       1.07     55.93
흰색       (255,255,255)    255.00     255      255       0.00      0.00
검정       (  0,  0,  0)      0.00       0        0       0.00      0.00
```

## rgb_to_gray 포트 요약

| 포트 | 방향 | 비트폭 | 설명 |
|------|------|--------|------|
| `aclk` | 입력 | 1 | 시스템 클럭 |
| `aresetn` | 입력 | 1 | 비동기 리셋 (Active-Low) |
| `filter_enable` | 입력 | 1 | 1: Grayscale, 0: Bypass |
| `s_axis_tdata` | 입력 | 24 | RGB888 픽셀 입력 |
| `s_axis_tvalid` | 입력 | 1 | 데이터 유효 |
| `s_axis_tready` | 출력 | 1 | 수신 준비 |
| `s_axis_tlast` | 입력 | 1 | 라인 끝 |
| `s_axis_tuser[0]` | 입력 | 1 | 프레임 첫 픽셀 (SOF) |
| `m_axis_tdata` | 출력 | 24 | {Gray,Gray,Gray} 또는 RGB |
| `m_axis_tvalid` | 출력 | 1 | 출력 유효 |
| `m_axis_tready` | 입력 | 1 | 다운스트림 수신 준비 |
| `m_axis_tlast` | 출력 | 1 | 라인 끝 (동기화) |
| `m_axis_tuser` | 출력 | 1 | SOF (동기화) |

## 파이프라인 레이턴시

입력 → 출력: **1 클럭**

```
Clock 1: s_tvalid & s_tready (핸드셰이크)
Clock 2: m_tvalid = 1, m_tdata = {Gray,Gray,Gray}
```

## 비트폭 설계

```
입력:    8bit R,  8bit G,  8bit B
곱셈:   16bit(R×77), 16bit(G×150), 16bit(B×29)
누산:   16bit acc (최대 77×255+150×255+29×255 = 65280 < 65536)
출력:    8bit Gray = acc >> 8
확장:   24bit {Gray,Gray,Gray}
```

## 관련 챕터

- Chapter 20: AXI4-Stream Video Filter Testbench (tb_video_filter.sv -- 공용 TB)
- Chapter 21: AXI4-Stream Video Filter 기본 구조 (video_passthrough -- 골격)
- Chapter 22: RGB to Grayscale 설계 (이 챕터)
- Chapter 23: Threshold/Invert/Brightness 필터 (Grayscale 입력)
- Chapter 24: 3x3 영상 필터 설계 (Line Buffer 기반)
- Chapter 25: 영상 필터 통합 실습
