// =============================================================================
// psum_bram.sv
// Partial Sum BRAM: INT32 누산 버퍼 (H_out × W_out 공간)
//
// 교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
// 섹션: 26.2 Partial Sum 저장
//
// 동작: Read-Modify-Write 패턴 지원
//   - 읽기 레이턴시: 2클럭 (SDP BRAM registered output)
//   - 쓰기: 1클럭 동기 쓰기
//   - clear: 전체를 0으로 초기화 (채널 루프 시작 전)
// =============================================================================

module psum_bram #(
    parameter int H_OUT  = 28,   // 출력 Feature Map 높이
    parameter int W_OUT  = 28,   // 출력 Feature Map 너비
    parameter int DEPTH  = H_OUT * W_OUT,
    parameter int ADDR_W = $clog2(DEPTH)
) (
    input  logic               clk,
    input  logic               rst_n,
    // ------------------------------------------------------------------
    // 초기화 포트: clear=1이면 addr에 0을 쓴다
    // ------------------------------------------------------------------
    input  logic               clear,       // 1클럭 펄스 또는 유지 신호
    input  logic [ADDR_W-1:0]  clear_addr,  // 초기화할 주소
    // ------------------------------------------------------------------
    // 쓰기 포트
    // ------------------------------------------------------------------
    input  logic               wr_en,
    input  logic [ADDR_W-1:0]  wr_addr,
    input  logic signed [31:0] wr_data,     // INT32 Partial Sum
    // ------------------------------------------------------------------
    // 읽기 포트
    // ------------------------------------------------------------------
    input  logic               rd_en,
    input  logic [ADDR_W-1:0]  rd_addr,
    output logic signed [31:0] rd_data,     // INT32 Partial Sum
    output logic               rd_valid     // 읽기 유효 (rd_en 후 2클럭)
);

// =============================================================================
// 내부 BRAM (INT32 × DEPTH)
// =============================================================================
logic signed [31:0] mem [0:DEPTH-1];

// =============================================================================
// 쓰기 포트 (동기, clear 우선)
// =============================================================================
always_ff @(posedge clk) begin
    if (clear) begin
        mem[clear_addr] <= 32'sh0;
    end else if (wr_en) begin
        mem[wr_addr] <= wr_data;
    end
end

// =============================================================================
// 읽기 포트 (2클럭 파이프라인)
// =============================================================================
logic signed [31:0] rd_data_r1;
logic               rd_valid_r1;

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        rd_data_r1 <= 32'sh0;
        rd_valid_r1 <= 1'b0;
        rd_data     <= 32'sh0;
        rd_valid    <= 1'b0;
    end else begin
        // 클럭 1
        rd_data_r1  <= mem[rd_addr];
        rd_valid_r1 <= rd_en;
        // 클럭 2
        rd_data     <= rd_data_r1;
        rd_valid    <= rd_valid_r1;
    end
end

// =============================================================================
// 초기화
// =============================================================================
`ifdef SIMULATION
initial begin
    for (int i = 0; i < DEPTH; i++) begin
        mem[i] = 32'sh0;
    end
end
`endif

endmodule
