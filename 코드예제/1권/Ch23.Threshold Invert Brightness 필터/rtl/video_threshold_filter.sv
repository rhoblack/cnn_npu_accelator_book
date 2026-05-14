// video_threshold_filter.sv
// Threshold + Invert + Brightness 통합 AXI4-Stream 필터
// 1권 Chapter 23 -- Threshold / Invert / Brightness 필터
//
// 지원 필터:
//   filter_sel = 0: Bypass (원본 RGB)
//   filter_sel = 1: Threshold 이진화 (gray >= threshold_val ? 255 : 0)
//   filter_sel = 2: Invert 반전 (~gray)
//   filter_sel = 3: Brightness 밝기 조정 (gray + brightness_off, Saturation)
//   filter_sel = 4: Grayscale only (BT.601, 원본 색상 제거)
//
// 입력: RGB888 24비트 (또는 Grayscale {G,G,G} 24비트)
// 출력: {result, result, result} 24비트 (Bypass 제외)
//
// AXI GPIO 연결 (32비트):
//   gpio_out[2:0]   → filter_sel
//   gpio_out[15:8]  → threshold_val
//   gpio_out[23:16] → brightness_off (signed 8비트)
//
// 파이프라인: 1단 (1클럭 레이턴시)

module video_threshold_filter #(
    parameter int DATA_WIDTH  = 24,   // TDATA 비트폭 (RGB888: 24)
    parameter int TUSER_WIDTH = 1     // TUSER 비트폭 (SOF: 1)
) (
    input  logic                    aclk,
    input  logic                    aresetn,

    // 필터 제어 레지스터 (AXI GPIO 연결)
    input  logic [2:0]              filter_sel,       // 필터 선택 (0~4)
    input  logic [7:0]              threshold_val,    // Threshold 임계값 (0~255)
    input  logic signed [7:0]       brightness_off,   // Brightness 오프셋 (-128~127)

    // Slave 포트 (RGB888 입력)
    input  logic [DATA_WIDTH-1:0]   s_axis_tdata,
    input  logic                    s_axis_tvalid,
    output logic                    s_axis_tready,
    input  logic                    s_axis_tlast,
    input  logic [TUSER_WIDTH-1:0]  s_axis_tuser,

    // Master 포트 (24비트 출력)
    output logic [DATA_WIDTH-1:0]   m_axis_tdata,
    output logic                    m_axis_tvalid,
    input  logic                    m_axis_tready,
    output logic                    m_axis_tlast,
    output logic [TUSER_WIDTH-1:0]  m_axis_tuser
);

    // ----------------------------------------------------------
    // 채널 분리 (조합 논리)
    // RGB888: [23:16]=R, [15:8]=G, [7:0]=B
    // ----------------------------------------------------------
    logic [7:0] r_ch, g_ch, b_ch;
    assign r_ch = s_axis_tdata[23:16];
    assign g_ch = s_axis_tdata[15: 8];
    assign b_ch = s_axis_tdata[ 7: 0];

    // ----------------------------------------------------------
    // BT.601 Grayscale 변환 (조합 논리)
    // Gray = (R×77 + G×150 + B×29) >> 8
    // ----------------------------------------------------------
    logic [15:0] gray_acc;
    logic  [7:0] gray_val;
    always_comb begin
        gray_acc = (16'(r_ch) * 8'd77)
                 + (16'(g_ch) * 8'd150)
                 + (16'(b_ch) * 8'd29);
        gray_val = (|gray_acc[15:8]) ? 8'hFF : gray_acc[7:0];
    end

    // ----------------------------------------------------------
    // Threshold 이진화
    // gray >= threshold_val → 255 (흰색)
    // gray <  threshold_val → 0   (검정)
    // ----------------------------------------------------------
    logic [7:0] thresh_result;
    always_comb
        thresh_result = (gray_val >= threshold_val) ? 8'hFF : 8'h00;

    // ----------------------------------------------------------
    // Invert 반전
    // output = ~gray = 255 - gray (8비트에서 동일)
    // ----------------------------------------------------------
    logic [7:0] invert_result;
    assign invert_result = ~gray_val;

    // ----------------------------------------------------------
    // Brightness 밝기 조정 + Saturation Clipping
    // output = gray + brightness_off (부호 있는 덧셈)
    // 결과 범위: -128 ~ 382 → 0~255 클리핑
    // 10비트 부호 있는 중간 값으로 오버플로 방지
    // ----------------------------------------------------------
    logic signed [9:0] bright_sum;
    logic         [7:0] bright_result;
    always_comb begin
        // gray_val: 0~255 (부호 없음) → {2'b0, gray_val} 부호 없는 9비트
        // brightness_off: -128~127 (부호 있는 8비트) → 부호 확장 10비트
        bright_sum = $signed({2'b0, gray_val})
                   + $signed({{2{brightness_off[7]}}, brightness_off});

        if (bright_sum < $signed(10'd0))
            bright_result = 8'h00;           // 하단 Saturation (0)
        else if (bright_sum > $signed(10'd255))
            bright_result = 8'hFF;           // 상단 Saturation (255)
        else
            bright_result = bright_sum[7:0]; // 정상 범위
    end

    // ----------------------------------------------------------
    // 필터 선택 MUX (조합 논리)
    // ----------------------------------------------------------
    logic [7:0] selected_gray;
    always_comb begin
        case (filter_sel)
            3'd0:    selected_gray = gray_val;       // Grayscale (Bypass 시 사용 안 함)
            3'd1:    selected_gray = thresh_result;  // Threshold 이진화
            3'd2:    selected_gray = invert_result;  // Invert 반전
            3'd3:    selected_gray = bright_result;  // Brightness 조정
            3'd4:    selected_gray = gray_val;       // Grayscale only
            default: selected_gray = gray_val;
        endcase
    end

    // 최종 출력 픽셀 결정
    //   filter_sel == 0: 원본 RGB 통과 (Bypass)
    //   그 외: {selected_gray, selected_gray, selected_gray} (흑백 24비트)
    logic [DATA_WIDTH-1:0] out_pixel;
    always_comb begin
        if (filter_sel == 3'd0)
            out_pixel = s_axis_tdata;   // 원본 RGB Bypass
        else
            out_pixel = {selected_gray, selected_gray, selected_gray};
    end

    // ----------------------------------------------------------
    // TREADY 논리 (Backpressure 처리)
    // ----------------------------------------------------------
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    // ----------------------------------------------------------
    // 1단 파이프라인 레지스터
    // ----------------------------------------------------------
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= '0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                m_axis_tdata  <= out_pixel;
                m_axis_tvalid <= 1'b1;
                m_axis_tlast  <= s_axis_tlast;
                m_axis_tuser  <= s_axis_tuser;
            end else if (m_axis_tready) begin
                m_axis_tvalid <= 1'b0;
            end
        end
    end

endmodule
