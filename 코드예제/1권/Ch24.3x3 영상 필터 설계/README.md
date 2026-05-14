# Ch24. 3x3 영상 필터 설계 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/sobel_filter.sv` | 3×3 Sobel Edge Detection 전용 필터 (BRAM Line Buffer) |
| `rtl/video_3x3_filter.sv` | Blur / Gaussian / Sharpen / Sobel X/Y / Edge 통합 필터 |
| `python/sobel_golden_gen.py` | Sobel Golden Reference 생성 (Testbench용 .hex) |

## 주요 설계 포인트

### Line Buffer (BRAM 추론)

```systemverilog
(* ram_style = "block" *) logic [7:0] lb0 [0:IMG_WIDTH-1];
(* ram_style = "block" *) logic [7:0] lb1 [0:IMG_WIDTH-1];
```

- `ram_style = "block"`: Vivado BRAM 추론 강제 어트리뷰트
- IMG_WIDTH=1280: 1280 × 8bit = 10KB → BRAM 자동 추론

### Window Buffer 슬라이딩

```
이전:  [A B C]    이후:  [B C lb0_out]
       [D E F]           [E F lb1_out]
       [G H I]           [H I gray_in]
```

### TUSER/TLAST 지연

Line Buffer BRAM 읽기 1클럭 지연 + Window 슬라이딩으로 인해
출력이 입력보다 약 2라인 지연됨. 2단 시프트 레지스터로 동기화.

## 시뮬레이션 (Vivado)

### sobel_filter 시뮬레이션

Ch20 Testbench DUT를 `sobel_filter`로 변경:

```systemverilog
sobel_filter #(
    .IMG_WIDTH  (IMG_WIDTH),
    .IMG_HEIGHT (IMG_HEIGHT),
    .DATA_WIDTH (8),      // Grayscale 입력
    .OUT_WIDTH  (24)      // HDMI 출력
) u_dut (
    .aclk          (clk),
    .aresetn        (aresetn),
    .s_axis_tdata  (s_tdata[7:0]),
    .s_axis_tvalid (s_tvalid),
    .s_axis_tready (s_tready),
    .s_axis_tlast  (s_tlast),
    .s_axis_tuser  (s_tuser[0]),
    .m_axis_tdata  (m_tdata),
    .m_axis_tvalid (m_tvalid),
    .m_axis_tready (m_tready),
    .m_axis_tlast  (m_tlast),
    .m_axis_tuser  (m_tuser[0])
);
```

주의: `DATA_WIDTH=8`이므로 Testbench `DATA_WIDTH` 파라미터도 8로 설정

### video_3x3_filter 시뮬레이션

```systemverilog
video_3x3_filter #(
    .IMG_WIDTH (IMG_WIDTH),
    .IMG_HEIGHT(IMG_HEIGHT)
) u_dut (
    .filter_sel (3'd6),  // Edge Magnitude
    ...
);
```

## Python Golden Reference 생성

### 기본 실행

```bash
python python/sobel_golden_gen.py
```

### 수직선 패턴 .hex 파일 생성

```bash
python python/sobel_golden_gen.py --hex --pattern vline
```

생성 파일:
- `golden_sobel_x_8x8.hex`
- `golden_sobel_y_8x8.hex`
- `golden_edge_mag_8x8.hex`
- `golden_blur_8x8.hex`
- `golden_gaussian_8x8.hex`
- `golden_sharpen_8x8.hex`
- `input_pattern_8x8.hex`

### Testbench에서 읽기

```systemverilog
logic [7:0] golden_edge [0:63];  // 8×8
initial $readmemh("golden_edge_mag_8x8.hex", golden_edge);

// 검증 시:
exp_edge = golden_edge[row * IMG_WIDTH + col];
actual   = m_tdata[7:0];
diff     = $abs($signed({1'b0, actual}) - $signed({1'b0, exp_edge}));
if (diff > 2) $error("[%0d][%0d]: exp=%0d act=%0d", row, col, exp_edge, actual);
```

## video_3x3_filter 필터 선택

| filter_sel | 필터 | 커널 |
|-----------|------|------|
| 0 | Bypass | 원본 그대로 |
| 1 | Blur | [1,1,1;1,1,1;1,1,1]/8 근사 |
| 2 | Gaussian | [1,2,1;2,4,2;1,2,1]/16 |
| 3 | Sharpen | [0,-1,0;-1,5,-1;0,-1,0] |
| 4 | Sobel X | [-1,0,1;-2,0,2;-1,0,1] |
| 5 | Sobel Y | [-1,-2,-1;0,0,0;1,2,1] |
| 6 | Edge Mag | \|Gx\|+\|Gy\| |

## 영상 필터 → CNN Convolution 연결

| 영상 필터 (1권 Ch24) | CNN Convolution (2권 Ch23) |
|---------------------|--------------------------|
| 고정 커널 (Sobel, Blur) | 학습된 가중치 |
| 단일 채널 Grayscale | 다중 채널 Feature Map |
| Line Buffer + Window | MAC Array 확장 |
| Zero Padding | Same/Valid Padding 선택 |

## 관련 챕터

- Chapter 22: RGB to Grayscale (sobel_filter 입력 전처리)
- Chapter 23: Threshold / Invert / Brightness (1픽셀 단위 필터)
- Chapter 24: 3x3 영상 필터 설계 (이 챕터)
- Chapter 25: 영상 필터 통합 실습
- 2권 Chapter 23: CNN Convolution Core (Line Buffer 구조 확장)
