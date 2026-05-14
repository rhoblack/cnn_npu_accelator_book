// tb_ping_pong.sv — Ping-Pong Feature Map Buffer Testbench
// 저장 경로: 코드예제\2권\Ch18.BRAM Buffer 설계\tb\tb_ping_pong.sv
//
// 검증 시나리오:
//   시나리오 1: 초기 상태 (sel=0) — Bank0 쓰기, Bank1 읽기
//   시나리오 2: frame_done 후 전환 (sel=1) — Bank1 쓰기, Bank0 읽기
//   시나리오 3: 데이터 정확성 — 이전 프레임 데이터가 올바르게 읽히는지
//   시나리오 4: frame_done 연속 2회 — sel 2회 반전 → 원상복구 확인
//
// 참조: 2권 Ch18-C 실습

`timescale 1ns/1ps

module tb_ping_pong;

    localparam int DEPTH  = 16;   // 시뮬레이션 단순화: 16 word
    localparam int DATA_W = 8;
    localparam real CLK_T = 10.0;

    logic                      clk, rst_n;
    logic                      wr_en, rd_en;
    logic [$clog2(DEPTH)-1:0]  wr_addr, rd_addr;
    logic [DATA_W-1:0]         wr_data, rd_data;
    logic                      frame_done;
    logic                      wr_bank, rd_bank;

    ping_pong_buf #(.DEPTH(DEPTH), .DATA_W(DATA_W)) u_dut (.*);

    initial clk = 0;
    always #(CLK_T/2) clk = ~clk;

    int pass_cnt = 0, fail_cnt = 0;

    // ── 헬퍼 태스크 ──────────────────────────────────

    task write_frame(input logic [DATA_W-1:0] base_val);
        // DEPTH 워드를 순서대로 쓰기 (base_val, base_val+1, ...)
        for (int i = 0; i < DEPTH; i++) begin
            @(posedge clk);
            wr_en   = 1'b1;
            wr_addr = i[$clog2(DEPTH)-1:0];
            wr_data = base_val + DATA_W'(i);
        end
        @(posedge clk); wr_en = 1'b0;
    endtask

    task read_check(input logic [DATA_W-1:0] base_val, input string tag);
        // 전체 DEPTH 읽고 비교
        for (int i = 0; i < DEPTH; i++) begin
            @(posedge clk);
            rd_en   = 1'b1;
            rd_addr = i[$clog2(DEPTH)-1:0];
            @(posedge clk); rd_en = 1'b0;
            @(posedge clk); // dout 확정
            if (rd_data === (base_val + DATA_W'(i))) begin
                pass_cnt++;
            end else begin
                $display("[FAIL] %s: addr=%0d, got=0x%02X, exp=0x%02X",
                         tag, i, rd_data, base_val + DATA_W'(i));
                fail_cnt++;
            end
        end
        if (fail_cnt == 0) $display("[PASS] %s: 전체 %0d word 검증 완료", tag, DEPTH);
    endtask

    task do_frame_done();
        @(posedge clk); frame_done = 1'b1;
        @(posedge clk); frame_done = 1'b0;
    endtask

    // =========================================================================
    // 메인 테스트
    // =========================================================================
    initial begin
        $display("===== Ping-Pong Buffer Testbench =====");

        // 초기화
        rst_n = 0; wr_en = 0; rd_en = 0;
        wr_addr = 0; rd_addr = 0; wr_data = 0; frame_done = 0;
        repeat(4) @(posedge clk);
        rst_n = 1;
        repeat(2) @(posedge clk);

        // ── 시나리오 1: 프레임 0 쓰기 ─────────────────
        $display("\n[시나리오 1] 프레임 0: Bank%0d에 데이터 A(0xA0~) 쓰기", wr_bank);
        write_frame(8'hA0);
        $display("  wr_bank=%0d, rd_bank=%0d (sel=0 초기)", wr_bank, rd_bank);

        // ── frame_done: 뱅크 전환 ─────────────────────
        $display("\n[전환] frame_done 발생 → 뱅크 역할 전환");
        do_frame_done();
        $display("  wr_bank=%0d, rd_bank=%0d", wr_bank, rd_bank);

        // ── 시나리오 2: 프레임 1 쓰기 + 프레임 0 읽기 동시 ─
        $display("\n[시나리오 2] 프레임 1 쓰기(Bank%0d) + 프레임 0 읽기(Bank%0d) 동시",
                 wr_bank, rd_bank);

        fork
            write_frame(8'hB0);  // DMA: Bank1에 데이터 B 쓰기
            read_check(8'hA0, "시나리오2-읽기");  // MAC: Bank0의 데이터 A 확인
        join

        // ── frame_done: 다시 전환 ─────────────────────
        do_frame_done();

        // ── 시나리오 3: 프레임 2 쓰기 + 프레임 1 읽기 ─
        $display("\n[시나리오 3] 프레임 2 쓰기(Bank%0d) + 프레임 1 읽기(Bank%0d)",
                 wr_bank, rd_bank);
        fork
            write_frame(8'hC0);
            read_check(8'hB0, "시나리오3-읽기");
        join

        // ── 시나리오 4: frame_done 연속 2회 ──────────
        $display("\n[시나리오 4] frame_done 연속 2회 → sel 원상복구 확인");
        logic prev_sel;
        prev_sel = wr_bank;
        do_frame_done();
        do_frame_done();
        if (wr_bank === prev_sel) begin
            $display("[PASS] 2회 전환 후 sel 원상복구: wr_bank=%0d", wr_bank);
            pass_cnt++;
        end else begin
            $display("[FAIL] 2회 전환 후 sel 불일치");
            fail_cnt++;
        end

        // ── 결과 ──────────────────────────────────────
        #100;
        $display("\n===================================");
        $display("결과: PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0) $display("ALL TESTS PASSED");
        else               $display("%0d TESTS FAILED", fail_cnt);
        $finish;
    end

    initial begin #500000; $display("[TIMEOUT]"); $finish; end

endmodule
