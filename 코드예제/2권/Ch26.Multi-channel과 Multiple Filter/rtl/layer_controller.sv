// =============================================================================
// layer_controller.sv
// Layer Controller: Output Channel Loop (k = 0..C_OUT-1) 제어
//
// 교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
// 섹션: 26.4 Output Channel Loop, 26.6 Layer Controller 구조
//
// 역할:
//   - k 루프를 돌며 multi_channel_ctrl을 반복 호출
//   - 각 k 완료 후 Bias 가산 + ReLU + Saturation → INT8 출력
//   - 출력 BRAM에 Y[k][h][w] 저장
//   - 모든 k 완료 후 done 출력
//
// 하위 모듈:
//   - multi_channel_ctrl.sv
//   - psum_bram.sv
//   - weight_buffer.sv (외부 포트로 연결)
// =============================================================================

module layer_controller #(
    parameter int C_OUT  = 8,
    parameter int C_IN   = 1,
    parameter int H_OUT  = 28,
    parameter int W_OUT  = 28,
    parameter int K      = 3,
    // 파생 파라미터
    parameter int COUT_W    = (C_OUT > 1) ? $clog2(C_OUT) : 1,
    parameter int CIN_W     = (C_IN  > 1) ? $clog2(C_IN)  : 1,
    parameter int PSUM_AW   = $clog2(H_OUT * W_OUT),
    parameter int OUT_AW    = $clog2(C_OUT * H_OUT * W_OUT),
    parameter int WBUF_AW   = $clog2(C_OUT * C_IN * K * K),
    parameter int BIAS_AW   = (C_OUT > 1) ? $clog2(C_OUT) : 1
) (
    input  logic               clk,
    input  logic               rst_n,
    // ------------------------------------------------------------------
    // 외부 제어
    // ------------------------------------------------------------------
    input  logic               start,
    output logic               done,
    // ------------------------------------------------------------------
    // Feature Map BRAM (외부)
    // ------------------------------------------------------------------
    output logic               fmap_rd_en,
    output logic [PSUM_AW-1:0] fmap_rd_addr,   // 단순화: 채널 오프셋은 외부 계산
    input  logic signed [7:0]  fmap_rd_data,
    // ------------------------------------------------------------------
    // Weight Buffer (외부)
    // ------------------------------------------------------------------
    output logic [COUT_W-1:0]  wbuf_k,
    output logic [CIN_W-1:0]   wbuf_c,
    output logic [1:0]         wbuf_r,
    output logic [1:0]         wbuf_s,
    output logic               wbuf_rd_en,
    input  logic signed [7:0]  wbuf_rd_data,
    input  logic               wbuf_rd_valid,
    // ------------------------------------------------------------------
    // Bias (외부)
    // ------------------------------------------------------------------
    output logic [BIAS_AW-1:0] bias_addr,
    input  logic signed [15:0] bias_data,
    // ------------------------------------------------------------------
    // Output BRAM (외부)
    // ------------------------------------------------------------------
    output logic               out_wen,
    output logic [OUT_AW-1:0]  out_addr,
    output logic signed [7:0]  out_wdata,
    // ------------------------------------------------------------------
    // Conv Core 인터페이스 (외부)
    // ------------------------------------------------------------------
    output logic               conv_start,
    output logic [CIN_W-1:0]   conv_ch_sel,
    input  logic               conv_pix_valid,
    input  logic signed [23:0] conv_pix_data,
    input  logic               conv_done
);

localparam int PSUM_DEPTH = H_OUT * W_OUT;

// =============================================================================
// FSM: Output Channel Loop
// =============================================================================
typedef enum logic [3:0] {
    LS_IDLE       = 4'd0,
    LS_OUT_INIT   = 4'd1,   // k = 0, 내부 초기화
    LS_IN_CH_RUN  = 4'd2,   // multi_channel_ctrl 실행
    LS_BIAS_READ  = 4'd3,   // Bias 읽기 (1클럭)
    LS_BIAS_WAIT  = 4'd4,   // Bias 읽기 완료 대기
    LS_RQ_START   = 4'd5,   // ReLU+Quant+OutStore 시작
    LS_RQ_RUN     = 4'd6,   // Partial Sum 읽기 → ReLU/Sat → 출력 쓰기
    LS_K_INC      = 4'd7,   // k 증가
    LS_DONE       = 4'd8
} ls_state_t;

ls_state_t ls_r, ls_ns;

// =============================================================================
// 카운터
// =============================================================================
logic [COUT_W-1:0] k_r;          // 현재 출력 채널 인덱스
logic              mch_start;
logic              mch_done;

// RQ(ReLU+Quant) 단계 픽셀 주소 카운터
logic [PSUM_AW-1:0] rq_addr;
logic               rq_done;
logic               rq_psum_rd_en;
logic               rq_out_wen;
logic signed [31:0] rq_psum_data;
logic               rq_psum_valid;

// =============================================================================
// 상태 레지스터
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) ls_r <= LS_IDLE;
    else        ls_r <= ls_ns;
end

always_comb begin
    ls_ns = ls_r;
    case (ls_r)
        LS_IDLE:      if (start)       ls_ns = LS_OUT_INIT;
        LS_OUT_INIT:                   ls_ns = LS_IN_CH_RUN;
        LS_IN_CH_RUN: if (mch_done)    ls_ns = LS_BIAS_READ;
        LS_BIAS_READ:                  ls_ns = LS_BIAS_WAIT;
        LS_BIAS_WAIT:                  ls_ns = LS_RQ_START;
        LS_RQ_START:                   ls_ns = LS_RQ_RUN;
        LS_RQ_RUN:    if (rq_done)     ls_ns = LS_K_INC;
        LS_K_INC: begin
            if (k_r == COUT_W'(C_OUT-1)) ls_ns = LS_DONE;
            else                          ls_ns = LS_OUT_INIT;
        end
        LS_DONE:                       ls_ns = LS_IDLE;
        default:                       ls_ns = LS_IDLE;
    endcase
end

// =============================================================================
// k 카운터
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        k_r <= '0;
    end else begin
        case (ls_r)
            LS_IDLE:   k_r <= '0;
            LS_K_INC:  k_r <= (k_r == COUT_W'(C_OUT-1)) ? '0 : k_r + 1'b1;
            default: ;
        endcase
    end
end

// =============================================================================
// multi_channel_ctrl 기동
// =============================================================================
assign mch_start = (ls_r == LS_OUT_INIT);

// =============================================================================
// Bias 읽기
// =============================================================================
assign bias_addr = k_r[BIAS_AW-1:0];

// bias_data는 LS_BIAS_WAIT에서 유효 (1클럭 레이턴시 가정)
logic signed [15:0] bias_r;
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) bias_r <= '0;
    else if (ls_r == LS_BIAS_WAIT) bias_r <= bias_data;
end

// =============================================================================
// Partial Sum BRAM (내부 인스턴스)
// =============================================================================
logic               psum_clear;
logic [PSUM_AW-1:0] psum_clear_addr;
logic               psum_wr_en;
logic [PSUM_AW-1:0] psum_wr_addr;
logic signed [31:0] psum_wr_data;
logic               psum_rd_en;
logic [PSUM_AW-1:0] psum_rd_addr;
logic signed [31:0] psum_rd_data;
logic               psum_rd_valid;

psum_bram #(
    .H_OUT(H_OUT),
    .W_OUT(W_OUT)
) u_psum_bram (
    .clk          (clk),
    .rst_n        (rst_n),
    .clear        (psum_clear),
    .clear_addr   (psum_clear_addr),
    .wr_en        (psum_wr_en),
    .wr_addr      (psum_wr_addr),
    .wr_data      (psum_wr_data),
    .rd_en        (psum_rd_en),
    .rd_addr      (psum_rd_addr),
    .rd_data      (psum_rd_data),
    .rd_valid     (psum_rd_valid)
);

// =============================================================================
// multi_channel_ctrl 인스턴스
// =============================================================================
logic [PSUM_AW-1:0] mch_pix_addr;

multi_channel_ctrl #(
    .C_IN  (C_IN),
    .C_OUT (C_OUT),
    .H_OUT (H_OUT),
    .W_OUT (W_OUT),
    .K     (K)
) u_mch_ctrl (
    .clk             (clk),
    .rst_n           (rst_n),
    .start           (mch_start),
    .k_idx           (k_r),
    .done            (mch_done),
    .psum_clear      (psum_clear),
    .psum_clear_addr (psum_clear_addr),
    .psum_wr_en      (psum_wr_en),
    .psum_wr_addr    (psum_wr_addr),
    .psum_wr_data    (psum_wr_data),
    .psum_rd_en      (psum_rd_en),
    .psum_rd_addr    (psum_rd_addr),
    .psum_rd_data    (psum_rd_data),
    .psum_rd_valid   (psum_rd_valid),
    .conv_start      (conv_start),
    .conv_ch_sel     (conv_ch_sel),
    .conv_pix_valid  (conv_pix_valid),
    .conv_pix_data   (conv_pix_data),
    .conv_done       (conv_done),
    .wbuf_k          (wbuf_k),
    .wbuf_c          (wbuf_c),
    .pix_addr_out    (mch_pix_addr)
);

// =============================================================================
// ReLU + Saturation + Output Store (LS_RQ_RUN 단계)
// =============================================================================
// PSUM BRAM에서 픽셀을 순서대로 읽고, Bias 가산 → ReLU → Saturation → 출력 쓰기

logic [PSUM_AW-1:0] rq_cnt;
localparam int PSUM_TOTAL = H_OUT * W_OUT;

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        rq_cnt  <= '0;
        rq_done <= 1'b0;
    end else if (ls_r == LS_RQ_START) begin
        rq_cnt  <= '0;
        rq_done <= 1'b0;
    end else if (ls_r == LS_RQ_RUN) begin
        if (rq_cnt == PSUM_AW'(PSUM_TOTAL - 1)) begin
            rq_done <= 1'b1;
            rq_cnt  <= '0;
        end else begin
            rq_cnt  <= rq_cnt + 1'b1;
            rq_done <= 1'b0;
        end
    end else begin
        rq_done <= 1'b0;
    end
end

// PSUM 읽기 (LS_RQ_RUN에서 순서대로)
assign rq_psum_rd_en = (ls_r == LS_RQ_RUN);

// 파이프라인: rq_cnt → [BRAM 읽기 2클럭] → psum_rd_valid → Bias+ReLU+Sat → 출력 쓰기
// 읽기 주소는 LS_RQ_RUN에서 PSUM 주소를 직접 override (mch_ctrl과 시간 분리)
// 실제 구현에서는 psum_rd_en과 psum_rd_addr에 멀티플렉서 필요
// 여기서는 LS_RQ_RUN에서만 사용하므로 직접 할당

// Bias + ReLU + Saturation 파이프라인
logic signed [31:0] biased;
logic signed [7:0]  relu_sat;

always_comb begin
    biased   = psum_rd_data + {{16{bias_r[15]}}, bias_r};
    // ReLU: 음수면 0
    if (biased < 32'sh0) begin
        relu_sat = 8'sh0;
    end else if (biased > 32'sh127) begin
        relu_sat = 8'sh127;   // Saturation 상한
    end else begin
        relu_sat = biased[7:0];
    end
end

// Output BRAM 쓰기 (psum_rd_valid 신호 기준)
// 출력 주소: k * H_OUT * W_OUT + pix_index
logic [OUT_AW-1:0] rq_out_base;
assign rq_out_base = OUT_AW'(k_r) * OUT_AW'(PSUM_TOTAL);

// psum_rd_addr의 2클럭 지연 추적
logic [PSUM_AW-1:0] rq_cnt_d1, rq_cnt_d2;
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        rq_cnt_d1 <= '0;
        rq_cnt_d2 <= '0;
    end else begin
        rq_cnt_d1 <= rq_cnt;
        rq_cnt_d2 <= rq_cnt_d1;
    end
end

assign out_wen   = psum_rd_valid && (ls_r == LS_RQ_RUN || ls_r == LS_K_INC);
assign out_addr  = rq_out_base + OUT_AW'(rq_cnt_d2);
assign out_wdata = relu_sat;

// done
assign done = (ls_r == LS_DONE);

// fmap 인터페이스 (단순화 — 실제 구현에서 conv_core가 직접 접근)
assign fmap_rd_en   = 1'b0;
assign fmap_rd_addr = '0;

// wbuf r, s (conv_core가 직접 접근하므로 여기서는 0)
assign wbuf_r      = 2'd0;
assign wbuf_s      = 2'd0;
assign wbuf_rd_en  = 1'b0;

endmodule
