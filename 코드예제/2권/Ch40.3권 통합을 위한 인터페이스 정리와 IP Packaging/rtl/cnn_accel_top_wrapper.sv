// =============================================================================
// cnn_accel_top_wrapper.sv
// CNN Accelerator Custom IP 최상위 래퍼
// IP Packager에서 이 모듈을 최상위로 등록
// 인터페이스:
//   - S_AXI:         AXI4-Lite Slave (레지스터 제어)
//   - S_AXIS_INPUT:  AXI4-Stream Slave  (입력 Feature Map)
//   - M_AXIS_OUTPUT: AXI4-Stream Master (출력 Feature Map)
// =============================================================================

`timescale 1ns / 1ps

module cnn_accel_top_wrapper #(
  // IP Packager에 노출할 파라미터 (Customization Parameters)
  parameter int IMG_H         = 28,
  parameter int IMG_W         = 28,
  parameter int NUM_CHANNELS  = 1,
  parameter int NUM_FILTERS   = 8,
  parameter int KER_SIZE      = 3,
  parameter int POOL_SIZE     = 2,
  parameter int SCALE_SHIFT   = 8,

  // AXI4-Lite 파라미터
  parameter int C_S_AXI_DATA_WIDTH  = 32,
  parameter int C_S_AXI_ADDR_WIDTH  = 7   // 128 byte 주소 공간
) (
  // -------------------------------------------------------------------------
  // 공통 클럭 / 리셋
  // -------------------------------------------------------------------------
  input  logic                          aclk,
  input  logic                          aresetn,

  // -------------------------------------------------------------------------
  // AXI4-Lite Slave (S_AXI)
  // PS → PL 레지스터 제어
  // -------------------------------------------------------------------------
  // Write Address Channel
  input  logic                          s_axi_awvalid,
  output logic                          s_axi_awready,
  input  logic [C_S_AXI_ADDR_WIDTH-1:0] s_axi_awaddr,
  input  logic [2:0]                    s_axi_awprot,
  // Write Data Channel
  input  logic                          s_axi_wvalid,
  output logic                          s_axi_wready,
  input  logic [C_S_AXI_DATA_WIDTH-1:0] s_axi_wdata,
  input  logic [C_S_AXI_DATA_WIDTH/8-1:0] s_axi_wstrb,
  // Write Response Channel
  output logic                          s_axi_bvalid,
  input  logic                          s_axi_bready,
  output logic [1:0]                    s_axi_bresp,
  // Read Address Channel
  input  logic                          s_axi_arvalid,
  output logic                          s_axi_arready,
  input  logic [C_S_AXI_ADDR_WIDTH-1:0] s_axi_araddr,
  input  logic [2:0]                    s_axi_arprot,
  // Read Data Channel
  output logic                          s_axi_rvalid,
  input  logic                          s_axi_rready,
  output logic [C_S_AXI_DATA_WIDTH-1:0] s_axi_rdata,
  output logic [1:0]                    s_axi_rresp,

  // -------------------------------------------------------------------------
  // AXI4-Stream Slave (S_AXIS_INPUT)
  // AXI DMA MM2S → CNN Accelerator 입력 Feature Map
  // -------------------------------------------------------------------------
  input  logic [31:0]                   s_axis_tdata,
  input  logic                          s_axis_tvalid,
  output logic                          s_axis_tready,
  input  logic                          s_axis_tlast,
  input  logic [3:0]                    s_axis_tkeep,

  // -------------------------------------------------------------------------
  // AXI4-Stream Master (M_AXIS_OUTPUT)
  // CNN Accelerator MaxPool 출력 → AXI DMA S2MM
  // -------------------------------------------------------------------------
  output logic [31:0]                   m_axis_tdata,
  output logic                          m_axis_tvalid,
  input  logic                          m_axis_tready,
  output logic                          m_axis_tlast,
  output logic [3:0]                    m_axis_tkeep
);

  // -------------------------------------------------------------------------
  // 내부 레지스터
  // -------------------------------------------------------------------------
  logic [31:0] reg_ctrl;
  logic [31:0] reg_status;
  logic [31:0] reg_input_addr;
  logic [31:0] reg_weight_addr;
  logic [31:0] reg_output_addr;
  logic [31:0] reg_size_cfg;
  logic [31:0] reg_filter_cfg;
  logic [31:0] reg_debug_cnt;

  // -------------------------------------------------------------------------
  // 내부 제어 신호
  // -------------------------------------------------------------------------
  logic        cnn_start;
  logic        cnn_busy;
  logic        cnn_done;
  logic        cnn_error;
  logic [31:0] debug_cnt_r;

  // -------------------------------------------------------------------------
  // AXI4-Lite Slave 핸드쉐이크 내부 신호
  // -------------------------------------------------------------------------
  logic aw_active;  // Write Address 수신 완료
  logic w_active;   // Write Data 수신 완료
  logic [C_S_AXI_ADDR_WIDTH-1:0] aw_addr_lat;  // 래치된 쓰기 주소

  // ==========================================================================
  // AXI4-Lite Slave 구현
  // ==========================================================================

  // Write Address Channel
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin
      s_axi_awready <= 1'b0;
      aw_active     <= 1'b0;
      aw_addr_lat   <= '0;
    end else begin
      if (!aw_active && s_axi_awvalid && s_axi_wvalid) begin
        s_axi_awready <= 1'b1;
        aw_active     <= 1'b1;
        aw_addr_lat   <= s_axi_awaddr;
      end else begin
        s_axi_awready <= 1'b0;
      end
    end
  end

  // Write Data Channel
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin
      s_axi_wready <= 1'b0;
      w_active     <= 1'b0;
    end else begin
      if (!w_active && s_axi_awvalid && s_axi_wvalid) begin
        s_axi_wready <= 1'b1;
        w_active     <= 1'b1;
      end else begin
        s_axi_wready <= 1'b0;
      end
    end
  end

  // 레지스터 쓰기
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin
      reg_ctrl         <= '0;
      reg_input_addr   <= '0;
      reg_weight_addr  <= '0;
      reg_output_addr  <= '0;
      reg_size_cfg     <= '0;
      reg_filter_cfg   <= '0;
    end else begin
      // START bit 자동 클리어
      if (cnn_busy) reg_ctrl[0] <= 1'b0;

      if (s_axi_wready && s_axi_wvalid && aw_active) begin
        case (aw_addr_lat[5:2])  // 4바이트 단위 주소
          3'd0: reg_ctrl         <= s_axi_wdata;
          3'd2: reg_input_addr   <= s_axi_wdata;
          3'd3: reg_weight_addr  <= s_axi_wdata;
          3'd4: reg_output_addr  <= s_axi_wdata;
          3'd5: reg_size_cfg     <= s_axi_wdata;
          3'd6: reg_filter_cfg   <= s_axi_wdata;
          default: ;
        endcase
      end
    end
  end

  // Write Response Channel
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin
      s_axi_bvalid <= 1'b0;
      s_axi_bresp  <= 2'b00;
    end else begin
      if (aw_active && w_active && !s_axi_bvalid) begin
        s_axi_bvalid <= 1'b1;
        s_axi_bresp  <= 2'b00;  // OKAY
      end else if (s_axi_bready && s_axi_bvalid) begin
        s_axi_bvalid <= 1'b0;
      end
    end
  end

  // Read Address + Data Channel (단순 구현)
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin
      s_axi_arready <= 1'b0;
      s_axi_rvalid  <= 1'b0;
      s_axi_rdata   <= '0;
      s_axi_rresp   <= 2'b00;
    end else begin
      if (s_axi_arvalid && !s_axi_rvalid) begin
        s_axi_arready <= 1'b1;
        s_axi_rvalid  <= 1'b1;
        s_axi_rresp   <= 2'b00;
        // 레지스터 읽기 디코더
        case (s_axi_araddr[5:2])
          3'd0: s_axi_rdata <= reg_ctrl;
          3'd1: s_axi_rdata <= {29'b0, cnn_error, cnn_done, cnn_busy};  // STATUS
          3'd2: s_axi_rdata <= reg_input_addr;
          3'd3: s_axi_rdata <= reg_weight_addr;
          3'd4: s_axi_rdata <= reg_output_addr;
          3'd5: s_axi_rdata <= reg_size_cfg;
          3'd6: s_axi_rdata <= reg_filter_cfg;
          3'd7: s_axi_rdata <= debug_cnt_r;
          default: s_axi_rdata <= 32'hDEAD_BEEF;
        endcase
      end else begin
        s_axi_arready <= 1'b0;
        if (s_axi_rready) s_axi_rvalid <= 1'b0;
      end
    end
  end

  // -------------------------------------------------------------------------
  // CNN START 펄스 생성 (CTRL[0] 상승 엣지)
  // -------------------------------------------------------------------------
  logic ctrl_start_prev;
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) ctrl_start_prev <= 1'b0;
    else          ctrl_start_prev <= reg_ctrl[0];
  end
  assign cnn_start = reg_ctrl[0] & ~ctrl_start_prev;

  // -------------------------------------------------------------------------
  // 디버그 카운터 (추론 시작부터 완료까지)
  // -------------------------------------------------------------------------
  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn)       debug_cnt_r <= '0;
    else if (cnn_start) debug_cnt_r <= '0;
    else if (cnn_busy)  debug_cnt_r <= debug_cnt_r + 1;
  end

  // -------------------------------------------------------------------------
  // CNN Accelerator Core 인스턴스
  // (conv_core_top.sv를 구현한 실제 CNN 코어 연결)
  // -------------------------------------------------------------------------
  conv_core_top #(
    .IMG_H        (IMG_H),
    .IMG_W        (IMG_W),
    .NUM_FILTERS  (NUM_FILTERS),
    .NUM_CHANNELS (NUM_CHANNELS),
    .KER_SIZE     (KER_SIZE),
    .SCALE_SHIFT  (SCALE_SHIFT)
  ) u_conv_core (
    .clk          (aclk),
    .rst_n        (aresetn),
    // 제어 인터페이스
    .start        (cnn_start),
    .busy         (cnn_busy),
    .done         (cnn_done),
    .error        (cnn_error),
    // 레지스터에서 전달
    .input_addr   (reg_input_addr),
    .weight_addr  (reg_weight_addr),
    .output_addr  (reg_output_addr),
    .img_h        (reg_size_cfg[15:8]),
    .img_w        (reg_size_cfg[7:0]),
    .num_channels (reg_filter_cfg[15:8]),
    .num_filters  (reg_filter_cfg[7:0]),
    // AXI4-Stream 입력 (DMA MM2S에서)
    .s_axis_tdata (s_axis_tdata),
    .s_axis_tvalid(s_axis_tvalid),
    .s_axis_tready(s_axis_tready),
    .s_axis_tlast (s_axis_tlast),
    .s_axis_tkeep (s_axis_tkeep),
    // AXI4-Stream 출력 (DMA S2MM으로)
    .m_axis_tdata (m_axis_tdata),
    .m_axis_tvalid(m_axis_tvalid),
    .m_axis_tready(m_axis_tready),
    .m_axis_tlast (m_axis_tlast),
    .m_axis_tkeep (m_axis_tkeep)
  );

endmodule
