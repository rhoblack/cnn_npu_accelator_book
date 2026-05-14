// video_passthrough.sv
// AXI4-Stream Video Pass-Through 필터 (1클럭 파이프라인)
// 1권 Chapter 21 -- AXI4-Stream Video Filter 기본 구조
//
// 기능:
//   - 입력 픽셀을 1 클럭 지연하여 그대로 출력 (Pass-Through)
//   - TUSER/TLAST/TVALID를 데이터와 동일하게 지연 (타이밍 동기화)
//   - s_axis_tready = !m_axis_tvalid || m_axis_tready (SKID 방지)
//
// 사용:
//   Ch22~Ch25 필터의 기본 골격. 픽셀 처리 부분만 교체하면 된다.
//   Ch20 Testbench (tb_video_filter.sv) DUT로 직접 연결 가능.

module video_passthrough #(
    parameter int DATA_WIDTH  = 24,    // 픽셀 비트폭 (RGB888: 24)
    parameter int TUSER_WIDTH = 1      // TUSER 비트폭 (SOF: 1)
) (
    // 클럭 / 리셋
    input  logic                    aclk,
    input  logic                    aresetn,

    // Slave (입력) 포트
    input  logic [DATA_WIDTH-1:0]   s_axis_tdata,
    input  logic                    s_axis_tvalid,
    output logic                    s_axis_tready,
    input  logic                    s_axis_tlast,
    input  logic [TUSER_WIDTH-1:0]  s_axis_tuser,

    // Master (출력) 포트
    output logic [DATA_WIDTH-1:0]   m_axis_tdata,
    output logic                    m_axis_tvalid,
    input  logic                    m_axis_tready,
    output logic                    m_axis_tlast,
    output logic [TUSER_WIDTH-1:0]  m_axis_tuser
);

    // TREADY 논리:
    //   출력 레지스터가 비어 있거나(!m_axis_tvalid)
    //   다운스트림이 데이터를 받고 있으면(m_axis_tready) 입력 수용
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    // 1단 파이프라인 레지스터
    //   핸드셰이크(tvalid & tready) 완료 시 새 픽셀 로드
    //   Backpressure(m_tvalid=1, m_tready=0) 시 홀드
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= '0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                // 핸드셰이크 완료 -- 새 픽셀 로드
                // ─────────────────────────────────────────────────
                // 픽셀 처리 로직 삽입 위치:
                //   m_axis_tdata <= process(s_axis_tdata);
                // Pass-Through: 데이터 그대로
                // ─────────────────────────────────────────────────
                m_axis_tdata  <= s_axis_tdata;   // Pass-Through
                m_axis_tvalid <= 1'b1;
                m_axis_tlast  <= s_axis_tlast;   // 라인 끝 신호 동기화
                m_axis_tuser  <= s_axis_tuser;   // Frame Start 신호 동기화
            end else if (m_axis_tready) begin
                // 출력이 수신됨 -- 입력 없으므로 유효 플래그 내림
                m_axis_tvalid <= 1'b0;
            end
            // m_tvalid=1, m_tready=0: 홀드 (아무것도 하지 않음)
        end
    end

endmodule
