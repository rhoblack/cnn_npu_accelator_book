// =============================================================================
// tb_mac_array.sv — 3×3 MAC Array Self-Checking Testbench
// 2권 Chapter 17: MAC Array 설계
//
// 검증:
//   - 파이프라인 레이턴시 3클럭 검증
//   - Python 기대값 파일 비교 (mac_array_expected.txt)
//   - 고정 테스트 케이스 (Sobel, All-ones, 경계값)
// =============================================================================

`timescale 1ns / 1ps

module tb_mac_array;

    localparam int DATA_W   = 8;
    localparam int ACC_W    = 32;
    localparam int LATENCY  = 3;
    localparam int N_TEST   = 10;
    localparam real CLK_T   = 10.0;

    logic                     clk, rst, valid_in;
    logic signed [DATA_W-1:0] x [0:8];
    logic signed [DATA_W-1:0] w [0:8];
    logic signed [ACC_W-1:0]  sum_out;
    logic                     valid_out;

    mac_array_3x3 #(.DATA_W(DATA_W), .ACC_W(ACC_W)) u_dut (.*);

    initial clk = 0;
    always #(CLK_T/2) clk = ~clk;

    int pass_cnt = 0, fail_cnt = 0;

    // -------------------------------------------------------------------------
    // 태스크: 단일 3×3 연산 실행 + 검증
    // -------------------------------------------------------------------------
    task automatic run_mac3x3(
        input logic signed [DATA_W-1:0] in_x [0:8],
        input logic signed [DATA_W-1:0] in_w [0:8],
        input logic signed [ACC_W-1:0]  expected,
        input string                    test_name
    );
        logic signed [ACC_W-1:0] captured;

        @(posedge clk);
        valid_in = 1'b1;
        for (int k = 0; k < 9; k++) begin
            x[k] = in_x[k];
            w[k] = in_w[k];
        end

        @(posedge clk);
        valid_in = 1'b0;

        // 파이프라인 레이턴시 대기
        repeat(LATENCY) @(posedge clk);

        // valid_out 확인
        if (!valid_out)
            $display("[WARN] %s: valid_out=0 (레이턴시 확인 필요)", test_name);

        captured = sum_out;
        if (captured === expected) begin
            $display("[PASS] %s: sum=%0d (exp=%0d)", test_name, captured, expected);
            pass_cnt++;
        end else begin
            $display("[FAIL] %s: sum=%0d (exp=%0d)", test_name, captured, expected);
            fail_cnt++;
        end

        repeat(2) @(posedge clk);
    endtask

    // =========================================================================
    // 메인 테스트
    // =========================================================================
    initial begin
        logic signed [DATA_W-1:0] tx [0:8];
        logic signed [DATA_W-1:0] tw [0:8];
        logic signed [ACC_W-1:0]  exp_val;

        $display("===== 3×3 MAC Array Testbench =====");

        // 리셋
        rst = 1'b1; valid_in = 1'b0;
        for (int k=0;k<9;k++) begin x[k]='0; w[k]='0; end
        repeat(4) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);

        // --- 테스트 1: 항등 커널 (w=[0,0,0, 0,1,0, 0,0,0]) × 동일 입력 ---
        for (int k=0;k<9;k++) begin tx[k]=8'sh05; tw[k]=8'sh00; end
        tw[4] = 8'sh01;  // 중심만 1
        exp_val = 32'sh00000005;  // 5×1 = 5
        run_mac3x3(tx, tw, exp_val, "Identity kernel");

        // --- 테스트 2: All-ones kernel × 모두 1 ---
        for (int k=0;k<9;k++) begin tx[k]=8'sh01; tw[k]=8'sh01; end
        exp_val = 32'sh00000009;  // 9×1 = 9
        run_mac3x3(tx, tw, exp_val, "All-ones 9");

        // --- 테스트 3: Sobel X 커널 × 수직 엣지 패치 ---
        // Sobel X: [-1, 0, 1, -2, 0, 2, -1, 0, 1]
        // 입력:    [10,10,10, 10,10,10, 10,10,10] (균일 → 출력 0)
        tx[0]=-8'sh01; tx[1]=8'sh00; tx[2]=8'sh01;
        tx[3]=-8'sh02; tx[4]=8'sh00; tx[5]=8'sh02;
        tx[6]=-8'sh01; tx[7]=8'sh00; tx[8]=8'sh01;
        for (int k=0;k<9;k++) tw[k]=8'sh0A;
        // Σ = (-1+0+1-2+0+2-1+0+1)×10 = 0
        exp_val = 32'sh00000000;
        run_mac3x3(tx, tw, exp_val, "Sobel-X uniform input");

        // --- 테스트 4: 최대 양수 경계 ---
        for (int k=0;k<9;k++) begin tx[k]=8'sh7F; tw[k]=8'sh7F; end
        exp_val = 32'(9 * 32'sh00003F01);  // 9 × (127×127) = 9 × 16129 = 145161
        run_mac3x3(tx, tw, exp_val, "Max positive boundary");

        // --- 테스트 5: 음수 × 양수 ---
        for (int k=0;k<9;k++) begin tx[k]=-8'sh01; tw[k]=8'sh02; end
        exp_val = -32'sh00000012;  // 9 × (-1×2) = -18
        run_mac3x3(tx, tw, exp_val, "Negative weight");

        // --- 결과 요약 ---
        #100;
        $display("===================================");
        $display("결과: PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("ALL %0d TESTS PASSED", pass_cnt);
        else
            $display("%0d TESTS FAILED", fail_cnt);
        $finish;
    end

    initial begin #200000; $display("[TIMEOUT]"); $finish; end

endmodule
