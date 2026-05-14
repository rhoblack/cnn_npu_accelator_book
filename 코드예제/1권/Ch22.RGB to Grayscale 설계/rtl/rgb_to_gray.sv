// rgb_to_gray.sv
// RGB888 → Grayscale AXI4-Stream 필터
// 1권 Chapter 22 -- RGB to Grayscale 설계
//
// 변환 공식 (ITU-R BT.601 고정소수점 근사):
//   Gray = (R×77 + G×150 + B×29) >> 8
//   가중치: 0.299≈77/256, 0.587≈150/256, 0.114≈29/256
//   77+150+29 = 256 → 흰색(255,255,255) → Gray=255 (정확)
//
// 출력 포맷:
//   m_axis_tdata = {Gray[7:0], Gray[7:0], Gray[7:0]}  (24비트 RGB888)
//   HDMI TX IP(RGB888 기대)에 직접 연결 가능
//
// 파이프라인:
//   1단 (1클럭 레이턴시) — 곱셈 조합 + 레지스터 1개
//
// filter_enable 제어:
//   1 → Grayscale 변환 출력
//   0 → 원본 RGB Bypass 출력
//   AXI GPIO gpio_io_o[0] 연결 권장

module rgb_to_gray #(
    parameter int IMG_WIDTH   = 1280,   // 영상 가로 픽셀 수 (타이밍 확인용)
    parameter int IMG_HEIGHT  = 720,    // 영상 세로 픽셀 수 (타이밍 확인용)
    parameter int DATA_WIDTH  = 24,     // TDATA 비트폭 (RGB888: 24)
    parameter int TUSER_WIDTH = 1       // TUSER 비트폭 (SOF: 1)
) (
    input  logic                    aclk,
    input  logic                    aresetn,

    // 필터 Enable (AXI GPIO gpio_io_o[0] 연결)
    // 1: Grayscale 변환, 0: RGB Bypass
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
    // 채널 분리 (조합 논리, 레이턴시 0)
    // RGB888: TDATA[23:16]=R, [15:8]=G, [7:0]=B
    // ----------------------------------------------------------
    logic [7:0] r_ch, g_ch, b_ch;
    assign r_ch = s_axis_tdata[23:16];
    assign g_ch = s_axis_tdata[15: 8];
    assign b_ch = s_axis_tdata[ 7: 0];

    // ----------------------------------------------------------
    // BT.601 가중치 Grayscale 연산 (조합 논리)
    //   acc = R×77 + G×150 + B×29  (16비트 누산, 오버플로 방지)
    //   gray = acc >> 8 = acc[15:8]  (나누기 256)
    //   Saturation: acc[15:8] != 0 → 256 이상 → 255 클리핑
    // ----------------------------------------------------------
    logic [15:0] acc;
    logic  [7:0] gray_sat;

    always_comb begin
        // 16비트 누산 (8bit × 8bit = 16bit, 세 항 합산 시 최대 ~65280 < 2^16)
        acc = (16'(r_ch) * 8'd77)
            + (16'(g_ch) * 8'd150)
            + (16'(b_ch) * 8'd29);

        // 상위 바이트가 0이 아니면 256 이상 → Saturation
        // acc[15:8] != 0이면 acc >> 8 결과가 256 이상임
        if (|acc[15:8])
            gray_sat = 8'hFF;   // 255로 클리핑 (Saturation)
        else
            gray_sat = acc[7:0]; // 정상 범위: acc[15:8] >> 8 = acc[7:0]
        // 참고: 정상 가중치 합(256)에서 R=G=B=255 → acc=65280 → acc>>8=255
        //       gray_sat = 8'hFF 분기는 잘못된 가중치 사용 시 방어용
    end

    // ----------------------------------------------------------
    // TREADY 논리 (Backpressure 처리)
    //   출력 레지스터가 비어 있거나(!m_axis_tvalid)
    //   다운스트림이 수신 중이면(m_axis_tready) 새 입력 수용
    // ----------------------------------------------------------
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    // ----------------------------------------------------------
    // 1단 파이프라인 레지스터
    //   핸드셰이크(tvalid & tready) 완료 시 결과를 출력 레지스터에 저장
    //   Backpressure(m_tvalid=1, m_tready=0) 시 홀드
    // ----------------------------------------------------------
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= '0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                // filter_enable에 따라 Grayscale 또는 Bypass 선택
                if (filter_enable)
                    // Grayscale: 세 채널에 동일한 Gray 값 복제
                    // HDMI TX IP가 RGB888을 기대하므로 24비트로 확장
                    m_axis_tdata <= {gray_sat, gray_sat, gray_sat};
                else
                    // Bypass: 원본 RGB 데이터 통과
                    m_axis_tdata <= s_axis_tdata;

                m_axis_tvalid <= 1'b1;
                m_axis_tlast  <= s_axis_tlast;   // 라인 끝 신호 동기화
                m_axis_tuser  <= s_axis_tuser;   // Frame Start 신호 동기화
            end else if (m_axis_tready) begin
                // 출력 수신 완료, 새 입력 없음 → 유효 플래그 내림
                m_axis_tvalid <= 1'b0;
            end
            // m_tvalid=1, m_tready=0: 홀드 (아무것도 하지 않음)
        end
    end

endmodule
