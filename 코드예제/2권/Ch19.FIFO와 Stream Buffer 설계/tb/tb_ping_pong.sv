// =============================================================================
// tb_ping_pong.sv
// Ping-Pong Buffer Testbench — bank_sel 전환 및 연속 Write/Read 검증
//
// 저장 경로: 코드예제\2권\Ch19.FIFO와 Stream Buffer 설계\tb\tb_ping_pong.sv
// 교재: 2권 Chapter 19. FIFO와 Stream Buffer 설계 (19.3b절)
//
// 검증 항목:
//   TC1: 첫 번째 라인 Write → Read 데이터 일치
//   TC2: bank_sel 전환 후 두 번째 라인 Write/Read 동시 진행
//   TC3: 연속 3라인 — 각 라인 데이터 무결성
// =============================================================================

`timescale 1ns/1ps

module tb_ping_pong;

    localparam int DATA_W = 8;
    localparam int LINE_W = 28;    // MNIST 한 행
    localparam real CLK_T = 10.0;

    // DUT 신호
    logic                          clk, rst;
    logic [DATA_W-1:0]             wr_data;
    logic                          wr_en;
    logic                          wr_ready, wr_done;
    logic [$clog2(LINE_W)-1:0]     rd_addr;
    logic [DATA_W-1:0]             rd_data;
    logic                          rd_valid;

    ping_pong_buffer #(
        .DATA_W(DATA_W),
        .LINE_W(LINE_W)
    ) u_dut (.*);

    initial clk = 0;
    always #(CLK_T / 2) clk = ~clk;

    // 검증 배열
    logic [DATA_W-1:0] ref_line [0:2][0:LINE_W-1];
    int fail_cnt = 0;
    int pass_cnt = 0;

    // 라인 쓰기 태스크
    task write_line(input int line_idx);
        for (int i = 0; i < LINE_W; i++) begin
            @(posedge clk);
            wr_en   = 1'b1;
            wr_data = 8'(line_idx * 28 + i);    // 고유 패턴
            ref_line[line_idx][i] = wr_data;
            while (!wr_ready) @(posedge clk);
        end
        @(posedge clk);
        wr_en = 1'b0;
    endtask

    // 라인 읽기 검증 태스크
    task verify_line(input int line_idx);
        for (int i = 0; i < LINE_W; i++) begin
            @(posedge clk);
            rd_addr = $bits(rd_addr)'(i);
            @(posedge clk);
            if (rd_data === ref_line[line_idx][i]) begin
                pass_cnt++;
            end else begin
                $display("[FAIL] Line%0d[%0d]: got=%0d, exp=%0d",
                         line_idx, i, rd_data, ref_line[line_idx][i]);
                fail_cnt++;
            end
        end
    endtask

    initial begin
        $display("===== Ping-Pong Buffer Testbench =====");
        $display("DATA_W=%0d, LINE_W=%0d", DATA_W, LINE_W);

        rst     = 1'b1;
        wr_en   = 1'b0;
        wr_data = '0;
        rd_addr = '0;
        repeat(4) @(posedge clk);
        rst = 1'b0;
        repeat(2) @(posedge clk);

        // TC1: 라인 0 쓰기 → 완료 후 읽기 검증
        $display("[TC1] 라인 0 Write...");
        write_line(0);
        wait(wr_done);
        @(posedge clk);
        $display("[TC1] 라인 0 Read 검증...");
        verify_line(0);

        // TC2: 라인 1 쓰기 (Bank 전환), 동시에 라인 0 Read 가능
        $display("[TC2] 라인 1 Write + 라인 0 Read 동시...");
        fork
            write_line(1);
            verify_line(0);
        join
        @(posedge clk);

        // TC3: 라인 2 연속
        $display("[TC3] 라인 2 Write 연속...");
        write_line(2);
        wait(wr_done);
        @(posedge clk);
        verify_line(1);   // 이전 라인 검증

        // 결과
        $display("--------------------------------------");
        $display("PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("ALL %0d TESTS PASSED", pass_cnt);
        else
            $display("FAILED");
        $finish;
    end

    initial begin #500_000; $display("[TIMEOUT]"); $finish; end

endmodule
