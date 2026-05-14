// axis_video_passthrough.sv
// AXI4-Stream Video Pass-through 기본 템플릿 (1클럭 파이프라인)
// 1권 Chapter 18 -- AXI4-Stream Video 신호
//
// 기능:
//   - AXI4-Stream Video 입력을 1클럭 지연 후 출력
//   - TDATA, TVALID, TREADY, TLAST, TUSER 모두 전달
//   - Backpressure: s_axis_tready = m_axis_tready
//
// 사용:
//   모든 영상 필터의 기본 골격으로 사용한다.
//   픽셀 처리는 "m_axis_tdata <= s_axis_tdata;" 부분을 수정한다.

module axis_video_passthrough #(
    parameter int TDATA_WIDTH = 24   // RGB888 기본값 (24비트)
)(
    input  logic                      aclk,
    input  logic                      aresetn,

    // Slave (입력) 포트
    input  logic [TDATA_WIDTH-1:0]    s_axis_tdata,
    input  logic                      s_axis_tvalid,
    output logic                      s_axis_tready,
    input  logic                      s_axis_tlast,
    input  logic                      s_axis_tuser,

    // Master (출력) 포트
    output logic [TDATA_WIDTH-1:0]    m_axis_tdata,
    output logic                      m_axis_tvalid,
    input  logic                      m_axis_tready,
    output logic                      m_axis_tlast,
    output logic                      m_axis_tuser
);

    // Backpressure: 출력이 받을 준비가 됐을 때만 입력도 받는다
    assign s_axis_tready = m_axis_tready;

    // 1클럭 파이프라인 레지스터
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= 1'b0;
            m_axis_tdata  <= '0;
        end else if (s_axis_tvalid && s_axis_tready) begin
            // ──────────────────────────────────────────────
            // 여기서 픽셀 처리를 수행한다.
            // Pass-through: 입력을 그대로 출력으로 복사
            // 다른 필터로 교체 시 이 라인만 수정하면 된다.
            // ──────────────────────────────────────────────
            m_axis_tdata  <= s_axis_tdata;   // 처리 없이 그대로 전달
            m_axis_tvalid <= s_axis_tvalid;
            m_axis_tlast  <= s_axis_tlast;
            m_axis_tuser  <= s_axis_tuser;
        end else if (m_axis_tvalid && m_axis_tready) begin
            // 데이터가 전송됐으나 새 데이터 없음 -> valid 클리어
            m_axis_tvalid <= 1'b0;
        end
    end

endmodule


// ===========================================================
// Grayscale 변환 참고 코드 (pass-through 대신 아래 라인 사용)
// ===========================================================
//
// logic [7:0] r_in, g_in, b_in, gray;
// assign r_in = s_axis_tdata[23:16];
// assign g_in = s_axis_tdata[15:8];
// assign b_in = s_axis_tdata[7:0];
// assign gray = (77*r_in + 150*g_in + 29*b_in) >> 8;
//   // Y = 0.299*R + 0.587*G + 0.114*B (정수 근사, 256 스케일)
//
// m_axis_tdata <= {gray, gray, gray};  // R=G=B=gray
