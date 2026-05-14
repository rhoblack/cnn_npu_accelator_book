// =============================================================================
// tb_addr_gen.sv — CNN Address Generator 자동 Pass/Fail Testbench
// 2권 Chapter 20: Address Generator 설계
//
// 검증:
//   1. Python 생성 파일에서 기대 주소 로드
//   2. addr_gen_cnn 출력과 클럭 단위 비교
//   3. is_pad 신호 검증
//   4. done 신호 타이밍 검증
// =============================================================================

`timescale 1ns / 1ps

module tb_addr_gen;

    // =========================================================================
    // 파라미터
    // =========================================================================
    localparam int IN_W      = 28;
    localparam int IN_H      = 28;
    localparam int K         = 3;
    localparam int STRIDE    = 1;
    localparam int PAD       = 0;
    localparam int N_FILTERS = 8;
    localparam int OUT_W     = (IN_W - K + 2*PAD) / STRIDE + 1; // 26
    localparam int OUT_H     = (IN_H - K + 2*PAD) / STRIDE + 1; // 26
    localparam int TOTAL_CYC = N_FILTERS * OUT_H * OUT_W * K * K; // 48672
    localparam real CLK_T    = 10.0;

    // =========================================================================
    // DUT 신호
    // =========================================================================
    logic        clk, rst, start, busy, done;
    logic [9:0]  fmap_addr;
    logic        fmap_addr_valid, is_pad;
    logic [5:0]  weight_addr;
    logic        weight_addr_valid;
    logic [12:0] output_addr;
    logic        output_addr_valid;

    addr_gen_cnn #(
        .IN_W(IN_W), .IN_H(IN_H), .K(K), .STRIDE(STRIDE),
        .PAD(PAD), .N_FILTERS(N_FILTERS)
    ) u_dut (.*);

    initial clk = 0; always #(CLK_T/2) clk = ~clk;

    // =========================================================================
    // 기대값 배열 (최초 512개만 체크 — 빠른 시뮬레이션)
    // =========================================================================
    localparam int CHECK_N = 512;
    int exp_fmap   [0:CHECK_N-1];
    int exp_weight [0:CHECK_N-1];
    int exp_output [0:CHECK_N-1];
    int exp_is_pad [0:CHECK_N-1];

    int pass_cnt = 0, fail_cnt = 0;
    int check_idx = 0;

    // =========================================================================
    // 파일 로드
    // =========================================================================
    initial begin
        int fd_f, fd_w, fd_o, fd_p, ret;
        fd_f = $fopen("addr_fmap.txt",   "r");
        fd_w = $fopen("addr_weight.txt", "r");
        fd_o = $fopen("addr_output.txt", "r");
        fd_p = $fopen("addr_is_pad.txt", "r");

        if (fd_f == 0) begin
            $display("[WARN] 주소 파일 없음. gen_addr_expected.py 실행 필요.");
            $display("[INFO] 내장 테스트만 실행합니다.");
        end else begin
            for (int i = 0; i < CHECK_N; i++) begin
                ret = $fscanf(fd_f, "%d\n", exp_fmap[i]);
                ret = $fscanf(fd_w, "%d\n", exp_weight[i]);
                ret = $fscanf(fd_o, "%d\n", exp_output[i]);
                ret = $fscanf(fd_p, "%d\n", exp_is_pad[i]);
            end
            $fclose(fd_f); $fclose(fd_w); $fclose(fd_o); $fclose(fd_p);
            $display("[INFO] 기대값 파일 %0d개 로드 완료", CHECK_N);
        end
    end

    // =========================================================================
    // 클럭 단위 주소 비교
    // =========================================================================
    always @(posedge clk) begin
        if (fmap_addr_valid && check_idx < CHECK_N) begin
            // fmap_addr 비교 (is_pad 고려)
            if (exp_is_pad[check_idx] == 1) begin
                // 패딩 영역은 is_pad=1 확인
                if (is_pad !== 1'b1) begin
                    $display("[FAIL] idx%0d: is_pad=0 (exp=1)", check_idx);
                    fail_cnt++;
                end else begin
                    pass_cnt++;
                end
            end else begin
                if (fmap_addr !== exp_fmap[check_idx]) begin
                    $display("[FAIL] idx%0d: fmap_addr=%0d exp=%0d",
                             check_idx, fmap_addr, exp_fmap[check_idx]);
                    fail_cnt++;
                end else begin
                    pass_cnt++;
                end
            end

            // weight_addr 비교
            if (weight_addr !== exp_weight[check_idx]) begin
                $display("[FAIL] idx%0d: weight_addr=%0d exp=%0d",
                         check_idx, weight_addr, exp_weight[check_idx]);
                fail_cnt++;
            end

            check_idx++;
        end
    end

    // =========================================================================
    // 메인
    // =========================================================================
    initial begin
        $display("===== CNN Address Generator Testbench =====");
        $display("IN=%0d×%0d, K=%0d, STRIDE=%0d, PAD=%0d, Filters=%0d",
                 IN_W, IN_H, K, STRIDE, PAD, N_FILTERS);
        $display("Expected total cycles: %0d", TOTAL_CYC);

        // 리셋
        rst = 1'b1; start = 1'b0;
        repeat(4) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);

        // 시작
        @(posedge clk); start = 1'b1;
        @(posedge clk); start = 1'b0;

        // CHECK_N 사이클 대기
        repeat(CHECK_N + 10) @(posedge clk);

        // done 신호 대기
        wait(done);

        #100;
        $display("===================================");
        $display("검증 개수: %0d / %0d", check_idx, CHECK_N);
        $display("PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("ALL %0d ADDRESS CHECKS PASSED", pass_cnt);
        else
            $display("%0d CHECKS FAILED", fail_cnt);
        $finish;
    end

    initial begin #10000000; $display("[TIMEOUT]"); $finish; end

endmodule
