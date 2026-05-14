// =============================================================================
// tb_layer_controller_full.sv
// Layer Controller FSM Testbench — 정상 흐름 + Timeout 오류 검증
// 2권 Chapter 13 — FSM과 Controller 설계
// =============================================================================

`timescale 1ns/1ps

module tb_layer_controller_full;

    localparam int CLK_PERIOD    = 10;  // 10 ns
    localparam int TIMEOUT_CLK   = 20;  // 짧은 타임아웃 (테스트용)
    localparam int KERNEL_SQ     = 9;

    // -------------------------------------------------------------------------
    // DUT 포트
    // -------------------------------------------------------------------------
    logic clk, rst, start, sw_reset;
    logic load_weight_done, load_input_done, store_done;
    logic load_weight_en, load_input_en, compute_en, store_en;
    logic busy, done, error_flag;
    logic [3:0] error_code;
    logic [2:0] state_dbg;

    // -------------------------------------------------------------------------
    // DUT 인스턴스화
    // -------------------------------------------------------------------------
    layer_controller_full #(
        .TIMEOUT_CLOCKS(TIMEOUT_CLK),
        .KERNEL_SQ     (KERNEL_SQ),
        .WEIGHT_NUM    (KERNEL_SQ)
    ) DUT (
        .clk             (clk),
        .rst             (rst),
        .start           (start),
        .sw_reset        (sw_reset),
        .load_weight_done(load_weight_done),
        .load_input_done (load_input_done),
        .store_done      (store_done),
        .load_weight_en  (load_weight_en),
        .load_input_en   (load_input_en),
        .compute_en      (compute_en),
        .store_en        (store_en),
        .busy            (busy),
        .done            (done),
        .error_flag      (error_flag),
        .error_code      (error_code),
        .state_dbg       (state_dbg)
    );

    // -------------------------------------------------------------------------
    // 클럭 및 공통
    // -------------------------------------------------------------------------
    initial clk = 0;
    always #(CLK_PERIOD/2) clk = ~clk;

    int error_cnt = 0;

    task automatic cw(input int n=1);
        repeat(n) @(posedge clk); #1;
    endtask

    task automatic chk(input logic sig, input logic exp, input string msg);
        if (sig !== exp) begin
            $error("[FAIL] %s: exp=%0b got=%0b t=%0t", msg, exp, sig, $realtime);
            error_cnt++;
        end else
            $display("[PASS] %s", msg);
    endtask

    // -------------------------------------------------------------------------
    // 테스트 시퀀스
    // -------------------------------------------------------------------------
    initial begin
        $display("=== Ch13 Layer Controller Full Testbench ===");

        rst=1; start=0; sw_reset=0;
        load_weight_done=0; load_input_done=0; store_done=0;
        cw(3);
        rst = 0; cw(1);
        chk(busy, 0, "IDLE: busy==0");

        // -----------------------------------------------
        // 테스트 1: 정상 흐름
        // -----------------------------------------------
        $display("--- Test 1: 정상 흐름 ---");
        start = 1; cw(1); start = 0;
        cw(1);
        chk(load_weight_en, 1, "LOAD_WEIGHT: load_weight_en==1");
        chk(busy, 1, "LOAD_WEIGHT: busy==1");

        load_weight_done = 1; cw(1); load_weight_done = 0;
        cw(1);
        chk(load_input_en, 1, "LOAD_INPUT: load_input_en==1");

        load_input_done = 1; cw(1); load_input_done = 0;
        cw(1);
        chk(compute_en, 1, "COMPUTE: compute_en==1");

        // KERNEL_SQ 클럭 대기 (카운터가 자동으로 compute_done 생성)
        cw(KERNEL_SQ + 2);
        chk(store_en, 1, "STORE_OUTPUT: store_en==1");

        store_done = 1; cw(1); store_done = 0;
        cw(1);
        chk(done, 1, "DONE: done==1");
        cw(1);
        chk(busy, 0, "After DONE: busy==0");

        // -----------------------------------------------
        // 테스트 2: Timeout → ERROR 전이
        // -----------------------------------------------
        $display("--- Test 2: Timeout → ERROR ---");
        start = 1; cw(1); start = 0;
        cw(1);
        chk(load_weight_en, 1, "Timeout test: LOAD_WEIGHT 진입");

        // load_weight_done을 주지 않고 타임아웃 대기
        cw(TIMEOUT_CLK + 5);
        chk(error_flag, 1, "Timeout: error_flag==1");
        chk(busy, 0, "Timeout: busy==0 in ERROR");
        if (error_code != 4'h1)
            $display("[WARN] error_code expected 1, got %0h", error_code);
        else
            $display("[PASS] error_code == ERR_TIMEOUT_WEIGHT");

        // sw_reset으로 복구
        sw_reset = 1; cw(1); sw_reset = 0;
        cw(1);
        chk(busy, 0, "After sw_reset: IDLE, busy==0");
        chk(error_flag, 0, "After sw_reset: error_flag==0");

        // -----------------------------------------------
        // 최종 결과
        // -----------------------------------------------
        cw(2);
        $display("=== 완료: %0s ===",
            error_cnt == 0 ? "PASS" : $sformatf("FAIL (%0d errors)", error_cnt));
        $finish;
    end

    initial begin #50000; $display("[TIMEOUT]"); $finish; end

endmodule
