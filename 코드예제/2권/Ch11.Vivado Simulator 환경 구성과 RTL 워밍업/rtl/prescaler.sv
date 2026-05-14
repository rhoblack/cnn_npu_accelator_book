// =============================================================================
// prescaler.sv
// 클럭 분주기 (Prescaler)
// 2권 Chapter 11 — 보드 LED 실습용
// =============================================================================
// 기능: clk_in을 DIV_RATIO로 분주하여 tick 펄스 생성
// Zybo Z7-20: 125 MHz / 62_500_000 = 2 Hz (0.5초 주기)
// =============================================================================

`timescale 1ns/1ps

module prescaler #(
    parameter int DIV_RATIO = 62_500_000   // 125 MHz → 2 Hz
) (
    input  logic clk,
    input  logic rst,
    output logic tick   // 1클럭 폭 펄스
);

    localparam int CNT_MAX = DIV_RATIO - 1;

    logic [$clog2(DIV_RATIO)-1:0] cnt;

    always_ff @(posedge clk) begin
        if (rst) begin
            cnt  <= '0;
            tick <= 1'b0;
        end else begin
            if (cnt == CNT_MAX[($clog2(DIV_RATIO)-1):0]) begin
                cnt  <= '0;
                tick <= 1'b1;
            end else begin
                cnt  <= cnt + 1'b1;
                tick <= 1'b0;
            end
        end
    end

endmodule
