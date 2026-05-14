# Ch23. Threshold / Invert / Brightness 필터 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/video_threshold_filter.sv` | Threshold + Invert + Brightness 통합 AXI4-Stream 필터 |
| `sw/filter_ctrl.c` | AXI GPIO로 필터 모드/파라미터 제어 (Bare-metal C) |

## 필터 선택 코드 (filter_sel[2:0])

| filter_sel | 필터 | 동작 |
|-----------|------|------|
| 0 | Bypass | 원본 RGB 통과 |
| 1 | Threshold | gray >= threshold_val → 255, 미만 → 0 |
| 2 | Invert | ~gray (255 - gray) |
| 3 | Brightness | gray + brightness_off (Saturation Clipping 포함) |
| 4 | Grayscale | BT.601 가중치 변환만 적용 |

## AXI GPIO 레지스터 매핑 (32비트)

```
gpio_out[2:0]   → filter_sel       (3비트)
gpio_out[15:8]  → threshold_val    (8비트, 0~255)
gpio_out[23:16] → brightness_off   (8비트, 부호 있음 -128~127)
```

## 시뮬레이션 (Vivado)

### Ch20 Testbench와 연결

`tb_video_filter.sv`의 DUT를 `video_threshold_filter`로 변경:

```systemverilog
video_threshold_filter #(
    .DATA_WIDTH (24),
    .TUSER_WIDTH(1)
) u_dut (
    .aclk           (clk),
    .aresetn        (aresetn),
    .filter_sel     (3'd1),       // 1=Threshold
    .threshold_val  (8'd128),     // 임계값 128
    .brightness_off (8'sd0),      // 사용 안 함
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

### 각 필터별 Golden Reference 함수 (Testbench에 추가)

```systemverilog
// Threshold 예상값 (BT.601 Gray 먼저 계산 후 이진화)
function automatic logic [23:0] ref_threshold;
    input logic [7:0] r, g, b;
    input logic [7:0] thresh;
    logic [15:0] acc;
    logic [7:0]  gray, t;
    begin
        acc  = (16'(r)*8'd77) + (16'(g)*8'd150) + (16'(b)*8'd29);
        gray = (|acc[15:8]) ? 8'hFF : acc[7:0];
        t    = (gray >= thresh) ? 8'hFF : 8'h00;
        return {t, t, t};
    end
endfunction

// Invert 예상값
function automatic logic [23:0] ref_invert;
    input logic [7:0] r, g, b;
    logic [15:0] acc;
    logic [7:0]  gray, inv;
    begin
        acc  = (16'(r)*8'd77) + (16'(g)*8'd150) + (16'(b)*8'd29);
        gray = (|acc[15:8]) ? 8'hFF : acc[7:0];
        inv  = ~gray;
        return {inv, inv, inv};
    end
endfunction

// Brightness 예상값 (Saturation 포함)
function automatic logic [23:0] ref_brightness;
    input logic [7:0] r, g, b;
    input logic signed [7:0] offset;
    logic [15:0]      acc;
    logic [7:0]       gray;
    logic signed [9:0] s;
    logic [7:0]        result;
    begin
        acc = (16'(r)*8'd77) + (16'(g)*8'd150) + (16'(b)*8'd29);
        gray = (|acc[15:8]) ? 8'hFF : acc[7:0];
        s = $signed({2'b0, gray}) + $signed({{2{offset[7]}}, offset});
        if (s < 0)        result = 8'h00;
        else if (s > 255) result = 8'hFF;
        else              result = s[7:0];
        return {result, result, result};
    end
endfunction
```

## 빌드 방법 (Vitis Bare-metal)

1. Vitis 프로젝트에 `filter_ctrl.c` 추가
2. AXI GPIO 베이스 주소 확인:
   - Vivado Address Editor → AXI GPIO → Base Address
   - BSP `xparameters.h`: `XPAR_AXI_GPIO_0_BASEADDR`
3. AXI GPIO IP 설정: GPIO Width = 32, All Outputs

## Saturation Clipping 동작

```
입력 gray=200, brightness_off=+100
  bright_sum = 200 + 100 = 300 → 255로 클리핑

입력 gray=30, brightness_off=-100
  bright_sum = 30 - 100 = -70 → 0으로 클리핑

입력 gray=128, brightness_off=+50
  bright_sum = 128 + 50 = 178 → 정상 (178)
```

## 관련 챕터

- Chapter 22: RGB to Grayscale 설계 (BT.601, gray_val 기반)
- Chapter 23: Threshold / Invert / Brightness 필터 (이 챕터)
- Chapter 24: 3x3 영상 필터 설계 (Line Buffer, Convolution)
- Chapter 25: 영상 필터 통합 실습
