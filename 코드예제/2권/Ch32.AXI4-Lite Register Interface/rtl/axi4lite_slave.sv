// axi4lite_slave.sv
// Chapter 32 — CNN 가속기 AXI4-Lite Slave 레지스터 인터페이스
//
// 기능:
//   - AXI4-Lite 5채널 (AW/W/B/AR/R) 완전 구현
//   - CNN 가속기 제어/상태 레지스터 (REG_CTRL, REG_STATUS, ...)
//   - Write 경로: AWVALID/AWREADY + WVALID/WREADY + BVALID/BREADY
//   - Read  경로: ARVALID/ARREADY + RVALID/RREADY/RDATA
//
// Vivado IP Packager 연동 시 AXI4-Lite Slave 인터페이스로 선언
// Base Address: 설계자가 Vivado Block Design에서 지정 (예: 0x43C0_0000)

`timescale 1ns/1ps

module axi4lite_slave #(
    parameter ADDR_W = 7,    // 레지스터 주소 비트 (128 바이트 공간)
    parameter DATA_W = 32    // 데이터 버스 폭 (AXI4-Lite: 32 or 64)
)(
    // AXI4-Lite Global
    input  logic                  s_axi_aclk,
    input  logic                  s_axi_aresetn,
    // AXI4-Lite Write Address Channel (AW)
    input  logic [ADDR_W-1:0]     s_axi_awaddr,
    input  logic [2:0]            s_axi_awprot,   // 교육용: 무시
    input  logic                  s_axi_awvalid,
    output logic                  s_axi_awready,
    // AXI4-Lite Write Data Channel (W)
    input  logic [DATA_W-1:0]     s_axi_wdata,
    input  logic [(DATA_W/8)-1:0] s_axi_wstrb,
    input  logic                  s_axi_wvalid,
    output logic                  s_axi_wready,
    // AXI4-Lite Write Response Channel (B)
    output logic [1:0]            s_axi_bresp,
    output logic                  s_axi_bvalid,
    input  logic                  s_axi_bready,
    // AXI4-Lite Read Address Channel (AR)
    input  logic [ADDR_W-1:0]     s_axi_araddr,
    input  logic [2:0]            s_axi_arprot,   // 교육용: 무시
    input  logic                  s_axi_arvalid,
    output logic                  s_axi_arready,
    // AXI4-Lite Read Data Channel (R)
    output logic [DATA_W-1:0]     s_axi_rdata,
    output logic [1:0]            s_axi_rresp,
    output logic                  s_axi_rvalid,
    input  logic                  s_axi_rready,
    // CNN 가속기 내부 인터페이스 (RTL 연결용)
    output logic                  cnn_start,       // 가속기 시작 펄스
    output logic                  cnn_reset,       // 소프트웨어 리셋
    output logic [31:0]           cnn_input_addr,  // 입력 DDR 주소
    output logic [31:0]           cnn_weight_addr, // Weight DDR 주소
    output logic [31:0]           cnn_output_addr, // 출력 DDR 주소
    output logic [7:0]            cnn_height,      // Feature Map 높이
    output logic [7:0]            cnn_width,       // Feature Map 너비
    output logic [3:0]            cnn_num_filters, // 필터 수
    output logic [3:0]            cnn_stride,      // Stride
    output logic [1:0]            cnn_padding,     // Padding 모드
    input  logic                  cnn_done,        // 가속기 완료 플래그
    input  logic                  cnn_busy,        // 가속기 동작 중
    input  logic                  cnn_error        // 가속기 오류
);
    // =========================================================
    // 레지스터 주소 정의 (오프셋, 바이트 단위)
    // =========================================================
    localparam ADDR_CTRL        = 7'h00;
    localparam ADDR_INPUT_ADDR  = 7'h04;
    localparam ADDR_WEIGHT_ADDR = 7'h08;
    localparam ADDR_OUTPUT_ADDR = 7'h0C;
    localparam ADDR_STATUS      = 7'h10;
    localparam ADDR_SIZE        = 7'h14;
    localparam ADDR_CONFIG      = 7'h18;
    // =========================================================
    // 내부 레지스터
    // =========================================================
    logic [DATA_W-1:0] reg_ctrl;         // 0x00
    logic [DATA_W-1:0] reg_input_addr;   // 0x04
    logic [DATA_W-1:0] reg_weight_addr;  // 0x08
    logic [DATA_W-1:0] reg_output_addr;  // 0x0C
    // reg_status는 읽기 전용 — cnn_done/busy/error에서 생성
    logic [DATA_W-1:0] reg_size;         // 0x14
    logic [DATA_W-1:0] reg_config;       // 0x18
    // =========================================================
    // Write 경로 내부 신호
    // =========================================================
    logic aw_hs;  // AW 핸드셰이크 발생
    logic  w_hs;  //  W 핸드셰이크 발생
    logic [ADDR_W-1:0] wr_addr_r; // 캡처된 쓰기 주소
    // =========================================================
    // AW 채널: AWREADY 생성
    // AWREADY는 AWVALID와 WVALID가 모두 들어온 후 1 사이클 펄스
    // (단순 구현: AWVALID 수신 즉시 AWREADY=1, 동시 수락)
    // =========================================================
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            s_axi_awready <= 1'b0;
            wr_addr_r     <= '0;
        end else begin
            if (!s_axi_awready && s_axi_awvalid && s_axi_wvalid) begin
                s_axi_awready <= 1'b1;
                wr_addr_r     <= s_axi_awaddr;
            end else begin
                s_axi_awready <= 1'b0;
            end
        end
    end
    assign aw_hs = s_axi_awready && s_axi_awvalid;
    // =========================================================
    // W 채널: WREADY 생성
    // =========================================================
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            s_axi_wready <= 1'b0;
        end else begin
            if (!s_axi_wready && s_axi_wvalid && s_axi_awvalid) begin
                s_axi_wready <= 1'b1;
            end else begin
                s_axi_wready <= 1'b0;
            end
        end
    end
    assign w_hs = s_axi_wready && s_axi_wvalid;
    // =========================================================
    // 레지스터 쓰기 디코더
    // =========================================================
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            reg_ctrl        <= '0;
            reg_input_addr  <= '0;
            reg_weight_addr <= '0;
            reg_output_addr <= '0;
            reg_size        <= '0;
            reg_config      <= 32'h0000_0001; // 기본값: 1 filter
        end else if (w_hs) begin
            // WSTRB 기반 바이트 쓰기
            case (wr_addr_r)
                ADDR_CTRL: begin
                    for (int i = 0; i < 4; i++) begin
                        if (s_axi_wstrb[i]) reg_ctrl[i*8 +: 8] <= s_axi_wdata[i*8 +: 8];
                    end
                end
                ADDR_INPUT_ADDR: begin
                    for (int i = 0; i < 4; i++) begin
                        if (s_axi_wstrb[i]) reg_input_addr[i*8 +: 8] <= s_axi_wdata[i*8 +: 8];
                    end
                end
                ADDR_WEIGHT_ADDR: begin
                    for (int i = 0; i < 4; i++) begin
                        if (s_axi_wstrb[i]) reg_weight_addr[i*8 +: 8] <= s_axi_wdata[i*8 +: 8];
                    end
                end
                ADDR_OUTPUT_ADDR: begin
                    for (int i = 0; i < 4; i++) begin
                        if (s_axi_wstrb[i]) reg_output_addr[i*8 +: 8] <= s_axi_wdata[i*8 +: 8];
                    end
                end
                ADDR_SIZE: begin
                    for (int i = 0; i < 4; i++) begin
                        if (s_axi_wstrb[i]) reg_size[i*8 +: 8] <= s_axi_wdata[i*8 +: 8];
                    end
                end
                ADDR_CONFIG: begin
                    for (int i = 0; i < 4; i++) begin
                        if (s_axi_wstrb[i]) reg_config[i*8 +: 8] <= s_axi_wdata[i*8 +: 8];
                    end
                end
                default: ; // 알 수 없는 주소: 무시
            endcase
        end else begin
            // START 비트 자동 클리어 (1사이클 펄스)
            reg_ctrl[0] <= 1'b0;
        end
    end
    // =========================================================
    // B 채널: Write Response
    // =========================================================
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            s_axi_bvalid <= 1'b0;
            s_axi_bresp  <= 2'b00;
        end else begin
            if (aw_hs && w_hs && !s_axi_bvalid) begin
                s_axi_bvalid <= 1'b1;
                s_axi_bresp  <= 2'b00; // OKAY
            end else if (s_axi_bready && s_axi_bvalid) begin
                s_axi_bvalid <= 1'b0;
            end
        end
    end
    // =========================================================
    // AR 채널: ARREADY 생성
    // =========================================================
    logic [ADDR_W-1:0] rd_addr_r;
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            s_axi_arready <= 1'b0;
            rd_addr_r     <= '0;
        end else begin
            if (!s_axi_arready && s_axi_arvalid) begin
                s_axi_arready <= 1'b1;
                rd_addr_r     <= s_axi_araddr;
            end else begin
                s_axi_arready <= 1'b0;
            end
        end
    end
    // =========================================================
    // R 채널: Read Data 생성
    // =========================================================
    logic [DATA_W-1:0] reg_status_r;
    assign reg_status_r = {29'b0, cnn_error, cnn_busy, cnn_done};
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            s_axi_rvalid <= 1'b0;
            s_axi_rdata  <= '0;
            s_axi_rresp  <= 2'b00;
        end else begin
            if (s_axi_arready && s_axi_arvalid && !s_axi_rvalid) begin
                s_axi_rvalid <= 1'b1;
                s_axi_rresp  <= 2'b00;
                case (rd_addr_r)
                    ADDR_CTRL:        s_axi_rdata <= reg_ctrl;
                    ADDR_INPUT_ADDR:  s_axi_rdata <= reg_input_addr;
                    ADDR_WEIGHT_ADDR: s_axi_rdata <= reg_weight_addr;
                    ADDR_OUTPUT_ADDR: s_axi_rdata <= reg_output_addr;
                    ADDR_STATUS:      s_axi_rdata <= reg_status_r;
                    ADDR_SIZE:        s_axi_rdata <= reg_size;
                    ADDR_CONFIG:      s_axi_rdata <= reg_config;
                    default: begin
                        s_axi_rdata <= 32'hDEAD_BEEF; // 알 수 없는 주소
                        s_axi_rresp <= 2'b10; // SLVERR
                    end
                endcase
            end else if (s_axi_rready && s_axi_rvalid) begin
                s_axi_rvalid <= 1'b0;
            end
        end
    end
    // =========================================================
    // CNN 가속기 내부 인터페이스 연결
    // =========================================================
    assign cnn_start       = reg_ctrl[0];
    assign cnn_reset       = reg_ctrl[1];
    assign cnn_input_addr  = reg_input_addr;
    assign cnn_weight_addr = reg_weight_addr;
    assign cnn_output_addr = reg_output_addr;
    assign cnn_height      = reg_size[15:8];
    assign cnn_width       = reg_size[7:0];
    assign cnn_num_filters = reg_config[3:0];
    assign cnn_stride      = reg_config[7:4];
    assign cnn_padding     = reg_config[9:8];

endmodule : axi4lite_slave
