// axis_video_checker.sv
// AXI4-Stream Video 프로토콜 검증 모듈 (시뮬레이션 전용)
// 1권 Chapter 18 -- AXI4-Stream Video 신호
//
// 기능:
//   - AXI4-Stream 프로토콜 규칙 위반을 자동 감지 (SVA Assertion)
//   - 프레임/라인/픽셀 카운터 (시뮬레이션 관찰용)
//
// 사용법:
//   Testbench에서 모니터링할 신호에 연결하여 인스턴스화한다.
//   `ifndef SYNTHESIS 블록으로 합성 시 자동 제외된다.
//
// 검증 규칙:
//   규칙 1: TVALID=1 후 TREADY=0이면 TVALID는 유지해야 함
//   규칙 2: TLAST=1이면 반드시 TVALID=1이어야 함
//   규칙 3: TUSER=1이면 반드시 TVALID=1이어야 함

module axis_video_checker #(
    parameter string MODULE_NAME = "axis_video"
)(
    input logic        aclk,
    input logic        aresetn,
    input logic [23:0] tdata,
    input logic        tvalid,
    input logic        tready,
    input logic        tlast,
    input logic        tuser
);

`ifndef SYNTHESIS

    // ──────────────────────────────────────────────────
    // 규칙 1: TVALID=1이면 TREADY=1이 될 때까지 유지
    //         (TVALID 중간에 0으로 내리면 안 됨)
    // ──────────────────────────────────────────────────
    TVALID_MUST_STAY_HIGH: assert property (
        @(posedge aclk) disable iff (!aresetn)
        (tvalid && !tready) |=> tvalid
    ) else $error("[%s] 프로토콜 위반: TVALID=1 후 TREADY=0인 상태에서 TVALID가 0으로 낮아짐",
                  MODULE_NAME);

    // ──────────────────────────────────────────────────
    // 규칙 2: TLAST=1이면 반드시 TVALID=1이어야 함
    // ──────────────────────────────────────────────────
    TLAST_ONLY_WITH_VALID: assert property (
        @(posedge aclk) disable iff (!aresetn)
        tlast |-> tvalid
    ) else $error("[%s] 프로토콜 위반: TLAST=1이지만 TVALID=0", MODULE_NAME);

    // ──────────────────────────────────────────────────
    // 규칙 3: TUSER=1이면 반드시 TVALID=1이어야 함
    // ──────────────────────────────────────────────────
    TUSER_ONLY_WITH_VALID: assert property (
        @(posedge aclk) disable iff (!aresetn)
        tuser |-> tvalid
    ) else $error("[%s] 프로토콜 위반: TUSER=1이지만 TVALID=0", MODULE_NAME);

    // ──────────────────────────────────────────────────
    // 통계 카운터 (시뮬레이션 관찰용)
    // ──────────────────────────────────────────────────
    int unsigned frame_count = 0;
    int unsigned line_count  = 0;
    int unsigned pixel_count = 0;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            frame_count <= 0;
            line_count  <= 0;
            pixel_count <= 0;
        end else if (tvalid && tready) begin
            pixel_count <= pixel_count + 1;
            if (tuser) begin
                frame_count <= frame_count + 1;
                line_count  <= 0;
                $display("[%s] Frame #%0d 시작  (총 픽셀: %0d)",
                         MODULE_NAME, frame_count + 1, pixel_count);
            end
            if (tlast) begin
                line_count <= line_count + 1;
            end
        end
    end

`endif  // SYNTHESIS

endmodule
