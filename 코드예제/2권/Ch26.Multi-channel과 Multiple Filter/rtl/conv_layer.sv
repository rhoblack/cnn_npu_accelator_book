// =============================================================================
// conv_layer.sv
// CNN Conv Layer 최상위 통합 모듈
//
// 교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
// 섹션: 26.9 Conv Layer 통합 모듈
//
// 역할:
//   Part 5 (Ch22~Ch26)에서 설계한 모든 모듈을 통합하여
//   단일 CNN Conv Layer (Multi-channel + Multiple Filter)를 구현한다.
//
// 포함 모듈:
//   - layer_controller.sv  (Ch26)
//   - multi_channel_ctrl.sv (Ch26)
//   - weight_buffer.sv      (Ch26)
//   - psum_bram.sv          (Ch26)
//   - conv_core_3x3.sv      (Ch23) ← 외부 포트로 연결
//   - Feature Map BRAM      (외부 포트로 연결)
//   - Output BRAM           (외부 포트로 연결)
//
// 파라미터:
//   C_IN, C_OUT, H_IN, W_IN, K, STRIDE, PAD
//
// 주의:
//   conv_core_3x3.sv는 Ch23에서 설계하였으므로 여기서는 포트만 연결한다.
//   실제 시뮬레이션 시 Ch23 RTL 파일을 함께 컴파일한다.
// =============================================================================

module conv_layer #(
    parameter int C_IN   = 1,
    parameter int C_OUT  = 8,
    parameter int H_IN   = 28,
    parameter int W_IN   = 28,
    parameter int K      = 3,
    parameter int STRIDE = 1,
    parameter int PAD    = 1,
    // 파생 파라미터 (외부 override 금지)
    parameter int H_OUT      = (H_IN + 2*PAD - K) / STRIDE + 1,
    parameter int W_OUT      = (W_IN + 2*PAD - K) / STRIDE + 1,
    parameter int FMAP_DEPTH = C_IN * H_IN * W_IN,
    parameter int WBUF_DEPTH = C_OUT * C_IN * K * K,
    parameter int OUT_DEPTH  = C_OUT * H_OUT * W_OUT,
    parameter int FMAP_AW    = $clog2(FMAP_DEPTH),
    parameter int WBUF_AW    = $clog2(WBUF_DEPTH),
    parameter int OUT_AW     = $clog2(OUT_DEPTH),
    parameter int BIAS_AW    = (C_OUT > 1) ? $clog2(C_OUT) : 1,
    parameter int COUT_W     = (C_OUT > 1) ? $clog2(C_OUT) : 1,
    parameter int CIN_W      = (C_IN  > 1) ? $clog2(C_IN)  : 1
) (
    input  logic               clk,
    input  logic               rst_n,
    // ------------------------------------------------------------------
    // 제어 인터페이스
    // ------------------------------------------------------------------
    input  logic               start,
    output logic               done,
    // ------------------------------------------------------------------
    // Feature Map BRAM 인터페이스 (외부 SDP BRAM 또는 AXI BRAM Controller)
    // ------------------------------------------------------------------
    output logic               fmap_rd_en,
    output logic [FMAP_AW-1:0] fmap_rd_addr,
    input  logic signed [7:0]  fmap_rd_data,
    // ------------------------------------------------------------------
    // Weight BRAM Write 인터페이스 (PS → Weight Buffer 로딩)
    // ------------------------------------------------------------------
    input  logic               wbuf_wr_en,
    input  logic [WBUF_AW-1:0] wbuf_wr_addr,
    input  logic [7:0]         wbuf_wr_data,
    // ------------------------------------------------------------------
    // Bias 인터페이스
    // ------------------------------------------------------------------
    output logic [BIAS_AW-1:0] bias_addr,
    input  logic signed [15:0] bias_data,
    // ------------------------------------------------------------------
    // Output BRAM 인터페이스 (PL → DDR 또는 다음 레이어)
    // ------------------------------------------------------------------
    output logic               out_wen,
    output logic [OUT_AW-1:0]  out_addr,
    output logic signed [7:0]  out_wdata
);

// =============================================================================
// 내부 신호 — Weight Buffer 읽기 (Layer Controller → Weight Buffer)
// =============================================================================
logic [COUT_W-1:0]  wbuf_rd_k;
logic [CIN_W-1:0]   wbuf_rd_c;
logic [1:0]         wbuf_rd_r;
logic [1:0]         wbuf_rd_s;
logic               wbuf_rd_en_int;
logic signed [7:0]  wbuf_rd_data;
logic               wbuf_rd_valid;

// =============================================================================
// 내부 신호 — Conv Core 인터페이스
// =============================================================================
logic               conv_start_int;
logic [CIN_W-1:0]   conv_ch_sel;
logic               conv_pix_valid;
logic signed [23:0] conv_pix_data;
logic               conv_done_int;

// =============================================================================
// Weight Buffer 인스턴스
// =============================================================================
weight_buffer #(
    .C_OUT(C_OUT),
    .C_IN (C_IN),
    .K    (K)
) u_weight_buf (
    .clk       (clk),
    .rst_n     (rst_n),
    // Write Port (PS 로딩)
    .wr_en     (wbuf_wr_en),
    .wr_addr   (wbuf_wr_addr),
    .wr_data   (wbuf_wr_data),
    // Read Port (Conv Core)
    .rd_k      (wbuf_rd_k),
    .rd_c      (wbuf_rd_c),
    .rd_r      (wbuf_rd_r),
    .rd_s      (wbuf_rd_s),
    .rd_en     (wbuf_rd_en_int),
    .rd_data   (wbuf_rd_data),
    .rd_valid  (wbuf_rd_valid)
);

// =============================================================================
// Layer Controller 인스턴스
// =============================================================================
layer_controller #(
    .C_OUT (C_OUT),
    .C_IN  (C_IN),
    .H_OUT (H_OUT),
    .W_OUT (W_OUT),
    .K     (K)
) u_layer_ctrl (
    .clk            (clk),
    .rst_n          (rst_n),
    .start          (start),
    .done           (done),
    // Feature Map (단순화 — 실제로는 conv_core 내부에서 접근)
    .fmap_rd_en     (fmap_rd_en),
    .fmap_rd_addr   (fmap_rd_addr),
    .fmap_rd_data   (fmap_rd_data),
    // Weight Buffer
    .wbuf_k         (wbuf_rd_k),
    .wbuf_c         (wbuf_rd_c),
    .wbuf_r         (wbuf_rd_r),
    .wbuf_s         (wbuf_rd_s),
    .wbuf_rd_en     (wbuf_rd_en_int),
    .wbuf_rd_data   (wbuf_rd_data),
    .wbuf_rd_valid  (wbuf_rd_valid),
    // Bias
    .bias_addr      (bias_addr),
    .bias_data      (bias_data),
    // Output BRAM
    .out_wen        (out_wen),
    .out_addr       (out_addr),
    .out_wdata      (out_wdata),
    // Conv Core
    .conv_start     (conv_start_int),
    .conv_ch_sel    (conv_ch_sel),
    .conv_pix_valid (conv_pix_valid),
    .conv_pix_data  (conv_pix_data),
    .conv_done      (conv_done_int)
);

// =============================================================================
// Conv Core 연결 스텁
// (실제 구현에서는 conv_core_3x3, line_buffer, padding_ctrl, stride_ctrl을
//  여기에 인스턴스화하고 위 신호들과 연결한다)
//
// 시뮬레이션용 동작 모델 (BFM: Bus Functional Model)
// =============================================================================
`ifdef SIMULATION
// 시뮬레이션에서는 conv_core_3x3 BFM을 사용
// 실제 합성 시 이 블록을 제거하고 실제 모듈로 대체한다
conv_core_3x3_bfm #(
    .C_IN  (C_IN),
    .H_IN  (H_IN),
    .W_IN  (W_IN),
    .K     (K),
    .PAD   (PAD),
    .STRIDE(STRIDE)
) u_conv_bfm (
    .clk          (clk),
    .rst_n        (rst_n),
    .start        (conv_start_int),
    .ch_sel       (conv_ch_sel),
    .fmap_addr    (fmap_rd_addr),
    .fmap_data    (fmap_rd_data),
    .wbuf_k       (wbuf_rd_k),
    .wbuf_c       (wbuf_rd_c),
    .wbuf_r       (wbuf_rd_r),
    .wbuf_s       (wbuf_rd_s),
    .wbuf_data    (wbuf_rd_data),
    .pix_valid    (conv_pix_valid),
    .pix_data     (conv_pix_data),
    .done         (conv_done_int)
);
`else
// 합성 모드: 실제 conv_core_3x3 인스턴스 (Ch23 파일 필요)
// 여기에 실제 모듈 인스턴스화 코드를 작성한다
assign conv_pix_valid = 1'b0;
assign conv_pix_data  = '0;
assign conv_done_int  = 1'b0;
`endif

endmodule
