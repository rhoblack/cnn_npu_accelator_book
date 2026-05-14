// truncation_vs_rounding.sv
// CNN NPU 가속기 교재 — 2권 Ch10. Accumulator Bit Width 계산
//
// Truncation과 Round-half-up을 각각 구현하고 출력 차이를 비교하는 모듈
// 교육 목적: 두 방식의 차이를 RTL 수준에서 이해한다.
//
// 포트:
//   clk, rst     : 클럭, 리셋
//   acc_i        : INT32 Accumulator 입력
//   valid_i      : 입력 유효
//   trunc_o      : Truncation 결과 (INT8)
//   round_o      : Round-half-up 결과 (INT8)
//   sat_flag_o   : 포화 발생 플래그 (1=포화)

`timescale 1ns/1ps

module truncation_vs_rounding #(
    parameter int SHIFT   = 14,    // Re-quantization shift (MNIST 기준)
    parameter int ACC_W   = 32,    // Accumulator 비트폭
    parameter int OUT_W   = 8      // 출력 비트폭 (INT8)
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic signed [ACC_W-1:0] acc_i,
    input  logic                    valid_i,
    output logic signed [OUT_W-1:0] trunc_o,     // Truncation 결과
    output logic signed [OUT_W-1:0] round_o,     // Round-half-up 결과
    output logic                    trunc_sat_o, // Truncation 포화 플래그
    output logic                    round_sat_o  // Round-half-up 포화 플래그
);

    // ─────────────────────────────────────────────
    // 로컬 파라미터
    // ─────────────────────────────────────────────
    localparam int OUT_MAX =  (1 << (OUT_W-1)) - 1;  //  127
    localparam int OUT_MIN = -(1 << (OUT_W-1));       // -128

    // ─────────────────────────────────────────────
    // Truncation 경로
    // ─────────────────────────────────────────────
    // 단순 산술 오른쪽 시프트 (>>> 연산자)
    // acc_i[SHIFT-1] = 1이면 반올림 없이 버림

    logic signed [ACC_W-1:0] trunc_shifted;
    assign trunc_shifted = acc_i >>> SHIFT;

    logic trunc_sat;
    logic signed [OUT_W-1:0] trunc_result;

    always_comb begin
        if (trunc_shifted > OUT_MAX) begin
            trunc_result = OUT_W'(OUT_MAX);
            trunc_sat    = 1'b1;
        end else if (trunc_shifted < OUT_MIN) begin
            trunc_result = OUT_W'(OUT_MIN);
            trunc_sat    = 1'b1;
        end else begin
            trunc_result = trunc_shifted[OUT_W-1:0];
            trunc_sat    = 1'b0;
        end
    end

    // ─────────────────────────────────────────────
    // Round-half-up 경로
    // ─────────────────────────────────────────────
    // (acc + 2^(SHIFT-1)) >>> SHIFT
    // +1비트 확장으로 반올림 덧셈 오버플로 방지

    logic signed [ACC_W:0]   acc_ext;       // 1비트 부호 확장
    logic signed [ACC_W:0]   acc_rounded;   // 반올림 덧셈 결과
    logic signed [ACC_W:0]   round_shifted;

    assign acc_ext     = {acc_i[ACC_W-1], acc_i};          // 부호 확장
    assign acc_rounded = acc_ext + (ACC_W+1)'(1 << (SHIFT-1));
    assign round_shifted = acc_rounded >>> SHIFT;

    logic round_sat;
    logic signed [OUT_W-1:0] round_result;

    always_comb begin
        if (round_shifted > OUT_MAX) begin
            round_result = OUT_W'(OUT_MAX);
            round_sat    = 1'b1;
        end else if (round_shifted < OUT_MIN) begin
            round_result = OUT_W'(OUT_MIN);
            round_sat    = 1'b1;
        end else begin
            round_result = round_shifted[OUT_W-1:0];
            round_sat    = 1'b0;
        end
    end

    // ─────────────────────────────────────────────
    // 출력 레지스터
    // ─────────────────────────────────────────────
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            trunc_o     <= '0;
            round_o     <= '0;
            trunc_sat_o <= 1'b0;
            round_sat_o <= 1'b0;
        end else if (valid_i) begin
            trunc_o     <= trunc_result;
            round_o     <= round_result;
            trunc_sat_o <= trunc_sat;
            round_sat_o <= round_sat;
        end
    end

endmodule


// ─────────────────────────────────────────────────────────────────────────────
// Testbench
// ─────────────────────────────────────────────────────────────────────────────
// 실행: xvlog truncation_vs_rounding.sv && xelab tb_truncation_vs_rounding && xsim ...
// 또는 ModelSim: vlog truncation_vs_rounding.sv && vsim tb_truncation_vs_rounding

module tb_truncation_vs_rounding;

    localparam int SHIFT  = 14;
    localparam int ACC_W  = 32;
    localparam int OUT_W  = 8;

    logic                    clk = 0;
    logic                    rst;
    logic signed [ACC_W-1:0] acc_i;
    logic                    valid_i;
    logic signed [OUT_W-1:0] trunc_o, round_o;
    logic                    trunc_sat_o, round_sat_o;

    truncation_vs_rounding #(.SHIFT(SHIFT), .ACC_W(ACC_W), .OUT_W(OUT_W)) dut (.*);

    always #5 clk = ~clk;  // 100MHz

    // 테스트 벡터: (acc, 설명)
    // Round-half-up이 Truncation보다 1 더 큰 경우에 주목
    int test_vectors[12] = '{
        8191,     //  0.4999: T=0, R=1
        8192,     //  0.5000: T=0, R=1
        8193,     //  0.5001: T=0, R=1
        16384,    //  1.0000: T=1, R=1
        24575,    //  1.4999: T=1, R=1
        24576,    //  1.5000: T=1, R=2
        0,        //  0.0000: T=0, R=0
        -8192,    // -0.5000: T=-1, R=0 (Round-half-up 비대칭!)
        -8193,    // -0.5001: T=-1, R=-1
        147456,   //  9.0000: T=9, R=9 (3×3 최악 누산)
        2113536,  //  128.xx: T=128 → SAT=127, R=129 → SAT=127
        -2097152  // -128.00: T=-128, R=-128
    };

    string descriptions[12] = '{
        " 8191 (0.4999): T≠R 예상",
        " 8192 (0.5000): T≠R 예상",
        " 8193 (0.5001): T≠R 예상",
        "16384 (1.0000): T=R=1",
        "24575 (1.4999): T=R=1",
        "24576 (1.5000): T=1,R=2 예상",
        "    0 (0.0000): T=R=0",
        "-8192 (-0.500): T=-1,R=0 (비대칭)",
        "-8193 (-0.500): T=R=-1",
        "147456 (9.00) : T=R=9",
        "2113536 (128+): 포화 예상",
        "-2097152(-128): 포화 예상"
    };

    task apply_and_check(input int acc_val, input string desc);
        acc_i   = acc_val;
        valid_i = 1;
        @(posedge clk); #1;
        valid_i = 0;
        @(posedge clk); #1;
        $display("  ACC=%10d  T=%4d (sat=%b)  R=%4d (sat=%b)  | %s",
                 acc_val, $signed(trunc_o), trunc_sat_o,
                 $signed(round_o), round_sat_o, desc);
    endtask

    initial begin
        rst = 1; valid_i = 0; acc_i = 0;
        repeat(3) @(posedge clk);
        rst = 0;
        @(posedge clk);

        $display("\n[TB] Truncation vs Round-half-up 비교 (SHIFT=%0d)", SHIFT);
        $display("  %10s  %8s  %14s  | 설명", "ACC", "Truncation", "Round-half-up");
        $display("  " + {60{"-"}});

        for (int i = 0; i < 12; i++) begin
            apply_and_check(test_vectors[i], descriptions[i]);
        end

        $display("\n[TB] 완료");
        $finish;
    end

endmodule
