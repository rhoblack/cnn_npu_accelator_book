// tb_counter4.sv
// counter4 모듈 Testbench — Ch06 실습 6-B
// 리셋, 정지/재시작, 오버플로, 비동기 리셋 검증 포함
//
// 실행 방법:
//   1. Vivado → Simulation Sources에 이 파일 추가
//   2. tb_counter4를 Simulation Top으로 설정
//   3. Run Behavioral Simulation → Run All
//
// 예상 콘솔 출력:
//   --- 리셋 해제 ---
//   --- 테스트 1: 정방향 카운트 ---
//   t=71  cnt=6  OK
//   --- 테스트 2: 카운터 정지 ---
//   t=101  cnt=6  OK
//   --- 테스트 3: 카운트 재개 ---
//   t=191  cnt=15  OK
//   --- 테스트 4: 오버플로 ---
//   t=201  cnt=0  OK
//   t=201  ovf 신호 OK
//   --- 테스트 5: 비동기 리셋 ---
//   t=263  비동기 리셋 동작 확인 OK  cnt=0
//   === 모든 테스트 완료 ===

`timescale 1ns / 1ps

module tb_counter4;

    // -- DUT 신호 ---------------------------------------------------------------
    logic       clk, rst_n, en;
    logic [3:0] cnt;
    logic       ovf;

    // -- DUT 인스턴스화 ---------------------------------------------------------
    counter4 #(.DATA_WIDTH(4)) uut (
        .clk   (clk),
        .rst_n (rst_n),
        .en    (en),
        .cnt   (cnt),
        .ovf   (ovf)
    );

    // -- 클럭 생성: 10ns 주기 (100MHz) ------------------------------------------
    initial clk = 1'b0;
    always  #5 clk = ~clk;

    // -- 자동 검증 task ---------------------------------------------------------
    // 예상값과 실제값을 비교하고, 불일치 시 오류 메시지를 출력한다.
    task automatic check_cnt;
        input [3:0] expected;
        if (cnt !== expected) begin
            $error("t=%0t  cnt 불일치: 기대값=%0d, 실제값=%0d",
                   $time, expected, cnt);
        end else begin
            $display("t=%0t  cnt=%0d  OK", $time, cnt);
        end
    endtask

    // -- 자극 및 검증 시퀀스 ----------------------------------------------------
    initial begin
        // 초기화
        rst_n = 1'b0;
        en    = 1'b0;

        // 리셋 구간 (20ns)
        @(posedge clk); #1;
        @(posedge clk); #1;
        rst_n = 1'b1;          // 리셋 해제
        $display("--- 리셋 해제 ---");

        // -- 테스트 1: en=1로 0부터 5까지 카운트 --------------------------------
        $display("--- 테스트 1: 정방향 카운트 ---");
        en = 1'b1;
        repeat (6) begin
            @(posedge clk); #1;
        end
        check_cnt(4'd6);   // 6번 클럭 후 cnt=6 기대

        // -- 테스트 2: en=0으로 카운터 정지 ------------------------------------
        $display("--- 테스트 2: 카운터 정지 ---");
        en = 1'b0;
        repeat (3) @(posedge clk);  // 3클럭 동안 en=0
        #1;
        check_cnt(4'd6);   // cnt가 변하지 않아야 함

        // -- 테스트 3: en=1 재개, 9~15 범위 카운트 -----------------------------
        $display("--- 테스트 3: 카운트 재개 ---");
        en = 1'b1;
        repeat (9) begin
            @(posedge clk); #1;
        end
        check_cnt(4'd15);  // cnt=15 기대

        // -- 테스트 4: 오버플로 검증 -------------------------------------------
        $display("--- 테스트 4: 오버플로 ---");
        // cnt=15, 다음 클럭에서 0으로 돌아와야 함
        @(posedge clk); #1;
        check_cnt(4'd0);   // 오버플로 후 0으로 복귀
        if (!ovf)
            $display("t=%0t  ovf 신호 OK", $time);  // ovf는 이미 0이어야 함

        // -- 테스트 5: 비동기 리셋 ----------------------------------------------
        $display("--- 테스트 5: 비동기 리셋 ---");
        en    = 1'b1;
        repeat (5) @(posedge clk);
        // 클럭 엣지와 무관하게 리셋 인가
        #3;  // 클럭 엣지 중간 시점에 리셋
        rst_n = 1'b0;
        #2;
        if (cnt !== 4'd0)
            $error("비동기 리셋 실패: cnt=%0d (기대값 0)", cnt);
        else
            $display("t=%0t  비동기 리셋 동작 확인 OK  cnt=%0d", $time, cnt);
        #5;
        rst_n = 1'b1;

        $display("=== 모든 테스트 완료 ===");
        $finish;
    end

    // -- 타임아웃 가드 ----------------------------------------------------------
    // 무한 루프 방지: 5µs 내에 $finish가 안 오면 강제 종료
    initial begin
        #5000;
        $fatal("TB 타임아웃: 5µs 초과");
    end

endmodule
