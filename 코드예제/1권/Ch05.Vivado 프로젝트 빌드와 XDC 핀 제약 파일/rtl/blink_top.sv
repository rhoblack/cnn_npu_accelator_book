// blink_top.sv
// Zybo Z7-20 LED 점멸 — 125MHz 클럭 기반 카운터
// 빌드 환경: Vivado 2022.2, 타깃: xc7z020clg400-1
//
// 동작:
//   - LED 4개가 1Hz(초당 1회)로 동시 점멸
//   - BTN0(rst_n)을 누르면 카운터와 LED 리셋
//
// 핀 연결 (blink_top.xdc 참조):
//   sys_clk → K17 (125MHz 온보드 클럭)
//   rst_n   → K18 (BTN0, active-low PULLUP)
//   led[3:0] → M14/M15/G14/D18

`timescale 1ns / 1ps

module blink_top (
    // 125 MHz 온보드 클럭 (PL 핀 K17)
    input  logic        sys_clk,
    // 액티브-로우 리셋 (BTN0, K18)
    input  logic        rst_n,
    // Zybo Z7-20 녹색 LED 4개 (M14/M15/G14/D18)
    output logic [3:0]  led
);

    // -- 1Hz 점멸을 위한 파라미터 ----------------------------------------------
    // 125 MHz / 2 = 62,500,000 클럭 = 0.5초 → 토글하면 1Hz 점멸
    localparam int BLINK_DIV = 62_500_000;

    // -- 카운터 선언 ------------------------------------------------------------
    logic [26:0] cnt;          // 2^27 = 134M > 62.5M, 충분한 비트 폭
    logic        blink_tick;   // BLINK_DIV마다 1클럭 HIGH

    // -- 카운터 로직 ------------------------------------------------------------
    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt        <= '0;
            blink_tick <= 1'b0;
        end else if (cnt == BLINK_DIV - 1) begin
            cnt        <= '0;
            blink_tick <= 1'b1;     // 매 0.5초마다 1클럭 펄스
        end else begin
            cnt        <= cnt + 1;
            blink_tick <= 1'b0;
        end
    end

    // -- LED 토글 레지스터 -------------------------------------------------------
    // blink_tick이 들어올 때마다 반전
    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n)
            led <= 4'b0000;
        else if (blink_tick)
            led <= ~led;
    end

endmodule
