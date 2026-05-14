// rgb_to_gray_avg.sv
// RGB888 → Grayscale AXI4-Stream 필터 (단순 평균 방식)
// 1권 Chapter 22 -- RGB to Grayscale 설계 (실습 1 단계 A)
//
// 변환 공식 (1/3 근사 — 85/256):
//   sum  = R + G + B          (최대 765, 10비트)
//   Gray = (sum × 85) >> 8    (1/3 ≈ 85/256, 오차 < 0.4%)
//
// 비교 대상: rgb_to_gray.sv (BT.601 가중치 방식)
// 시각 품질 차이를 실습에서 직접 비교한다.
//
// 포트 인터페이스는 rgb_to_gray.sv와 동일하므로
// Ch20 Testbench DUT를 그대로 교체하여 시뮬레이션 가능.

module rgb_to_gray_avg #(
    parameter int IMG_WIDTH   = 1280,
    parameter int IMG_HEIGHT  = 720,
    parameter int DATA_WIDTH  = 24,
    parameter int TUSER_WIDTH = 1
) (
    input  logic                    aclk,
    input  logic                    aresetn,

    // 필터 Enable (1: 단순 평균 Grayscale, 0: RGB Bypass)
    input  logic                    filter_enable,

    // Slave 포트 (RGB888 입력)
    input  logic [DATA_WIDTH-1:0]   s_axis_tdata,
    input  logic                    s_axis_tvalid,
    output logic                    s_axis_tready,
    input  logic                    s_axis_tlast,
    input  logic [TUSER_WIDTH-1:0]  s_axis_tuser,

    // Master 포트 (RGB888 출력 — Grayscale 시 {G,G,G})
    output logic [DATA_WIDTH-1:0]   m_axis_tdata,
    output logic                    m_axis_tvalid,
    input  logic                    m_axis_tready,
    output logic                    m_axis_tlast,
    output logic [TUSER_WIDTH-1:0]  m_axis_tuser
);

    // ----------------------------------------------------------
    // 채널 분리 (조합 논리)
    // ----------------------------------------------------------
    logic [7:0] r_ch, g_ch, b_ch;
    assign r_ch = s_axis_tdata[23:16];
    assign g_ch = s_axis_tdata[15: 8];
    assign b_ch = s_axis_tdata[ 7: 0];

    // ----------------------------------------------------------
    // 단순 평균 연산 (조합 논리)
    //   방법: 1/3 ≈ 85/256
    //   sum3   = R + G + B        (10비트, 최대 765)
    //   div3   = sum3 × 85        (18비트, 최대 765×85=65025 < 2^17)
    //   gray_avg = div3 >> 8      (나누기 256 ≈ 나누기 3의 근사)
    //
    //   오차: |85/256 - 1/3| = |85/256 - 256/768| ≈ 0.003 (0.3%)
    // ----------------------------------------------------------
    logic  [9:0] sum3;      // R+G+B 합산 (최대 765)
    logic [17:0] div3;      // sum3 × 85 (최대 65025)
    logic  [7:0] gray_avg;  // 최종 Grayscale (8비트)

    always_comb begin
        sum3 = {2'b0, r_ch} + {2'b0, g_ch} + {2'b0, b_ch};  // 10비트

        // 1/3 근사: × 85 후 >> 8
        div3 = {8'b0, sum3} * 18'd85;  // 18비트 곱셈

        // Saturation: div3[17:8] 상위 10비트가 0이 아니면 256 이상
        // (실제로는 거의 발생하지 않으나 방어적 구현)
        if (|div3[17:8])
            gray_avg = 8'hFF;
        else
            gray_avg = div3[7:0];
    end

    // ----------------------------------------------------------
    // TREADY 논리
    // ----------------------------------------------------------
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    // ----------------------------------------------------------
    // 1단 파이프라인 레지스터
    // ----------------------------------------------------------
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= '0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                if (filter_enable)
                    m_axis_tdata <= {gray_avg, gray_avg, gray_avg};
                else
                    m_axis_tdata <= s_axis_tdata;

                m_axis_tvalid <= 1'b1;
                m_axis_tlast  <= s_axis_tlast;
                m_axis_tuser  <= s_axis_tuser;
            end else if (m_axis_tready) begin
                m_axis_tvalid <= 1'b0;
            end
        end
    end

endmodule
