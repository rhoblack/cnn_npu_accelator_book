// =============================================================
// integrated_filter_pipeline.sv
// 역할: Level 4 통합 필터 파이프라인 최상위 모듈
//       Stage 1: Grayscale
//       Stage 2: Brightness / Threshold / Invert (선택)
//       Stage 3: Blur / Sobel / Sharpen (선택)
// 1권 Chapter 29 -- 1권 최종 프로젝트 (Level 4)
//
// 의존 모듈:
//   video_filter_top.sv  (Ch25 설계)
//   sobel_filter.sv      (Ch24 설계)
//   axi_ctrl_regs_v2.sv  (이 챕터)
//
// 합성 환경: Vivado 2022.1, 대상 보드: Zybo Z7-20
// =============================================================
module integrated_filter_pipeline #(
    parameter int FRAME_WIDTH  = 1280,
    parameter int FRAME_HEIGHT = 720
) (
    input  logic        aclk,
    input  logic        aresetn,

    // AXI4-Stream Slave 입력 (RGB888)
    input  logic [23:0] s_axis_tdata,
    input  logic        s_axis_tvalid,
    output logic        s_axis_tready,
    input  logic        s_axis_tlast,
    input  logic        s_axis_tuser,

    // AXI4-Stream Master 출력 (처리된 영상)
    output logic [23:0] m_axis_tdata,
    output logic        m_axis_tvalid,
    input  logic        m_axis_tready,
    output logic        m_axis_tlast,
    output logic        m_axis_tuser,

    // AXI4-Lite 슬레이브 (PS 제어 레지스터)
    input  logic [4:0]  s_axi_awaddr,
    input  logic        s_axi_awvalid,
    output logic        s_axi_awready,
    input  logic [31:0] s_axi_wdata,
    input  logic [3:0]  s_axi_wstrb,
    input  logic        s_axi_wvalid,
    output logic        s_axi_wready,
    output logic [1:0]  s_axi_bresp,
    output logic        s_axi_bvalid,
    input  logic        s_axi_bready,
    input  logic [4:0]  s_axi_araddr,
    input  logic        s_axi_arvalid,
    output logic        s_axi_arready,
    output logic [31:0] s_axi_rdata,
    output logic [1:0]  s_axi_rresp,
    output logic        s_axi_rvalid,
    input  logic        s_axi_rready
);

    // -------------------------------------------------------
    // 제어 레지스터 신호
    // -------------------------------------------------------
    logic        filter_enable;   // CTRL[0]
    logic        stage1_gray_en;  // STAGE1[0]
    logic [1:0]  stage2_mode;     // STAGE2[1:0]
    logic [1:0]  stage3_mode;     // STAGE3[1:0]
    logic [7:0]  threshold_val;   // THRESHOLD[7:0]
    logic [7:0]  brightness_val;  // BRIGHTNESS[7:0]

    // -------------------------------------------------------
    // AXI4-Lite 레지스터 블록 인스턴스
    // -------------------------------------------------------
    axi_ctrl_regs_v2 u_regs (
        .s_axi_aclk     (aclk),
        .s_axi_aresetn  (aresetn),
        .s_axi_awaddr   (s_axi_awaddr),
        .s_axi_awvalid  (s_axi_awvalid),
        .s_axi_awready  (s_axi_awready),
        .s_axi_wdata    (s_axi_wdata),
        .s_axi_wstrb    (s_axi_wstrb),
        .s_axi_wvalid   (s_axi_wvalid),
        .s_axi_wready   (s_axi_wready),
        .s_axi_bresp    (s_axi_bresp),
        .s_axi_bvalid   (s_axi_bvalid),
        .s_axi_bready   (s_axi_bready),
        .s_axi_araddr   (s_axi_araddr),
        .s_axi_arvalid  (s_axi_arvalid),
        .s_axi_arready  (s_axi_arready),
        .s_axi_rdata    (s_axi_rdata),
        .s_axi_rresp    (s_axi_rresp),
        .s_axi_rvalid   (s_axi_rvalid),
        .s_axi_rready   (s_axi_rready),
        // 사용자 출력
        .filter_enable  (filter_enable),
        .stage1_gray_en (stage1_gray_en),
        .stage2_mode    (stage2_mode),
        .stage3_mode    (stage3_mode),
        .threshold_val  (threshold_val),
        .brightness_val (brightness_val)
    );

    // -------------------------------------------------------
    // Stage 간 AXI4-Stream 연결 버스
    // -------------------------------------------------------
    logic [23:0] s1_tdata,  s2_tdata;
    logic        s1_tvalid, s2_tvalid;
    logic        s1_tready, s2_tready;
    logic        s1_tlast,  s2_tlast;
    logic        s1_tuser,  s2_tuser;

    // -------------------------------------------------------
    // Stage 1: Grayscale Converter
    // stage1_gray_en=1이면 Grayscale(mode=01), 0이면 Bypass(mode=00)
    // -------------------------------------------------------
    video_filter_top u_stage1 (
        .aclk           (aclk),
        .aresetn        (aresetn),
        .s_axis_tdata   (s_axis_tdata),
        .s_axis_tvalid  (s_axis_tvalid),
        .s_axis_tready  (s_axis_tready),
        .s_axis_tlast   (s_axis_tlast),
        .s_axis_tuser   (s_axis_tuser),
        .m_axis_tdata   (s1_tdata),
        .m_axis_tvalid  (s1_tvalid),
        .m_axis_tready  (s1_tready),
        .m_axis_tlast   (s1_tlast),
        .m_axis_tuser   (s1_tuser),
        .ctrl_reg       ({8'h00, 8'h80, 8'h00,
                          5'b0, stage1_gray_en ? 3'd1 : 3'd0})
    );

    // -------------------------------------------------------
    // Stage 2: Brightness / Threshold / Invert 선택
    // stage2_mode: 0=Bypass, 1=Threshold, 2=Invert, 3=Brightness
    // -------------------------------------------------------
    video_filter_top u_stage2 (
        .aclk           (aclk),
        .aresetn        (aresetn),
        .s_axis_tdata   (s1_tdata),
        .s_axis_tvalid  (s1_tvalid),
        .s_axis_tready  (s1_tready),
        .s_axis_tlast   (s1_tlast),
        .s_axis_tuser   (s1_tuser),
        .m_axis_tdata   (s2_tdata),
        .m_axis_tvalid  (s2_tvalid),
        .m_axis_tready  (s2_tready),
        .m_axis_tlast   (s2_tlast),
        .m_axis_tuser   (s2_tuser),
        .ctrl_reg       ({8'h00, brightness_val, threshold_val,
                          5'b0, stage2_mode, 1'b0})
    );

    // -------------------------------------------------------
    // Stage 3: Sobel (mode=2'b10) / Bypass (mode=2'b00)
    // -------------------------------------------------------
    generate
        begin : stage3_gen
            logic [23:0] sobel_tdata;
            logic        sobel_tvalid;
            logic        sobel_tready;
            logic        sobel_tlast;
            logic        sobel_tuser;

            sobel_filter #(
                .FRAME_WIDTH (FRAME_WIDTH),
                .FRAME_HEIGHT(FRAME_HEIGHT)
            ) u_sobel (
                .aclk          (aclk),
                .aresetn       (aresetn),
                .s_axis_tdata  (s2_tdata),
                .s_axis_tvalid (s2_tvalid & (stage3_mode == 2'b10)),
                .s_axis_tready (sobel_tready),
                .s_axis_tlast  (s2_tlast),
                .s_axis_tuser  (s2_tuser),
                .m_axis_tdata  (sobel_tdata),
                .m_axis_tvalid (sobel_tvalid),
                .m_axis_tready (m_axis_tready),
                .m_axis_tlast  (sobel_tlast),
                .m_axis_tuser  (sobel_tuser)
            );

            // Stage 3 MUX: Sobel 또는 Bypass
            always_comb begin
                if (stage3_mode == 2'b10) begin
                    // Sobel 모드
                    m_axis_tdata  = sobel_tdata;
                    m_axis_tvalid = sobel_tvalid;
                    s2_tready     = sobel_tready;
                    m_axis_tlast  = sobel_tlast;
                    m_axis_tuser  = sobel_tuser;
                end else begin
                    // Bypass 모드
                    m_axis_tdata  = s2_tdata;
                    m_axis_tvalid = s2_tvalid;
                    s2_tready     = m_axis_tready;
                    m_axis_tlast  = s2_tlast;
                    m_axis_tuser  = s2_tuser;
                end
            end
        end
    endgenerate

endmodule
