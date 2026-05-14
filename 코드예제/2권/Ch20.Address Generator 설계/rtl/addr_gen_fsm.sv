// =============================================================================
// addr_gen_fsm.sv — FSM 기반 CNN Address Generator
// 2권 Chapter 20: Address Generator 설계 (섹션 20.10)
//
// 기능:
//   - IDLE → ROW → COL → CH 4상태 FSM
//   - pause/resume 지원 (외부 stall 대응)
//   - IN_CH > 1 시 CH 상태로 채널 루프 확장
//   - MNIST 교육용 기본값: IN_CH=1 (CH 상태 미사용)
//
// 섹션 20.10 FSM 설계 참조 코드
// =============================================================================

`timescale 1ns / 1ps

module addr_gen_fsm #(
    parameter int IN_W      = 28,
    parameter int IN_H      = 28,
    parameter int K         = 3,
    parameter int STRIDE    = 1,
    parameter int PAD       = 0,
    parameter int N_FILTERS = 8,
    parameter int IN_CH     = 1
) (
    input  logic clk,
    input  logic rst,
    input  logic start,
    input  logic pause,     // High: 모든 카운터 동결

    output logic busy,
    output logic done,

    output logic [$clog2(IN_W*IN_H)-1:0] fmap_addr,
    output logic                         fmap_addr_valid,
    output logic                         is_pad,

    output logic [$clog2(N_FILTERS*K*K)-1:0] weight_addr,
    output logic                             weight_addr_valid,

    output logic [$clog2(N_FILTERS*((IN_H-K+2*PAD)/STRIDE+1)*
                                   ((IN_W-K+2*PAD)/STRIDE+1))-1:0] output_addr,
    output logic output_addr_valid
);

    // -------------------------------------------------------------------------
    // 파생 파라미터
    // -------------------------------------------------------------------------
    localparam int OUT_W = (IN_W - K + 2*PAD) / STRIDE + 1;
    localparam int OUT_H = (IN_H - K + 2*PAD) / STRIDE + 1;

    // -------------------------------------------------------------------------
    // 상태 정의
    // -------------------------------------------------------------------------
    typedef enum logic [1:0] {
        ST_IDLE = 2'b00,  // 대기, 카운터 초기화
        ST_ROW  = 2'b01,  // cy 루프 진행 기점
        ST_COL  = 2'b10,  // cx + kr + kc 루프 (주소 출력 구간)
        ST_CH   = 2'b11   // 채널 루프 (IN_CH > 1 확장)
    } state_t;

    state_t state, next_state;

    // -------------------------------------------------------------------------
    // 카운터
    // -------------------------------------------------------------------------
    logic [$clog2(N_FILTERS)-1:0]  f_cnt;
    logic [$clog2(IN_CH+1)-1:0]   ch_cnt;
    logic [$clog2(OUT_H)-1:0]     cy_cnt;
    logic [$clog2(OUT_W)-1:0]     cx_cnt;
    logic [$clog2(K)-1:0]         kr_cnt;
    logic [$clog2(K)-1:0]         kc_cnt;

    // -------------------------------------------------------------------------
    // 루프 종료 조건
    // -------------------------------------------------------------------------
    logic kc_last, kr_last, cx_last, cy_last, f_last, ch_last;
    assign kc_last = (kc_cnt == K - 1);
    assign kr_last = (kr_cnt == K - 1);
    assign cx_last = (cx_cnt == OUT_W - 1);
    assign cy_last = (cy_cnt == OUT_H - 1);
    assign f_last  = (f_cnt  == N_FILTERS - 1);
    assign ch_last = (ch_cnt == IN_CH - 1);

    // -------------------------------------------------------------------------
    // 상태 레지스터 (pause 시 동결)
    // -------------------------------------------------------------------------
    always_ff @(posedge clk or posedge rst) begin
        if (rst)         state <= ST_IDLE;
        else if (!pause) state <= next_state;
    end

    // -------------------------------------------------------------------------
    // 다음 상태 조합 논리
    // -------------------------------------------------------------------------
    always_comb begin
        next_state = state;
        case (state)
            ST_IDLE: begin
                if (start) next_state = ST_ROW;
            end
            ST_ROW: begin
                // ROW 상태는 1클럭 기점 역할 — 바로 COL로 전이
                next_state = ST_COL;
            end
            ST_COL: begin
                // 커널 + 열 루프 완료 시 다음 상태 결정
                if (kc_last && kr_last && cx_last) begin
                    if (IN_CH > 1 && !ch_last)
                        next_state = ST_CH;
                    else if (cy_last && f_last)
                        next_state = ST_IDLE;
                    else
                        next_state = ST_ROW;
                end
            end
            ST_CH: begin
                // 채널 완료 시 다음 행 또는 종료
                if (ch_last) begin
                    if (cy_last && f_last) next_state = ST_IDLE;
                    else                   next_state = ST_ROW;
                end else begin
                    next_state = ST_CH;
                end
            end
        endcase
    end

    // -------------------------------------------------------------------------
    // 카운터 업데이트 (pause 시 동결)
    // -------------------------------------------------------------------------
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            {f_cnt, ch_cnt, cy_cnt, cx_cnt, kr_cnt, kc_cnt} <= '0;
        end else if (!pause) begin
            case (state)
                ST_IDLE: begin
                    if (start)
                        {f_cnt, ch_cnt, cy_cnt, cx_cnt, kr_cnt, kc_cnt} <= '0;
                end
                ST_COL: begin
                    // 내부 카운터 증가 (kc 최내층)
                    if (!kc_last) begin
                        kc_cnt <= kc_cnt + 1;
                    end else begin
                        kc_cnt <= '0;
                        if (!kr_last) begin
                            kr_cnt <= kr_cnt + 1;
                        end else begin
                            kr_cnt <= '0;
                            if (!cx_last) begin
                                cx_cnt <= cx_cnt + 1;
                            end else begin
                                cx_cnt <= '0;
                            end
                        end
                    end
                end
                ST_ROW: begin
                    // COL 완료 후 ROW 재진입 시 cy/f 업데이트
                    if (!cy_last) begin
                        cy_cnt <= cy_cnt + 1;
                    end else begin
                        cy_cnt <= '0;
                        ch_cnt <= '0;  // 채널 리셋
                        if (!f_last) f_cnt <= f_cnt + 1;
                        else         f_cnt <= '0;
                    end
                end
                ST_CH: begin
                    if (!ch_last) ch_cnt <= ch_cnt + 1;
                    else          ch_cnt <= '0;
                end
                default: ;
            endcase
        end
    end

    // -------------------------------------------------------------------------
    // 주소 계산 (조합 논리)
    // -------------------------------------------------------------------------
    logic signed [$clog2(IN_H)+2:0] cy_global;
    logic signed [$clog2(IN_W)+2:0] cx_global;

    assign cy_global = $signed({1'b0, cy_cnt}) * STRIDE
                     + $signed({1'b0, kr_cnt}) - $signed(PAD);
    assign cx_global = $signed({1'b0, cx_cnt}) * STRIDE
                     + $signed({1'b0, kc_cnt}) - $signed(PAD);

    assign is_pad    = (cy_global < 0) || (cy_global >= IN_H)
                    || (cx_global < 0) || (cx_global >= IN_W);

    assign fmap_addr   = is_pad ? '0
                       : ($unsigned(cy_global) * IN_W + $unsigned(cx_global));
    assign weight_addr = f_cnt * K * K + kr_cnt * K + kc_cnt;
    assign output_addr = f_cnt * OUT_H * OUT_W + cy_cnt * OUT_W + cx_cnt;

    // -------------------------------------------------------------------------
    // 출력 제어 신호
    // -------------------------------------------------------------------------
    assign fmap_addr_valid   = (state == ST_COL);
    assign weight_addr_valid = (state == ST_COL);
    assign output_addr_valid = (state == ST_COL) && kc_last && kr_last;
    assign busy = (state != ST_IDLE);
    assign done = (state == ST_COL) && kc_last && kr_last
               && cx_last && cy_last && f_last && ch_last;

endmodule
