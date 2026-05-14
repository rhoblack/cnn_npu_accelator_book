// dsp48e1_mac_int8.sv
// ====================
// 2권 Chapter 2 - DSP48E1 INT8 MAC 추론(inference) 최소 예시
//
// 기능:
//   P = A_in * B_in + P  (누산 모드)
//   또는
//   P = A_in * B_in + C_in  (1회 연산 모드)
//
// DSP48E1 자동 추론 조건:
//   - signed 비트폭: A=18비트, B=18비트, P=48비트
//   - always_ff 블록 내 곱셈 + 덧셈 패턴
//   - 중간에 비트 자르기(truncation) 없음
//
// Vivado 합성 후 확인:
//   Synthesis Report → Section 4 - DSP48E1 수 = 1개 확인

`timescale 1ns/1ps

module dsp48e1_mac_int8 (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        clr,         // 누산기 클리어 (1: P=0으로 리셋)
    input  logic        en,          // Enable (0이면 유지)
    input  logic signed [7:0]  a_in, // INT8 Activation 입력
    input  logic signed [7:0]  b_in, // INT8 Weight 입력
    output logic signed [47:0] p_out // 48비트 누산 출력
);

    // ── 파이프라인 스테이지 레지스터 ─────────────────
    // 2권에서는 1-스테이지 파이프라인으로 시작한다.
    // (MREG=0: 곱셈 레지스터 없음, PREG=1: P 출력 레지스터 있음)

    logic signed [17:0] a_reg;   // A 포트: INT8 → 18비트 부호 확장
    logic signed [17:0] b_reg;   // B 포트: INT8 → 18비트 부호 확장
    logic signed [47:0] p_reg;   // P 레지스터 (누산기)

    // ── 입력 레지스터 (선택적, 타이밍 개선용) ────────
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_reg <= '0;
            b_reg <= '0;
        end else if (en) begin
            // INT8 → 18비트 부호 확장 (sign extension)
            a_reg <= {{10{a_in[7]}}, a_in};
            b_reg <= {{10{b_in[7]}}, b_in};
        end
    end

    // ── 곱셈 + 누산 (DSP48E1 핵심 패턴) ─────────────
    // Vivado가 이 패턴을 인식하여 RAMB36이 아닌 DSP48E1을 사용한다.
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            p_reg <= '0;
        end else if (clr) begin
            // CLR: 누산기를 0으로 리셋 (새 출력 픽셀 시작 시)
            p_reg <= '0;
        end else if (en) begin
            // MAC: 곱셈 결과를 누산기에 더함
            // P = a_reg * b_reg + P  ← 이 패턴이 DSP48E1 Inference의 핵심
            p_reg <= a_reg * b_reg + p_reg;
        end
    end

    assign p_out = p_reg;

endmodule
