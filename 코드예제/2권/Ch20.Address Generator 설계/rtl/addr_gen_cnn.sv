// =============================================================================
// addr_gen_cnn.sv — CNN Address Generator
// 2권 Chapter 20: Address Generator 설계
//
// 기능:
//   - 4중 중첩 루프: Filter × Output_Y × Output_X × Kernel(kr,kc)
//   - Feature Map 주소 생성 (Stride, Padding 반영)
//   - Weight 주소 생성
//   - Output 주소 생성
//   - 패딩 영역 is_pad 신호 (BRAM 대신 0 사용)
//
// 파라미터 기본값: MNIST Conv Layer (28×28 In, 3×3 Kernel, 8 Filters, Stride=1, Pad=0)
// =============================================================================

`timescale 1ns / 1ps

module addr_gen_cnn #(
    parameter int IN_W      = 28,
    parameter int IN_H      = 28,
    parameter int K         = 3,
    parameter int STRIDE    = 1,
    parameter int PAD       = 0,
    parameter int N_FILTERS = 8,
    parameter int IN_CH     = 1   // 교육용: Grayscale 단일 채널
) (
    input  logic  clk,
    input  logic  rst,
    input  logic  start,      // 주소 생성 시작
    output logic  busy,       // 실행 중
    output logic  done,       // 전체 완료

    // Feature Map 주소
    output logic [$clog2(IN_W*IN_H*IN_CH)-1:0] fmap_addr,
    output logic                                fmap_addr_valid,
    output logic                                is_pad,          // 패딩 영역이면 1

    // Weight 주소
    output logic [$clog2(N_FILTERS*K*K*IN_CH)-1:0] weight_addr,
    output logic                                    weight_addr_valid,

    // Output 주소 (픽셀 완료 시)
    output logic [$clog2(N_FILTERS * ((IN_W-K+2*PAD)/STRIDE+1) *
                         ((IN_H-K+2*PAD)/STRIDE+1))-1:0] output_addr,
    output logic                                          output_addr_valid
);

    // =========================================================================
    // 출력 크기 계산
    // =========================================================================
    localparam int OUT_W = (IN_W - K + 2*PAD) / STRIDE + 1;  // 26
    localparam int OUT_H = (IN_H - K + 2*PAD) / STRIDE + 1;  // 26

    // =========================================================================
    // 카운터
    // =========================================================================
    logic [$clog2(N_FILTERS)-1:0] f_cnt;    // 필터 인덱스
    logic [$clog2(OUT_H)-1:0]     cy_cnt;   // 출력 행
    logic [$clog2(OUT_W)-1:0]     cx_cnt;   // 출력 열
    logic [$clog2(K)-1:0]         kr_cnt;   // 커널 행
    logic [$clog2(K)-1:0]         kc_cnt;   // 커널 열

    // =========================================================================
    // FSM
    // =========================================================================
    typedef enum logic [1:0] {
        IDLE  = 2'b00,
        RUN   = 2'b01,
        DONE  = 2'b10
    } state_t;
    state_t state;

    // =========================================================================
    // 주소 계산 (조합 논리)
    // =========================================================================
    logic signed [$clog2(IN_W)+1:0] cy_global, cx_global;
    assign cy_global = cy_cnt * STRIDE + kr_cnt - PAD;
    assign cx_global = cx_cnt * STRIDE + kc_cnt - PAD;

    assign is_pad = (cy_global < 0) || (cy_global >= IN_H) ||
                    (cx_global < 0) || (cx_global >= IN_W);

    assign fmap_addr   = is_pad ? '0 :
                         (cy_global * IN_W + cx_global);
    assign weight_addr = f_cnt * K * K + kr_cnt * K + kc_cnt;
    assign output_addr = f_cnt * OUT_H * OUT_W + cy_cnt * OUT_W + cx_cnt;

    // =========================================================================
    // 유효 신호
    // =========================================================================
    assign fmap_addr_valid   = (state == RUN);
    assign weight_addr_valid = (state == RUN);
    // output_addr_valid: 9번의 kernel 순환 마지막에만 유효
    assign output_addr_valid = (state == RUN) &&
                               (kr_cnt == K-1) && (kc_cnt == K-1);

    // =========================================================================
    // 상태 머신 + 카운터 업데이트
    // =========================================================================
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            state  <= IDLE;
            f_cnt  <= '0;
            cy_cnt <= '0;
            cx_cnt <= '0;
            kr_cnt <= '0;
            kc_cnt <= '0;
        end else begin
            case (state)
                IDLE: begin
                    if (start) begin
                        state  <= RUN;
                        f_cnt  <= '0;
                        cy_cnt <= '0;
                        cx_cnt <= '0;
                        kr_cnt <= '0;
                        kc_cnt <= '0;
                    end
                end

                RUN: begin
                    // 가장 내부 루프: kc
                    if (kc_cnt == K - 1) begin
                        kc_cnt <= '0;
                        // 다음 루프: kr
                        if (kr_cnt == K - 1) begin
                            kr_cnt <= '0;
                            // 다음 루프: cx
                            if (cx_cnt == OUT_W - 1) begin
                                cx_cnt <= '0;
                                // 다음 루프: cy
                                if (cy_cnt == OUT_H - 1) begin
                                    cy_cnt <= '0;
                                    // 다음 루프: f
                                    if (f_cnt == N_FILTERS - 1) begin
                                        state <= DONE;
                                    end else begin
                                        f_cnt <= f_cnt + 1'b1;
                                    end
                                end else begin
                                    cy_cnt <= cy_cnt + 1'b1;
                                end
                            end else begin
                                cx_cnt <= cx_cnt + 1'b1;
                            end
                        end else begin
                            kr_cnt <= kr_cnt + 1'b1;
                        end
                    end else begin
                        kc_cnt <= kc_cnt + 1'b1;
                    end
                end

                DONE: begin
                    state <= IDLE;
                end

                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
    assign done = (state == DONE);

endmodule
