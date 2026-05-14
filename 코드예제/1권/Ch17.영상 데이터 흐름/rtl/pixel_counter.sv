// pixel_counter.sv
// AXI4-Stream Video 픽셀 위치 카운터
// 1권 Chapter 17 -- 영상 데이터 흐름
//
// TUSER[0]=1: Frame Start (프레임 첫 번째 픽셀)
// TLAST=1   : Line End   (라인 마지막 픽셀)
//
// pixel_valid = TVALID & TREADY 조건에서만 카운터 동작
// -> Backpressure(TREADY=0) 상황에서 오동작 방지

module pixel_counter #(
    parameter int H_ACTIVE = 1280,   // 한 라인의 유효 픽셀 수
    parameter int V_ACTIVE = 720     // 유효 라인 수
)(
    input  logic        aclk,
    input  logic        aresetn,
    // AXI4-Stream 제어 신호
    input  logic        s_axis_tvalid,
    input  logic        s_axis_tready,
    input  logic        s_axis_tlast,
    input  logic [0:0]  s_axis_tuser,
    // 픽셀 위치 출력
    output logic [$clog2(H_ACTIVE)-1:0] pixel_x,  // 열 번호 (0 ~ H_ACTIVE-1)
    output logic [$clog2(V_ACTIVE)-1:0] pixel_y,  // 행 번호 (0 ~ V_ACTIVE-1)
    output logic        frame_start,  // 프레임 첫 픽셀 펄스 (1클럭)
    output logic        line_end      // 라인 마지막 픽셀 펄스 (1클럭)
);

    // 유효한 데이터 전송 여부: TVALID=1 이고 TREADY=1일 때만 실제 전송
    logic pixel_valid;
    assign pixel_valid = s_axis_tvalid & s_axis_tready;

    // Frame Start 및 Line End 출력
    assign frame_start = pixel_valid & s_axis_tuser[0];
    assign line_end    = pixel_valid & s_axis_tlast;

    // 픽셀 열(X) 카운터
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            pixel_x <= '0;
        end else if (pixel_valid) begin
            if (s_axis_tlast)
                pixel_x <= '0;           // 라인 끝 -> 다음 라인의 첫 픽셀
            else
                pixel_x <= pixel_x + 1;  // 다음 픽셀로 이동
        end
    end

    // 픽셀 행(Y) 카운터
    // TUSER[0]=1 (Frame Start)이 TLAST보다 높은 우선순위를 가짐
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            pixel_y <= '0;
        end else if (pixel_valid) begin
            if (s_axis_tuser[0])
                pixel_y <= '0;           // Frame Start -> 첫 번째 라인
            else if (s_axis_tlast)
                pixel_y <= pixel_y + 1;  // 라인 끝 -> 다음 라인으로
        end
    end

endmodule
