// =============================================================================
// Module: activation_pool_top.sv
// Chapter: 2권 Chapter 25 - ReLU와 Max Pooling 설계
// Description:
//   conv_padded.sv (Ch24) 출력을 받아 ReLU + Saturation + 2×2 Max Pooling을
//   순서대로 처리하는 최상위 통합 모듈.
//
//   내부 파이프라인:
//     conv_out[23:0] → relu → saturation(24→8) → max_pool_2x2 → pool_out[7:0]
//     레이턴시 합계: 2 클럭 (relu+sat: 1클럭, max_pool: 1클럭)
//
// Parameters:
//   WIDTH    : 입력 특징 맵 열 수 (기본 28)
//   HEIGHT   : 입력 특징 맵 행 수 (기본 28)
//   LEAKY_EN : 1이면 Leaky ReLU, 0이면 표준 ReLU
// Ports:
//   clk        : 시스템 클럭
//   rst        : 동기 리셋 (active high)
//   conv_out   : Conv Core 출력 (24비트 signed)
//   conv_valid : conv_out 유효
//   pool_out   : 최종 Pooling 출력 (8비트 unsigned, ReLU 이후)
//   pool_valid : pool_out 유효
// =============================================================================

`timescale 1ns/1ps

module activation_pool_top #(
    parameter int WIDTH    = 28,
    parameter int HEIGHT   = 28,
    parameter bit LEAKY_EN = 1'b0
) (
    input  logic                     clk,
    input  logic                     rst,
    // Conv Core 입력
    input  logic signed [23:0]       conv_out,
    input  logic                     conv_valid,
    // Pooling 출력
    output logic [7:0]               pool_out,
    output logic                     pool_valid
);

    // -----------------------------------------------------------------
    // 1단계: ReLU 모듈 (1클럭)
    // -----------------------------------------------------------------
    logic signed [23:0] relu_out_wide;
    logic               relu_valid;

    relu #(
        .DATA_W   (24),
        .LEAKY_EN (LEAKY_EN)
    ) u_relu (
        .clk      (clk),
        .rst      (rst),
        .data_in  (conv_out),
        .valid_in (conv_valid),
        .data_out (relu_out_wide),
        .valid_out(relu_valid)
    );

    // -----------------------------------------------------------------
    // 2단계: Saturation (24비트 signed → 8비트 unsigned)
    //   ReLU 이후이므로 음수 없음 → unsigned 범위 [0, 255] clipping
    //   단, 본 모듈은 INT8 signed 출력 범위 [0, 127]로 제한
    //   (다음 레이어가 signed MAC을 사용하므로 양수 127 한계 적용)
    // -----------------------------------------------------------------
    logic [7:0]  sat_out;
    logic        sat_valid;

    // Saturation 조합 논리
    logic signed [23:0] sat_comb_in;
    logic [7:0]         sat_comb_out;

    assign sat_comb_in = relu_out_wide;

    always_comb begin
        if (sat_comb_in > 24'sd127)
            sat_comb_out = 8'h7F;                     // 127 (양수 포화)
        else if (sat_comb_in < 24'sd0)
            sat_comb_out = 8'h00;                     // 0 (음수 → ReLU 이후 불가, 안전장치)
        else
            sat_comb_out = sat_comb_in[7:0];
    end

    // Saturation 출력 레지스터 (relu 레지스터와 동일 클럭에서 캡처 → 추가 레이턴시 없음)
    // relu.sv가 이미 1클럭을 소모하므로 sat는 조합 논리만 사용
    // (총 relu + sat = 1 클럭)
    assign sat_out   = sat_comb_out;
    assign sat_valid = relu_valid;

    // -----------------------------------------------------------------
    // 3단계: 2×2 Max Pooling (1클럭)
    // -----------------------------------------------------------------
    max_pool_2x2 #(
        .WIDTH  (WIDTH),
        .HEIGHT (HEIGHT)
    ) u_max_pool (
        .clk       (clk),
        .rst       (rst),
        .pixel_in  (sat_out),
        .valid_in  (sat_valid),
        .pool_out  (pool_out),
        .pool_valid(pool_valid)
    );

endmodule
