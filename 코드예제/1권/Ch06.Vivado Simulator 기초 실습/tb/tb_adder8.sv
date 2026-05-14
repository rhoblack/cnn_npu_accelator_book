// tb_adder8.sv
// adder8 모듈 Self-Checking Testbench — Ch06 실습 6-C
// 자동 오류 검출: 예상값 != 실제값이면 $error로 실패 보고
//
// 실행 방법:
//   1. Simulation Sources에 이 파일 추가
//   2. tb_adder8를 Simulation Top으로 설정
//   3. Run Behavioral Simulation → Run All
//
// 예상 출력:
//   [TEST 1] 0+0+0: sum=0 cout=0  PASS
//   [TEST 2] 127+1+0: sum=128 cout=0  PASS
//   [TEST 3] 255+1+0: sum=0 cout=1  PASS (오버플로)
//   [TEST 4] 200+100+1: sum=45 cout=1  PASS (오버플로)
//   PASS: 모든 테스트 성공 (4/4)

`timescale 1ns / 1ps

module tb_adder8;

    // -- DUT 신호 ---------------------------------------------------------------
    logic [7:0] a, b, sum;
    logic       cin, cout;

    // 실패 카운터
    integer fail_cnt = 0;
    integer test_cnt = 0;

    // -- DUT 인스턴스화 ---------------------------------------------------------
    adder8 uut (
        .a   (a),
        .b   (b),
        .cin (cin),
        .sum (sum),
        .cout(cout)
    );

    // -- 자동 검증 task ---------------------------------------------------------
    task automatic check_result;
        input [7:0]  exp_sum;
        input        exp_cout;
        input string test_name;
        begin
            test_cnt = test_cnt + 1;
            #5;  // 조합 회로 정착 대기
            if (sum !== exp_sum || cout !== exp_cout) begin
                $error("[%s] 실패: 기대(sum=%0d, cout=%b) vs 실제(sum=%0d, cout=%b)",
                       test_name, exp_sum, exp_cout, sum, cout);
                fail_cnt = fail_cnt + 1;
            end else begin
                $display("[%s] %0d+%0d+%b: sum=%0d cout=%b  PASS",
                         test_name, a, b, cin, sum, cout);
            end
        end
    endtask

    // -- 테스트 시퀀스 ----------------------------------------------------------
    initial begin
        $display("=== adder8 Self-Checking Testbench 시작 ===");

        // TEST 1: 0 + 0 + 0 = 0 (cout=0)
        a = 8'd0;   b = 8'd0;   cin = 1'b0;
        check_result(8'd0, 1'b0, "TEST 1");

        // TEST 2: 127 + 1 + 0 = 128 (cout=0, 오버플로 없음)
        a = 8'd127; b = 8'd1;   cin = 1'b0;
        check_result(8'd128, 1'b0, "TEST 2");

        // TEST 3: 255 + 1 + 0 = 256 → sum=0, cout=1 (오버플로)
        a = 8'd255; b = 8'd1;   cin = 1'b0;
        check_result(8'd0, 1'b1, "TEST 3");

        // TEST 4: 200 + 100 + 1 = 301 → sum=45, cout=1 (오버플로)
        a = 8'd200; b = 8'd100; cin = 1'b1;
        check_result(8'd45, 1'b1, "TEST 4");

        // TEST 5: 최대값 테스트 255 + 255 + 1 = 511 → sum=255, cout=1
        a = 8'd255; b = 8'd255; cin = 1'b1;
        check_result(8'd255, 1'b1, "TEST 5");

        // TEST 6: cin만 1인 경우 0 + 0 + 1 = 1
        a = 8'd0;   b = 8'd0;   cin = 1'b1;
        check_result(8'd1, 1'b0, "TEST 6");

        // -- 최종 결과 출력 ---------------------------------------------------
        $display("");
        if (fail_cnt == 0)
            $display("PASS: 모든 테스트 성공 (%0d/%0d)", test_cnt, test_cnt);
        else
            $error("FAIL: %0d개 테스트 실패 (%0d/%0d 성공)",
                   fail_cnt, test_cnt - fail_cnt, test_cnt);

        $finish;
    end

endmodule
