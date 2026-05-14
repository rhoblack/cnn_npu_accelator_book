// =============================================================================
// line_window_top.sv
// Line Buffer + Window Buffer 통합 최상위 모듈 — 2권 Chapter 22
//
// 구조:
//   pixel_in → Line Buffer 0 (W-1 지연, Row N-1 제공)
//            → Line Buffer 1 (W-1 지연, Line Buffer 0 입력을 받아 Row N-2 제공)
//            → Window Buffer (3×3 윈도우 조립 + valid 생성)
//
// 파라미터:
//   DATA_W   : 픽셀 데이터 비트폭 (기본 8, signed INT8)
//   IMG_W    : Feature Map 열 수 (기본 28)
//   IMG_H    : Feature Map 행 수 (기본 28)
//   PAD      : Zero Padding 크기 0=valid, 1=same (기본 1)
//   USE_BRAM : Line Buffer 구현 방식 0=ShiftReg, 1=BRAM (기본 0)
//
// 포트:
//   clk         : 시스템 클럭
//   rst_n       : Active-low 동기 리셋
//   pixel_in    : 입력 픽셀 (INT8)
//   pixel_valid : 입력 픽셀 유효 스트로브
//   win_out     : 3×3 윈도우 병렬 출력 [row][col] (signed INT8)
//   win_valid   : 윈도우 유효 신호
//   win_row     : 윈도우 중심 행 인덱스
//   win_col     : 윈도우 중심 열 인덱스
// =============================================================================

`timescale 1ns / 1ps

module line_window_top #(
    parameter int DATA_W   = 8,
    parameter int IMG_W    = 28,
    parameter int IMG_H    = 28,
    parameter int PAD      = 1,
    parameter int USE_BRAM = 0
) (
    input  logic                      clk,
    input  logic                      rst_n,
    // 입력 스트림
    input  logic signed [DATA_W-1:0]  pixel_in,
    input  logic                      pixel_valid,
    // 3×3 윈도우 출력
    output logic signed [DATA_W-1:0]  win_out [0:2][0:2],
    output logic                      win_valid,
    output logic [$clog2(IMG_H)-1:0]  win_row,
    output logic [$clog2(IMG_W)-1:0]  win_col
);

// -----------------------------------------------------------------------
// 내부 신호: Line Buffer 연결
// -----------------------------------------------------------------------
logic signed [DATA_W-1:0] lb0_out;   // Row N-1 (현재 행의 1행 전)
logic signed [DATA_W-1:0] lb1_out;   // Row N-2 (현재 행의 2행 전)

// -----------------------------------------------------------------------
// Line Buffer 0 인스턴스
// 입력: pixel_in (Row N)
// 출력: lb0_out (Row N-1, W-1 클럭 지연)
// -----------------------------------------------------------------------
line_buffer #(
    .DATA_W  (DATA_W),
    .IMG_W   (IMG_W),
    .USE_BRAM(USE_BRAM)
) u_lb0 (
    .clk     (clk),
    .rst_n   (rst_n),
    .wr_en   (pixel_valid),
    .data_in (pixel_in),
    .data_out(lb0_out)
);

// -----------------------------------------------------------------------
// Line Buffer 1 인스턴스
// 입력: lb0_out (Row N-1) — Line Buffer 0의 출력을 추가 W-1 클럭 지연
// 출력: lb1_out (Row N-2, 2×(W-1) 클럭 지연)
//
// 주의: lb0_out은 pixel_valid와 동일한 클럭에서 유효하므로
//       Line Buffer 1의 wr_en도 pixel_valid를 사용한다.
// -----------------------------------------------------------------------
line_buffer #(
    .DATA_W  (DATA_W),
    .IMG_W   (IMG_W),
    .USE_BRAM(USE_BRAM)
) u_lb1 (
    .clk     (clk),
    .rst_n   (rst_n),
    .wr_en   (pixel_valid),
    .data_in (lb0_out),
    .data_out(lb1_out)
);

// -----------------------------------------------------------------------
// Window Buffer 인스턴스
// -----------------------------------------------------------------------
window_buffer #(
    .DATA_W(DATA_W),
    .IMG_W (IMG_W),
    .IMG_H (IMG_H),
    .PAD   (PAD)
) u_win_buf (
    .clk        (clk),
    .rst_n      (rst_n),
    .pixel_valid(pixel_valid),
    .pixel_in   (pixel_in),
    .lb0_out    (lb0_out),
    .lb1_out    (lb1_out),
    .win_out    (win_out),
    .win_valid  (win_valid),
    .win_row    (win_row),
    .win_col    (win_col)
);

endmodule
