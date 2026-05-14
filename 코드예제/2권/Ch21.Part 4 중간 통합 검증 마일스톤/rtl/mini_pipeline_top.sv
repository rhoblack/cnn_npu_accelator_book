// =============================================================================
// mini_pipeline_top.sv
// 2권 Chapter 21: Part 4 중간 통합 검증 마일스톤
//
// 구성 블록:
//   1. addr_gen_cnn   (Ch20) : Feature Map / Weight 주소 생성
//   2. sdp_ram x2    (Ch18) : Feature Map / Weight BRAM Buffer
//   3. mac_array_3x3 (Ch17) : 3×3 MAC 어레이 (9개 MAC Unit 병렬, Ch16)
//   4. axis_fifo     (Ch19) : AXI4-Stream 출력 FIFO
//
// 데이터 흐름:
//   start → addr_gen_cnn → BRAM 읽기(1클럭) → [Shift Reg 9개 누산]
//        → mac_array_3x3(3클럭) → axis_fifo(1클럭) → m_tdata
//
// 전체 레이턴시: 9(누산) + 3(MAC) + 1(FIFO) + 1(BRAM) = 13클럭 (최초 출력)
// Throughput   : 파이프라인 충전 후 9클럭 당 1 출력 (1 픽셀)
//
// 파라미터:
//   IN_W / IN_H  : 입력 Feature Map 크기 (기본 28×28, MNIST)
//   K            : 커널 크기 (기본 3)
//   STRIDE       : 스트라이드 (기본 1)
//   PAD          : 패딩 활성화 (0=VALID, 1=SAME)
//   N_FILTERS    : 출력 필터 수 (기본 8)
//   DATA_W       : 입력 데이터 비트폭 (기본 8, INT8)
//   ACC_W        : 누산기 비트폭 (기본 32, INT32)
// =============================================================================

`timescale 1ns / 1ps

module mini_pipeline_top #(
    parameter int IN_W      = 28,
    parameter int IN_H      = 28,
    parameter int K         = 3,
    parameter int STRIDE    = 1,
    parameter int PAD       = 0,
    parameter int N_FILTERS = 8,
    parameter int DATA_W    = 8,
    parameter int ACC_W     = 32
) (
    input  logic  clk,
    input  logic  rst,
    input  logic  start,

    // BRAM 쓰기 인터페이스 (Testbench 초기화용)
    input  logic        fmap_we,
    input  logic [9:0]  fmap_waddr,
    input  logic [7:0]  fmap_wdata,
    input  logic        wt_we,
    input  logic [5:0]  wt_waddr,
    input  logic [7:0]  wt_wdata,

    // AXI4-Stream 출력
    output logic [ACC_W-1:0] m_tdata,
    output logic              m_tvalid,
    input  logic              m_tready,
    output logic              m_tlast,

    // 상태 신호
    output logic  busy,
    output logic  done
);

    // =========================================================================
    // 파생 파라미터
    // =========================================================================
    localparam int OUT_W = (IN_W - K + 2*PAD) / STRIDE + 1;
    localparam int OUT_H = (IN_H - K + 2*PAD) / STRIDE + 1;
    localparam int FMAP_DEPTH = IN_W * IN_H;        // 784
    localparam int WT_DEPTH   = N_FILTERS * K * K;  // 72

    // =========================================================================
    // 주소 생성기 신호
    // =========================================================================
    logic [9:0]  fmap_addr;
    logic        fmap_addr_valid;
    logic        is_pad;
    logic [5:0]  weight_addr;
    logic        weight_addr_valid;
    logic [12:0] output_addr;
    logic        output_addr_valid;

    addr_gen_cnn #(
        .IN_W      (IN_W),
        .IN_H      (IN_H),
        .K         (K),
        .STRIDE    (STRIDE),
        .PAD       (PAD),
        .N_FILTERS (N_FILTERS)
    ) u_addr_gen (
        .clk              (clk),
        .rst              (rst),
        .start            (start),
        .busy             (busy),
        .done             (done),
        .fmap_addr        (fmap_addr),
        .fmap_addr_valid  (fmap_addr_valid),
        .is_pad           (is_pad),
        .weight_addr      (weight_addr),
        .weight_addr_valid(weight_addr_valid),
        .output_addr      (output_addr),
        .output_addr_valid(output_addr_valid)
    );

    // =========================================================================
    // Feature Map BRAM Buffer
    // =========================================================================
    logic [DATA_W-1:0] fmap_dout;

    sdp_ram #(
        .DATA_W (DATA_W),
        .DEPTH  (FMAP_DEPTH)
    ) u_fmap_bram (
        .clka  (clk),
        .wea   (fmap_we),
        .addra (fmap_waddr),
        .dina  (fmap_wdata),
        .clkb  (clk),
        .enb   (fmap_addr_valid),
        .addrb (fmap_addr),
        .doutb (fmap_dout)
    );

    // =========================================================================
    // Weight BRAM Buffer
    // =========================================================================
    logic [DATA_W-1:0] wt_dout;

    sdp_ram #(
        .DATA_W (DATA_W),
        .DEPTH  (WT_DEPTH)
    ) u_wt_bram (
        .clka  (clk),
        .wea   (wt_we),
        .addra (wt_waddr),
        .dina  (wt_wdata),
        .clkb  (clk),
        .enb   (weight_addr_valid),
        .addrb (weight_addr),
        .doutb (wt_dout)
    );

    // =========================================================================
    // BRAM 읽기 레이턴시 보상 — 1클럭 등록
    // fmap_addr_valid를 1클럭 지연시켜 BRAM doutb 유효 타이밍에 맞춘다.
    // =========================================================================
    logic mac_en;
    logic mac_is_pad;

    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            mac_en     <= 1'b0;
            mac_is_pad <= 1'b0;
        end else begin
            mac_en     <= fmap_addr_valid;
            mac_is_pad <= is_pad;
        end
    end

    // 패딩 영역 처리: is_pad=1이면 픽셀 입력을 0으로 대체
    logic signed [DATA_W-1:0] mac_pixel;
    logic signed [DATA_W-1:0] mac_weight;

    assign mac_pixel  = mac_is_pad ? '0 : signed'(fmap_dout);
    assign mac_weight = signed'(wt_dout);

    // =========================================================================
    // 9-요소 Shift Register — MAC Array 입력 준비
    // 9클럭 동안 픽셀/가중치를 순차 수집 후 MAC Array에 한꺼번에 투입
    // (Part 5 Line Buffer 도입 후에는 이 블록이 제거됨)
    // =========================================================================
    logic signed [DATA_W-1:0] x_reg [0:8];
    logic signed [DATA_W-1:0] w_reg [0:8];
    logic [3:0] k_cnt;
    logic mac_array_en;

    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            k_cnt        <= 4'd0;
            mac_array_en <= 1'b0;
            for (int i = 0; i < 9; i++) begin
                x_reg[i] <= '0;
                w_reg[i] <= '0;
            end
        end else if (mac_en) begin
            x_reg[k_cnt] <= mac_pixel;
            w_reg[k_cnt] <= mac_weight;
            if (k_cnt == 4'd8) begin
                k_cnt        <= 4'd0;
                mac_array_en <= 1'b1;
            end else begin
                k_cnt        <= k_cnt + 1'b1;
                mac_array_en <= 1'b0;
            end
        end else begin
            mac_array_en <= 1'b0;
        end
    end

    // =========================================================================
    // MAC Array 3×3 (Ch17)
    // 9개 입력을 병렬로 받아 3클럭 파이프라인으로 누산 완료
    // =========================================================================
    logic signed [ACC_W-1:0] mac_sum_out;
    logic                    mac_valid_out;

    mac_array_3x3 #(
        .DATA_W (DATA_W),
        .ACC_W  (ACC_W)
    ) u_mac_array (
        .clk       (clk),
        .rst       (rst),
        .valid_in  (mac_array_en),
        .x         (x_reg),
        .w         (w_reg),
        .sum_out   (mac_sum_out),
        .valid_out (mac_valid_out)
    );

    // =========================================================================
    // Output FIFO — AXI4-Stream (Ch19)
    // mac_valid_out → s_tvalid / m_tdata로 출력
    // =========================================================================
    axis_fifo #(
        .DATA_W (ACC_W),
        .DEPTH  (16)
    ) u_out_fifo (
        .clk      (clk),
        .rst      (rst),
        .s_tdata  (mac_sum_out),
        .s_tvalid (mac_valid_out),
        .s_tready (),           // 교육용: 다운스트림 항상 준비 가정
        .s_tlast  (done),
        .m_tdata  (m_tdata),
        .m_tvalid (m_tvalid),
        .m_tready (m_tready),
        .m_tlast  (m_tlast),
        .full     (),
        .empty    (),
        .almost_full  (),
        .almost_empty (),
        .count    ()
    );

endmodule
