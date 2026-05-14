// =============================================================================
// mac_unit.sv — MAC Unit (Multiply-Accumulate)
// 2권 Chapter 16: MAC Unit 설계
//
// 기능:
//   - Signed INT8 × INT8 곱셈 → Signed INT16 결과
//   - Signed INT32 Accumulator (누산)
//   - Clear / Enable 제어
//   - Saturation (INT32 → INT8 범위 클리핑)
//   - 2단계 파이프라인 (MREG + PREG → DSP48E1 Inference)
//
// 파이프라인 레이턴시: 2 클럭
//   Cycle N:   a, b 입력
//   Cycle N+1: product = a*b (MREG 등록)
//   Cycle N+2: acc += product (PREG 등록)
//
// DSP48E1 Inference 조건:
//   - signed 연산 사용
//   - 등록된(registered) 곱셈 후 누산 패턴
//   - (* use_dsp = "yes" *) attribute 적용
// =============================================================================

`timescale 1ns / 1ps

module mac_unit #(
    parameter int DATA_W  = 8,   // 입력 데이터 비트폭 (INT8)
    parameter int ACC_W   = 32   // Accumulator 비트폭 (INT32)
) (
    input  logic                    clk,
    input  logic                    rst,        // 비동기 리셋 (active-high)
    input  logic                    clear,      // 누산기 초기화 (픽셀 계산 시작 전)
    input  logic                    en,         // Enable (유효 데이터 입력 시)
    input  logic signed [DATA_W-1:0] a,         // 피연산자 A (Weight)
    input  logic signed [DATA_W-1:0] b,         // 피연산자 B (Pixel / Feature Map)
    output logic signed [ACC_W-1:0]  acc_out,   // 누산 결과 (INT32)
    output logic signed [DATA_W-1:0] sat_out,   // Saturation 적용 출력 (INT8)
    output logic                    valid_out   // 출력 유효 신호 (파이프라인 레이턴시 반영)
);

    // =========================================================================
    // 내부 신호 정의
    // =========================================================================
    localparam int PRODUCT_W = DATA_W * 2;  // 16bit (8×8)

    // Stage 1: 곱셈 결과 레지스터 (MREG)
    (* use_dsp = "yes" *)
    logic signed [PRODUCT_W-1:0] product_reg;   // MREG

    // Stage 2: 누산 레지스터 (PREG)
    logic signed [ACC_W-1:0] acc_reg;           // PREG (내부 누산)

    // Clear/Enable 파이프라인 정렬 (레이턴시 2클럭)
    logic en_d1, en_d2;
    logic clear_d1, clear_d2;

    // =========================================================================
    // Stage 0 → Stage 1: 곱셈 (MREG)
    // =========================================================================
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            product_reg <= '0;
            en_d1       <= 1'b0;
            clear_d1    <= 1'b0;
        end else begin
            en_d1    <= en;
            clear_d1 <= clear;
            if (en)
                product_reg <= a * b;   // signed × signed → signed [15:0]
            else
                product_reg <= '0;
        end
    end

    // =========================================================================
    // Stage 1 → Stage 2: 누산 (PREG)
    // =========================================================================
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            acc_reg  <= '0;
            en_d2    <= 1'b0;
            clear_d2 <= 1'b0;
        end else begin
            en_d2    <= en_d1;
            clear_d2 <= clear_d1;
            if (clear_d1)
                acc_reg <= ACC_W'(signed'(product_reg));  // clear: 첫 product로 시작
            else if (en_d1)
                acc_reg <= acc_reg + ACC_W'(signed'(product_reg));
            // en_d1=0, clear_d1=0: acc_reg 유지
        end
    end

    // =========================================================================
    // 출력 할당
    // =========================================================================
    assign acc_out   = acc_reg;
    assign valid_out = en_d2;   // 파이프라인 레이턴시 2클럭 후 유효

    // Saturation: INT32 → INT8 범위 클리핑
    always_comb begin
        if (acc_reg > 32'sh7F)         // > 127
            sat_out = 8'sh7F;
        else if (acc_reg < -32'sh80)   // < -128
            sat_out = -8'sh80;
        else
            sat_out = DATA_W'(signed'(acc_reg));
    end

endmodule
