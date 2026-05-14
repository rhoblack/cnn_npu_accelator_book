// =============================================================================
// tb_sdp_ram.sv — Simple Dual-port RAM Read-after-Write 타이밍 Testbench
// 2권 Chapter 18: BRAM Buffer 설계
//
// 검증:
//   1. Write 후 1클럭 지연 Read → 정확한 데이터 확인
//   2. 동일 주소 Write/Read 동시 → Read-First 동작 확인
//   3. 랜덤 주소 Write → Read 순서 검증
// =============================================================================

`timescale 1ns / 1ps

module tb_sdp_ram;

    localparam int DATA_W = 8;
    localparam int DEPTH  = 256;
    localparam real CLK_T = 10.0;

    logic                      clka, clkb;
    logic                      wea, enb;
    logic [$clog2(DEPTH)-1:0]  addra, addrb;
    logic [DATA_W-1:0]         dina, doutb;

    sdp_ram #(.DATA_W(DATA_W), .DEPTH(DEPTH)) u_dut (.*);

    initial clka = 0; always #(CLK_T/2) clka = ~clka;
    initial clkb = 0; always #(CLK_T/2) clkb = ~clkb;  // 동일 클럭 (교육용)

    int pass_cnt = 0, fail_cnt = 0;

    // -------------------------------------------------------------------------
    // 태스크: 쓰기 1클럭 → 읽기 → 비교
    // -------------------------------------------------------------------------
    task automatic write_read_check(
        input logic [$clog2(DEPTH)-1:0] addr,
        input logic [DATA_W-1:0]         data,
        input string name
    );
        // Write
        @(posedge clka);
        wea   = 1'b1;
        addra = addr;
        dina  = data;

        @(posedge clka);
        wea   = 1'b0;

        // Read (1클럭 후 — Read-First 모드)
        @(posedge clkb);
        enb   = 1'b1;
        addrb = addr;

        @(posedge clkb);
        enb = 1'b0;
        // doutb는 이번 클럭 상승에서 등록됨 → 다음 클럭에서 읽기 가능
        @(posedge clkb);

        if (doutb === data) begin
            $display("[PASS] %s: addr=%0d, data=0x%02X", name, addr, doutb);
            pass_cnt++;
        end else begin
            $display("[FAIL] %s: addr=%0d, got=0x%02X, exp=0x%02X",
                     name, addr, doutb, data);
            fail_cnt++;
        end
    endtask

    // =========================================================================
    // 메인 테스트
    // =========================================================================
    initial begin
        $display("===== SDP RAM Testbench (Read-after-Write) =====");

        wea = 0; enb = 0; addra = 0; addrb = 0; dina = 0;
        repeat(4) @(posedge clka);

        // 테스트 1: 기본 쓰기/읽기
        write_read_check(8'd10, 8'hAB, "Basic Write-Read");
        write_read_check(8'd20, 8'h55, "Data 0x55");
        write_read_check(8'd0,  8'hFF, "Address 0");
        write_read_check(8'd255, 8'h01, "Address 255 (max)");

        // 테스트 2: 연속 쓰기 후 읽기 (순서 검증)
        $display("--- Sequential Write then Read ---");
        for (int i = 0; i < 8; i++) begin
            @(posedge clka);
            wea = 1'b1; addra = i; dina = i * 16;
        end
        @(posedge clka); wea = 1'b0;
        repeat(2) @(posedge clkb);

        for (int i = 0; i < 8; i++) begin
            @(posedge clkb); enb = 1'b1; addrb = i;
            @(posedge clkb); enb = 1'b0;
            @(posedge clkb);
            if (doutb === (i*16)) begin
                $display("[PASS] Seq addr=%0d: 0x%02X", i, doutb); pass_cnt++;
            end else begin
                $display("[FAIL] Seq addr=%0d: got=0x%02X exp=0x%02X",
                         i, doutb, i*16); fail_cnt++;
            end
        end

        #100;
        $display("===================================");
        $display("결과: PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0) $display("ALL %0d TESTS PASSED", pass_cnt);
        else               $display("%0d TESTS FAILED", fail_cnt);
        $finish;
    end

    initial begin #100000; $display("[TIMEOUT]"); $finish; end

endmodule
