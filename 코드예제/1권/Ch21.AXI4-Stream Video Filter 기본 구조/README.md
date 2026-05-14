# Ch21. AXI4-Stream Video Filter 기본 구조 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/video_passthrough.sv` | AXI4-Stream Video Pass-Through 필터 (1클럭 파이프라인) |
| `rtl/video_passthrough_with_enable.sv` | Enable Register 포함 Pass-Through (AXI GPIO 연결) |
| `sw/filter_gpio_ctrl.c` | AXI GPIO로 Filter Enable 제어 (Bare-metal C) |

## 시뮬레이션 (Vivado)

### Ch20 Testbench와 연결

`tb_video_filter.sv`의 DUT 인스턴스를 `video_passthrough`로 변경:

```systemverilog
video_passthrough #(
    .DATA_WIDTH (24),
    .TUSER_WIDTH(1)
) u_dut (
    .aclk          (clk),
    .aresetn       (aresetn),
    .s_axis_tdata  (s_tdata),
    .s_axis_tvalid (s_tvalid),
    .s_axis_tready (s_tready),
    .s_axis_tlast  (s_tlast),
    .s_axis_tuser  (s_tuser),
    .m_axis_tdata  (m_tdata),
    .m_axis_tvalid (m_tvalid),
    .m_axis_tready (m_tready),
    .m_axis_tlast  (m_tlast),
    .m_axis_tuser  (m_tuser)
);
```

Pass-Through이므로 입력 == 출력 (1클럭 지연)이면 PASS.

## 빌드 방법 (Vitis Bare-metal)

Vitis 프로젝트에 `filter_gpio_ctrl.c` 추가.

AXI GPIO 베이스 주소 확인:
- Vivado Address Editor -> AXI GPIO -> Base Address 확인
- Vitis BSP `xparameters.h`에서 `XPAR_AXI_GPIO_0_BASEADDR` 확인

## video_passthrough 포트 요약

| 포트 | 방향 | 설명 |
|------|------|------|
| `s_axis_tdata[DATA_WIDTH-1:0]` | 입력 | 픽셀 데이터 |
| `s_axis_tvalid` | 입력 | 데이터 유효 |
| `s_axis_tready` | 출력 | 수신 준비 (Backpressure) |
| `s_axis_tlast` | 입력 | 라인 마지막 픽셀 |
| `s_axis_tuser[0]` | 입력 | 프레임 첫 픽셀 (Frame Start) |
| `m_axis_*` | 출력 | 처리된 픽셀 스트림 |

## TREADY 논리

```systemverilog
assign s_axis_tready = !m_axis_tvalid || m_axis_tready;
```

- 출력 레지스터가 비어 있으면(`!m_axis_tvalid`) 언제나 수신 가능
- 출력 레지스터에 데이터가 있어도 다운스트림이 받는 중이면(`m_axis_tready`) 수신 가능

## 필터로 확장하는 방법

`video_passthrough.sv`의 아래 줄을 교체:

```systemverilog
m_axis_tdata <= s_axis_tdata;   // <- 이 줄을 필터 로직으로 교체
```

예시 (Grayscale, Ch22):
```systemverilog
logic [7:0] r, g, b, gray;
assign r    = s_axis_tdata[23:16];
assign g    = s_axis_tdata[15:8];
assign b    = s_axis_tdata[7:0];
assign gray = (77*r + 150*g + 29*b) >> 8;
// always_ff 블록 안에서:
m_axis_tdata <= {gray, gray, gray};
```

## 관련 챕터

- Chapter 18: AXI4-Stream Video 신호 (axis_video_passthrough 기초)
- Chapter 20: AXI4-Stream Video Filter Testbench 설계 (tb_video_filter.sv)
- Chapter 21: AXI4-Stream Video Filter 기본 구조 (이 챕터)
- Chapter 22: RGB to Grayscale 설계 (video_passthrough 기반)
- Chapter 23: Threshold/Invert/Brightness 필터
- Chapter 24: 3x3 영상 필터 설계
- Chapter 25: 영상 필터 통합 실습
