// =============================================================================
// padding_ctrl.sv
// Zero Padding Controller for 3x3 CNN Convolution
// =============================================================================
// 기능:
//   - 입력 픽셀 스트림에 대해 Zero Padding 마스킹을 수행한다.
//   - 현재 입력 좌표(row_in, col_in)를 추적하여 패딩 영역 여부를 판단한다.
//   - 패딩 영역에 해당하는 윈도우 픽셀을 0으로 강제하여 출력한다.
//   - Padding FSM: IDLE → ROW_FILL → PROCESSING → ROW_FLUSH
//
// 파라미터:
//   H      - 입력 이미지 높이 (기본: 28)
//   W      - 입력 이미지 너비 (기본: 28)
//   K      - 커널 크기 (기본: 3)
//   PAD    - 패딩 폭 (기본: 1, Same Conv = (K-1)/2)
//
// 전제: 입력 픽셀은 래스터 스캔 순서로 들어온다. (row 0부터, col 0부터)
//       win_valid는 Ch22 line_window_top에서 생성된 신호를 사용한다.
// =============================================================================

`timescale 1ns / 1ps

module padding_ctrl #(
    parameter int H      = 28,
    parameter int W      = 28,
    parameter int K      = 3,
    parameter int PAD    = 1
)(
    input  logic                    clk,
    input  logic                    rst,         // 동기 리셋 (active high)
    // --- 입력 인터페이스 (line_window_top 연결) ---
    input  logic signed [7:0]       win_in [0:K*K-1],  // K×K 윈도우 픽셀
    input  logic                    win_valid_in,       // 윈도우 유효 신호
    input  logic [$clog2(H)-1:0]    row_in,             // 현재 입력 행 (0~H-1)
    input  logic [$clog2(W)-1:0]    col_in,             // 현재 입력 열 (0~W-1)
    input  logic                    frame_start,        // 프레임 시작 펄스
    // --- 출력 인터페이스 (stride_ctrl 연결) ---
    output logic signed [7:0]       win_out [0:K*K-1],  // 패딩 마스킹된 윈도우
    output logic                    win_valid_out        // 출력 유효 신호
);

    // =========================================================================
    // 로컬 파라미터
    // =========================================================================
    localparam int H_PAD = H + 2 * PAD;    // 패딩 포함 높이
    localparam int W_PAD = W + 2 * PAD;    // 패딩 포함 너비

    // =========================================================================
    // Padding FSM 상태 정의
    // =========================================================================
    typedef enum logic [1:0] {
        IDLE        = 2'b00,
        ROW_FILL    = 2'b01,
        PROCESSING  = 2'b10,
        ROW_FLUSH   = 2'b11
    } pad_state_t;

    pad_state_t state, next_state;

    // =========================================================================
    // 내부 카운터
    // =========================================================================
    logic [$clog2(H_PAD)-1:0] pad_row_cnt;     // ROW_FILL / ROW_FLUSH 행 카운터
    logic [$clog2(W_PAD)-1:0] pad_col_cnt;     // ROW_FILL / ROW_FLUSH 열 카운터
    logic                     fill_done;        // 상단 패딩 행 완료 플래그
    logic                     flush_done;       // 하단 패딩 행 완료 플래그
    logic                     proc_done;        // 실제 처리 완료 플래그

    // =========================================================================
    // 상태 레지스터 (클럭드 프로세스)
    // =========================================================================
    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
        end else begin
            state <= next_state;
        end
    end

    // =========================================================================
    // 다음 상태 결정 (조합 로직)
    // =========================================================================
    always_comb begin
        next_state = state;
        case (state)
            IDLE: begin
                if (frame_start) begin
                    if (PAD > 0)
                        next_state = ROW_FILL;
                    else
                        next_state = PROCESSING;
                end
            end
            ROW_FILL: begin
                if (fill_done)
                    next_state = PROCESSING;
            end
            PROCESSING: begin
                if (proc_done) begin
                    if (PAD > 0)
                        next_state = ROW_FLUSH;
                    else
                        next_state = IDLE;
                end
            end
            ROW_FLUSH: begin
                if (flush_done)
                    next_state = IDLE;
            end
            default: next_state = IDLE;
        endcase
    end

    // =========================================================================
    // 패딩 행/열 카운터 관리 (클럭드)
    // =========================================================================
    always_ff @(posedge clk) begin
        if (rst) begin
            pad_row_cnt <= '0;
            pad_col_cnt <= '0;
        end else begin
            case (state)
                ROW_FILL, ROW_FLUSH: begin
                    // 열 카운터 증가
                    if (pad_col_cnt == W_PAD[$clog2(W_PAD)-1:0] - 1) begin
                        pad_col_cnt <= '0;
                        if (pad_row_cnt == PAD[$clog2(H_PAD)-1:0] - 1)
                            pad_row_cnt <= '0;
                        else
                            pad_row_cnt <= pad_row_cnt + 1;
                    end else begin
                        pad_col_cnt <= pad_col_cnt + 1;
                    end
                end
                default: begin
                    pad_row_cnt <= '0;
                    pad_col_cnt <= '0;
                end
            endcase
        end
    end

    // =========================================================================
    // 완료 플래그 생성 (조합)
    // =========================================================================
    assign fill_done  = (pad_row_cnt == PAD[$clog2(H_PAD)-1:0] - 1) &&
                        (pad_col_cnt == W_PAD[$clog2(W_PAD)-1:0] - 1);
    assign flush_done = fill_done;  // 동일 조건
    assign proc_done  = win_valid_in &&
                        (row_in == H[$clog2(H)-1:0] - 1) &&
                        (col_in == W[$clog2(W)-1:0] - 1);

    // =========================================================================
    // 윈도우 픽셀 패딩 마스킹 (조합 로직)
    // =========================================================================
    // 각 윈도우 픽셀에 대한 행/열 경계 판단
    // win[i]의 입력 좌표: (row_in + dr, col_in + dc) where dr,dc ∈ {-1,0,1}
    // 패딩 기준: 원본 입력 범위 [0, H-1] x [0, W-1]

    always_comb begin
        for (int i = 0; i < K*K; i++) begin
            automatic int dr = (i / K) - PAD;  // 윈도우 상대 행 오프셋 (-1,0,+1)
            automatic int dc = (i % K) - PAD;  // 윈도우 상대 열 오프셋 (-1,0,+1)
            automatic int r_abs = int'(row_in) + dr;  // 절대 행 좌표
            automatic int c_abs = int'(col_in) + dc;  // 절대 열 좌표
            // 범위 이탈 시 0 마스킹
            if (r_abs < 0 || r_abs >= H || c_abs < 0 || c_abs >= W)
                win_out[i] = 8'sh00;
            else
                win_out[i] = win_in[i];
        end
    end

    // =========================================================================
    // 출력 유효 신호
    // =========================================================================
    // ROW_FILL / ROW_FLUSH 상태에서는 Zero 행을 출력할 때 별도 Valid 생성
    // PROCESSING 상태에서는 입력 win_valid_in을 그대로 통과
    assign win_valid_out = (state == PROCESSING) ? win_valid_in :
                           (state == ROW_FILL || state == ROW_FLUSH) ? 1'b1 :
                           1'b0;

    // =========================================================================
    // Assertions (시뮬레이션 전용)
    // =========================================================================
    // synthesis translate_off
    // PAD 파라미터 유효성 검사
    initial begin
        assert (K % 2 == 1) else
            $error("padding_ctrl: K=%0d는 홀수여야 합니다 (Same Padding 요구사항)", K);
        assert (PAD == (K-1)/2 || PAD == 0) else
            $warning("padding_ctrl: PAD=%0d는 비표준 패딩입니다 (K=%0d 기준 권장값: %0d)",
                     PAD, K, (K-1)/2);
    end
    // synthesis translate_on

endmodule
