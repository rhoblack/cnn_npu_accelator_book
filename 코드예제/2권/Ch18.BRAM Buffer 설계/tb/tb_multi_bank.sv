// tb_multi_bank.sv — 멀티 뱅크 Feature Map Buffer Testbench
// 저장 경로: 코드예제\2권\Ch18.BRAM Buffer 설계\tb\tb_multi_bank.sv
//
// 검증:
//   1. 채널별 독립 쓰기 — wea 개별 제어로 채널 선택 쓰기
//   2. 병렬 읽기 — 단일 주소로 NUM_CH개 채널 동시 읽기
//   3. 채널 간 간섭 없음 — 한 채널 쓰기가 다른 채널에 영향 없는지 확인
//
// 참조: 2권 Ch18.11절 (멀티 뱅크 설계 패턴)

`timescale 1ns/1ps

module tb_multi_bank;

    localparam int NUM_CH  = 4;   // 시뮬레이션 단순화: 4채널
    localparam int DEPTH   = 16;  // 16 word
    localparam int DATA_W  = 8;
    localparam real CLK_T  = 10.0;

    logic                          clka, clkb;
    logic [NUM_CH-1:0]             wea;
    logic [$clog2(DEPTH)-1:0]      addra, addrb;
    logic [DATA_W-1:0]             dina [0:NUM_CH-1];
    logic                          enb;
    logic [DATA_W-1:0]             doutb [0:NUM_CH-1];

    multi_bank_fmap_buf #(.NUM_CH(NUM_CH), .DEPTH(DEPTH), .DATA_W(DATA_W)) u_dut (.*);

    initial clka = 0; always #(CLK_T/2) clka = ~clka;
    initial clkb = 0; always #(CLK_T/2) clkb = ~clkb;

    int pass_cnt = 0, fail_cnt = 0;

    initial begin
        $display("===== Multi-Bank Feature Map Buffer Testbench =====");
        wea = '0; enb = 0; addra = 0; addrb = 0;
        for (int c = 0; c < NUM_CH; c++) dina[c] = 0;
        repeat(4) @(posedge clka);

        // ── 테스트 1: 전체 채널 동시 쓰기 ───────────────
        $display("\n[테스트 1] 전체 채널 동시 쓰기");
        for (int addr = 0; addr < DEPTH; addr++) begin
            @(posedge clka);
            wea   = '1;           // 모든 채널 쓰기
            addra = addr[$clog2(DEPTH)-1:0];
            for (int c = 0; c < NUM_CH; c++)
                dina[c] = DATA_W'(addr * NUM_CH + c);
        end
        @(posedge clka); wea = '0;
        repeat(2) @(posedge clkb);

        // 읽기 및 검증
        for (int addr = 0; addr < DEPTH; addr++) begin
            @(posedge clkb); enb = 1; addrb = addr[$clog2(DEPTH)-1:0];
            @(posedge clkb); enb = 0;
            @(posedge clkb);
            for (int c = 0; c < NUM_CH; c++) begin
                logic [DATA_W-1:0] exp_val;
                exp_val = DATA_W'(addr * NUM_CH + c);
                if (doutb[c] === exp_val) pass_cnt++;
                else begin
                    $display("[FAIL] 테스트1: ch=%0d addr=%0d got=0x%02X exp=0x%02X",
                             c, addr, doutb[c], exp_val);
                    fail_cnt++;
                end
            end
        end
        if (fail_cnt == 0) $display("[PASS] 테스트1: 전 채널 병렬 읽기 검증 완료");

        // ── 테스트 2: 채널 선택 쓰기 (채널 간 간섭 확인) ──
        $display("\n[테스트 2] 채널 0만 선택 쓰기 → 다른 채널 불변 확인");
        // 채널 0 주소 5에만 새 값 쓰기
        @(posedge clka);
        wea = 4'b0001; addra = 5; dina[0] = 8'hFF;
        @(posedge clka); wea = '0;
        repeat(2) @(posedge clkb);

        // 주소 5 읽기
        @(posedge clkb); enb = 1; addrb = 5;
        @(posedge clkb); enb = 0;
        @(posedge clkb);
        // ch0: 0xFF (새 값), ch1~3: 원래 값(5*4+1=21, 5*4+2=22, 5*4+3=23)
        if (doutb[0] === 8'hFF) begin $display("[PASS] ch0 쓰기 반영"); pass_cnt++; end
        else begin $display("[FAIL] ch0 쓰기 미반영: got=%02X", doutb[0]); fail_cnt++; end
        for (int c = 1; c < NUM_CH; c++) begin
            logic [DATA_W-1:0] exp_val;
            exp_val = DATA_W'(5 * NUM_CH + c);
            if (doutb[c] === exp_val) pass_cnt++;
            else begin
                $display("[FAIL] 간섭: ch%0d got=0x%02X exp=0x%02X", c, doutb[c], exp_val);
                fail_cnt++;
            end
        end
        if (fail_cnt == 0) $display("[PASS] 테스트2: 채널 간 간섭 없음 확인");

        #100;
        $display("\n===================================");
        $display("결과: PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0) $display("ALL TESTS PASSED");
        else               $display("%0d TESTS FAILED", fail_cnt);
        $finish;
    end

    initial begin #200000; $display("[TIMEOUT]"); $finish; end

endmodule
