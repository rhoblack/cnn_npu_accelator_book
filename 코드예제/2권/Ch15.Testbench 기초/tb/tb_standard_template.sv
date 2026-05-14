// =============================================================================
// tb_standard_template.sv
// 표준 CNN NPU Testbench 템플릿
// 2권 Chapter 15 — Testbench 기초
// =============================================================================
// 사용법: 이 파일을 복사하고 <MODULE_NAME>을 실제 모듈명으로 교체하라.
// =============================================================================

`timescale 1ns/1ps

module tb_standard_template;

    // =========================================================================
    // 1. 파라미터 및 상수
    // =========================================================================
    localparam int CLK_PERIOD = 10;       // 10 ns = 100 MHz
    localparam int TIMEOUT_NS = 100_000;  // 100 us 타임아웃

    // =========================================================================
    // 2. DUT 포트 신호 선언 (실제 모듈에 맞게 수정)
    // =========================================================================
    logic        clk;
    logic        rst;
    // 입력 신호 예시:
    logic signed [7:0]  data_in;
    logic               valid_in;
    // 출력 신호 예시:
    logic signed [15:0] result_out;
    logic               valid_out;

    // =========================================================================
    // 3. DUT 인스턴스화 (실제 모듈명과 포트로 교체)
    // =========================================================================
    // <MODULE_NAME> #(
    //     .DATA_WIDTH(8)
    // ) DUT (
    //     .clk       (clk),
    //     .rst       (rst),
    //     .data_in   (data_in),
    //     .valid_in  (valid_in),
    //     .result_out(result_out),
    //     .valid_out (valid_out)
    // );

    // =========================================================================
    // 4. 클럭 생성
    // =========================================================================
    initial clk = 1'b0;
    always #(CLK_PERIOD / 2) clk = ~clk;

    // =========================================================================
    // 5. 공통 태스크
    // =========================================================================
    int pass_cnt = 0;
    int fail_cnt = 0;

    // 클럭 대기 (셋업 마진 포함)
    task automatic wait_clk(input int n = 1);
        repeat (n) @(posedge clk);
        #1;
    endtask

    // 리셋
    task automatic do_reset();
        rst      = 1'b1;
        valid_in = 1'b0;
        data_in  = '0;
        wait_clk(3);
        rst = 1'b0;
        wait_clk(1);
    endtask

    // 정확히 일치하는지 검사
    task automatic check_exact(
        input logic signed [31:0] actual,
        input logic signed [31:0] expected,
        input string              msg
    );
        if (actual !== expected) begin
            $error("[FAIL] %s: expected=%0d, got=%0d", msg, expected, actual);
            fail_cnt++;
        end else begin
            $display("[PASS] %s: %0d", msg, actual);
            pass_cnt++;
        end
    endtask

    // ±1 LSB 허용 검사 (Fixed-point 반올림 오차 허용)
    task automatic check_within_1lsb(
        input logic signed [31:0] actual,
        input logic signed [31:0] expected,
        input string              msg
    );
        int diff;
        diff = int'(actual) - int'(expected);
        if (diff < -1 || diff > 1) begin
            $error("[FAIL] %s: expected=%0d, got=%0d (diff=%0d)",
                   msg, expected, actual, diff);
            fail_cnt++;
        end else begin
            $display("[PASS] %s: %0d (diff=%0d)", msg, actual, diff);
            pass_cnt++;
        end
    endtask

    // =========================================================================
    // 6. File I/O 벡터 (선택 사항)
    // =========================================================================
    // localparam int N_VECTORS = 100;
    // logic signed [7:0]  input_vec  [0:N_VECTORS-1];
    // logic signed [15:0] expect_vec [0:N_VECTORS-1];
    //
    // initial begin
    //     $readmemh("input.mem",    input_vec);
    //     $readmemh("expected.mem", expect_vec);
    // end

    // =========================================================================
    // 7. 메인 자극 시퀀스
    // =========================================================================
    initial begin
        $display("=== tb_standard_template 시작 ===");

        do_reset();

        // 테스트 케이스 1
        wait_clk(1);
        data_in  = 8'sh05;
        valid_in = 1'b1;
        wait_clk(1);
        valid_in = 1'b0;
        wait_clk(2); // 파이프라인 결과 대기
        // check_exact($signed(result_out), 16'sh0019, "Test1: 5*5=25"); // 예시

        // 테스트 케이스 2 — 추가
        // ...

        wait_clk(5);
        $display("=== 시뮬레이션 완료 ===");
        $finish;
    end

    // =========================================================================
    // 8. 최종 요약 출력
    // =========================================================================
    final begin
        $display("==========================================");
        $display("  PASS: %0d, FAIL: %0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("  [결과] PASS");
        else begin
            $display("  [결과] FAIL");
            $fatal(1, "검증 실패: %0d 오류", fail_cnt);
        end
        $display("==========================================");
    end

    // 타임아웃
    initial begin
        #TIMEOUT_NS;
        $fatal(2, "[TIMEOUT] %0d ns 초과", TIMEOUT_NS);
    end

endmodule
