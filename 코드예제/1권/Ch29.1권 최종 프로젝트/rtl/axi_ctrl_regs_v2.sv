// =============================================================
// axi_ctrl_regs_v2.sv
// 역할: Level 4용 통합 AXI4-Lite 제어 레지스터 블록 (7개 레지스터)
// 1권 Chapter 29 -- 1권 최종 프로젝트 (Level 4)
//
// 레지스터 맵:
//   오프셋  레지스터    비트     기능
//   0x00   CTRL        [0]      전체 필터 Enable
//   0x04   STAGE1      [0]      Grayscale Enable
//   0x08   STAGE2      [1:0]    0=Bypass, 1=Brightness, 2=Threshold, 3=Invert
//   0x0C   STAGE3      [1:0]    0=Bypass, 1=Blur, 2=Sobel, 3=Sharpen
//   0x10   THRESHOLD   [7:0]    Threshold 기준값 (0~255)
//   0x14   BRIGHTNESS  [7:0]    밝기 조정값 (0=어둡게, 128=유지, 255=밝게)
//   0x18   STATUS      [0]      읽기 전용 (filter_enable 상태)
//
// AXI4-Lite 동작:
//   - 동시 Write: awvalid & wvalid → 1클록에 처리
//   - 읽기: arvalid → 1클록 후 rvalid + rdata
//   - BRESP/RRESP: 항상 OKAY(2'b00)
//
// 합성 환경: Vivado 2022.1, 대상 보드: Zybo Z7-20
// =============================================================
module axi_ctrl_regs_v2 (
    input  logic        s_axi_aclk,
    input  logic        s_axi_aresetn,

    // AXI4-Lite Write 채널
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

    // AXI4-Lite Read 채널
    input  logic [4:0]  s_axi_araddr,
    input  logic        s_axi_arvalid,
    output logic        s_axi_arready,
    output logic [31:0] s_axi_rdata,
    output logic [1:0]  s_axi_rresp,
    output logic        s_axi_rvalid,
    input  logic        s_axi_rready,

    // 사용자 출력 신호
    output logic        filter_enable,
    output logic        stage1_gray_en,
    output logic [1:0]  stage2_mode,
    output logic [1:0]  stage3_mode,
    output logic [7:0]  threshold_val,
    output logic [7:0]  brightness_val
);

    // -------------------------------------------------------
    // 레지스터 배열 (인덱스 = 오프셋 / 4)
    // -------------------------------------------------------
    logic [31:0] regs [0:6];

    // 오프셋 인덱스 상수
    localparam int CTRL_IDX       = 0;   // 0x00
    localparam int STAGE1_IDX     = 1;   // 0x04
    localparam int STAGE2_IDX     = 2;   // 0x08
    localparam int STAGE3_IDX     = 3;   // 0x0C
    localparam int THRESHOLD_IDX  = 4;   // 0x10
    localparam int BRIGHTNESS_IDX = 5;   // 0x14
    localparam int STATUS_IDX     = 6;   // 0x18 (읽기 전용)

    // 출력 신호 매핑
    assign filter_enable   = regs[CTRL_IDX][0];
    assign stage1_gray_en  = regs[STAGE1_IDX][0];
    assign stage2_mode     = regs[STAGE2_IDX][1:0];
    assign stage3_mode     = regs[STAGE3_IDX][1:0];
    assign threshold_val   = regs[THRESHOLD_IDX][7:0];
    assign brightness_val  = regs[BRIGHTNESS_IDX][7:0];

    // STATUS: 읽기 전용 — 현재 활성화된 Stage 정보 반영
    wire [31:0] status_val = {28'b0,
                               stage3_mode,
                               stage1_gray_en,
                               filter_enable};

    // -------------------------------------------------------
    // Write 처리 (AW + W 채널 동시 수락)
    // -------------------------------------------------------
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            regs[CTRL_IDX]       <= 32'h0000_0001;  // 기본: 필터 Enable
            regs[STAGE1_IDX]     <= 32'h0000_0001;  // Grayscale On
            regs[STAGE2_IDX]     <= 32'h0000_0000;  // Bypass
            regs[STAGE3_IDX]     <= 32'h0000_0000;  // Bypass
            regs[THRESHOLD_IDX]  <= 32'h0000_0080;  // 128
            regs[BRIGHTNESS_IDX] <= 32'h0000_0080;  // 128 (유지)
            regs[STATUS_IDX]     <= 32'h0;          // 읽기 전용
            s_axi_awready <= 1'b0;
            s_axi_wready  <= 1'b0;
            s_axi_bvalid  <= 1'b0;
            s_axi_bresp   <= 2'b00;
        end else begin
            // AW + W 동시 수락
            if (s_axi_awvalid && s_axi_wvalid &&
                !s_axi_awready && !s_axi_wready) begin
                s_axi_awready <= 1'b1;
                s_axi_wready  <= 1'b1;
                // 주소 [4:2]로 레지스터 인덱스 선택 (word 정렬)
                case (s_axi_awaddr[4:2])
                    3'd0: regs[CTRL_IDX]       <= s_axi_wdata;
                    3'd1: regs[STAGE1_IDX]     <= s_axi_wdata;
                    3'd2: regs[STAGE2_IDX]     <= s_axi_wdata;
                    3'd3: regs[STAGE3_IDX]     <= s_axi_wdata;
                    3'd4: regs[THRESHOLD_IDX]  <= s_axi_wdata;
                    3'd5: regs[BRIGHTNESS_IDX] <= s_axi_wdata;
                    // 3'd6: STATUS — 쓰기 무시
                    default: ; /* 주소 범위 밖: 무시 */
                endcase
            end else begin
                s_axi_awready <= 1'b0;
                s_axi_wready  <= 1'b0;
            end

            // B 채널: Write Response
            if (s_axi_awready) begin
                s_axi_bvalid <= 1'b1;
                s_axi_bresp  <= 2'b00;  // OKAY
            end else if (s_axi_bready) begin
                s_axi_bvalid <= 1'b0;
            end
        end
    end

    // -------------------------------------------------------
    // Read 처리 (AR 채널 수락 → 1클록 후 R 채널 응답)
    // -------------------------------------------------------
    always_ff @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            s_axi_arready <= 1'b0;
            s_axi_rvalid  <= 1'b0;
            s_axi_rdata   <= 32'h0;
            s_axi_rresp   <= 2'b00;
        end else begin
            if (s_axi_arvalid && !s_axi_arready) begin
                s_axi_arready <= 1'b1;
                s_axi_rvalid  <= 1'b1;
                s_axi_rresp   <= 2'b00;  // OKAY
                case (s_axi_araddr[4:2])
                    3'd0: s_axi_rdata <= regs[CTRL_IDX];
                    3'd1: s_axi_rdata <= regs[STAGE1_IDX];
                    3'd2: s_axi_rdata <= regs[STAGE2_IDX];
                    3'd3: s_axi_rdata <= regs[STAGE3_IDX];
                    3'd4: s_axi_rdata <= regs[THRESHOLD_IDX];
                    3'd5: s_axi_rdata <= regs[BRIGHTNESS_IDX];
                    3'd6: s_axi_rdata <= status_val;
                    default: s_axi_rdata <= 32'hDEAD_BEEF;
                endcase
            end else begin
                s_axi_arready <= 1'b0;
                if (s_axi_rready) s_axi_rvalid <= 1'b0;
            end
        end
    end

endmodule
