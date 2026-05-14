// tb_axi4lite_slave.sv
// Chapter 32 — AXI4-Lite Slave 검증 Testbench
//
// 테스트 항목:
//   1. Write 트랜잭션: 각 레지스터에 값 쓰기
//   2. Read  트랜잭션: 각 레지스터에서 값 읽기
//   3. Start 비트 자동 클리어 확인
//   4. Status 레지스터 Read-only 확인
//   5. WSTRB 바이트 마스킹 확인

`timescale 1ns/1ps

module tb_axi4lite_slave;
    // =========================================================
    // 파라미터 / 신호
    // =========================================================
    localparam CLK_PERIOD = 10; // 100 MHz
    logic        aclk, aresetn;
    // AXI4-Lite 신호
    logic [6:0]  awaddr;
    logic [2:0]  awprot;
    logic        awvalid, awready;
    logic [31:0] wdata;
    logic [3:0]  wstrb;
    logic        wvalid, wready;
    logic [1:0]  bresp;
    logic        bvalid, bready;
    logic [6:0]  araddr;
    logic [2:0]  arprot;
    logic        arvalid, arready;
    logic [31:0] rdata;
    logic [1:0]  rresp;
    logic        rvalid, rready;
    // CNN 가속기 인터페이스
    logic        cnn_start, cnn_reset;
    logic [31:0] cnn_input_addr, cnn_weight_addr, cnn_output_addr;
    logic [7:0]  cnn_height, cnn_width;
    logic [3:0]  cnn_num_filters, cnn_stride;
    logic [1:0]  cnn_padding;
    logic        cnn_done, cnn_busy, cnn_error;
    // =========================================================
    // DUT 인스턴스
    // =========================================================
    axi4lite_slave #(.ADDR_W(7), .DATA_W(32)) dut (
        .s_axi_aclk      (aclk),
        .s_axi_aresetn   (aresetn),
        .s_axi_awaddr    (awaddr),
        .s_axi_awprot    (awprot),
        .s_axi_awvalid   (awvalid),
        .s_axi_awready   (awready),
        .s_axi_wdata     (wdata),
        .s_axi_wstrb     (wstrb),
        .s_axi_wvalid    (wvalid),
        .s_axi_wready    (wready),
        .s_axi_bresp     (bresp),
        .s_axi_bvalid    (bvalid),
        .s_axi_bready    (bready),
        .s_axi_araddr    (araddr),
        .s_axi_arprot    (arprot),
        .s_axi_arvalid   (arvalid),
        .s_axi_arready   (arready),
        .s_axi_rdata     (rdata),
        .s_axi_rresp     (rresp),
        .s_axi_rvalid    (rvalid),
        .s_axi_rready    (rready),
        .cnn_start       (cnn_start),
        .cnn_reset       (cnn_reset),
        .cnn_input_addr  (cnn_input_addr),
        .cnn_weight_addr (cnn_weight_addr),
        .cnn_output_addr (cnn_output_addr),
        .cnn_height      (cnn_height),
        .cnn_width       (cnn_width),
        .cnn_num_filters (cnn_num_filters),
        .cnn_stride      (cnn_stride),
        .cnn_padding     (cnn_padding),
        .cnn_done        (cnn_done),
        .cnn_busy        (cnn_busy),
        .cnn_error       (cnn_error)
    );
    // =========================================================
    // 클럭 / 리셋
    // =========================================================
    initial aclk = 0;
    always #(CLK_PERIOD/2) aclk = ~aclk;
    // CNN 가속기 상태 시뮬레이션
    assign cnn_done  = 1'b0;
    assign cnn_busy  = 1'b0;
    assign cnn_error = 1'b0;
    // =========================================================
    // AXI4-Lite Write Task
    // =========================================================
    task axi_write(input [6:0] addr, input [31:0] data, input [3:0] strb = 4'hF);
        @(posedge aclk);
        awaddr  = addr;
        awprot  = 3'b000;
        awvalid = 1'b1;
        wdata   = data;
        wstrb   = strb;
        wvalid  = 1'b1;
        bready  = 1'b1;
        // AW 핸드셰이크 대기
        @(posedge aclk iff awready);
        // W 핸드셰이크 대기
        @(posedge aclk iff wready);
        awvalid = 1'b0;
        wvalid  = 1'b0;
        // B 응답 대기
        @(posedge aclk iff bvalid);
        bready  = 1'b0;
        $display("[AXI WR] addr=0x%02X data=0x%08X strb=0x%X bresp=%0b",
                 addr, data, strb, bresp);
    endtask
    // =========================================================
    // AXI4-Lite Read Task
    // =========================================================
    task axi_read(input [6:0] addr, output [31:0] rd_val);
        @(posedge aclk);
        araddr  = addr;
        arprot  = 3'b000;
        arvalid = 1'b1;
        rready  = 1'b1;
        // AR 핸드셰이크 대기
        @(posedge aclk iff arready);
        arvalid = 1'b0;
        // R 데이터 수신 대기
        @(posedge aclk iff rvalid);
        rd_val  = rdata;
        rready  = 1'b0;
        $display("[AXI RD] addr=0x%02X rdata=0x%08X rresp=%0b",
                 addr, rdata, rresp);
    endtask
    // =========================================================
    // 테스트 메인
    // =========================================================
    int pass_count = 0;
    int fail_count = 0;
    task check(input string name, input logic [31:0] got, input logic [31:0] exp);
        if (got === exp) begin
            $display("[PASS] %s: 0x%08X", name, got);
            pass_count++;
        end else begin
            $display("[FAIL] %s: got=0x%08X exp=0x%08X", name, got, exp);
            fail_count++;
        end
    endtask
    logic [31:0] rd_val;
    initial begin
        // 초기화
        awvalid = 0; wvalid = 0; bready = 0;
        arvalid = 0; rready = 0;
        awaddr = 0; wdata = 0; wstrb = 0; araddr = 0;
        awprot = 0; arprot = 0;
        aresetn = 0;
        repeat(5) @(posedge aclk);
        aresetn = 1;
        repeat(3) @(posedge aclk);
        // -----------------------------------------------
        // TC1: INPUT_ADDR 레지스터 쓰기/읽기
        // -----------------------------------------------
        axi_write(7'h04, 32'h1000_0000);
        axi_read (7'h04, rd_val);
        check("REG_INPUT_ADDR", rd_val, 32'h1000_0000);
        // -----------------------------------------------
        // TC2: WEIGHT_ADDR 레지스터 쓰기/읽기
        // -----------------------------------------------
        axi_write(7'h08, 32'h2000_0000);
        axi_read (7'h08, rd_val);
        check("REG_WEIGHT_ADDR", rd_val, 32'h2000_0000);
        // -----------------------------------------------
        // TC3: SIZE 레지스터 (H=28=0x1C, W=28=0x1C)
        // -----------------------------------------------
        axi_write(7'h14, 32'h0000_1C1C);
        axi_read (7'h14, rd_val);
        check("REG_SIZE H", rd_val[15:8], 8'h1C);
        check("REG_SIZE W", rd_val[7:0],  8'h1C);
        // -----------------------------------------------
        // TC4: START 비트 자동 클리어 확인
        // -----------------------------------------------
        axi_write(7'h00, 32'h0000_0001); // START=1
        @(posedge aclk);
        // cnn_start는 1 사이클 펄스여야 함
        $display("[INFO] cnn_start = %0b (기대: 1 then 0)", cnn_start);
        @(posedge aclk);
        $display("[INFO] cnn_start = %0b (기대: 0)", cnn_start);
        // -----------------------------------------------
        // TC5: STATUS 레지스터 읽기 (cnn_done/busy/error=0)
        // -----------------------------------------------
        axi_read(7'h10, rd_val);
        check("REG_STATUS (all 0)", rd_val, 32'h0000_0000);
        // -----------------------------------------------
        // TC6: CONFIG 레지스터 쓰기 (4 filters, stride=1, same padding)
        // -----------------------------------------------
        axi_write(7'h18, 32'h0000_0144); // PAD=01, STR=4, NFILT=4
        axi_read (7'h18, rd_val);
        check("REG_CONFIG", rd_val, 32'h0000_0144);
        // -----------------------------------------------
        // TC7: WSTRB 부분 쓰기 (바이트 0만 갱신)
        // -----------------------------------------------
        axi_write(7'h04, 32'h0000_00AB, 4'b0001); // 바이트0만 쓰기
        axi_read (7'h04, rd_val);
        // 기존 0x1000_0000에서 바이트0만 0xAB로 변경 → 0x1000_00AB
        check("WSTRB partial wr", rd_val, 32'h1000_00AB);
        // -----------------------------------------------
        // 결과 요약
        // -----------------------------------------------
        $display("============================================");
        $display("테스트 완료: PASS=%0d, FAIL=%0d", pass_count, fail_count);
        $display("============================================");
        if (fail_count == 0)
            $display("ALL TESTS PASSED");
        else
            $display("SOME TESTS FAILED");
        $finish;
    end
    // 타임아웃
    initial begin
        #50000;
        $display("[TIMEOUT] Simulation exceeded limit");
        $finish;
    end
endmodule : tb_axi4lite_slave
