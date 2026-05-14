// =============================================================================
// tb_mac_unit.sv — MAC Unit Self-Checking Testbench
// 2권 Chapter 16: MAC Unit 설계
//
// 검증 방법:
//   1. gen_mac_testvec.py로 생성된 파일 읽기
//      - mac_input_a.txt   : signed INT8 피연산자 A
//      - mac_input_b.txt   : signed INT8 피연산자 B
//      - mac_expected.txt  : 기대 누산 결과 (INT32)
//   2. MAC Unit에 입력 인가 (파이프라인 레이턴시 고려)
//   3. 출력과 기대값 비교 → Pass/Fail
//
// 파이프라인 레이턴시: 2클럭
// =============================================================================

`timescale 1ns / 1ps

module tb_mac_unit;

    // =========================================================================
    // 파라미터
    // =========================================================================
    localparam int  DATA_W  = 8;
    localparam int  ACC_W   = 32;
    localparam int  LATENCY = 2;        // MAC Unit 파이프라인 레이턴시
    localparam int  N_TEST  = 20;       // 테스트 벡터 수 (gen_mac_testvec.py와 일치)
    localparam real CLK_PERIOD = 10.0;  // 100 MHz

    // =========================================================================
    // DUT 신호
    // =========================================================================
    logic                      clk;
    logic                      rst;
    logic                      clear;
    logic                      en;
    logic signed [DATA_W-1:0]  a;
    logic signed [DATA_W-1:0]  b;
    logic signed [ACC_W-1:0]   acc_out;
    logic signed [DATA_W-1:0]  sat_out;
    logic                      valid_out;

    // =========================================================================
    // DUT 인스턴스
    // =========================================================================
    mac_unit #(
        .DATA_W (DATA_W),
        .ACC_W  (ACC_W)
    ) u_mac (
        .clk       (clk),
        .rst       (rst),
        .clear     (clear),
        .en        (en),
        .a         (a),
        .b         (b),
        .acc_out   (acc_out),
        .sat_out   (sat_out),
        .valid_out (valid_out)
    );

    // =========================================================================
    // 클럭 생성
    // =========================================================================
    initial clk = 1'b0;
    always #(CLK_PERIOD/2.0) clk = ~clk;

    // =========================================================================
    // 테스트 벡터 파일 경로
    // (Vivado Simulation에서는 프로젝트 루트 기준 상대 경로 또는 절대 경로 사용)
    // =========================================================================
    string  FILE_A   = "mac_input_a.txt";
    string  FILE_B   = "mac_input_b.txt";
    string  FILE_EXP = "mac_expected.txt";

    // =========================================================================
    // 테스트 벡터 배열
    // =========================================================================
    logic signed [DATA_W-1:0] tv_a    [0:N_TEST-1];
    logic signed [DATA_W-1:0] tv_b    [0:N_TEST-1];
    logic signed [ACC_W-1:0]  tv_exp  [0:N_TEST-1];

    // =========================================================================
    // 검증 결과 카운터
    // =========================================================================
    int pass_cnt = 0;
    int fail_cnt = 0;

    // =========================================================================
    // 태스크: 리셋
    // =========================================================================
    task do_reset();
        rst   = 1'b1;
        clear = 1'b0;
        en    = 1'b0;
        a     = '0;
        b     = '0;
        repeat(4) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);
    endtask

    // =========================================================================
    // 태스크: 단일 MAC 시퀀스 검증
    //   - n_mac 번 MAC 수행 후 누산 결과 검증
    //   - clear는 첫 입력에 자동 적용
    // =========================================================================
    task automatic run_mac_seq(
        input int               idx,        // 테스트 인덱스 (단일 연산)
        input logic signed [DATA_W-1:0] in_a,
        input logic signed [DATA_W-1:0] in_b,
        input logic signed [ACC_W-1:0]  expected
    );
        // clear + 첫 번째 입력
        @(posedge clk);
        clear = 1'b1;
        en    = 1'b1;
        a     = in_a;
        b     = in_b;

        @(posedge clk);
        clear = 1'b0;
        en    = 1'b0;
        a     = '0;
        b     = '0;

        // 파이프라인 레이턴시 대기 (LATENCY-1 추가 클럭)
        repeat(LATENCY - 1) @(posedge clk);

        // 결과 확인
        @(posedge clk);
        if (acc_out === expected) begin
            $display("[PASS] Test %0d: a=%0d, b=%0d, acc=%0d (expected=%0d)",
                     idx, in_a, in_b, acc_out, expected);
            pass_cnt++;
        end else begin
            $display("[FAIL] Test %0d: a=%0d, b=%0d, acc=%0d (expected=%0d)",
                     idx, in_a, in_b, acc_out, expected);
            fail_cnt++;
        end
    endtask

    // =========================================================================
    // 태스크: 9회 누산 시퀀스 검증 (3×3 Convolution 시뮬레이션)
    // =========================================================================
    task automatic run_conv3x3(
        input logic signed [DATA_W-1:0] wa [0:8],  // 9개 Weight
        input logic signed [DATA_W-1:0] xa [0:8],  // 9개 Pixel
        input logic signed [ACC_W-1:0]  expected
    );
        logic signed [ACC_W-1:0] captured;

        // 첫 번째 입력에 clear
        @(posedge clk);
        clear = 1'b1;
        en    = 1'b1;
        a = wa[0]; b = xa[0];

        @(posedge clk);
        clear = 1'b0;
        en    = 1'b1;
        a = wa[1]; b = xa[1];

        for (int k = 2; k < 9; k++) begin
            @(posedge clk);
            a = wa[k]; b = xa[k];
        end

        @(posedge clk);
        en = 1'b0;
        a = '0; b = '0;

        // 파이프라인 플러시
        repeat(LATENCY + 1) @(posedge clk);

        captured = acc_out;
        if (captured === expected) begin
            $display("[PASS] Conv3x3: acc=%0d (expected=%0d)", captured, expected);
            pass_cnt++;
        end else begin
            $display("[FAIL] Conv3x3: acc=%0d (expected=%0d)", captured, expected);
            fail_cnt++;
        end
    endtask

    // =========================================================================
    // 메인 테스트
    // =========================================================================
    initial begin : tb_main
        int fd_a, fd_b, fd_exp;
        int scan_ret;
        int temp_val;

        $display("===== MAC Unit Testbench Start =====");
        $display("DATA_W=%0d, ACC_W=%0d, LATENCY=%0d", DATA_W, ACC_W, LATENCY);

        // --- 리셋 ---
        do_reset();

        // --- 테스트 벡터 파일 읽기 ---
        fd_a   = $fopen(FILE_A,   "r");
        fd_b   = $fopen(FILE_B,   "r");
        fd_exp = $fopen(FILE_EXP, "r");

        if (fd_a == 0 || fd_b == 0 || fd_exp == 0) begin
            $display("[WARN] 테스트 벡터 파일 없음. 내장 테스트만 실행합니다.");
            $display("[INFO] gen_mac_testvec.py를 먼저 실행하여 파일을 생성하세요.");
        end else begin
            $display("[INFO] 테스트 벡터 파일 로드 성공.");
            for (int i = 0; i < N_TEST; i++) begin
                scan_ret = $fscanf(fd_a,   "%d\n", temp_val); tv_a[i]   = temp_val[7:0];
                scan_ret = $fscanf(fd_b,   "%d\n", temp_val); tv_b[i]   = temp_val[7:0];
                scan_ret = $fscanf(fd_exp, "%d\n", temp_val); tv_exp[i] = temp_val;
            end
            $fclose(fd_a);
            $fclose(fd_b);
            $fclose(fd_exp);

            // 파일 기반 테스트 실행
            $display("--- 파일 기반 단일 MAC 테스트 (%0d개) ---", N_TEST);
            for (int i = 0; i < N_TEST; i++) begin
                run_mac_seq(i, tv_a[i], tv_b[i], tv_exp[i]);
            end
        end

        // --- 내장 고정 테스트 ---
        $display("--- 내장 고정 테스트 ---");

        // 테스트 1: 양수 × 양수
        run_mac_seq(100, 8'sh03, 8'sh05, 32'sh0000000F);  // 3×5=15

        // 테스트 2: 음수 × 양수
        run_mac_seq(101, -8'sh01, 8'sh04, -32'sh00000004); // -1×4=-4

        // 테스트 3: 음수 × 음수
        run_mac_seq(102, -8'sh02, -8'sh03, 32'sh00000006); // -2×-3=6

        // 테스트 4: 최대값 경계
        run_mac_seq(103, 8'sh7F, 8'sh7F, 32'sh00003F01);   // 127×127=16129

        // 테스트 5: 최솟값 경계
        run_mac_seq(104, -8'sh80, 8'sh7F, -32'sh00003F80); // -128×127=-16256

        // --- 3×3 Convolution 누산 테스트 ---
        $display("--- 3×3 Convolution 누산 테스트 ---");
        begin
            // Sobel Y 커널: [-1,-2,-1, 0,0,0, 1,2,1]
            logic signed [DATA_W-1:0] sobel_w [0:8];
            logic signed [DATA_W-1:0] test_x  [0:8];
            logic signed [ACC_W-1:0]  expected_acc;

            sobel_w[0] = -8'sh01; sobel_w[1] = -8'sh02; sobel_w[2] = -8'sh01;
            sobel_w[3] =  8'sh00; sobel_w[4] =  8'sh00; sobel_w[5] =  8'sh00;
            sobel_w[6] =  8'sh01; sobel_w[7] =  8'sh02; sobel_w[8] =  8'sh01;

            // 입력 패치: 모든 픽셀 = 10
            for (int k = 0; k < 9; k++) test_x[k] = 8'sh0A;

            // 기대값: (-1+(-2)+(-1)+0+0+0+1+2+1) × 10 = 0
            expected_acc = 32'sh00000000;

            run_conv3x3(sobel_w, test_x, expected_acc);
        end

        // --- 결과 요약 ---
        #100;
        $display("===================================");
        $display("테스트 결과: PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("ALL %0d TESTS PASSED", pass_cnt);
        else
            $display("FAILED: %0d tests failed", fail_cnt);
        $display("===================================");

        $finish;
    end

    // =========================================================================
    // 타임아웃 감시
    // =========================================================================
    initial begin
        #500000;
        $display("[ERROR] Testbench TIMEOUT");
        $finish;
    end

endmodule
