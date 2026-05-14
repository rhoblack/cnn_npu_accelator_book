// tb_reset_cdc.sv
// Ch25. Clock 도메인 분석과 Reset 동기화
// reset_sync + cdc_sync_1bit 통합 Testbench
//
// 시뮬레이션 실행:
//   Vivado Simulator에서 Behavioral Simulation으로 실행
//   시뮬레이션 시간: 500 ns

`timescale 1ns/1ps

module tb_reset_cdc;

    // ─── 클럭 파라미터 ────────────────────────────────────────
    localparam real CLK100_PERIOD  = 10.0;   // 100 MHz → 10 ns
    localparam real CLK148_PERIOD  = 6.7337; // 148.5 MHz → ~6.73 ns

    // ─── 신호 선언 ────────────────────────────────────────────
    logic clk100  = 1'b0;
    logic clk148  = 1'b0;
    logic arst_n  = 1'b1;

    // reset_sync 출력
    logic axi_rst_n;
    logic pixel_rst_n;

    // cdc_sync_1bit 테스트 신호
    logic src_pulse    = 1'b0;  // 100 MHz 도메인에서 발생하는 펄스
    logic dst_sync;             // 148.5 MHz 도메인으로 동기화된 출력

    // ─── 클럭 생성 ────────────────────────────────────────────
    always #(CLK100_PERIOD/2)  clk100 = ~clk100;
    always #(CLK148_PERIOD/2)  clk148 = ~clk148;

    // ─── DUT 인스턴스 ─────────────────────────────────────────
    // AXI 도메인 리셋 동기화 (100 MHz)
    reset_sync #(.STAGES(2)) u_axi_rst (
        .arst_n (arst_n),
        .clk    (clk100),
        .srst_n (axi_rst_n)
    );

    // Pixel 도메인 리셋 동기화 (148.5 MHz)
    reset_sync #(.STAGES(2)) u_pix_rst (
        .arst_n (arst_n),
        .clk    (clk148),
        .srst_n (pixel_rst_n)
    );

    // CDC 1비트 동기화: 100 MHz → 148.5 MHz
    cdc_sync_1bit #(.STAGES(2)) u_cdc (
        .src_data  (src_pulse),
        .dst_clk   (clk148),
        .dst_rst_n (pixel_rst_n),
        .dst_data  (dst_sync)
    );

    // ─── 테스트 시퀀스 ────────────────────────────────────────
    integer pass_count = 0;
    integer fail_count = 0;

    initial begin
        $display("=== Reset Sync + CDC 1-bit Testbench ===");
        $display("CLK100 = 100 MHz, CLK148 = 148.5 MHz");

        // ── 테스트 1: 초기 상태 (리셋 없음) ──────────────────
        #5;
        assert (arst_n == 1'b1) else $fatal("FAIL: 초기 arst_n != 1");

        // ── 테스트 2: 비동기 리셋 인가 (Async Assert) ────────
        $display("\n[TEST1] Async Reset Assert");
        @(posedge clk100) #2;
        arst_n = 1'b0;  // 클럭과 비동기로 리셋

        // 1 ns 후 axi_rst_n이 0이 되어야 함 (Async)
        #1;
        if (axi_rst_n == 1'b0) begin
            $display("PASS: axi_rst_n goes LOW immediately (async)");
            pass_count++;
        end else begin
            $display("FAIL: axi_rst_n did not go LOW immediately");
            fail_count++;
        end

        // ── 테스트 3: 리셋 해제 (Sync De-assert) ─────────────
        $display("\n[TEST2] Sync Reset De-assert");
        #(CLK100_PERIOD * 3);  // 3클럭 후
        arst_n = 1'b1;

        // 2클럭 후 axi_rst_n이 1이 되어야 함
        @(posedge clk100) #1;  // 1st clock
        assert (axi_rst_n == 1'b0)
            else $display("WARN: axi_rst_n deasserted too early (after 1 clk)");
        @(posedge clk100) #1;  // 2nd clock
        assert (axi_rst_n == 1'b0)
            else $display("WARN: axi_rst_n might have deasserted");
        @(posedge clk100) #1;  // 3rd clock (STAGES=2, so should be 1 now)

        if (axi_rst_n == 1'b1) begin
            $display("PASS: axi_rst_n goes HIGH after 2 clocks (sync)");
            pass_count++;
        end else begin
            $display("FAIL: axi_rst_n did not deassert after 2 clocks");
            fail_count++;
        end

        // ── 테스트 4: CDC 1비트 동기화 ────────────────────────
        $display("\n[TEST3] CDC 1-bit Synchronizer (100MHz → 148.5MHz)");
        // 시스템이 안정화될 때까지 대기
        #50;

        // src_pulse를 100 MHz 도메인에서 1클럭 펄스 인가
        @(posedge clk100);
        src_pulse = 1'b1;
        @(posedge clk100);
        src_pulse = 1'b0;

        // dst_sync가 최대 3클럭(148.5 MHz) 내에 1이 되어야 함
        fork
            begin
                repeat (5) @(posedge clk148);
                if (dst_sync == 1'b0) begin
                    $display("FAIL: dst_sync did not propagate within 5 dst clocks");
                    fail_count++;
                end else begin
                    $display("PASS: CDC propagation successful");
                    pass_count++;
                end
            end
            begin
                @(posedge dst_sync);
                $display("PASS: dst_sync received at dst_clk domain");
                pass_count++;
            end
        join_any

        // ── 최종 결과 ─────────────────────────────────────────
        #50;
        $display("\n=== Testbench Summary ===");
        $display("PASS: %0d, FAIL: %0d", pass_count, fail_count);
        if (fail_count == 0)
            $display("STATUS: ALL TESTS PASSED");
        else
            $display("STATUS: SOME TESTS FAILED");
        $finish;
    end

    // ─── 타임아웃 워치독 ──────────────────────────────────────
    initial begin
        #500;
        $display("ERROR: Simulation timeout (500 ns)");
        $finish;
    end

endmodule
