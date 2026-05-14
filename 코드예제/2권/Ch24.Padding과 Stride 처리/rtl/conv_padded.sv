// =============================================================================
// conv_padded.sv
// Padded Convolution Wrapper (conv_core_3x3 + padding_ctrl + stride_ctrl)
// =============================================================================
// 기능:
//   - padding_ctrl, stride_ctrl, conv_core_3x3 세 모듈을 통합한 최상위 래퍼.
//   - 입력: INT8 픽셀 스트림 (래스터 스캔), 3×3 INT8 가중치, INT32 바이어스
//   - 출력: INT8 결과 픽셀, 출력 좌표 (row_out, col_out), 프레임 완료 펄스
//
// 파이프라인:
//   입력 픽셀 → [line_window_top (외부)] → win[0..8], win_valid
//            → [padding_ctrl] → padded_win[0..8], padded_valid
//            → [stride_ctrl]  → strided_win[0..8], strided_valid
//            → [conv_core_3x3] → out_data (INT8), out_valid
//                              → [출력 좌표 카운터] → row_out, col_out
//
// 전제: line_window_top (Ch22)이 상위에서 연결되며, 이 모듈은 win[] 이후를 담당한다.
//
// 파라미터:
//   H, W   - 입력 크기 (기본: 28×28)
//   K      - 커널 크기 (기본: 3)
//   PAD    - 패딩 폭 (기본: 1)
//   STRIDE - 스트라이드 (기본: 1)
//   PIPE   - conv_core_3x3 파이프라인 단계 수 (기본: 5, Ch23과 일치)
// =============================================================================

`timescale 1ns / 1ps

module conv_padded #(
    parameter int H      = 28,
    parameter int W      = 28,
    parameter int K      = 3,
    parameter int PAD    = 1,
    parameter int STRIDE = 1,
    parameter int PIPE   = 5,       // conv_core_3x3 파이프라인 단계
    // 자동 계산
    parameter int H_OUT  = (H + 2*PAD - K) / STRIDE + 1,
    parameter int W_OUT  = (W + 2*PAD - K) / STRIDE + 1
)(
    input  logic                        clk,
    input  logic                        rst,
    // --- 입력 인터페이스 (line_window_top 연결) ---
    input  logic signed [7:0]           win_in  [0:K*K-1],  // 3×3 윈도우 픽셀
    input  logic                        win_valid_in,        // 윈도우 유효
    input  logic [$clog2(H)-1:0]        row_in,              // 입력 행 좌표
    input  logic [$clog2(W)-1:0]        col_in,              // 입력 열 좌표
    input  logic                        frame_start,         // 프레임 시작 펄스
    // --- 가중치/바이어스 인터페이스 ---
    input  logic signed [7:0]           weight  [0:K*K-1],  // 3×3 INT8 가중치
    input  logic signed [31:0]          bias,                // INT32 바이어스
    // --- 출력 인터페이스 ---
    output logic signed [7:0]           out_data,            // INT8 결과 픽셀
    output logic                        out_valid,           // 출력 유효
    output logic [$clog2(H_OUT+1)-1:0]  row_out,             // 출력 행 좌표
    output logic [$clog2(W_OUT+1)-1:0]  col_out,             // 출력 열 좌표
    output logic                        frame_done           // 프레임 완료 펄스
);

    // =========================================================================
    // 내부 연결 신호
    // =========================================================================
    // padding_ctrl → stride_ctrl
    logic signed [7:0]  padded_win  [0:K*K-1];
    logic               padded_valid;

    // stride_ctrl → conv_core_3x3
    logic signed [7:0]  strided_win  [0:K*K-1];
    logic               strided_valid;
    logic [$clog2(H_OUT+1)-1:0] row_win;    // Win Valid 기준 행 (예비)
    logic [$clog2(W_OUT+1)-1:0] col_win;    // Win Valid 기준 열 (예비)
    logic                       frame_win;  // Win Valid 기준 완료 (예비)

    // conv_core_3x3 출력
    logic signed [7:0]  core_out_data;
    logic               core_out_valid;

    // =========================================================================
    // 1단계: Padding Controller
    // =========================================================================
    padding_ctrl #(
        .H   (H),
        .W   (W),
        .K   (K),
        .PAD (PAD)
    ) u_padding_ctrl (
        .clk           (clk),
        .rst           (rst),
        .win_in        (win_in),
        .win_valid_in  (win_valid_in),
        .row_in        (row_in),
        .col_in        (col_in),
        .frame_start   (frame_start),
        .win_out       (padded_win),
        .win_valid_out (padded_valid)
    );

    // =========================================================================
    // 2단계: Stride Controller
    // =========================================================================
    stride_ctrl #(
        .H      (H),
        .W      (W),
        .K      (K),
        .PAD    (PAD),
        .STRIDE (STRIDE),
        .H_OUT  (H_OUT),
        .W_OUT  (W_OUT)
    ) u_stride_ctrl (
        .clk           (clk),
        .rst           (rst),
        .win_in        (padded_win),
        .win_valid_in  (padded_valid),
        .row_in        (row_in),
        .col_in        (col_in),
        .win_out       (strided_win),
        .win_valid_out (strided_valid),
        .row_out       (row_win),
        .col_out       (col_win),
        .frame_done    (frame_win)
    );

    // =========================================================================
    // 3단계: conv_core_3x3 (Ch23에서 완성된 모듈, 변경 없음)
    // =========================================================================
    conv_core_3x3 #(
        .PIPE (PIPE)
    ) u_conv_core (
        .clk       (clk),
        .rst       (rst),
        .win       (strided_win),
        .weight    (weight),
        .bias      (bias),
        .in_valid  (strided_valid),
        .out_data  (core_out_data),
        .out_valid (core_out_valid)
    );

    assign out_data  = core_out_data;
    assign out_valid = core_out_valid;

    // =========================================================================
    // 4단계: 출력 좌표 카운터 (out_valid 기준)
    // 파이프라인 지연(PIPE 클럭) 후 out_valid가 나오므로 이 카운터가 정확한 좌표 제공
    // =========================================================================
    always_ff @(posedge clk) begin
        if (rst) begin
            row_out    <= '0;
            col_out    <= '0;
            frame_done <= 1'b0;
        end else begin
            frame_done <= 1'b0;
            if (core_out_valid) begin
                if (col_out == ($clog2(W_OUT+1))'(W_OUT - 1)) begin
                    col_out <= '0;
                    if (row_out == ($clog2(H_OUT+1))'(H_OUT - 1)) begin
                        row_out    <= '0;
                        frame_done <= 1'b1;
                    end else begin
                        row_out <= row_out + 1;
                    end
                end else begin
                    col_out <= col_out + 1;
                end
            end
        end
    end

    // =========================================================================
    // 파라미터 표시 (시뮬레이션 전용)
    // =========================================================================
    // synthesis translate_off
    initial begin
        $display("[conv_padded] 파라미터 설정:");
        $display("  입력:  %0d × %0d, 커널: %0d × %0d", H, W, K, K);
        $display("  PAD:   %0d, STRIDE: %0d", PAD, STRIDE);
        $display("  출력:  %0d × %0d", H_OUT, W_OUT);
        $display("  파이프라인: %0d 단계", PIPE);
    end
    // synthesis translate_on

endmodule
