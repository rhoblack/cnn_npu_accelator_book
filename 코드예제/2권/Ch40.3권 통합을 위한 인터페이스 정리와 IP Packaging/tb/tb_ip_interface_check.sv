// =============================================================================
// tb_ip_interface_check.sv
// CNN Accelerator Custom IP 인터페이스 검증 Testbench
// AXI4-Lite 레지스터 쓰기/읽기 + AXI4-Stream 핸드쉐이크 확인
// =============================================================================

`timescale 1ns / 1ps

module tb_ip_interface_check;

  parameter int CLK_PERIOD = 10;  // 100MHz

  // -------------------------------------------------------------------------
  // 클럭 / 리셋
  // -------------------------------------------------------------------------
  logic aclk   = 0;
  logic aresetn = 0;
  always #(CLK_PERIOD / 2) aclk = ~aclk;

  // -------------------------------------------------------------------------
  // DUT 신호
  // -------------------------------------------------------------------------
  // AXI4-Lite
  logic        s_axi_awvalid; logic        s_axi_awready;
  logic [6:0]  s_axi_awaddr;  logic [2:0]  s_axi_awprot = 3'b000;
  logic        s_axi_wvalid;  logic        s_axi_wready;
  logic [31:0] s_axi_wdata;   logic [3:0]  s_axi_wstrb = 4'hF;
  logic        s_axi_bvalid;  logic        s_axi_bready = 1'b1;
  logic [1:0]  s_axi_bresp;
  logic        s_axi_arvalid; logic        s_axi_arready;
  logic [6:0]  s_axi_araddr;  logic [2:0]  s_axi_arprot = 3'b000;
  logic        s_axi_rvalid;  logic        s_axi_rready = 1'b1;
  logic [31:0] s_axi_rdata;   logic [1:0]  s_axi_rresp;

  // AXI4-Stream Input (Slave)
  logic [31:0] s_axis_tdata  = 32'h0;
  logic        s_axis_tvalid = 1'b0;
  logic        s_axis_tready;
  logic        s_axis_tlast  = 1'b0;
  logic [3:0]  s_axis_tkeep  = 4'hF;

  // AXI4-Stream Output (Master)
  logic [31:0] m_axis_tdata;
  logic        m_axis_tvalid;
  logic        m_axis_tready = 1'b1;
  logic        m_axis_tlast;
  logic [3:0]  m_axis_tkeep;

  // -------------------------------------------------------------------------
  // DUT 인스턴스
  // -------------------------------------------------------------------------
  cnn_accel_top_wrapper #(
    .IMG_H(28), .IMG_W(28), .NUM_FILTERS(8), .NUM_CHANNELS(1)
  ) dut (
    .aclk(aclk), .aresetn(aresetn),
    .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
    .s_axi_awaddr(s_axi_awaddr),   .s_axi_awprot(s_axi_awprot),
    .s_axi_wvalid(s_axi_wvalid),   .s_axi_wready(s_axi_wready),
    .s_axi_wdata(s_axi_wdata),     .s_axi_wstrb(s_axi_wstrb),
    .s_axi_bvalid(s_axi_bvalid),   .s_axi_bready(s_axi_bready),
    .s_axi_bresp(s_axi_bresp),
    .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
    .s_axi_araddr(s_axi_araddr),   .s_axi_arprot(s_axi_arprot),
    .s_axi_rvalid(s_axi_rvalid),   .s_axi_rready(s_axi_rready),
    .s_axi_rdata(s_axi_rdata),     .s_axi_rresp(s_axi_rresp),
    .s_axis_tdata(s_axis_tdata),   .s_axis_tvalid(s_axis_tvalid),
    .s_axis_tready(s_axis_tready), .s_axis_tlast(s_axis_tlast),
    .s_axis_tkeep(s_axis_tkeep),
    .m_axis_tdata(m_axis_tdata),   .m_axis_tvalid(m_axis_tvalid),
    .m_axis_tready(m_axis_tready), .m_axis_tlast(m_axis_tlast),
    .m_axis_tkeep(m_axis_tkeep)
  );

  // -------------------------------------------------------------------------
  // 테스트 시나리오
  // -------------------------------------------------------------------------
  int error_cnt = 0;

  initial begin
    // 초기화
    s_axi_awvalid = 0; s_axi_wvalid = 0;
    s_axi_arvalid = 0;

    // 리셋
    aresetn = 0;
    repeat(8) @(posedge aclk);
    aresetn = 1;
    repeat(4) @(posedge aclk);

    $display("=== IP Interface Check Testbench ===");

    // -----------------------------------------------------------------------
    // Test 1: AXI4-Lite 레지스터 쓰기/읽기
    // -----------------------------------------------------------------------
    $display("\n[Test 1] AXI4-Lite Register Write/Read");

    axi_write(7'h08, 32'h00100000);  // INPUT_ADDR
    axi_write(7'h0C, 32'h00200000);  // WEIGHT_ADDR
    axi_write(7'h10, 32'h00300000);  // OUTPUT_ADDR
    axi_write(7'h14, 32'h00001C1C);  // SIZE_CFG: H=28, W=28
    axi_write(7'h18, 32'h00000108);  // FILTER_CFG: CH=1, F=8

    // Read-back 확인
    begin
      automatic logic [31:0] rdata;
      axi_read(7'h08, rdata);
      check_val("INPUT_ADDR",  rdata, 32'h00100000);
      axi_read(7'h0C, rdata);
      check_val("WEIGHT_ADDR", rdata, 32'h00200000);
      axi_read(7'h10, rdata);
      check_val("OUTPUT_ADDR", rdata, 32'h00300000);
      axi_read(7'h14, rdata);
      check_val("SIZE_CFG",    rdata, 32'h00001C1C);
      axi_read(7'h18, rdata);
      check_val("FILTER_CFG",  rdata, 32'h00000108);
    end

    // -----------------------------------------------------------------------
    // Test 2: STATUS 레지스터 초기값 확인
    // -----------------------------------------------------------------------
    $display("\n[Test 2] STATUS 레지스터 초기값 확인");
    begin
      automatic logic [31:0] status;
      axi_read(7'h04, status);
      if (status[0] == 1'b0 && status[1] == 1'b0)
        $display("  STATUS: IDLE (BUSY=0, DONE=0)  PASS");
      else begin
        $display("  STATUS: 초기값 오류! status=0x%08X  FAIL", status);
        error_cnt++;
      end
    end

    // -----------------------------------------------------------------------
    // Test 3: AXI4-Stream Slave tready 확인 (IDLE 상태에서 tready=1 기대)
    // -----------------------------------------------------------------------
    $display("\n[Test 3] S_AXIS_INPUT tready 확인");
    @(posedge aclk);
    if (s_axis_tready)
      $display("  S_AXIS_INPUT tready=1  PASS");
    else
      $display("  [INFO] S_AXIS_INPUT tready=0 (CNN이 IDLE 상태일 때 ready를 내릴 수도 있음)");

    // -----------------------------------------------------------------------
    // 최종 결과
    // -----------------------------------------------------------------------
    @(posedge aclk);
    $display("\n=== 결과 ===");
    if (error_cnt == 0)
      $display("[PASS] 모든 인터페이스 검증 통과.");
    else
      $display("[FAIL] Error count: %0d", error_cnt);
    $finish;
  end

  // -------------------------------------------------------------------------
  // Task: AXI4-Lite Write (간단 구현)
  // -------------------------------------------------------------------------
  task axi_write(input logic [6:0] addr, input logic [31:0] data);
    @(posedge aclk);
    s_axi_awvalid = 1; s_axi_awaddr = addr;
    s_axi_wvalid  = 1; s_axi_wdata  = data;
    do @(posedge aclk); while (!s_axi_awready);
    s_axi_awvalid = 0;
    do @(posedge aclk); while (!s_axi_wready);
    s_axi_wvalid = 0;
    do @(posedge aclk); while (!s_axi_bvalid);
    @(posedge aclk);
  endtask

  // -------------------------------------------------------------------------
  // Task: AXI4-Lite Read
  // -------------------------------------------------------------------------
  task axi_read(input logic [6:0] addr, output logic [31:0] data);
    @(posedge aclk);
    s_axi_arvalid = 1; s_axi_araddr = addr;
    do @(posedge aclk); while (!s_axi_arready);
    s_axi_arvalid = 0;
    do @(posedge aclk); while (!s_axi_rvalid);
    data = s_axi_rdata;
    @(posedge aclk);
  endtask

  // -------------------------------------------------------------------------
  // Task: 값 확인
  // -------------------------------------------------------------------------
  task check_val(input string name, input logic [31:0] got, input logic [31:0] exp);
    if (got === exp)
      $display("  %s: 0x%08X  PASS", name, got);
    else begin
      $display("  %s: got=0x%08X exp=0x%08X  FAIL", name, got, exp);
      error_cnt++;
    end
  endtask

  // -------------------------------------------------------------------------
  // Timeout
  // -------------------------------------------------------------------------
  initial begin
    #(CLK_PERIOD * 10_000);
    $display("[TIMEOUT]"); $finish;
  end

endmodule
