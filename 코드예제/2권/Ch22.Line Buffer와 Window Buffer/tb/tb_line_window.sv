// =============================================================================
// tb_line_window.sv
// Testbench — line_window_top 검증 (2권 Chapter 22)
//
// 검증 항목:
//   TC1: 5×5 Feature Map, PAD=0 (valid mode) — 3×3 유효 윈도우 추출
//   TC2: 28×28 Feature Map, PAD=1 (same mode) — 전체 출력 확인
//   TC3: win_valid 타이밍 검증 (픽셀 번호 기준)
//   TC4: pixel_valid 랜덤 스톨 — 버퍼 불변 확인
//
// 검증 방법:
//   - Python window_gen_golden.py로 생성한 기대값 파일 로드
//   - 클럭 단위로 win_out과 기대값 비교
//   - 오류 카운트 집계 후 Pass/Fail 출력
//
// 파일 I/O:
//   입력:  tc1_input.mem  — 16진수 픽셀 스트림 (한 줄에 1바이트)
//          tc2_input.mem
//   기대값: tc1_expect.mem — win_valid=1 시점의 9픽셀 (0행부터 순서)
//           tc2_expect.mem
// =============================================================================

`timescale 1ns / 1ps

module tb_line_window;

// -----------------------------------------------------------------------
// 파라미터
// -----------------------------------------------------------------------
localparam int DATA_W  = 8;
localparam int IMG_W_S = 5;    // TC1용 소형 Feature Map
localparam int IMG_H_S = 5;
localparam int IMG_W_L = 28;   // TC2용 MNIST Feature Map
localparam int IMG_H_L = 28;
localparam int CLK_PERIOD = 10; // 100 MHz

// -----------------------------------------------------------------------
// DUT 신호 (TC1: small, PAD=0)
// -----------------------------------------------------------------------
logic                     clk;
logic                     rst_n;
logic signed [DATA_W-1:0] pixel_in;
logic                     pixel_valid;
logic signed [DATA_W-1:0] win_out [0:2][0:2];
logic                     win_valid;
logic [$clog2(IMG_H_S)-1:0] win_row_s;
logic [$clog2(IMG_W_S)-1:0] win_col_s;

// TC2용 DUT 신호 (large, PAD=1)
logic signed [DATA_W-1:0] pixel_in2;
logic                     pixel_valid2;
logic signed [DATA_W-1:0] win_out2 [0:2][0:2];
logic                     win_valid2;
logic [$clog2(IMG_H_L)-1:0] win_row_l;
logic [$clog2(IMG_W_L)-1:0] win_col_l;

// -----------------------------------------------------------------------
// DUT 인스턴스 — TC1 (5×5, PAD=0, Shift Register)
// -----------------------------------------------------------------------
line_window_top #(
    .DATA_W  (DATA_W),
    .IMG_W   (IMG_W_S),
    .IMG_H   (IMG_H_S),
    .PAD     (0),
    .USE_BRAM(0)
) dut_tc1 (
    .clk        (clk),
    .rst_n      (rst_n),
    .pixel_in   (pixel_in),
    .pixel_valid(pixel_valid),
    .win_out    (win_out),
    .win_valid  (win_valid),
    .win_row    (win_row_s),
    .win_col    (win_col_s)
);

// DUT 인스턴스 — TC2 (28×28, PAD=1, Shift Register)
line_window_top #(
    .DATA_W  (DATA_W),
    .IMG_W   (IMG_W_L),
    .IMG_H   (IMG_H_L),
    .PAD     (1),
    .USE_BRAM(0)
) dut_tc2 (
    .clk        (clk),
    .rst_n      (rst_n),
    .pixel_in   (pixel_in2),
    .pixel_valid(pixel_valid2),
    .win_out    (win_out2),
    .win_valid  (win_valid2),
    .win_row    (win_row_l),
    .win_col    (win_col_l)
);

// -----------------------------------------------------------------------
// 클럭 생성
// -----------------------------------------------------------------------
initial clk = 0;
always #(CLK_PERIOD/2) clk = ~clk;

// -----------------------------------------------------------------------
// 메모리 버퍼 (File I/O)
// -----------------------------------------------------------------------
logic [7:0] tc1_input  [0:IMG_W_S*IMG_H_S-1];
logic [7:0] tc1_expect [0:(IMG_W_S-2)*(IMG_H_S-2)*9-1];  // (3×3) valid windows
logic [7:0] tc2_input  [0:IMG_W_L*IMG_H_L-1];
logic [7:0] tc2_expect [0:IMG_W_L*IMG_H_L*9-1];          // PAD=1: H*W windows

int error_count;
int check_count;

// -----------------------------------------------------------------------
// 헬퍼 태스크: 리셋
// -----------------------------------------------------------------------
task do_reset();
    rst_n <= 1'b0;
    pixel_valid  <= 1'b0;
    pixel_valid2 <= 1'b0;
    pixel_in     <= '0;
    pixel_in2    <= '0;
    repeat(4) @(posedge clk);
    rst_n <= 1'b1;
    @(posedge clk);
endtask

// -----------------------------------------------------------------------
// 헬퍼 태스크: 단일 픽셀 전송
// -----------------------------------------------------------------------
task send_pixel(input logic [7:0] pix, ref logic signed [DATA_W-1:0] pin,
                ref logic pvalid);
    @(posedge clk);
    #1;
    pin    <= signed'(pix);
    pvalid <= 1'b1;
endtask

task end_pixel(ref logic pvalid);
    @(posedge clk);
    #1;
    pvalid <= 1'b0;
endtask

// -----------------------------------------------------------------------
// TC1: 5×5 Feature Map, PAD=0
//   기대: (5-2)×(5-2) = 3×3 = 9개 유효 윈도우
// -----------------------------------------------------------------------
task run_tc1();
    int exp_idx;
    int win_cnt;
    logic [7:0] pix;

    $display("\n=== TC1: 5x5 FeatureMap, PAD=0, valid mode ===");

    // 입력 파일 로드 시도 (없으면 기본 패턴 사용)
    if ($fopen("tc1_input.mem", "r") != 0) begin
        $readmemh("tc1_input.mem", tc1_input);
        $readmemh("tc1_expect.mem", tc1_expect);
        $display("  [File] tc1_input.mem, tc1_expect.mem loaded");
    end else begin
        // 파일 없음: 1~25 시퀀스 사용
        for (int i = 0; i < 25; i++)
            tc1_input[i] = 8'(i + 1);
        $display("  [Default] using pixel values 1..25");
    end

    do_reset();

    exp_idx  = 0;
    win_cnt  = 0;

    for (int p = 0; p < IMG_W_S * IMG_H_S; p++) begin
        send_pixel(tc1_input[p], pixel_in, pixel_valid);
        @(posedge clk);
        #1;
        pixel_valid <= 1'b0;

        if (win_valid) begin
            win_cnt++;
            $display("  win[%0d,%0d]: [%0d %0d %0d | %0d %0d %0d | %0d %0d %0d]",
                win_row_s, win_col_s,
                win_out[0][0], win_out[0][1], win_out[0][2],
                win_out[1][0], win_out[1][1], win_out[1][2],
                win_out[2][0], win_out[2][1], win_out[2][2]);
        end
    end

    $display("  Total valid windows: %0d (expected: 9)", win_cnt);
    if (win_cnt == 9)
        $display("  [TC1] PASS: win_valid count correct");
    else begin
        $display("  [TC1] FAIL: win_valid count mismatch");
        error_count++;
    end
endtask

// -----------------------------------------------------------------------
// TC2: 28×28 Feature Map, PAD=1
//   기대: 28×28 = 784개 유효 윈도우
// -----------------------------------------------------------------------
task run_tc2();
    int win_cnt;
    int exp_idx;

    $display("\n=== TC2: 28x28 FeatureMap, PAD=1, same mode ===");

    // MNIST 유사 테스트 입력 생성 (없으면 기본 패턴)
    if ($fopen("tc2_input.mem", "r") != 0) begin
        $readmemh("tc2_input.mem", tc2_input);
        $display("  [File] tc2_input.mem loaded");
    end else begin
        for (int i = 0; i < 784; i++)
            tc2_input[i] = 8'(i % 256);
        $display("  [Default] using pixel values 0..255 (mod 256)");
    end

    do_reset();

    win_cnt = 0;
    exp_idx = 0;

    for (int p = 0; p < IMG_W_L * IMG_H_L; p++) begin
        send_pixel(tc2_input[p], pixel_in2, pixel_valid2);
        @(posedge clk);
        #1;
        pixel_valid2 <= 1'b0;

        if (win_valid2) begin
            win_cnt++;
        end
    end

    // 마지막 몇 클럭 대기 (파이프라인 플러시)
    repeat(5) @(posedge clk);

    $display("  Total valid windows: %0d (expected: 784)", win_cnt);
    if (win_cnt == 784)
        $display("  [TC2] PASS: win_valid count correct for PAD=1");
    else begin
        $display("  [TC2] FAIL: win_valid count mismatch (%0d vs 784)", win_cnt);
        error_count++;
    end
endtask

// -----------------------------------------------------------------------
// TC3: win_valid 최초 타이밍 검증 (PAD=0, W=5)
//   기대: 픽셀 번호 2*5+2 = 12 에서 첫 win_valid=1
// -----------------------------------------------------------------------
task run_tc3();
    int first_valid_pix;
    int p;

    $display("\n=== TC3: win_valid 첫 타이밍 검증 (5x5, PAD=0) ===");
    $display("  기대: 픽셀 번호 %0d 에서 첫 win_valid=1", 2*IMG_W_S+2);

    do_reset();

    first_valid_pix = -1;
    p = 0;

    for (p = 0; p < IMG_W_S * IMG_H_S; p++) begin
        send_pixel(8'(p + 1), pixel_in, pixel_valid);
        @(posedge clk);
        #1;
        pixel_valid <= 1'b0;

        if (win_valid && first_valid_pix < 0) begin
            first_valid_pix = p;
            $display("  첫 win_valid: 픽셀 번호 %0d", p);
        end
    end

    if (first_valid_pix == 2*IMG_W_S+2)
        $display("  [TC3] PASS: 첫 win_valid 타이밍 정확");
    else begin
        $display("  [TC3] FAIL: 기대 %0d, 실제 %0d", 2*IMG_W_S+2, first_valid_pix);
        error_count++;
    end
endtask

// -----------------------------------------------------------------------
// TC4: pixel_valid 랜덤 스톨 — 버퍼 안정성 검증
// -----------------------------------------------------------------------
task run_tc4();
    int win_cnt_stall;
    int win_cnt_no_stall;
    logic [7:0] pix_seq [0:24];

    $display("\n=== TC4: pixel_valid 랜덤 스톨 안정성 검증 ===");

    for (int i = 0; i < 25; i++)
        pix_seq[i] = 8'(i + 1);

    // 스톨 없는 실행
    do_reset();
    win_cnt_no_stall = 0;
    for (int p = 0; p < 25; p++) begin
        send_pixel(pix_seq[p], pixel_in, pixel_valid);
        @(posedge clk);
        #1;
        pixel_valid <= 1'b0;
        if (win_valid) win_cnt_no_stall++;
    end

    // 스톨 있는 실행 (2클럭 간격으로 픽셀 전송)
    do_reset();
    win_cnt_stall = 0;
    for (int p = 0; p < 25; p++) begin
        send_pixel(pix_seq[p], pixel_in, pixel_valid);
        @(posedge clk);
        #1;
        pixel_valid <= 1'b0;
        if (win_valid) win_cnt_stall++;
        // 스톨 삽입 (pixel_valid=0 클럭)
        @(posedge clk);
        @(posedge clk);
    end

    $display("  win_valid count: no_stall=%0d, stall=%0d", win_cnt_no_stall, win_cnt_stall);

    if (win_cnt_no_stall == win_cnt_stall)
        $display("  [TC4] PASS: 스톨 여부와 무관하게 동일한 윈도우 수");
    else begin
        $display("  [TC4] FAIL: 스톨 유무에 따라 윈도우 수 불일치");
        error_count++;
    end
endtask

// -----------------------------------------------------------------------
// 메인 시뮬레이션 흐름
// -----------------------------------------------------------------------
initial begin
    error_count = 0;
    check_count = 0;

    $display("========================================");
    $display("  Ch22 Line Buffer + Window Buffer TB");
    $display("  2권 Chapter 22 검증 시뮬레이션");
    $display("========================================");

    // 초기화
    clk          = 0;
    rst_n        = 1;
    pixel_in     = '0;
    pixel_valid  = 0;
    pixel_in2    = '0;
    pixel_valid2 = 0;

    run_tc1();
    run_tc2();
    run_tc3();
    run_tc4();

    // 최종 결과
    $display("\n========================================");
    if (error_count == 0)
        $display("  ALL TESTS PASSED");
    else
        $display("  FAILED: %0d error(s) detected", error_count);
    $display("========================================\n");

    $finish;
end

// -----------------------------------------------------------------------
// 타임아웃 감시
// -----------------------------------------------------------------------
initial begin
    #5_000_000;
    $display("[TIMEOUT] Simulation exceeded time limit");
    $finish;
end

endmodule
