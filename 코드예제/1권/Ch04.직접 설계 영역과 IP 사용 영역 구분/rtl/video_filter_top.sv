// video_filter_top.sv
// 1권 Video Filter 최상위 모듈 — Passthrough 버전
// AXI4-Stream Video 입력을 받아 그대로 출력하는 뼈대 구조
// 이후 grayscale.sv, threshold.sv, sobel_3x3.sv를 단계적으로 연결
//
// 빌드 환경: Vivado 2022.2
// 타깃: xc7z020clg400-1 (Zybo Z7-20)
// 의존성: axi_lite_regs.sv (Ch12에서 완성)

`timescale 1ns / 1ps

module video_filter_top #(
    // 픽셀 데이터 폭: RGB888 = 24, Grayscale = 8
    parameter integer C_AXIS_DATA_WIDTH = 24,
    // AXI4-Lite 데이터/주소 폭
    parameter integer C_AXI_LITE_DATA_WIDTH = 32,
    parameter integer C_AXI_LITE_ADDR_WIDTH = 6
) (
    // -- 클럭 / 리셋 -----------------------------------------------------------
    input  logic aclk,          // AXI 공통 클럭 (100~150 MHz)
    input  logic aresetn,       // 동기 리셋, active-low

    // -- AXI4-Stream 슬레이브 (입력, 카메라에서) --------------------------------
    input  logic [C_AXIS_DATA_WIDTH-1:0] s_axis_tdata,
    input  logic                          s_axis_tvalid,
    output logic                          s_axis_tready,
    input  logic                          s_axis_tlast,   // 라인 끝
    input  logic                          s_axis_tuser,   // 프레임 시작

    // -- AXI4-Stream 마스터 (출력, VDMA 또는 다음 필터로) ----------------------
    output logic [C_AXIS_DATA_WIDTH-1:0] m_axis_tdata,
    output logic                          m_axis_tvalid,
    input  logic                          m_axis_tready,
    output logic                          m_axis_tlast,
    output logic                          m_axis_tuser,

    // -- AXI4-Lite 슬레이브 (PS에서 레지스터 R/W) ------------------------------
    // 실제 AXI4-Lite 신호는 axi_lite_regs.sv 서브모듈이 처리
    input  logic [C_AXI_LITE_ADDR_WIDTH-1:0] s_axi_awaddr,
    input  logic                               s_axi_awvalid,
    output logic                               s_axi_awready,
    input  logic [C_AXI_LITE_DATA_WIDTH-1:0]  s_axi_wdata,
    input  logic [3:0]                         s_axi_wstrb,
    input  logic                               s_axi_wvalid,
    output logic                               s_axi_wready,
    output logic [1:0]                         s_axi_bresp,
    output logic                               s_axi_bvalid,
    input  logic                               s_axi_bready,
    input  logic [C_AXI_LITE_ADDR_WIDTH-1:0] s_axi_araddr,
    input  logic                               s_axi_arvalid,
    output logic                               s_axi_arready,
    output logic [C_AXI_LITE_DATA_WIDTH-1:0]  s_axi_rdata,
    output logic [1:0]                         s_axi_rresp,
    output logic                               s_axi_rvalid,
    input  logic                               s_axi_rready
);

    // -- 내부 레지스터 (axi_lite_regs.sv에서 관리) -----------------------------
    // reg_ctrl[1:0] = mode (00=pass, 01=gray, 10=thresh, 11=sobel)
    // reg_ctrl[2]   = enable (0=pass, 1=active)
    logic [31:0] reg_ctrl;
    // reg_thresh[7:0] = threshold value (0~255)
    logic [31:0] reg_thresh;
    // reg_status[0]   = frame_active (read-only)
    logic [31:0] reg_status;

    // -- AXI4-Lite 레지스터 서브모듈 -------------------------------------------
    // 상세 구현은 Ch12의 axi_lite_regs.sv 참조
    axi_lite_regs #(
        .C_DATA_WIDTH(C_AXI_LITE_DATA_WIDTH),
        .C_ADDR_WIDTH(C_AXI_LITE_ADDR_WIDTH)
    ) u_axi_regs (
        .aclk         (aclk),
        .aresetn      (aresetn),
        .s_axi_awaddr (s_axi_awaddr),
        .s_axi_awvalid(s_axi_awvalid),
        .s_axi_awready(s_axi_awready),
        .s_axi_wdata  (s_axi_wdata),
        .s_axi_wstrb  (s_axi_wstrb),
        .s_axi_wvalid (s_axi_wvalid),
        .s_axi_wready (s_axi_wready),
        .s_axi_bresp  (s_axi_bresp),
        .s_axi_bvalid (s_axi_bvalid),
        .s_axi_bready (s_axi_bready),
        .s_axi_araddr (s_axi_araddr),
        .s_axi_arvalid(s_axi_arvalid),
        .s_axi_arready(s_axi_arready),
        .s_axi_rdata  (s_axi_rdata),
        .s_axi_rresp  (s_axi_rresp),
        .s_axi_rvalid (s_axi_rvalid),
        .s_axi_rready (s_axi_rready),
        // 사용자 레지스터 출력
        .reg_ctrl     (reg_ctrl),
        .reg_thresh   (reg_thresh),
        .reg_status   (reg_status)
    );

    // -- 제어 신호 추출 ---------------------------------------------------------
    // 00=pass-through, 01=grayscale, 10=threshold, 11=sobel
    logic [1:0] filter_mode;
    logic       filter_enable;

    assign filter_mode   = reg_ctrl[1:0];
    assign filter_enable = reg_ctrl[2];

    // -- Passthrough 연결 (이후 챕터에서 filter_mode에 따라 교체) ---------------
    // 현재는 무조건 입력을 출력으로 직결
    assign m_axis_tdata  = s_axis_tdata;
    assign m_axis_tvalid = s_axis_tvalid;
    assign s_axis_tready = m_axis_tready;
    assign m_axis_tlast  = s_axis_tlast;
    assign m_axis_tuser  = s_axis_tuser;

    // -- 상태 레지스터 업데이트 ------------------------------------------------
    // frame_active: tuser가 High일 때 프레임이 시작됨
    assign reg_status = {31'b0, s_axis_tuser & s_axis_tvalid};

endmodule
