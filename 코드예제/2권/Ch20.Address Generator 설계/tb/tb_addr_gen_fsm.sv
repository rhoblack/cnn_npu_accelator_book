// =============================================================================
// tb_addr_gen_fsm.sv — FSM 기반 Address Generator Testbench
// 2권 Chapter 20: Address Generator 설계 (실습 20-C)
//
// 검증 시나리오:
//   1. 정상 동작 (start → done 타이밍 확인)
//   2. pause/resume 중간 정지/재개 후 주소 연속성 확인
//   3. Python 기대값과 클럭 단위 자동 비교
//   4. done 신호 총 사이클 수 검증
// =============================================================================

`timescale 1ns / 1ps

module tb_addr_gen_fsm;

    // -------------------------------------------------------------------------
    // 파라미터
    // -------------------------------------------------------------------------
    localparam int IN_W      = 28;
    localparam int IN_H      = 28;
    localparam int K         = 3;
    localparam int STRIDE    = 1;
    localparam int PAD       = 0;
    localparam int N_FILTERS = 8;
    localparam int IN_CH     = 1;
    localparam int OUT_W     = (IN_W - K + 2*PAD) / STRIDE + 1;  // 26
    localparam int OUT_H     = (IN_H - K + 2*PAD) / STRIDE + 1;  // 26
    localparam int TOTAL_CYC = N_FILTERS * OUT_H * OUT_W * K * K; // 48,672
    localparam real CLK_PERIOD = 10.0;  // 100 MHz

    // -------------------------------------------------------------------------
    // DUT 신호
    // -------------------------------------------------------------------------
    logic clk, rst, start, pause, busy, done;

    logic [$clog2(IN_W*IN_H)-1:0]                 fmap_addr;
    logic                                           fmap_addr_valid;
    logic                                           is_pad;
    logic [$clog2(N_FILTERS*K*K)-1:0]             weight_addr;
    logic                                           weight_addr_valid;
    logic [$clog2(N_FILTERS*OUT_H*OUT_W)-1:0]     output_addr;
    logic                                           output_addr_valid;

    addr_gen_fsm #(
        .IN_W(IN_W), .IN_H(IN_H), .K(K), .STRIDE(STRIDE),
        .PAD(PAD), .N_FILTERS(N_FILTERS), .IN_CH(IN_CH)
    ) u_dut (
        .clk(clk), .rst(rst), .start(start), .pause(pause),
        .busy(busy), .done(done),
        .fmap_addr(fmap_addr), .fmap_addr_valid(fmap_addr_valid), .is_pad(is_pad),
        .weight_addr(weight_addr), .weight_addr_valid(weight_addr_valid),
        .output_addr(output_addr), .output_addr_valid(output_addr_valid)
    );

    // 클럭 생성
    initial clk = 0;
    always #(CLK_PERIOD/2) clk = ~clk;

    // -------------------------------------------------------------------------
    // 기대값 배열 (Python gen_addr_expected.py 생성)
    // -------------------------------------------------------------------------
    localparam int CHECK_N = 512;
    int exp_fmap   [0:CHECK_N-1];
    int exp_weight [0:CHECK_N-1];
    int exp_output [0:CHECK_N-1];
    int exp_is_pad [0:CHECK_N-1];
    int pass_cnt = 0, fail_cnt = 0;
    int check_idx = 0;

    initial begin
        int fd_f, fd_w, fd_o, fd_p, ret;
        fd_f = $fopen("addr_fmap.txt",   "r");
        fd_w = $fopen("addr_weight.txt", "r");
        fd_o = $fopen("addr_output.txt", "r");
        fd_p = $fopen("addr_is_pad.txt", "r");
        if (fd_f == 0) begin
            $display("[WARN] 기대값 파일 없음 — python/gen_addr_expected.py 실행 필요");
        end else begin
            for (int i = 0; i < CHECK_N; i++) begin
                ret = $fscanf(fd_f, "%d\n", exp_fmap[i]);
                ret = $fscanf(fd_w, "%d\n", exp_weight[i]);
                ret = $fscanf(fd_o, "%d\n", exp_output[i]);
                ret = $fscanf(fd_p, "%d\n", exp_is_pad[i]);
            end
            $fclose(fd_f); $fclose(fd_w);
            $fclose(fd_o); $fclose(fd_p);
            $display("[INFO] 기대값 %0d개 로드 완료", CHECK_N);
        end
    end

    // -------------------------------------------------------------------------
    // 주소 비교 (클럭 단위)
    // -------------------------------------------------------------------------
    always @(posedge clk) begin
        if (fmap_addr_valid && check_idx < CHECK_N) begin
            // is_pad 검증
            if (exp_is_pad[check_idx] == 1) begin
                if (is_pad !== 1'b1) begin
                    $display("[FAIL] idx=%0d: is_pad=0 (exp=1)", check_idx);
                    fail_cnt++;
                end else pass_cnt++;
            end else begin
                // fmap_addr 검증
                if (int'(fmap_addr) !== exp_fmap[check_idx]) begin
                    $display("[FAIL] idx=%0d: fmap=%0d exp=%0d",
                             check_idx, fmap_addr, exp_fmap[check_idx]);
                    fail_cnt++;
                end else pass_cnt++;
                // weight_addr 검증
                if (int'(weight_addr) !== exp_weight[check_idx]) begin
                    $display("[FAIL] idx=%0d: weight=%0d exp=%0d",
                             check_idx, weight_addr, exp_weight[check_idx]);
                    fail_cnt++;
                end
            end
            check_idx++;
        end
    end

    // -------------------------------------------------------------------------
    // 총 사이클 카운터
    // -------------------------------------------------------------------------
    int cyc_cnt = 0;
    always @(posedge clk)
        if (fmap_addr_valid) cyc_cnt++;

    // -------------------------------------------------------------------------
    // 테스트 시나리오
    // -------------------------------------------------------------------------
    initial begin
        $display("=== FSM Address Generator Testbench ===");
        $display("총 예상 사이클: %0d", TOTAL_CYC);

        // 리셋
        rst = 1; start = 0; pause = 0;
        repeat(4) @(posedge clk);
        rst = 0; @(posedge clk);

        // ---- 시나리오 1: 정상 시작 ----
        $display("\n[SIM] 시나리오 1: 정상 시작");
        @(posedge clk); start = 1;
        @(posedge clk); start = 0;

        // ---- 시나리오 2: t=100클럭에서 pause 인가 ----
        repeat(100) @(posedge clk);
        $display("[SIM] 시나리오 2: pause 인가 (t=100)");
        pause = 1;
        repeat(50) @(posedge clk);  // 50클럭 정지

        // ---- 시나리오 3: resume ----
        $display("[SIM] 시나리오 3: pause 해제 (resume)");
        pause = 0;

        // done 대기
        wait(done);
        repeat(5) @(posedge clk);

        // ---- 결과 출력 ----
        $display("\n=== 테스트 결과 ===");
        $display("총 유효 사이클: %0d (예상: %0d) %s",
                 cyc_cnt, TOTAL_CYC,
                 (cyc_cnt == TOTAL_CYC) ? "PASS" : "FAIL");
        $display("주소 비교: PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("ALL %0d ADDRESS CHECKS PASSED", pass_cnt);
        else
            $display("%0d CHECKS FAILED", fail_cnt);
        $finish;
    end

    // 타임아웃
    initial begin
        #(TOTAL_CYC * 20 * CLK_PERIOD + 10000);
        $display("[TIMEOUT] done 신호 미발생");
        $finish;
    end

endmodule
