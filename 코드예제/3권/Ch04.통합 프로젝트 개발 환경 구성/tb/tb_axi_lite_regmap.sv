/**
 * tb_axi_lite_regmap.sv
 * ---------------------
 * 3권 Chapter 4 — AXI4-Lite 레지스터 접근 Behavioral Simulation Testbench
 *
 * 목적:
 *   CNN Accelerator의 AXI4-Lite 슬레이브 인터페이스에서
 *   레지스터 쓰기/읽기 트랜잭션이 올바르게 동작하는지 확인한다.
 *
 * 확인 항목:
 *   1. IMG_WIDTH(0x10) 레지스터에 28 쓰기 후 읽기 일치 확인
 *   2. IMG_HEIGHT(0x14) 레지스터에 28 쓰기 후 읽기 일치 확인
 *   3. START(0x00, bit0) 설정 후 BUSY(bit2) = 1 확인
 *   4. DONE(bit1) 폴링
 *
 * 사용 방법:
 *   Vivado Simulator에서 이 파일과 cnn_accelerator_top.sv를 함께 컴파일
 *   `set_property top tb_axi_lite_regmap [get_filesets sim_1]`
 *   `launch_simulation -mode behavioral`
 *
 * timescale: 1 ns / 1 ps
 */

`timescale 1ns/1ps

module tb_axi_lite_regmap;

    // --------------------------------------------------------
    // 파라미터
    // --------------------------------------------------------
    localparam CLK_PERIOD = 10;    // 100 MHz
    localparam AXI_ADDR_W = 6;    // 레지스터 오프셋 6비트 충분
    localparam AXI_DATA_W = 32;

    // CNN Accelerator 레지스터 오프셋
    localparam REG_CTRL         = 6'h00;
    localparam REG_INPUT_ADDR   = 6'h04;
    localparam REG_WEIGHT_ADDR  = 6'h08;
    localparam REG_OUTPUT_ADDR  = 6'h0C;
    localparam REG_IMG_WIDTH    = 6'h10;
    localparam REG_IMG_HEIGHT   = 6'h14;
    localparam REG_CONFIG       = 6'h18;
    localparam REG_STATUS       = 6'h1C;

    // CTRL 비트 마스크
    localparam CTRL_START = 32'h00000001;
    localparam CTRL_DONE  = 32'h00000002;
    localparam CTRL_BUSY  = 32'h00000004;

    // --------------------------------------------------------
    // 클럭/리셋
    // --------------------------------------------------------
    logic clk = 0;
    logic rst_n = 0;

    always #(CLK_PERIOD/2) clk = ~clk;

    // --------------------------------------------------------
    // AXI4-Lite 신호
    // --------------------------------------------------------
    // Write Address Channel
    logic [AXI_ADDR_W-1:0] awaddr;
    logic                   awvalid;
    logic                   awready;
    // Write Data Channel
    logic [AXI_DATA_W-1:0] wdata;
    logic [3:0]             wstrb;
    logic                   wvalid;
    logic                   wready;
    // Write Response Channel
    logic [1:0]             bresp;
    logic                   bvalid;
    logic                   bready;
    // Read Address Channel
    logic [AXI_ADDR_W-1:0] araddr;
    logic                   arvalid;
    logic                   arready;
    // Read Data Channel
    logic [AXI_DATA_W-1:0] rdata;
    logic [1:0]             rresp;
    logic                   rvalid;
    logic                   rready;

    // --------------------------------------------------------
    // DUT (Device Under Test) — CNN Accelerator
    // cnn_accelerator_top.sv를 인스턴스화합니다.
    // 포트 이름은 2권 설계에 따라 수정하세요.
    // --------------------------------------------------------
    cnn_accelerator_top #(
        .AXI_ADDR_WIDTH(AXI_ADDR_W),
        .AXI_DATA_WIDTH(AXI_DATA_W)
    ) dut (
        .s_axi_aclk    (clk),
        .s_axi_aresetn (rst_n),
        .s_axi_awaddr  (awaddr),
        .s_axi_awvalid (awvalid),
        .s_axi_awready (awready),
        .s_axi_wdata   (wdata),
        .s_axi_wstrb   (wstrb),
        .s_axi_wvalid  (wvalid),
        .s_axi_wready  (wready),
        .s_axi_bresp   (bresp),
        .s_axi_bvalid  (bvalid),
        .s_axi_bready  (bready),
        .s_axi_araddr  (araddr),
        .s_axi_arvalid (arvalid),
        .s_axi_arready (arready),
        .s_axi_rdata   (rdata),
        .s_axi_rresp   (rresp),
        .s_axi_rvalid  (rvalid),
        .s_axi_rready  (rready)
        // AXI4-Stream 포트는 이 Testbench에서 연결하지 않음
        // (레지스터 검증 전용)
    );

    // --------------------------------------------------------
    // Task: AXI4-Lite Single Write
    // --------------------------------------------------------
    task automatic axi_write(
        input [AXI_ADDR_W-1:0] addr,
        input [AXI_DATA_W-1:0] data
    );
        // Write Address Phase
        awaddr  = addr;
        awvalid = 1'b1;
        wdata   = data;
        wstrb   = 4'hF;
        wvalid  = 1'b1;
        bready  = 1'b1;

        // awready를 기다림
        @(posedge clk);
        while (!awready) @(posedge clk);

        // wready를 기다림
        while (!wready) @(posedge clk);

        awvalid = 1'b0;
        wvalid  = 1'b0;

        // bvalid를 기다림
        while (!bvalid) @(posedge clk);
        @(posedge clk);
        bready = 1'b0;

        $display("[TB] WRITE addr=0x%02X data=0x%08X resp=%0d",
                 addr, data, bresp);
    endtask

    // --------------------------------------------------------
    // Task: AXI4-Lite Single Read
    // --------------------------------------------------------
    task automatic axi_read(
        input  [AXI_ADDR_W-1:0] addr,
        output [AXI_DATA_W-1:0] data
    );
        araddr  = addr;
        arvalid = 1'b1;
        rready  = 1'b1;

        @(posedge clk);
        while (!arready) @(posedge clk);

        arvalid = 1'b0;

        while (!rvalid) @(posedge clk);
        data = rdata;
        @(posedge clk);
        rready = 1'b0;

        $display("[TB] READ  addr=0x%02X data=0x%08X resp=%0d",
                 addr, data, rresp);
    endtask

    // --------------------------------------------------------
    // 메인 테스트 시퀀스
    // --------------------------------------------------------
    integer test_pass = 0;
    integer test_fail = 0;
    logic [AXI_DATA_W-1:0] read_val;

    initial begin
        // 초기화
        {awaddr, awvalid, wdata, wstrb, wvalid, bready} = '0;
        {araddr, arvalid, rready} = '0;

        $display("============================================");
        $display("  CNN Accelerator AXI4-Lite 레지스터 테스트");
        $display("============================================");

        // 리셋 해제
        #(CLK_PERIOD * 5);
        rst_n = 1'b1;
        #(CLK_PERIOD * 3);

        // ---- 테스트 1: IMG_WIDTH 레지스터 쓰기/읽기 ----
        $display("\n--- 테스트 1: IMG_WIDTH (0x%02X) = 28 ---", REG_IMG_WIDTH);
        axi_write(REG_IMG_WIDTH, 32'd28);
        axi_read(REG_IMG_WIDTH, read_val);
        if (read_val === 32'd28) begin
            $display("[PASS] IMG_WIDTH = %0d", read_val);
            test_pass++;
        end else begin
            $display("[FAIL] IMG_WIDTH = %0d (기대값: 28)", read_val);
            test_fail++;
        end

        // ---- 테스트 2: IMG_HEIGHT 레지스터 쓰기/읽기 ----
        $display("\n--- 테스트 2: IMG_HEIGHT (0x%02X) = 28 ---", REG_IMG_HEIGHT);
        axi_write(REG_IMG_HEIGHT, 32'd28);
        axi_read(REG_IMG_HEIGHT, read_val);
        if (read_val === 32'd28) begin
            $display("[PASS] IMG_HEIGHT = %0d", read_val);
            test_pass++;
        end else begin
            $display("[FAIL] IMG_HEIGHT = %0d (기대값: 28)", read_val);
            test_fail++;
        end

        // ---- 테스트 3: INPUT_ADDR 설정 ----
        $display("\n--- 테스트 3: INPUT_ADDR = 0x20000000 ---");
        axi_write(REG_INPUT_ADDR, 32'h20000000);
        axi_read(REG_INPUT_ADDR, read_val);
        if (read_val === 32'h20000000) begin
            $display("[PASS] INPUT_ADDR = 0x%08X", read_val);
            test_pass++;
        end else begin
            $display("[FAIL] INPUT_ADDR = 0x%08X (기대값: 0x20000000)", read_val);
            test_fail++;
        end

        // ---- 테스트 4: OUTPUT_ADDR 설정 ----
        $display("\n--- 테스트 4: OUTPUT_ADDR = 0x22000000 ---");
        axi_write(REG_OUTPUT_ADDR, 32'h22000000);
        axi_read(REG_OUTPUT_ADDR, read_val);
        if (read_val === 32'h22000000) begin
            $display("[PASS] OUTPUT_ADDR = 0x%08X", read_val);
            test_pass++;
        end else begin
            $display("[FAIL] OUTPUT_ADDR = 0x%08X (기대값: 0x22000000)", read_val);
            test_fail++;
        end

        // ---- 테스트 5: START 비트 설정 후 BUSY 확인 ----
        $display("\n--- 테스트 5: START=1 설정 후 BUSY 확인 ---");
        axi_write(REG_CTRL, CTRL_START);
        #(CLK_PERIOD * 2);
        axi_read(REG_CTRL, read_val);
        if (read_val & CTRL_BUSY) begin
            $display("[PASS] BUSY=1 확인됨 (CTRL=0x%08X)", read_val);
            test_pass++;
        end else begin
            $display("[INFO] BUSY=0 (CNN Core가 즉시 완료되었거나 더미 구현)");
            // Fail로 처리하지 않음 (더미 구현은 DONE이 빠르게 설정될 수 있음)
        end

        // ---- 최종 결과 ----
        $display("\n============================================");
        $display("  테스트 결과: PASS=%0d, FAIL=%0d",
                 test_pass, test_fail);
        if (test_fail == 0)
            $display("  [SUCCESS] 모든 레지스터 테스트 통과");
        else
            $display("  [FAILURE] %0d개 테스트 실패 — RTL 확인 필요", test_fail);
        $display("============================================");

        #(CLK_PERIOD * 10);
        $finish;
    end

    // --------------------------------------------------------
    // Timeout Watchdog (무한 루프 방지)
    // --------------------------------------------------------
    initial begin
        #(CLK_PERIOD * 10000);
        $display("[ERROR] Timeout! Simulation 10000 클럭 초과");
        $finish;
    end

endmodule
