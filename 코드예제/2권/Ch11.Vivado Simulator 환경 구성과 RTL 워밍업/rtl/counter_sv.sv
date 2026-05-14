// =============================================================================
// counter_sv.sv
// SystemVerilog N비트 Up-counter
// 2권 Chapter 11 — Vivado Simulator 환경 구성과 RTL 워밍업
// =============================================================================
// 기능: 동기 리셋 Up-counter, enable 제어, 자연 오버플로
// 파라미터: WIDTH — 비트 폭 (기본 4)
// =============================================================================

`timescale 1ns/1ps

module counter_sv #(
    parameter int WIDTH = 4
) (
    input  logic             clk,
    input  logic             rst,    // 동기 리셋, 활성 하이
    input  logic             enable,
    output logic [WIDTH-1:0] count
);

    always_ff @(posedge clk) begin
        if (rst)
            count <= '0;
        else if (enable)
            count <= count + 1'b1;
        // enable = 0이면 count 유지
    end

endmodule
