// video_passthrough_with_enable.sv
// Enable Register 포함 AXI4-Stream Video Pass-Through 필터
// 1권 Chapter 21 -- AXI4-Stream Video Filter 기본 구조
//
// 기능:
//   - filter_enable=1: 필터 처리 (여기서는 Pass-Through, Ch22에서 Grayscale로 교체)
//   - filter_enable=0: Bypass (원본 픽셀 그대로 통과)
//   - AXI GPIO IP로 PS에서 filter_enable 제어
//
// 포트 filter_enable 연결:
//   Block Design에서 AXI GPIO의 gpio_io_o[0] -> filter_enable

module video_passthrough_with_enable #(
    parameter int DATA_WIDTH  = 24,
    parameter int TUSER_WIDTH = 1
) (
    input  logic                    aclk,
    input  logic                    aresetn,

    // 필터 Enable (AXI GPIO gpio_io_o[0] 연결)
    input  logic                    filter_enable,

    // Slave 포트
    input  logic [DATA_WIDTH-1:0]   s_axis_tdata,
    input  logic                    s_axis_tvalid,
    output logic                    s_axis_tready,
    input  logic                    s_axis_tlast,
    input  logic [TUSER_WIDTH-1:0]  s_axis_tuser,

    // Master 포트
    output logic [DATA_WIDTH-1:0]   m_axis_tdata,
    output logic                    m_axis_tvalid,
    input  logic                    m_axis_tready,
    output logic                    m_axis_tlast,
    output logic [TUSER_WIDTH-1:0]  m_axis_tuser
);

    // 처리된 픽셀 (Pass-Through: 입력 그대로)
    // Ch22 이후에 이 부분을 실제 필터 로직으로 교체
    logic [DATA_WIDTH-1:0] filtered_pixel;
    assign filtered_pixel = s_axis_tdata;   // <- 실제 필터 로직으로 교체

    // TREADY 논리
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    // 파이프라인 레지스터 -- Enable/Bypass 분기 포함
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= '0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                // Enable 신호에 따라 필터 또는 Bypass 선택
                m_axis_tdata  <= filter_enable ? filtered_pixel : s_axis_tdata;
                m_axis_tvalid <= 1'b1;
                m_axis_tlast  <= s_axis_tlast;
                m_axis_tuser  <= s_axis_tuser;
            end else if (m_axis_tready) begin
                m_axis_tvalid <= 1'b0;
            end
        end
    end

endmodule
