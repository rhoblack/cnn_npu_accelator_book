// =============================================================================
// mac_array_3x3.sv — 3×3 MAC Array
// 2권 Chapter 17: MAC Array 설계
//
// 기능:
//   - 9개 Signed INT8 곱셈 병렬 수행
//   - 4레벨 Adder Tree로 합산 (Partial Sum 포함)
//   - 3단계 파이프라인: Stage1(곱셈) + Stage2(Adder L1~L2) + Stage3(Adder L3~L4)
//   - 파이프라인 레이턴시: 3클럭
//
// DSP 사용량: 9개 DSP48E1 (MREG=1)
// =============================================================================

`timescale 1ns / 1ps

module mac_array_3x3 #(
    parameter int DATA_W = 8,   // INT8
    parameter int ACC_W  = 32   // INT32 출력
) (
    input  logic                      clk,
    input  logic                      rst,
    input  logic                      valid_in,
    input  logic signed [DATA_W-1:0]  x [0:8],  // 3×3 입력 픽셀 (1D로 펼침)
    input  logic signed [DATA_W-1:0]  w [0:8],  // 3×3 Weight
    output logic signed [ACC_W-1:0]   sum_out,  // Σ(x[i]×w[i]) 결과
    output logic                      valid_out
);

    localparam int PROD_W = DATA_W * 2;  // 16bit
    localparam int N_PIPE = 3;           // 파이프라인 단계 수

    // =========================================================================
    // Stage 1: 9개 병렬 곱셈 (MREG)
    // =========================================================================
    (* use_dsp = "yes" *)
    logic signed [PROD_W-1:0] prod_s1 [0:8];
    logic valid_s1;

    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            for (int i = 0; i < 9; i++) prod_s1[i] <= '0;
            valid_s1 <= 1'b0;
        end else begin
            valid_s1 <= valid_in;
            for (int i = 0; i < 9; i++) begin
                if (valid_in)
                    prod_s1[i] <= x[i] * w[i];
                else
                    prod_s1[i] <= '0;
            end
        end
    end

    // =========================================================================
    // Stage 2: Adder Tree Level 1 + Level 2
    //   L1: 4쌍 + 1 (p[8] 그대로)
    //     s0 = p[0]+p[1], s1 = p[2]+p[3], s2 = p[4]+p[5], s3 = p[6]+p[7], s4 = p[8]
    //   L2: 2쌍
    //     s5 = s0+s1, s6 = s2+s3
    // =========================================================================
    localparam int S2_W = PROD_W + 2;  // 최대 4개 합산 → +2bit

    logic signed [S2_W-1:0] sum_s2_a;   // s5 = (p[0]+p[1]) + (p[2]+p[3])
    logic signed [S2_W-1:0] sum_s2_b;   // s6 = (p[4]+p[5]) + (p[6]+p[7])
    logic signed [PROD_W:0]  sum_s2_c;  // s4 = p[8] (부호 확장)
    logic valid_s2;

    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            sum_s2_a <= '0;
            sum_s2_b <= '0;
            sum_s2_c <= '0;
            valid_s2 <= 1'b0;
        end else begin
            valid_s2 <= valid_s1;
            // L1 → L2 합산 (Adder Tree 레벨 통합)
            sum_s2_a <= S2_W'(signed'(prod_s1[0])) + S2_W'(signed'(prod_s1[1]))
                      + S2_W'(signed'(prod_s1[2])) + S2_W'(signed'(prod_s1[3]));
            sum_s2_b <= S2_W'(signed'(prod_s1[4])) + S2_W'(signed'(prod_s1[5]))
                      + S2_W'(signed'(prod_s1[6])) + S2_W'(signed'(prod_s1[7]));
            sum_s2_c <= (PROD_W+1)'(signed'(prod_s1[8]));
        end
    end

    // =========================================================================
    // Stage 3: Adder Tree 최종 합산 + ACC_W 확장
    // =========================================================================
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            sum_out   <= '0;
            valid_out <= 1'b0;
        end else begin
            valid_out <= valid_s2;
            sum_out   <= ACC_W'(signed'(sum_s2_a))
                       + ACC_W'(signed'(sum_s2_b))
                       + ACC_W'(signed'(sum_s2_c));
        end
    end

endmodule
