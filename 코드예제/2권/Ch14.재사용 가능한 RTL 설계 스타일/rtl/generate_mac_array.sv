// =============================================================================
// generate_mac_array.sv
// generate for를 이용한 9-MAC Array 자동 생성 예제
// 2권 Chapter 14 — 재사용 가능한 RTL 설계 스타일
// =============================================================================
// 구조: 9개 MAC 셀을 generate로 인스턴스화 → 결과를 Adder Tree로 합산
// 파라미터: KERNEL_SQ (기본 9), DATA_WIDTH, ACC_WIDTH
// =============================================================================

`timescale 1ns/1ps

// ─────────────────────────────────────────────────────────────────────────────
// 단일 MAC 셀 (Sub-module)
// ─────────────────────────────────────────────────────────────────────────────
module mac_cell #(
    parameter int DATA_WIDTH = 8,
    parameter int MUL_WIDTH  = DATA_WIDTH * 2
) (
    input  logic signed [DATA_WIDTH-1:0] a,
    input  logic signed [DATA_WIDTH-1:0] b,
    output logic signed [MUL_WIDTH-1:0]  result
);
    assign result = $signed(a) * $signed(b);
endmodule


// ─────────────────────────────────────────────────────────────────────────────
// MAC Array: generate for로 KERNEL_SQ개 MAC 셀 자동 생성
// ─────────────────────────────────────────────────────────────────────────────
module generate_mac_array #(
    parameter int DATA_WIDTH = 8,
    parameter int KERNEL_SQ  = 9,    // 3×3 = 9
    parameter int MUL_WIDTH  = DATA_WIDTH * 2,
    parameter int ACC_WIDTH  = MUL_WIDTH + $clog2(KERNEL_SQ) + 1
) (
    input  logic                                    clk,
    input  logic                                    rst,
    input  logic signed [DATA_WIDTH-1:0]            window  [0:KERNEL_SQ-1], // 입력 윈도우
    input  logic signed [DATA_WIDTH-1:0]            weights [0:KERNEL_SQ-1], // 가중치
    input  logic                                    valid_in,
    output logic signed [ACC_WIDTH-1:0]             psum_out,  // 부분합 합산 결과
    output logic                                    valid_out
);

    // -------------------------------------------------------------------------
    // 각 MAC 셀의 곱셈 결과
    // -------------------------------------------------------------------------
    logic signed [MUL_WIDTH-1:0] mac_results [0:KERNEL_SQ-1];

    // -------------------------------------------------------------------------
    // generate for: KERNEL_SQ개 MAC 셀 자동 인스턴스화
    // -------------------------------------------------------------------------
    generate
        for (genvar i = 0; i < KERNEL_SQ; i++) begin : gen_mac
            mac_cell #(
                .DATA_WIDTH(DATA_WIDTH),
                .MUL_WIDTH (MUL_WIDTH)
            ) u_mac_cell (
                .a      (window[i]),
                .b      (weights[i]),
                .result (mac_results[i])
            );
        end
    endgenerate

    // -------------------------------------------------------------------------
    // Adder Tree (3단계 합산)
    // KERNEL_SQ=9: 9개 → 5개 → 3개 → 2개 → 1개 (소프트 Adder Tree)
    // -------------------------------------------------------------------------
    logic signed [MUL_WIDTH+1:0]  sum_s1 [0:4]; // 1단: 9→5 (4쌍 + 1)
    logic signed [MUL_WIDTH+2:0]  sum_s2 [0:2]; // 2단: 5→3
    logic signed [MUL_WIDTH+3:0]  sum_s3 [0:1]; // 3단: 3→2
    logic signed [ACC_WIDTH-1:0]  sum_final;

    // 1단 합산
    assign sum_s1[0] = {mac_results[0][MUL_WIDTH-1], mac_results[0]} + {mac_results[1][MUL_WIDTH-1], mac_results[1]};
    assign sum_s1[1] = {mac_results[2][MUL_WIDTH-1], mac_results[2]} + {mac_results[3][MUL_WIDTH-1], mac_results[3]};
    assign sum_s1[2] = {mac_results[4][MUL_WIDTH-1], mac_results[4]} + {mac_results[5][MUL_WIDTH-1], mac_results[5]};
    assign sum_s1[3] = {mac_results[6][MUL_WIDTH-1], mac_results[6]} + {mac_results[7][MUL_WIDTH-1], mac_results[7]};
    assign sum_s1[4] = {mac_results[8][MUL_WIDTH-1], mac_results[8][MUL_WIDTH-1], mac_results[8]}; // 부호 확장

    // 2단 합산
    assign sum_s2[0] = {sum_s1[0][MUL_WIDTH+1], sum_s1[0]} + {sum_s1[1][MUL_WIDTH+1], sum_s1[1]};
    assign sum_s2[1] = {sum_s1[2][MUL_WIDTH+1], sum_s1[2]} + {sum_s1[3][MUL_WIDTH+1], sum_s1[3]};
    assign sum_s2[2] = {sum_s1[4][MUL_WIDTH+1], sum_s1[4][MUL_WIDTH+1], sum_s1[4]}; // 부호 확장

    // 3단 합산
    assign sum_s3[0] = {sum_s2[0][MUL_WIDTH+2], sum_s2[0]} + {sum_s2[1][MUL_WIDTH+2], sum_s2[1]};
    assign sum_s3[1] = {sum_s2[2][MUL_WIDTH+2], sum_s2[2][MUL_WIDTH+2], sum_s2[2]}; // 부호 확장

    // 최종 합산
    assign sum_final = {{(ACC_WIDTH-(MUL_WIDTH+4)){sum_s3[0][MUL_WIDTH+3]}}, sum_s3[0]}
                     + {{(ACC_WIDTH-(MUL_WIDTH+4)){sum_s3[1][MUL_WIDTH+3]}}, sum_s3[1]};

    // -------------------------------------------------------------------------
    // 결과 레지스터 (파이프라인 1단)
    // -------------------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (rst) begin
            psum_out  <= '0;
            valid_out <= 1'b0;
        end else begin
            psum_out  <= sum_final;
            valid_out <= valid_in;
        end
    end

endmodule
