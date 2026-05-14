// =============================================================================
// tb_layer_controller_enum.sv
// Layer Controller FSM Testbench
// 2권 Chapter 12 — SystemVerilog RTL 핵심 문법
// =============================================================================

`timescale 1ns/1ps

module tb_layer_controller_enum;

    localparam int CLK_PERIOD = 10;

    logic clk, rst, start;
    logic load_weight_done, load_input_done, compute_done, store_done;
    logic load_weight_en, load_input_en, compute_en, store_en;
    logic busy, done;
    logic [2:0] state_dbg;

    layer_controller_enum DUT (.*);

    initial clk = 0;
    always #(CLK_PERIOD/2) clk = ~clk;

    int error_cnt = 0;

    task automatic clk_wait(input int n = 1);
        repeat(n) @(posedge clk); #1;
    endtask

    task automatic check_signal(input logic sig, input logic exp, input string name);
        if (sig !== exp) begin
            $error("[FAIL] %s: expected %0b, got %0b at t=%0t", name, exp, sig, $realtime);
            error_cnt++;
        end else
            $display("[PASS] %s = %0b", name, sig);
    endtask

    initial begin
        $display("=== Ch12 Layer Controller FSM Testbench ===");
        rst = 1; start = 0;
        load_weight_done = 0; load_input_done = 0;
        compute_done = 0;     store_done = 0;

        clk_wait(3);
        check_signal(busy, 0, "IDLE: busy==0");
        check_signal(done, 0, "IDLE: done==0");

        // start 펄스
        rst = 0; clk_wait(1);
        start = 1; clk_wait(1); start = 0;
        clk_wait(1);
        check_signal(load_weight_en, 1, "LOAD_WEIGHT: load_weight_en==1");
        check_signal(busy, 1, "LOAD_WEIGHT: busy==1");

        // 가중치 로드 완료
        load_weight_done = 1; clk_wait(1); load_weight_done = 0;
        clk_wait(1);
        check_signal(load_input_en, 1, "LOAD_INPUT: load_input_en==1");

        // 입력 로드 완료
        load_input_done = 1; clk_wait(1); load_input_done = 0;
        clk_wait(1);
        check_signal(compute_en, 1, "COMPUTE: compute_en==1");

        // 연산 완료
        compute_done = 1; clk_wait(1); compute_done = 0;
        clk_wait(1);
        check_signal(store_en, 1, "STORE_OUTPUT: store_en==1");

        // 저장 완료
        store_done = 1; clk_wait(1); store_done = 0;
        clk_wait(1);
        check_signal(done, 1, "DONE_STATE: done==1");

        // DONE 후 IDLE 복귀
        clk_wait(1);
        check_signal(busy, 0, "After DONE: busy==0");
        check_signal(done, 0, "After DONE: done==0");

        clk_wait(2);
        $display("=== 완료: %0s ===", error_cnt == 0 ? "PASS" : $sformatf("FAIL (%0d errors)", error_cnt));
        $finish;
    end

    initial begin #5000; $display("[TIMEOUT]"); $finish; end

endmodule
