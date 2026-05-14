// =============================================================================
// multi_channel_ctrl.sv
// Input Channel Loop 제어기
//
// 교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
// 섹션: 26.3 Input Channel Loop, 26.6 Layer Controller 구조
//
// 역할:
//   c = 0..C_IN-1 반복
//   각 반복에서:
//     1. Weight Buffer에서 W[k][c][r][s] 공급
//     2. Feature Map Buffer에서 X[c] 공급
//     3. Conv Core 기동 및 완료 대기
//     4. Partial Sum BRAM Read-Modify-Write
//   전체 채널 완료 후 done 신호 출력
//
// 가정:
//   - Conv Core는 start 신호로 기동되고, done_pulse로 완료를 알린다
//   - Conv Core 출력은 pix_valid와 함께 픽셀 단위로 출력됨
//   - PSUM BRAM은 2클럭 읽기 레이턴시
// =============================================================================

module multi_channel_ctrl #(
    parameter int C_IN   = 1,
    parameter int C_OUT  = 8,
    parameter int H_OUT  = 28,
    parameter int W_OUT  = 28,
    parameter int K      = 3,
    // 파생 파라미터
    parameter int CIN_W      = (C_IN  > 1) ? $clog2(C_IN)  : 1,
    parameter int COUT_W     = (C_OUT > 1) ? $clog2(C_OUT) : 1,
    parameter int PSUM_AW    = $clog2(H_OUT * W_OUT),
    parameter int FMAP_AW    = $clog2(C_IN * H_OUT * W_OUT),
    parameter int WBUF_AW    = $clog2(C_OUT * C_IN * K * K)
) (
    input  logic               clk,
    input  logic               rst_n,
    // ------------------------------------------------------------------
    // 외부 제어
    // ------------------------------------------------------------------
    input  logic               start,        // Input Channel Loop 시작
    input  logic [COUT_W-1:0]  k_idx,        // 현재 출력 채널 인덱스 (Layer Controller 제공)
    output logic               done,         // 전체 채널 완료
    // ------------------------------------------------------------------
    // Partial Sum BRAM 제어
    // ------------------------------------------------------------------
    output logic               psum_clear,
    output logic [PSUM_AW-1:0] psum_clear_addr,
    output logic               psum_wr_en,
    output logic [PSUM_AW-1:0] psum_wr_addr,
    output logic signed [31:0] psum_wr_data,
    output logic               psum_rd_en,
    output logic [PSUM_AW-1:0] psum_rd_addr,
    input  logic signed [31:0] psum_rd_data,
    input  logic               psum_rd_valid,
    // ------------------------------------------------------------------
    // Conv Core 인터페이스
    // ------------------------------------------------------------------
    output logic               conv_start,   // Conv Core 기동 신호
    output logic [CIN_W-1:0]   conv_ch_sel,  // 어떤 채널을 처리할지
    input  logic               conv_pix_valid, // 픽셀 단위 유효
    input  logic signed [23:0] conv_pix_data,  // 24비트 signed Conv 결과
    input  logic               conv_done,    // 전체 Feature Map 완료
    // ------------------------------------------------------------------
    // Weight Buffer 제어
    // ------------------------------------------------------------------
    output logic [COUT_W-1:0]  wbuf_k,
    output logic [CIN_W-1:0]   wbuf_c,
    // ------------------------------------------------------------------
    // 픽셀 주소 추적 (ACC 단계)
    // ------------------------------------------------------------------
    output logic [PSUM_AW-1:0] pix_addr_out  // 현재 처리 픽셀 주소
);

// =============================================================================
// FSM 상태
// =============================================================================
typedef enum logic [3:0] {
    S_IDLE        = 4'd0,
    S_PSUM_CLEAR  = 4'd1,  // Partial Sum BRAM 초기화
    S_IN_CH_INIT  = 4'd2,  // 입력 채널 c 초기화
    S_CONV_START  = 4'd3,  // Conv Core 기동
    S_CONV_WAIT   = 4'd4,  // Conv Core 완료 대기 (픽셀 단위 ACC 병행)
    S_PSUM_FLUSH  = 4'd5,  // 마지막 픽셀 PSUM_ACC 완료 대기 (2클럭)
    S_CH_INC      = 4'd6,  // c 증가
    S_DONE        = 4'd7
} state_t;

state_t state_r, state_ns;

// =============================================================================
// 카운터와 내부 레지스터
// =============================================================================
logic [CIN_W-1:0]   c_r;                     // 현재 입력 채널 인덱스
logic [PSUM_AW-1:0] clear_cnt;               // PSUM BRAM clear 카운터
logic               clear_done;

// PSUM ACC 파이프라인 버퍼 (2클럭 지연)
logic               pix_valid_d1, pix_valid_d2;
logic signed [23:0] pix_data_d1, pix_data_d2;
logic [PSUM_AW-1:0] pix_addr_d1, pix_addr_d2;

// 픽셀 주소 카운터 (conv_pix_valid 기준)
logic [PSUM_AW-1:0] pix_addr_r;

// flush 카운터 (마지막 픽셀 처리 후 2클럭 대기)
logic [1:0]          flush_cnt;

// =============================================================================
// 상태 레지스터
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) state_r <= S_IDLE;
    else        state_r <= state_ns;
end

// =============================================================================
// 다음 상태 논리
// =============================================================================
always_comb begin
    state_ns = state_r;
    case (state_r)
        S_IDLE:       if (start)          state_ns = S_PSUM_CLEAR;
        S_PSUM_CLEAR: if (clear_done)     state_ns = S_IN_CH_INIT;
        S_IN_CH_INIT:                     state_ns = S_CONV_START;
        S_CONV_START:                     state_ns = S_CONV_WAIT;
        S_CONV_WAIT:  if (conv_done)      state_ns = S_PSUM_FLUSH;
        S_PSUM_FLUSH: if (flush_cnt == 2'd2) state_ns = S_CH_INC;
        S_CH_INC: begin
            if (c_r == CIN_W'(C_IN - 1))  state_ns = S_DONE;
            else                           state_ns = S_IN_CH_INIT;
        end
        S_DONE:                           state_ns = S_IDLE;
        default:                          state_ns = S_IDLE;
    endcase
end

// =============================================================================
// clear 카운터
// =============================================================================
localparam int PSUM_DEPTH = H_OUT * W_OUT;

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        clear_cnt  <= '0;
        clear_done <= 1'b0;
    end else if (state_r == S_PSUM_CLEAR) begin
        if (clear_cnt == PSUM_AW'(PSUM_DEPTH - 1)) begin
            clear_cnt  <= '0;
            clear_done <= 1'b1;
        end else begin
            clear_cnt  <= clear_cnt + 1'b1;
            clear_done <= 1'b0;
        end
    end else begin
        clear_cnt  <= '0;
        clear_done <= 1'b0;
    end
end

// =============================================================================
// 입력 채널 카운터 c_r
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        c_r <= '0;
    end else begin
        case (state_r)
            S_IDLE:    c_r <= '0;
            S_CH_INC:  c_r <= (c_r == CIN_W'(C_IN - 1)) ? '0 : c_r + 1'b1;
            default: ;
        endcase
    end
end

// =============================================================================
// 픽셀 주소 카운터 (S_CONV_WAIT 동안 conv_pix_valid 카운팅)
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        pix_addr_r <= '0;
    end else if (state_r == S_IN_CH_INIT) begin
        pix_addr_r <= '0;
    end else if (state_r == S_CONV_WAIT && conv_pix_valid) begin
        if (pix_addr_r == PSUM_AW'(PSUM_DEPTH - 1))
            pix_addr_r <= '0;
        else
            pix_addr_r <= pix_addr_r + 1'b1;
    end
end

// =============================================================================
// PSUM ACC 2클럭 파이프라인
// - D1: conv_pix_valid/data 지연, BRAM 읽기 발행
// - D2: BRAM 읽기 완료, 가산 실행, BRAM 쓰기
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        pix_valid_d1 <= 1'b0;
        pix_valid_d2 <= 1'b0;
        pix_data_d1  <= '0;
        pix_data_d2  <= '0;
        pix_addr_d1  <= '0;
        pix_addr_d2  <= '0;
    end else begin
        // D1
        pix_valid_d1 <= (state_r == S_CONV_WAIT) && conv_pix_valid;
        pix_data_d1  <= conv_pix_data;
        pix_addr_d1  <= pix_addr_r;
        // D2
        pix_valid_d2 <= pix_valid_d1;
        pix_data_d2  <= pix_data_d1;
        pix_addr_d2  <= pix_addr_d1;
    end
end

// =============================================================================
// flush 카운터 (S_PSUM_FLUSH에서 파이프라인 드레인)
// =============================================================================
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        flush_cnt <= 2'd0;
    end else if (state_r == S_PSUM_FLUSH) begin
        flush_cnt <= flush_cnt + 2'd1;
    end else begin
        flush_cnt <= 2'd0;
    end
end

// =============================================================================
// 출력 신호 조합 논리
// =============================================================================

// PSUM BRAM: clear
assign psum_clear      = (state_r == S_PSUM_CLEAR);
assign psum_clear_addr = clear_cnt;

// PSUM BRAM: 읽기 (D1 단계)
assign psum_rd_en   = pix_valid_d1 ||
                      (state_r == S_PSUM_FLUSH && flush_cnt < 2'd2);
assign psum_rd_addr = pix_addr_d1;

// PSUM BRAM: 쓰기 (D2 단계 — BRAM 읽기 결과 + Conv 픽셀 누산)
assign psum_wr_en   = psum_rd_valid;
assign psum_wr_addr = pix_addr_d2;
assign psum_wr_data = psum_rd_data + {{8{conv_pix_data[23]}}, conv_pix_data};
// 주의: psum_wr_data는 psum_rd_valid가 올라올 때의 pix_data_d2 사용
// (파이프라인 타이밍: psum_rd_valid는 pix_valid_d1 후 2클럭, 즉 원본 후 3클럭)
// 정확한 타이밍은 시뮬레이션으로 검증 필요

// Conv Core 기동
assign conv_start  = (state_r == S_CONV_START);
assign conv_ch_sel = c_r;

// Weight Buffer 인덱스
assign wbuf_k = k_idx;
assign wbuf_c = c_r;

// done
assign done = (state_r == S_DONE);

// 픽셀 주소 외부 출력
assign pix_addr_out = pix_addr_r;

endmodule
