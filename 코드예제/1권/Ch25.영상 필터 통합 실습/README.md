# Ch25. 영상 필터 통합 실습 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/video_filter_top.sv` | Part 5 통합 필터 최상위 모듈 |
| `sw/main_filter_ctrl.c` | UART 인터랙티브 필터 제어 Bare-metal C |

## 의존성 파일

`video_filter_top.sv`는 내부에 `sobel_filter`를 인스턴스화한다.
Vivado 프로젝트에 다음 파일을 함께 추가해야 한다:

| 파일 위치 | 용도 |
|----------|------|
| `Ch24.3x3 영상 필터 설계/rtl/sobel_filter.sv` | Sobel 3×3 필터 (필수) |

## 필터 선택 코드 (ctrl_reg[2:0])

| filter_sel | 필터 | 레이턴시 |
|-----------|------|---------|
| 0 | Bypass (원본 RGB) | 1클럭 |
| 1 | Grayscale BT.601 | 1클럭 |
| 2 | Threshold 이진화 | 1클럭 |
| 3 | Sobel Edge Detection | 2라인 + 3클럭 |
| 4 | Invert 반전 | 1클럭 |
| 5 | Brightness 조정 | 1클럭 |

## 제어 레지스터 맵 (ctrl_reg[31:0])

```
[31:24] 예약
[23:16] brightness_off  (부호 있는 8비트, -128~127)
[15:8]  threshold_val   (0~255)
[ 7:3]  예약
[ 2:0]  filter_sel      (0~5)
```

## 시뮬레이션 (Vivado)

### Ch20 Testbench에 연결

```systemverilog
logic [31:0] ctrl_reg = 32'h00_80_00; // Threshold=128, sel=Bypass

video_filter_top #(
    .IMG_WIDTH  (8),
    .IMG_HEIGHT (8),
    .DATA_WIDTH (24),
    .TUSER_WIDTH(1)
) u_dut (
    .aclk       (clk),
    .aresetn    (aresetn),
    .ctrl_reg   (ctrl_reg),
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

### 순차 필터 테스트

```systemverilog
// 각 filter_sel로 동일 프레임 전송 → 예상값 비교
for (int sel = 0; sel < 6; sel++) begin
    if (sel != 3) begin  // Sobel 제외 (레이턴시 다름)
        ctrl_reg = {8'h0, 8'h32, 8'd128, 3'(sel)};  // brightness=+50, thresh=128
        run_test_frames(1);
        $display("filter_sel=%0d: err=%0d", sel, error_count);
    end
end
```

## 빌드 (Vitis Bare-metal)

1. Vitis 프로젝트에 `main_filter_ctrl.c` 추가
2. AXI GPIO 베이스 주소 확인: `xparameters.h`의 `XPAR_AXI_GPIO_0_BASEADDR`
3. AXI GPIO IP 설정: GPIO Width = 32, All Output, No Interrupt

## UART 키 맵

| 키 | 동작 |
|----|------|
| '0' | Bypass (원본) |
| '1' | Grayscale |
| '2' | Threshold |
| '3' | Sobel |
| '4' | Invert |
| '5' | Brightness |
| '+' / '=' | Threshold +10 |
| '-' | Threshold -10 |
| 'b' | Brightness +10 |
| 'd' | Brightness -10 |
| 'r' / 'R' | 기본값 리셋 |
| 'h' / '?' | 도움말 |

## Block Design 연결

```
Pcam → MIPI CSI-2 → Demosaic → video_filter_top → AXI VDMA → HDMI TX
                                      ↑
                               AXI GPIO (ctrl_reg)
```

## 주의사항

**Sobel 레이턴시 불일치**: `filter_sel=3`(Sobel)은 다른 필터에 비해 2라인 이상 지연된다.
필터 전환 직후 첫 1~2 프레임은 화면이 어색하게 나올 수 있다.
프레임 단위 필터 전환을 원하면 TUSER=1 시점을 감지하여 ctrl_reg를 업데이트해야 한다.

## 관련 챕터

- Chapter 22: RGB to Grayscale (gray_val 계산)
- Chapter 23: Threshold / Invert / Brightness
- Chapter 24: 3x3 Sobel 필터 (sobel_filter.sv 의존성)
- Chapter 25: 영상 필터 통합 실습 (이 챕터)
- 2권 Chapter 22~: CNN NPU 가속기 (Line Buffer 구조 계승)
