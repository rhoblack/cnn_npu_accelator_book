// =============================================================================
// stride_ctrl.sv
// Stride Controller for Convolution Accelerator
// =============================================================================
// 기능:
//   - padding_ctrl 출력 윈도우에 대해 Stride 게이팅을 적용한다.
//   - Stride=1: 모든 유효 윈도우를 그대로 통과
//   - Stride=2: 패딩 포함 좌표(row_pad, col_pad)가 짝수인 위치만 통과
//   - 출력 좌표 (row_out, col_out)를 카운터로 추적하여 하위 모듈에 제공한다.
//   - frame_done 펄스: 한 프레임 처리 완료 시 1클럭 어서트
//
// 파라미터:
//   H      - 입력 높이 (기본: 28)
//   W      - 입력 너비 (기본: 28)
//   K      - 커널 크기 (기본: 3)
//   PAD    - 패딩 폭 (기본: 1)
//   STRIDE - 스트라이드 (기본: 1, 지원: 1 또는 2)
// =============================================================================

`timescale 1ns / 1ps

module stride_ctrl #(
    parameter int H      = 28,
    parameter int W      = 28,
    parameter int K      = 3,
    parameter int PAD    = 1,
    parameter int STRIDE = 1,
    // 자동 계산 파라미터
    parameter int H_OUT  = (H + 2*PAD - K) / STRIDE + 1,
    parameter int W_OUT  = (W + 2*PAD - K) / STRIDE + 1
)(
    input  logic                        clk,
    input  logic                        rst,
    // --- 입력 인터페이스 (padding_ctrl 연결) ---
    input  logic signed [7:0]           win_in [0:K*K-1],
    input  logic                        win_valid_in,
    input  logic [$clog2(H)-1:0]        row_in,        // 현재 입력 행 좌표
    input  logic [$clog2(W)-1:0]        col_in,        // 현재 입력 열 좌표
    // --- 출력 인터페이스 (conv_core_3x3 연결) ---
    output logic signed [7:0]           win_out [0:K*K-1],
    output logic                        win_valid_out,
    output logic [$clog2(H_OUT+1)-1:0]  row_out,       // 출력 행 좌표 (conv_core 후단용 예비)
    output logic [$clog2(W_OUT+1)-1:0]  col_out,       // 출력 열 좌표
    output logic                        frame_done      // 프레임 완료 펄스
);

    // =========================================================================
    // 내부 신호
    // =========================================================================
    logic stride_match;        // 현재 위치가 Stride 선택 위치인지
    logic valid_window_pos;    // 윈도우가 입력 범위 내에 있는지 (홀수 입력 Corner Case)

    // Stride 2 기준: 패딩 포함 좌표가 STRIDE의 배수 위치
    // PAD를 더하여 패딩 포함 좌표 계산
    logic [$clog2(H+2*PAD+1)-1:0] row_pad;
    logic [$clog2(W+2*PAD+1)-1:0] col_pad;

    assign row_pad = ($clog2(H+2*PAD+1))'(row_in) + ($clog2(H+2*PAD+1))'(PAD);
    assign col_pad = ($clog2(W+2*PAD+1))'(col_in) + ($clog2(W+2*PAD+1))'(PAD);

    // =========================================================================
    // Stride 매칭 로직
    // =========================================================================
    generate
        if (STRIDE == 1) begin : gen_stride1
            assign stride_match = 1'b1;  // 항상 통과
        end else if (STRIDE == 2) begin : gen_stride2
            // 패딩 포함 좌표가 짝수인 경우만 선택
            assign stride_match = (row_pad[0] == 1'b0) && (col_pad[0] == 1'b0);
        end else begin : gen_stride_other
            // STRIDE > 2: modulo 연산 (교육용 기본 지원 외)
            assign stride_match = ((row_pad % STRIDE) == 0) &&
                                  ((col_pad % STRIDE) == 0);
        end
    endgenerate

    // =========================================================================
    // 홀수 입력 크기 Corner Case 처리
    // 윈도우 오른쪽/아래쪽 끝이 패딩 포함 범위를 초과하지 않아야 함
    // =========================================================================
    assign valid_window_pos = (row_pad + K[$clog2(H+2*PAD+1)-1:0] - 1 <
                                ($clog2(H+2*PAD+1))'(H + 2*PAD)) &&
                              (col_pad + K[$clog2(W+2*PAD+1)-1:0] - 1 <
                                ($clog2(W+2*PAD+1))'(W + 2*PAD));

    // =========================================================================
    // 유효 신호 생성
    // =========================================================================
    assign win_valid_out = win_valid_in && stride_match && valid_window_pos;

    // =========================================================================
    // 윈도우 데이터 통과 (게이팅은 Valid 신호로만)
    // =========================================================================
    always_comb begin
        for (int i = 0; i < K*K; i++) begin
            win_out[i] = win_in[i];
        end
    end

    // =========================================================================
    // 출력 좌표 카운터 (win_valid_out 기준)
    // Note: conv_core_3x3의 5단계 파이프라인 후 out_valid 기준 카운터는
    //       conv_padded 래퍼에서 별도로 관리한다.
    //       여기서는 Win Valid 기준 예비 카운터를 제공한다.
    // =========================================================================
    always_ff @(posedge clk) begin
        if (rst) begin
            col_out    <= '0;
            row_out    <= '0;
            frame_done <= 1'b0;
        end else begin
            frame_done <= 1'b0;  // 기본 해제
            if (win_valid_out) begin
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
    // Assertions
    // =========================================================================
    // synthesis translate_off
    initial begin
        assert (STRIDE == 1 || STRIDE == 2) else
            $warning("stride_ctrl: STRIDE=%0d는 교육용 검증 범위 외입니다", STRIDE);
        assert (H_OUT > 0 && W_OUT > 0) else
            $error("stride_ctrl: 출력 크기가 0 이하입니다 (H=%0d W=%0d K=%0d P=%0d S=%0d)",
                   H, W, K, PAD, STRIDE);
    end
    // synthesis translate_on

endmodule
