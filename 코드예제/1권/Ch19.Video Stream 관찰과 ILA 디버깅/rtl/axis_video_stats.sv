// axis_video_stats.sv
// AXI4-Stream Video 통계 수집 모듈
// 1권 Chapter 19 -- Video Stream 관찰과 ILA 디버깅
//
// 기능:
//   - 프레임 카운터 (TUSER=1 감지)
//   - 라인 카운터 (TLAST=1 감지)
//   - 픽셀 카운터 (Handshake 완료 감지)
//   - Backpressure 카운터 (TVALID=1 & TREADY=0 사이클)
//   - 최대 연속 Backpressure 길이
//
// 사용:
//   스트림 신호에 탭으로 연결 (스트림에 영향 없음, 관찰 전용)
//
// 시뮬레이션: $display로 프레임 완료 시 통계 출력
// 하드웨어: 출력 포트를 AXI4-Lite Register로 연결하여 PS에서 읽기 가능

module axis_video_stats #(
    parameter int COUNTER_WIDTH = 32,
    parameter int V_ACTIVE      = 720    // 프레임 완료 감지용 라인 수
)(
    input  logic        aclk,
    input  logic        aresetn,
    input  logic        clear,           // 1-사이클 펄스로 카운터 리셋

    // 관찰할 스트림 신호 (스트림에 영향 없음)
    input  logic        tvalid,
    input  logic        tready,
    input  logic        tlast,
    input  logic        tuser,

    // 통계 출력
    output logic [COUNTER_WIDTH-1:0] frame_count,    // 수신된 프레임 수
    output logic [COUNTER_WIDTH-1:0] line_count,     // 수신된 총 라인 수
    output logic [COUNTER_WIDTH-1:0] pixel_count,    // 수신된 총 픽셀 수
    output logic [COUNTER_WIDTH-1:0] bp_count,       // Backpressure 발생 사이클 수
    output logic [COUNTER_WIDTH-1:0] bp_max_len      // 최대 연속 Backpressure 길이
);

    // 유효한 전송 사이클 (Handshake 완료)
    logic pixel_fire;
    assign pixel_fire = tvalid & tready;

    // 현재 연속 Backpressure 지속 길이
    logic [COUNTER_WIDTH-1:0] bp_current;

    always_ff @(posedge aclk) begin
        if (!aresetn || clear) begin
            frame_count <= '0;
            line_count  <= '0;
            pixel_count <= '0;
            bp_count    <= '0;
            bp_max_len  <= '0;
            bp_current  <= '0;
        end else begin
            // 픽셀/라인/프레임 카운터
            if (pixel_fire) begin
                pixel_count <= pixel_count + 1;

                // Frame Start 감지 (TUSER=1)
                if (tuser)
                    frame_count <= frame_count + 1;

                // Line End 감지 (TLAST=1)
                if (tlast)
                    line_count <= line_count + 1;
            end

            // Backpressure 카운터 (TVALID=1이고 TREADY=0인 사이클)
            if (tvalid && !tready) begin
                bp_count   <= bp_count + 1;
                bp_current <= bp_current + 1;
                // 최대 길이 갱신
                if (bp_current + 1 > bp_max_len)
                    bp_max_len <= bp_current + 1;
            end else begin
                bp_current <= '0;   // Backpressure 해제 시 초기화
            end
        end
    end

`ifndef SYNTHESIS
    // 시뮬레이션 시 프레임 완료마다 통계 출력
    // (720번째 라인이 완료될 때마다 출력)
    always @(posedge aclk) begin
        if (pixel_fire && tlast &&
            (line_count % COUNTER_WIDTH'(V_ACTIVE) == COUNTER_WIDTH'(V_ACTIVE - 1))) begin
            $display("[Stats] Frame %0d 완료 | 라인: %0d | 픽셀: %0d | BP사이클: %0d | 최대BP: %0d",
                     frame_count, line_count, pixel_count, bp_count, bp_max_len);
        end
    end
`endif

endmodule
