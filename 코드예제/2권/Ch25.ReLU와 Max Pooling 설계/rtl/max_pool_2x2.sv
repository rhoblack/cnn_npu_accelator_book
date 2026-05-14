// =============================================================================
// Module: max_pool_2x2.sv
// Chapter: 2권 Chapter 25 - ReLU와 Max Pooling 설계
// Description:
//   INT8 unsigned (ReLU 이후) 픽셀 스트림에 2×2 Max Pooling (Stride 2)을 적용.
//   Line Buffer 1개 (깊이 = WIDTH) + 이전 열 레지스터 2개로 2×2 윈도우 구성.
//   2단계 Comparator Tree로 4개 값의 최대를 구한다.
//   레이턴시: 1 클럭 (윈도우 완성 후 1클럭에 결과 출력)
// Parameters:
//   WIDTH  : 입력 특징 맵 열 수 (기본 28, MNIST 기준)
//   HEIGHT : 입력 특징 맵 행 수 (기본 28)
// Ports:
//   clk        : 시스템 클럭
//   rst        : 동기 리셋 (active high)
//   pixel_in   : Activation 출력 (8비트 unsigned)
//   valid_in   : pixel_in 유효
//   pool_out   : 2×2 Max Pooling 결과 (8비트)
//   pool_valid : pool_out 유효 (Stride 2 기준)
// =============================================================================

`timescale 1ns/1ps

module max_pool_2x2 #(
    parameter int WIDTH  = 28,
    parameter int HEIGHT = 28
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [7:0]  pixel_in,
    input  logic        valid_in,
    output logic [7:0]  pool_out,
    output logic        pool_valid
);

    // -----------------------------------------------------------------
    // 파라미터 검사
    // -----------------------------------------------------------------
    initial begin
        if (WIDTH % 2 != 0)
            $error("max_pool_2x2: WIDTH must be even (got %0d)", WIDTH);
        if (HEIGHT % 2 != 0)
            $error("max_pool_2x2: HEIGHT must be even (got %0d)", HEIGHT);
    end

    // -----------------------------------------------------------------
    // Row / Column 카운터
    // -----------------------------------------------------------------
    logic [$clog2(WIDTH)-1:0]  col_cnt;
    logic [$clog2(HEIGHT)-1:0] row_cnt;

    always_ff @(posedge clk) begin
        if (rst) begin
            col_cnt <= '0;
            row_cnt <= '0;
        end else if (valid_in) begin
            if (col_cnt == WIDTH[($clog2(WIDTH)-1):0] - 1) begin
                col_cnt <= '0;
                row_cnt <= (row_cnt == HEIGHT[($clog2(HEIGHT)-1):0] - 1) ? '0
                                                                          : row_cnt + 1;
            end else begin
                col_cnt <= col_cnt + 1;
            end
        end
    end

    // -----------------------------------------------------------------
    // Line Buffer: 깊이 WIDTH, 1행 지연
    // 합성 시 Shift Register (SRL32) 또는 BRAM으로 추론됨
    // -----------------------------------------------------------------
    logic [7:0] line_buf [0:WIDTH-1];
    logic [7:0] line_out;                 // Line Buffer 출구 (1행 이전 값)

    always_ff @(posedge clk) begin
        if (valid_in) begin
            // FIFO 방식: 인덱스 WIDTH-1이 가장 오래된 값
            for (int i = WIDTH-1; i > 0; i--)
                line_buf[i] <= line_buf[i-1];
            line_buf[0] <= pixel_in;
        end
    end
    assign line_out = line_buf[WIDTH-1];

    // -----------------------------------------------------------------
    // 이전 열 레지스터
    //   cur_prev  : 현재 행, 이전 열
    //   prev_prev : 이전 행, 이전 열
    // -----------------------------------------------------------------
    logic [7:0] cur_prev;    // row N,   col C-1
    logic [7:0] prev_prev;   // row N-1, col C-1

    always_ff @(posedge clk) begin
        if (rst) begin
            cur_prev  <= 8'h00;
            prev_prev <= 8'h00;
        end else if (valid_in) begin
            cur_prev  <= pixel_in;
            prev_prev <= line_out;
        end
    end

    // -----------------------------------------------------------------
    // 2×2 윈도우:
    //   p00 = prev_prev (row N-1, col C-1)
    //   p01 = line_out  (row N-1, col C)
    //   p10 = cur_prev  (row N,   col C-1)
    //   p11 = pixel_in  (row N,   col C)
    // -----------------------------------------------------------------
    logic [7:0] p00, p01, p10, p11;
    always_comb begin
        p00 = prev_prev;
        p01 = line_out;
        p10 = cur_prev;
        p11 = pixel_in;
    end

    // -----------------------------------------------------------------
    // 2단계 Comparator Tree
    //   Stage 1: max(p00, p01) → m01,  max(p10, p11) → m23
    //   Stage 2: max(m01, m23) → max_val
    // -----------------------------------------------------------------
    logic [7:0] m01, m23, max_val;

    // Stage 1 (조합 논리)
    assign m01 = (p00 >= p01) ? p00 : p01;
    assign m23 = (p10 >= p11) ? p10 : p11;

    // Stage 2 (조합 논리)
    assign max_val = (m01 >= m23) ? m01 : m23;

    // -----------------------------------------------------------------
    // Valid 조건: Stride 2
    //   홀수 행 (row_cnt[0]==1) AND 홀수 열 (col_cnt[0]==1)
    //   AND 입력 valid AND 충분한 행/열이 지났음
    // -----------------------------------------------------------------
    logic win_valid;
    assign win_valid = valid_in
                    && (row_cnt >= 1)
                    && (col_cnt >= 1)
                    && (row_cnt[0] == 1'b1)
                    && (col_cnt[0] == 1'b1);

    // -----------------------------------------------------------------
    // 출력 레지스터 (1클럭)
    // -----------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (rst) begin
            pool_out   <= 8'h00;
            pool_valid <= 1'b0;
        end else begin
            pool_out   <= max_val;
            pool_valid <= win_valid;
        end
    end

endmodule
