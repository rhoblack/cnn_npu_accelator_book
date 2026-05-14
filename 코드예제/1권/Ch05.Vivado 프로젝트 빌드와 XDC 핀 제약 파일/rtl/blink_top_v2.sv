// blink_top_v2.sv
// Zybo Z7-20 LED 마퀴(Marquee) 패턴 — 실습 5-C 해답
// LED가 0.25초마다 하나씩 이동, BTN1로 방향 반전
//
// 동작:
//   - 기본: LED0→1→2→3→0 순으로 순차 점등 (0.25초 간격)
//   - BTN1 누름: 방향 반전 (LED3→2→1→0→3)
//   - BTN0: 전체 리셋
//
// 핀 연결 (blink_top_v2.xdc 참조):
//   sys_clk  → K17 (125MHz 온보드 클럭)
//   rst_n    → K18 (BTN0, active-low)
//   dir_btn  → P16 (BTN1)
//   led[3:0] → M14/M15/G14/D18

`timescale 1ns / 1ps

module blink_top_v2 (
    input  logic        sys_clk,
    input  logic        rst_n,
    input  logic        dir_btn,   // BTN1: 방향 전환 버튼 (active-high)
    output logic [3:0]  led
);

    // -- 0.25초 타이밍 파라미터 ------------------------------------------------
    // 125 MHz × 0.25s = 31,250,000 클럭
    localparam int BLINK_DIV = 31_250_000;

    // -- 디바운스용 파라미터 (10ms = 1,250,000 클럭) ----------------------------
    localparam int DEBOUNCE_CNT = 1_250_000;

    // -- 카운터 및 제어 신호 ---------------------------------------------------
    logic [24:0] cnt;
    logic        blink_tick;
    logic [3:0]  led_pattern;
    logic        direction;        // 0=오른쪽 이동(shift left), 1=왼쪽 이동(shift right)

    // -- 디바운스 회로 ---------------------------------------------------------
    logic [20:0] debounce_cnt;
    logic        btn_stable;
    logic        btn_prev;
    logic        btn_edge;         // 상승 엣지 검출

    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            debounce_cnt <= '0;
            btn_stable   <= 1'b0;
        end else begin
            if (dir_btn != btn_stable) begin
                if (debounce_cnt == DEBOUNCE_CNT - 1) begin
                    btn_stable   <= dir_btn;
                    debounce_cnt <= '0;
                end else begin
                    debounce_cnt <= debounce_cnt + 1;
                end
            end else begin
                debounce_cnt <= '0;
            end
        end
    end

    // 버튼 상승 엣지 검출
    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            btn_prev <= 1'b0;
            btn_edge <= 1'b0;
        end else begin
            btn_prev <= btn_stable;
            btn_edge <= btn_stable & ~btn_prev;
        end
    end

    // -- 방향 토글 -------------------------------------------------------------
    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n)
            direction <= 1'b0;
        else if (btn_edge)
            direction <= ~direction;
    end

    // -- Blink 타이머 ----------------------------------------------------------
    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt        <= '0;
            blink_tick <= 1'b0;
        end else if (cnt == BLINK_DIV - 1) begin
            cnt        <= '0;
            blink_tick <= 1'b1;
        end else begin
            cnt        <= cnt + 1;
            blink_tick <= 1'b0;
        end
    end

    // -- LED 패턴 시프트 -------------------------------------------------------
    always_ff @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            led_pattern <= 4'b0001;  // LED0부터 시작
        end else if (blink_tick) begin
            if (direction == 1'b0)
                // 왼쪽 회전: LED0→1→2→3→0
                led_pattern <= {led_pattern[2:0], led_pattern[3]};
            else
                // 오른쪽 회전: LED3→2→1→0→3
                led_pattern <= {led_pattern[0], led_pattern[3:1]};
        end
    end

    assign led = led_pattern;

endmodule
