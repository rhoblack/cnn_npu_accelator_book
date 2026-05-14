// =============================================================================
// ff2_sync.sv
// 2FF Synchronizer — CDC 단일 비트 동기화
// 2권 Chapter 14 — 재사용 가능한 RTL 설계 스타일
// =============================================================================
// 용도: 서로 다른 클럭 도메인 간 1비트 제어 신호 동기화
// 주의: 다비트 데이터 버스에는 사용 금지 (Gray Code 또는 CDC FIFO 사용)
// =============================================================================

`timescale 1ns/1ps

module ff2_sync #(
    parameter int  WIDTH     = 1,
    parameter logic RESET_VAL = 1'b0
) (
    input  logic             clk_dst,   // 목적지 클럭 도메인
    input  logic             rst_dst,   // 목적지 도메인 동기 리셋
    input  logic [WIDTH-1:0] d,         // 출발지 도메인 신호
    output logic [WIDTH-1:0] q          // 동기화된 출력 (2클럭 지연)
);

    // Vivado: 메타안정성 해결을 위한 합성 속성
    (* ASYNC_REG = "TRUE" *)
    logic [WIDTH-1:0] sync_r1;
    (* ASYNC_REG = "TRUE" *)
    logic [WIDTH-1:0] sync_r2;

    always_ff @(posedge clk_dst) begin
        if (rst_dst) begin
            sync_r1 <= {WIDTH{RESET_VAL}};
            sync_r2 <= {WIDTH{RESET_VAL}};
        end else begin
            sync_r1 <= d;        // 1단 FF: 메타안정성 발생 가능
            sync_r2 <= sync_r1;  // 2단 FF: MTBF 대폭 향상
        end
    end

    assign q = sync_r2;

endmodule
