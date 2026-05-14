// axis_video_filter_with_ila.sv
// ILA Probe가 삽입된 AXI4-Stream Video 필터 (Grayscale 예시)
// 1권 Chapter 19 -- Video Stream 관찰과 ILA 디버깅
//
// mark_debug 속성을 사용한 ILA Probe 삽입 패턴:
//   1. 관찰할 신호를 dbg_* 중간 신호로 복사
//   2. (* mark_debug = "true" *) 속성 부여
//   3. Synthesis 후 Vivado Tools -> Set Up Debug에서 자동 감지
//
// 입/출력 양쪽 모두 Probe하여 필터 전후 차이를 비교 가능

module axis_video_filter_with_ila (
    input  logic        aclk,
    input  logic        aresetn,

    // Slave (입력) 포트
    input  logic [23:0] s_axis_tdata,
    input  logic        s_axis_tvalid,
    output logic        s_axis_tready,
    input  logic        s_axis_tlast,
    input  logic        s_axis_tuser,

    // Master (출력) 포트
    output logic [23:0] m_axis_tdata,
    output logic        m_axis_tvalid,
    input  logic        m_axis_tready,
    output logic        m_axis_tlast,
    output logic        m_axis_tuser
);

    // ─────────────────────────────────────────────────────
    // ILA Probe 신호 선언 (mark_debug 속성으로 ILA 자동 연결)
    // 입력(in) + 출력(out) 양방향 관찰
    // ─────────────────────────────────────────────────────
    (* mark_debug = "true" *) logic [23:0] dbg_in_tdata;
    (* mark_debug = "true" *) logic        dbg_in_tvalid;
    (* mark_debug = "true" *) logic        dbg_in_tready;
    (* mark_debug = "true" *) logic        dbg_in_tlast;
    (* mark_debug = "true" *) logic        dbg_in_tuser;

    (* mark_debug = "true" *) logic [23:0] dbg_out_tdata;
    (* mark_debug = "true" *) logic        dbg_out_tvalid;
    (* mark_debug = "true" *) logic        dbg_out_tready;
    (* mark_debug = "true" *) logic        dbg_out_tlast;
    (* mark_debug = "true" *) logic        dbg_out_tuser;

    // 디버그 신호를 실제 포트에 연결 (입력 관찰)
    assign dbg_in_tdata  = s_axis_tdata;
    assign dbg_in_tvalid = s_axis_tvalid;
    assign dbg_in_tready = s_axis_tready;
    assign dbg_in_tlast  = s_axis_tlast;
    assign dbg_in_tuser  = s_axis_tuser;

    // 디버그 신호를 실제 포트에 연결 (출력 관찰)
    assign dbg_out_tdata  = m_axis_tdata;
    assign dbg_out_tvalid = m_axis_tvalid;
    assign dbg_out_tready = m_axis_tready;
    assign dbg_out_tlast  = m_axis_tlast;
    assign dbg_out_tuser  = m_axis_tuser;

    // ─────────────────────────────────────────────────────
    // Backpressure 연결
    // ─────────────────────────────────────────────────────
    assign s_axis_tready = m_axis_tready;

    // ─────────────────────────────────────────────────────
    // Grayscale 필터 처리
    // Y = (77*R + 150*G + 29*B) >> 8
    // (0.299*R + 0.587*G + 0.114*B 의 256 스케일 정수 근사)
    // ─────────────────────────────────────────────────────
    logic [7:0]  r_ch, g_ch, b_ch, gray;
    logic [15:0] gray_sum;

    assign r_ch     = s_axis_tdata[23:16];
    assign g_ch     = s_axis_tdata[15:8];
    assign b_ch     = s_axis_tdata[7:0];
    assign gray_sum = (8'd77 * r_ch) + (8'd150 * g_ch) + (8'd29 * b_ch);
    assign gray     = gray_sum[15:8];

    // 파이프라인 레지스터 (1 클럭 지연)
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= 1'b0;
            m_axis_tdata  <= '0;
        end else if (s_axis_tvalid && s_axis_tready) begin
            m_axis_tdata  <= {gray, gray, gray};  // Grayscale 출력 (R=G=B=Y)
            m_axis_tvalid <= 1'b1;
            m_axis_tlast  <= s_axis_tlast;         // 라인 끝 신호 전달
            m_axis_tuser  <= s_axis_tuser;         // Frame Start 신호 전달
        end else if (m_axis_tvalid && m_axis_tready) begin
            m_axis_tvalid <= 1'b0;
        end
    end

endmodule
