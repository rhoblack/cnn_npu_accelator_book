// video_filter_top.sv
// Part 5 통합 필터 최상위 모듈
// 1권 Chapter 25 -- 영상 필터 통합 실습
//
// 지원 필터 (filter_sel[2:0]):
//   0: Bypass         — 원본 RGB 통과
//   1: Grayscale      — BT.601 변환 ({G,G,G} 출력)
//   2: Threshold      — Grayscale → 이진화
//   3: Sobel          — Grayscale → Sobel Edge (내부 Line Buffer 포함)
//   4: Invert         — ~Grayscale
//   5: Brightness     — Grayscale + brightness_off (Saturation)
//
// 제어 레지스터 (ctrl_reg[31:0] — AXI GPIO 연결):
//   [2:0]   filter_sel:    필터 선택
//   [7:3]   예약
//   [15:8]  threshold_val: Threshold 임계값 (0~255)
//   [23:16] brightness_off: Brightness 오프셋 (부호 있는 8비트, -128~127)
//   [31:24] 예약
//
// 파이프라인 레이턴시:
//   Bypass / Grayscale / Threshold / Invert / Brightness: 1클럭
//   Sobel (filter_sel=3): 2라인 + 약 3클럭 (Line Buffer 지연)
//   → 레이턴시 불일치: sel=3 사용 시 다운스트림 타이밍 주의
//
// Block Design 연결:
//   Demosaic → video_filter_top → VDMA
//   AXI GPIO (32비트 출력) → ctrl_reg

module video_filter_top #(
    parameter int IMG_WIDTH   = 1280,
    parameter int IMG_HEIGHT  = 720,
    parameter int DATA_WIDTH  = 24,     // RGB888: 24
    parameter int TUSER_WIDTH = 1
) (
    input  logic                    aclk,
    input  logic                    aresetn,

    // AXI GPIO 연결 (32비트 제어 레지스터)
    input  logic [31:0]             ctrl_reg,

    // Slave 포트 (RGB888 입력)
    input  logic [DATA_WIDTH-1:0]   s_axis_tdata,
    input  logic                    s_axis_tvalid,
    output logic                    s_axis_tready,
    input  logic                    s_axis_tlast,
    input  logic [TUSER_WIDTH-1:0]  s_axis_tuser,

    // Master 포트 (RGB888 또는 {G,G,G} 출력)
    output logic [DATA_WIDTH-1:0]   m_axis_tdata,
    output logic                    m_axis_tvalid,
    input  logic                    m_axis_tready,
    output logic                    m_axis_tlast,
    output logic [TUSER_WIDTH-1:0]  m_axis_tuser
);

    // ----------------------------------------------------------
    // 제어 레지스터 파싱
    // ----------------------------------------------------------
    logic [2:0]              filter_sel;
    logic [7:0]              threshold_val;
    logic signed [7:0]       brightness_off;

    assign filter_sel     = ctrl_reg[2:0];
    assign threshold_val  = ctrl_reg[15:8];
    assign brightness_off = ctrl_reg[23:16];

    // ----------------------------------------------------------
    // 채널 분리 (조합 논리)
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
    // ----------------------------------------------------------
    logic [7:0] thresh_result;
    assign thresh_result = (gray_val >= threshold_val) ? 8'hFF : 8'h00;

    // ----------------------------------------------------------
    // Invert 반전
    // ----------------------------------------------------------
    logic [7:0] invert_result;
    assign invert_result = ~gray_val;

    // ----------------------------------------------------------
    // Brightness + Saturation Clipping
    // ----------------------------------------------------------
    logic signed [9:0] bright_sum;
    logic         [7:0] bright_result;
    always_comb begin
        bright_sum = $signed({2'b0, gray_val})
                   + $signed({{2{brightness_off[7]}}, brightness_off});
        if (bright_sum < 0)        bright_result = 8'h00;
        else if (bright_sum > 255) bright_result = 8'hFF;
        else                       bright_result = bright_sum[7:0];
    end

    // ----------------------------------------------------------
    // Sobel 3×3 (내부 Line Buffer 포함)
    // 입력: gray_val (조합 논리 — Grayscale 변환 후)
    // 출력: sobel_m_tdata/tvalid/tready/tlast/tuser
    // 주의: Sobel은 2라인 지연 발생 → 다른 필터와 레이턴시 불일치
    // ----------------------------------------------------------
    logic [7:0]  sobel_s_tdata;
    logic        sobel_s_tvalid, sobel_s_tready;
    logic        sobel_s_tlast, sobel_s_tuser;
    logic [23:0] sobel_m_tdata;
    logic        sobel_m_tvalid, sobel_m_tready;
    logic        sobel_m_tlast, sobel_m_tuser;

    // Sobel 입력: Grayscale 변환 결과를 그대로 사용
    assign sobel_s_tdata  = gray_val;
    assign sobel_s_tvalid = s_axis_tvalid && (filter_sel == 3'd3);
    assign sobel_s_tlast  = s_axis_tlast;
    assign sobel_s_tuser  = s_axis_tuser[0];
    assign sobel_m_tready = m_axis_tready;

    sobel_filter #(
        .IMG_WIDTH  (IMG_WIDTH),
        .IMG_HEIGHT (IMG_HEIGHT),
        .DATA_WIDTH (8),
        .OUT_WIDTH  (24)
    ) u_sobel (
        .aclk           (aclk),
        .aresetn        (aresetn),
        .s_axis_tdata   (sobel_s_tdata),
        .s_axis_tvalid  (sobel_s_tvalid),
        .s_axis_tready  (sobel_s_tready),
        .s_axis_tlast   (sobel_s_tlast),
        .s_axis_tuser   (sobel_s_tuser),
        .m_axis_tdata   (sobel_m_tdata),
        .m_axis_tvalid  (sobel_m_tvalid),
        .m_axis_tready  (sobel_m_tready),
        .m_axis_tlast   (sobel_m_tlast),
        .m_axis_tuser   (sobel_m_tuser)
    );

    // ----------------------------------------------------------
    // 출력 픽셀 선택 MUX
    //   1클럭 파이프라인 필터: Bypass/Gray/Threshold/Invert/Brightness
    //   Sobel: 별도 인스턴스 출력 사용 (레이턴시 다름)
    // ----------------------------------------------------------
    logic [7:0]          mono;      // 단일 채널 Grayscale 결과
    logic [DATA_WIDTH-1:0] out_pixel;

    always_comb begin
        case (filter_sel)
            3'd0:    begin mono = '0;            out_pixel = s_axis_tdata;       end  // Bypass
            3'd1:    begin mono = gray_val;      out_pixel = {mono, mono, mono}; end  // Grayscale
            3'd2:    begin mono = thresh_result; out_pixel = {mono, mono, mono}; end  // Threshold
            3'd3:    begin mono = '0;            out_pixel = sobel_m_tdata;      end  // Sobel
            3'd4:    begin mono = invert_result; out_pixel = {mono, mono, mono}; end  // Invert
            3'd5:    begin mono = bright_result; out_pixel = {mono, mono, mono}; end  // Brightness
            default: begin mono = '0;            out_pixel = s_axis_tdata;       end
        endcase
    end

    // ----------------------------------------------------------
    // TREADY 논리
    //   Sobel 모드: sobel_filter의 s_tready 사용
    //   그 외: 1클럭 파이프라인 TREADY
    // ----------------------------------------------------------
    logic tready_1clk;
    assign tready_1clk = !m_axis_tvalid || m_axis_tready;

    assign s_axis_tready = (filter_sel == 3'd3) ? sobel_s_tready : tready_1clk;

    // ----------------------------------------------------------
    // 1클럭 파이프라인 레지스터 (Sobel 이외 필터)
    // ----------------------------------------------------------
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= '0;
        end else begin
            if (filter_sel == 3'd3) begin
                // Sobel 모드: sobel_filter 출력 사용
                m_axis_tdata  <= sobel_m_tdata;
                m_axis_tvalid <= sobel_m_tvalid;
                m_axis_tlast  <= sobel_m_tlast;
                m_axis_tuser  <= {1'(sobel_m_tuser)};
            end else begin
                // 1클럭 파이프라인 모드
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
    end

endmodule
