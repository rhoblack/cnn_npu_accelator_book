// =============================================================================
// tb_generate_mac_array.sv
// 9-MAC Array Testbench
// 2권 Chapter 14 — 재사용 가능한 RTL 설계 스타일
// =============================================================================

`timescale 1ns/1ps

module tb_generate_mac_array;

    localparam int DATA_WIDTH = 8;
    localparam int KERNEL_SQ  = 9;
    localparam int MUL_WIDTH  = DATA_WIDTH * 2;
    localparam int ACC_WIDTH  = MUL_WIDTH + $clog2(KERNEL_SQ) + 1;
    localparam int CLK_PERIOD = 10;

    logic                                clk, rst, valid_in;
    logic signed [DATA_WIDTH-1:0]        window  [0:KERNEL_SQ-1];
    logic signed [DATA_WIDTH-1:0]        weights [0:KERNEL_SQ-1];
    logic signed [ACC_WIDTH-1:0]         psum_out;
    logic                                valid_out;

    generate_mac_array #(
        .DATA_WIDTH(DATA_WIDTH),
        .KERNEL_SQ (KERNEL_SQ)
    ) DUT (.*);

    initial clk = 0;
    always #(CLK_PERIOD/2) clk = ~clk;

    int error_cnt = 0;

    task automatic cw(input int n=1); repeat(n) @(posedge clk); #1; endtask

    // 기대값 계산 (Python으로 사전 계산 가능)
    function automatic logic signed [ACC_WIDTH-1:0] expected_psum(
        input logic signed [DATA_WIDTH-1:0] w [0:KERNEL_SQ-1],
        input logic signed [DATA_WIDTH-1:0] k [0:KERNEL_SQ-1]
    );
        logic signed [ACC_WIDTH-1:0] s;
        s = '0;
        for (int i = 0; i < KERNEL_SQ; i++)
            s = s + (w[i] * k[i]);
        return s;
    endfunction

    initial begin
        $display("=== Ch14 MAC Array Testbench ===");
        rst = 1; valid_in = 0;
        for (int i = 0; i < KERNEL_SQ; i++) begin
            window[i]  = '0;
            weights[i] = '0;
        end
        cw(3); rst = 0;

        // 테스트 1: 모든 입력 = 1, 가중치 = 1 → 기대값 = 9
        $display("--- Test 1: 입력=1, 가중치=1, 기대값=9 ---");
        for (int i = 0; i < KERNEL_SQ; i++) begin
            window[i]  = 8'sh01;
            weights[i] = 8'sh01;
        end
        valid_in = 1; cw(2);
        if (psum_out !== ACC_WIDTH'(signed'(9)))
            $display("[FAIL] Test1: expected 9, got %0d", psum_out);
        else
            $display("[PASS] Test1: psum_out = %0d (기대: 9)", psum_out);

        // 테스트 2: 서로 다른 값
        $display("--- Test 2: 혼합 값 ---");
        for (int i = 0; i < KERNEL_SQ; i++) begin
            window[i]  = signed'(8'(i + 1));  // 1,2,...,9
            weights[i] = 8'sh02;               // 모두 2
        end
        cw(2);
        // 기대값: (1+2+...+9)*2 = 45*2 = 90
        if (psum_out !== ACC_WIDTH'(signed'(90)))
            $display("[FAIL] Test2: expected 90, got %0d", psum_out);
        else
            $display("[PASS] Test2: psum_out = %0d (기대: 90)", psum_out);

        // 테스트 3: 음수 가중치
        $display("--- Test 3: 음수 가중치 ---");
        for (int i = 0; i < KERNEL_SQ; i++) begin
            window[i]  = 8'sh01;
            weights[i] = 8'shFF; // -1
        end
        cw(2);
        // 기대값: 1 * (-1) * 9 = -9
        if (psum_out !== ACC_WIDTH'(signed'(-9)))
            $display("[FAIL] Test3: expected -9, got %0d", psum_out);
        else
            $display("[PASS] Test3: psum_out = %0d (기대: -9)", psum_out);

        valid_in = 0; cw(2);
        $display("=== 완료: error_cnt=%0d ===", error_cnt);
        $finish;
    end

    initial begin #5000; $display("[TIMEOUT]"); $finish; end

endmodule
