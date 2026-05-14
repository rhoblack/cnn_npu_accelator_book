// =============================================================================
// window_buffer.sv
// Window Buffer — 2권 Chapter 22
//
// 기능:
//   - Line Buffer 2개의 출력과 현재 픽셀을 받아 3×3 윈도우를 병렬 출력
//   - 행/열 카운터로 win_valid 생성
//   - Zero Padding (border masking) 선택 지원
//
// 파라미터:
//   DATA_W  : 픽셀 데이터 비트폭 (기본 8)
//   IMG_W   : Feature Map 열 수 (기본 28)
//   IMG_H   : Feature Map 행 수 (기본 28)
//   PAD     : 패딩 크기 0=valid mode, 1=same mode (기본 1)
//
// 포트:
//   clk          : 시스템 클럭
//   rst_n        : Active-low 리셋
//   pixel_valid  : 픽셀 유효 스트로브
//   pixel_in     : 현재 행 픽셀 (Row N)
//   lb0_out      : Line Buffer 0 출력 (Row N-1)
//   lb1_out      : Line Buffer 1 출력 (Row N-2)
//   win_out      : 3×3 윈도우 병렬 출력 [row][col]
//   win_valid    : 윈도우 유효 신호
//   win_row      : 현재 윈도우 중심 행 인덱스
//   win_col      : 현재 윈도우 중심 열 인덱스
// =============================================================================

`timescale 1ns / 1ps

module window_buffer #(
    parameter int DATA_W = 8,
    parameter int IMG_W  = 28,
    parameter int IMG_H  = 28,
    parameter int PAD    = 1
) (
    input  logic                  clk,
    input  logic                  rst_n,
    // 픽셀 스트림 입력
    input  logic                  pixel_valid,
    input  logic signed [DATA_W-1:0] pixel_in,   // Row N
    input  logic signed [DATA_W-1:0] lb0_out,    // Row N-1
    input  logic signed [DATA_W-1:0] lb1_out,    // Row N-2
    // 3×3 윈도우 출력
    output logic signed [DATA_W-1:0] win_out [0:2][0:2],
    output logic                  win_valid,
    output logic [$clog2(IMG_H)-1:0] win_row,
    output logic [$clog2(IMG_W)-1:0] win_col
);

// -----------------------------------------------------------------------
// 행/열 카운터
// -----------------------------------------------------------------------
logic [$clog2(IMG_H)-1:0] row_cnt;
logic [$clog2(IMG_W)-1:0] col_cnt;

always_ff @(posedge clk) begin
    if (!rst_n) begin
        row_cnt <= '0;
        col_cnt <= '0;
    end else if (pixel_valid) begin
        if (col_cnt == IMG_W[$clog2(IMG_W)-1:0] - 1) begin
            col_cnt <= '0;
            if (row_cnt == IMG_H[$clog2(IMG_H)-1:0] - 1)
                row_cnt <= '0;
            else
                row_cnt <= row_cnt + 1;
        end else begin
            col_cnt <= col_cnt + 1;
        end
    end
end

// -----------------------------------------------------------------------
// 행별 시프트 레지스터 (각 행 최근 3개 픽셀 저장)
// win_row0[0] = 가장 최신, win_row0[2] = 3 클럭 전
// -----------------------------------------------------------------------
logic signed [DATA_W-1:0] win_row0 [0:2];  // Row N   (현재 행)
logic signed [DATA_W-1:0] win_row1 [0:2];  // Row N-1
logic signed [DATA_W-1:0] win_row2 [0:2];  // Row N-2

always_ff @(posedge clk) begin
    if (!rst_n) begin
        win_row0[0] <= '0; win_row0[1] <= '0; win_row0[2] <= '0;
        win_row1[0] <= '0; win_row1[1] <= '0; win_row1[2] <= '0;
        win_row2[0] <= '0; win_row2[1] <= '0; win_row2[2] <= '0;
    end else if (pixel_valid) begin
        // Row N 시프트
        win_row0[2] <= win_row0[1];
        win_row0[1] <= win_row0[0];
        win_row0[0] <= pixel_in;
        // Row N-1 시프트 (lb0_out 입력)
        win_row1[2] <= win_row1[1];
        win_row1[1] <= win_row1[0];
        win_row1[0] <= lb0_out;
        // Row N-2 시프트 (lb1_out 입력)
        win_row2[2] <= win_row2[1];
        win_row2[1] <= win_row2[0];
        win_row2[0] <= lb1_out;
    end
end

// -----------------------------------------------------------------------
// 윈도우 조립 및 Zero Padding 마스킹
//
// 윈도우 좌표:
//   win_out[0][0..2] = Row N-2 의 (col-2, col-1, col)
//   win_out[1][0..2] = Row N-1 의 (col-2, col-1, col)
//   win_out[2][0..2] = Row N   의 (col-2, col-1, col)
//
// 주의: win_row2[2] = 2 클럭 전 lb1_out = Row N-2 의 col-2 픽셀
//       win_row2[0] = 현재 lb1_out    = Row N-2 의 col   픽셀
// -----------------------------------------------------------------------

// 내부 raw 윈도우 (패딩 없이)
logic signed [DATA_W-1:0] win_raw [0:2][0:2];
always_comb begin
    // Row N-2
    win_raw[0][0] = win_row2[2];
    win_raw[0][1] = win_row2[1];
    win_raw[0][2] = win_row2[0];
    // Row N-1
    win_raw[1][0] = win_row1[2];
    win_raw[1][1] = win_row1[1];
    win_raw[1][2] = win_row1[0];
    // Row N
    win_raw[2][0] = win_row0[2];
    win_raw[2][1] = win_row0[1];
    win_raw[2][2] = win_row0[0];
end

// Zero Padding 마스킹
generate if (PAD == 1) begin : gen_pad
    // 윈도우 내 각 픽셀의 실제 Feature Map 좌표 계산
    // 현재 픽셀 위치: (row_cnt, col_cnt)
    // 윈도우 [i][j] 의 Feature Map 좌표: (row_cnt - 2 + i, col_cnt - 2 + j)
    always_comb begin
        for (int i = 0; i < 3; i++) begin
            for (int j = 0; j < 3; j++) begin
                automatic int r = int'(row_cnt) - 2 + i;
                automatic int c = int'(col_cnt) - 2 + j;
                if (r < 0 || r >= IMG_H || c < 0 || c >= IMG_W)
                    win_out[i][j] = {DATA_W{1'b0}};
                else
                    win_out[i][j] = win_raw[i][j];
            end
        end
    end
end else begin : gen_no_pad
    always_comb begin
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 3; j++)
                win_out[i][j] = win_raw[i][j];
    end
end
endgenerate

// -----------------------------------------------------------------------
// win_valid 생성
// PAD=1 (same): pixel_valid 가 HIGH이면 항상 유효
//               (border 픽셀은 이미 0으로 마스킹됨)
// PAD=0 (valid): row_cnt >= 2 AND col_cnt >= 2
// -----------------------------------------------------------------------
generate if (PAD == 1) begin : gen_valid_pad
    assign win_valid = pixel_valid;
end else begin : gen_valid_nopad
    assign win_valid = pixel_valid &&
                       (row_cnt >= 2) &&
                       (col_cnt >= 2);
end
endgenerate

// -----------------------------------------------------------------------
// 출력 좌표 (윈도우 중심 픽셀 위치)
// -----------------------------------------------------------------------
assign win_row = row_cnt;
assign win_col = col_cnt;

endmodule
