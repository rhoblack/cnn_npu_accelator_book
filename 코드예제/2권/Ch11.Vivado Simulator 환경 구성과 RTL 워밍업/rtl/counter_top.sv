// =============================================================================
// counter_top.sv
// 보드용 Top 모듈 — Prescaler + 4비트 카운터 + LED 출력
// 2권 Chapter 11 — Zybo Z7-20 보드 실습
// =============================================================================
// 클럭: W5 (125 MHz 외부 클럭)
// 리셋: K18 (BTN0, 활성 하이)
// LED : M14/M15/G14/D18 (LD0~LD3)
// =============================================================================

`timescale 1ns/1ps

module counter_top (
    input  logic       clk,       // 125 MHz (W5)
    input  logic       rst,       // BTN0 (K18), 활성 하이
    output logic [3:0] led        // LD0~LD3 (M14,M15,G14,D18)
);

    logic tick;
    logic [3:0] count;

    // Prescaler: 125 MHz → 2 Hz
    prescaler #(
        .DIV_RATIO(62_500_000)
    ) u_prescaler (
        .clk  (clk),
        .rst  (rst),
        .tick (tick)
    );

    // 4비트 카운터: tick마다 1 증가
    counter_sv #(
        .WIDTH(4)
    ) u_counter (
        .clk    (clk),
        .rst    (rst),
        .enable (tick),
        .count  (count)
    );

    // LED 연결
    assign led = count;

endmodule
