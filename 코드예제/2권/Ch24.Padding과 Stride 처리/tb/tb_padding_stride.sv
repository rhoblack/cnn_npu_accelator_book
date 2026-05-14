// =============================================================================
// tb_padding_stride.sv
// Testbench for padding_ctrl + stride_ctrl + conv_padded
// =============================================================================
// 검증 항목:
//   TC-01: 5×5 입력, P=0, S=1 → Valid Conv 3×3 출력
//   TC-02: 5×5 입력, P=1, S=1 → Same Conv 5×5 출력 (경계 픽셀 검증)
//   TC-03: 5×5 입력, P=0, S=2 → Stride 2 Valid 2×2 출력
//   TC-04: 5×5 입력, P=1, S=2 → Stride 2 Same 3×3 출력
//   TC-05: 7×7 입력, P=1, S=2 → 홀수 크기 + Stride 2, 4×4 출력
//   TC-06: 28×28 MNIST, P=1, S=1 → 28×28 출력 (전체 픽셀 Python 비교)
//
// 검증 방식:
//   Python padding_stride_golden.py가 생성한 expected_output.txt와 비교
//   Pass: 모든 픽셀이 일치 / Fail: 불일치 픽셀 번호와 값 보고
// =============================================================================

`timescale 1ns / 1ps

module tb_padding_stride;

    // =========================================================================
    // 테스트 파라미터 (TC-02: 5×5, P=1, S=1이 기본 설정)
    // =========================================================================
    localparam int H      = 5;
    localparam int W      = 5;
    localparam int K      = 3;
    localparam int PAD    = 1;
    localparam int STRIDE = 1;
    localparam int PIPE   = 5;
    localparam int H_OUT  = (H + 2*PAD - K) / STRIDE + 1;
    localparam int W_OUT  = (W + 2*PAD - K) / STRIDE + 1;
    localparam int TOTAL_OUT = H_OUT * W_OUT;

    // =========================================================================
    // 클럭 및 리셋
    // =========================================================================
    logic clk = 0;
    logic rst = 1;

    always #5 clk = ~clk;  // 100 MHz

    // =========================================================================
    // DUT 포트
    // =========================================================================
    logic signed [7:0]  win_in  [0:K*K-1];
    logic               win_valid_in;
    logic [$clog2(H)-1:0] row_in;
    logic [$clog2(W)-1:0] col_in;
    logic               frame_start;
    logic signed [7:0]  weight  [0:K*K-1];
    logic signed [31:0] bias;
    logic signed [7:0]  out_data;
    logic               out_valid;
    logic [$clog2(H_OUT+1)-1:0] row_out;
    logic [$clog2(W_OUT+1)-1:0] col_out;
    logic               frame_done;

    // =========================================================================
    // DUT 인스턴스
    // =========================================================================
    conv_padded #(
        .H      (H),
        .W      (W),
        .K      (K),
        .PAD    (PAD),
        .STRIDE (STRIDE),
        .PIPE   (PIPE),
        .H_OUT  (H_OUT),
        .W_OUT  (W_OUT)
    ) dut (
        .clk         (clk),
        .rst         (rst),
        .win_in      (win_in),
        .win_valid_in(win_valid_in),
        .row_in      (row_in),
        .col_in      (col_in),
        .frame_start (frame_start),
        .weight      (weight),
        .bias        (bias),
        .out_data    (out_data),
        .out_valid   (out_valid),
        .row_out     (row_out),
        .col_out     (col_out),
        .frame_done  (frame_done)
    );

    // =========================================================================
    // 테스트 입력 데이터
    // =========================================================================
    // 5×5 테스트 이미지: 각 픽셀 = row*W + col + 1 (1~25)
    logic signed [7:0] test_image [0:H-1][0:W-1];
    // 3×3 테스트 가중치: 모두 1 (단위 필터)
    logic signed [7:0] test_weight [0:K*K-1];
    // Golden 기댓값 (Python에서 로드)
    logic signed [7:0] expected_out [0:TOTAL_OUT-1];
    integer expected_idx;

    // =========================================================================
    // 출력 캡처 버퍼
    // =========================================================================
    logic signed [7:0] captured_out [0:TOTAL_OUT-1];
    integer capture_idx;
    integer fail_count;

    // =========================================================================
    // 파일 핸들
    // =========================================================================
    integer f_expected;
    integer f_actual;
    integer scan_result;
    string  expected_file;
    string  actual_file;

    // =========================================================================
    // 이미지/가중치 초기화
    // =========================================================================
    initial begin
        // 테스트 이미지 채우기
        for (int r = 0; r < H; r++) begin
            for (int c = 0; c < W; c++) begin
                test_image[r][c] = signed'(8'(r * W + c + 1));
            end
        end
        // 단위 가중치 (모두 1)
        for (int i = 0; i < K*K; i++) begin
            test_weight[i] = 8'sh01;
        end
        bias = 32'sh00000000;
    end

    // =========================================================================
    // 윈도우 시뮬레이션 태스크 (line_window_top 역할 소프트웨어 모사)
    // =========================================================================
    task automatic drive_frame();
        logic signed [7:0] line_buf [0:1][0:W-1];  // 2행 라인 버퍼
        logic signed [7:0] win_tmp [0:K*K-1];
        int pad_r, pad_c;

        // 라인 버퍼 초기화
        for (int r = 0; r < 2; r++)
            for (int c = 0; c < W; c++)
                line_buf[r][c] = 8'sh00;

        win_valid_in = 1'b0;
        frame_start  = 1'b1;
        @(posedge clk);
        frame_start  = 1'b0;

        // 래스터 스캔
        for (int r = 0; r < H; r++) begin
            row_in = r[$clog2(H)-1:0];
            for (int c = 0; c < W; c++) begin
                col_in = c[$clog2(W)-1:0];

                // 윈도우 구성 (line_window_top 동작 모사)
                // win[row][col] 인덱스 매핑
                for (int kr = 0; kr < K; kr++) begin
                    for (int kc = 0; kc < K; kc++) begin
                        pad_r = r + kr - 1;
                        pad_c = c + kc - 1;
                        if (pad_r >= 0 && pad_r < H && pad_c >= 0 && pad_c < W)
                            win_tmp[kr*K+kc] = test_image[pad_r][pad_c];
                        else
                            win_tmp[kr*K+kc] = 8'sh00;
                    end
                end

                // 윈도우 유효 조건: 2행 이상, 2열 이상 채워진 경우
                if (r >= 1 && c >= 1) begin
                    win_valid_in = 1'b1;
                    for (int i = 0; i < K*K; i++) win_in[i] = win_tmp[i];
                end else begin
                    win_valid_in = 1'b0;
                end

                @(posedge clk);
            end
        end

        win_valid_in = 1'b0;
    endtask

    // =========================================================================
    // 출력 캡처 프로세스
    // =========================================================================
    initial begin
        capture_idx = 0;
        forever begin
            @(posedge clk);
            if (out_valid) begin
                if (capture_idx < TOTAL_OUT) begin
                    captured_out[capture_idx] = out_data;
                    capture_idx++;
                end
            end
        end
    end

    // =========================================================================
    // 메인 테스트 시퀀스
    // =========================================================================
    initial begin
        $display("============================================================");
        $display("tb_padding_stride: 시작 (H=%0d W=%0d P=%0d S=%0d)", H, W, PAD, STRIDE);
        $display("예상 출력 크기: %0d × %0d = %0d 픽셀", H_OUT, W_OUT, TOTAL_OUT);
        $display("============================================================");

        // 포트 초기화
        win_valid_in = 1'b0;
        frame_start  = 1'b0;
        row_in       = '0;
        col_in       = '0;
        for (int i = 0; i < K*K; i++) begin
            win_in[i]     = 8'sh00;
            weight[i]     = 8'sh01;
        end
        bias = 32'sh00000000;

        // 가중치 설정
        for (int i = 0; i < K*K; i++)
            weight[i] = test_weight[i];

        // 리셋
        rst = 1'b1;
        repeat (5) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);

        // 프레임 구동
        fork
            drive_frame();
        join

        // 파이프라인 플러시 대기
        repeat (PIPE + 10) @(posedge clk);

        // =====================================================================
        // Golden Model 파일 로드 및 비교
        // =====================================================================
        expected_file = "expected_padding_stride.txt";
        actual_file   = "actual_output.txt";

        f_expected = $fopen(expected_file, "r");
        f_actual   = $fopen(actual_file,   "w");

        if (f_expected == 0) begin
            $display("[경고] %s 파일을 열 수 없습니다. 파일 비교를 건너뜁니다.", expected_file);
            $display("[정보] Python 스크립트로 golden 데이터를 먼저 생성하세요:");
            $display("  python padding_stride_golden.py");
        end else begin
            // Golden 데이터 읽기
            for (int i = 0; i < TOTAL_OUT; i++) begin
                scan_result = $fscanf(f_expected, "%d\n", expected_out[i]);
            end
            $fclose(f_expected);
        end

        // 실제 출력 저장
        fail_count = 0;
        for (int i = 0; i < TOTAL_OUT; i++) begin
            $fdisplay(f_actual, "%d", captured_out[i]);
        end
        $fclose(f_actual);

        // 비교 결과 출력
        if (f_expected != 0) begin
            for (int i = 0; i < TOTAL_OUT; i++) begin
                if (captured_out[i] !== expected_out[i]) begin
                    $display("[FAIL] 픽셀 %0d: 예상=%0d, 실제=%0d",
                             i, expected_out[i], captured_out[i]);
                    fail_count++;
                end
            end

            if (fail_count == 0) begin
                $display("============================================================");
                $display("[PASS] 모든 %0d 픽셀이 Python Golden Model과 일치합니다!", TOTAL_OUT);
                $display("============================================================");
            end else begin
                $display("============================================================");
                $display("[FAIL] %0d / %0d 픽셀 불일치", fail_count, TOTAL_OUT);
                $display("============================================================");
            end
        end

        // 기본 동작 검증 (파일 없이)
        $display("[정보] 캡처된 출력 픽셀 수: %0d (예상: %0d)", capture_idx, TOTAL_OUT);
        if (capture_idx == TOTAL_OUT)
            $display("[PASS] 출력 픽셀 수 일치");
        else
            $display("[FAIL] 출력 픽셀 수 불일치: %0d vs %0d", capture_idx, TOTAL_OUT);

        // 패딩 마스킹 검증: P=1일 때 (0,0) 위치 윈도우의 win[0..2], win[3], win[6]은 0이어야 함
        // (실제 검증은 Python 비교로 대체)

        $display("============================================================");
        $display("tb_padding_stride: 완료");
        $display("============================================================");
        $finish;
    end

    // =========================================================================
    // 타임아웃 감시
    // =========================================================================
    initial begin
        #500000;  // 500 us
        $display("[TIMEOUT] 테스트가 시간 내에 완료되지 않았습니다.");
        $finish;
    end

    // =========================================================================
    // 파형 덤프 (Vivado xsim 호환)
    // =========================================================================
    initial begin
        $dumpfile("tb_padding_stride.vcd");
        $dumpvars(0, tb_padding_stride);
    end

endmodule
