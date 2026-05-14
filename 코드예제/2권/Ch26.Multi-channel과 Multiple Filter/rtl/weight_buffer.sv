// =============================================================================
// weight_buffer.sv
// Weight Buffer: 4D Weight Tensor [C_out][C_in][KH][KW]를 1D BRAM에 매핑
//
// 교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
// 섹션: 26.5 Weight Buffer 구조
//
// 주소 공식: addr = k*(C_IN*K*K) + c*(K*K) + r*K + s
// 데이터 폭: INT8 (8비트 signed)
// BRAM 타입: Simple Dual Port (Write: PS/AXI, Read: Conv Core)
// =============================================================================

module weight_buffer #(
    parameter int C_OUT = 8,    // 출력 채널 수
    parameter int C_IN  = 1,    // 입력 채널 수
    parameter int K     = 3,    // 커널 크기 (K×K 정방형 가정)
    // 내부 파생 파라미터
    parameter int DEPTH = C_OUT * C_IN * K * K,
    parameter int ADDR_W = $clog2(DEPTH),
    parameter int COUT_W = (C_OUT > 1) ? $clog2(C_OUT) : 1,
    parameter int CIN_W  = (C_IN  > 1) ? $clog2(C_IN)  : 1
) (
    input  logic               clk,
    input  logic               rst_n,
    // ------------------------------------------------------------------
    // Write Port: PS(ARM)가 학습된 Weight를 로딩할 때 사용
    // (AXI BRAM Controller 또는 AXI4-Lite → 이 포트로 연결)
    // ------------------------------------------------------------------
    input  logic               wr_en,
    input  logic [ADDR_W-1:0]  wr_addr,
    input  logic [7:0]         wr_data,   // INT8 signed
    // ------------------------------------------------------------------
    // Read Port A: 4D 인덱스 기반 접근 (Conv Core 사용)
    // ------------------------------------------------------------------
    input  logic [COUT_W-1:0]  rd_k,      // 출력 채널 인덱스
    input  logic [CIN_W-1:0]   rd_c,      // 입력 채널 인덱스
    input  logic [1:0]         rd_r,      // 커널 행 (0~K-1)
    input  logic [1:0]         rd_s,      // 커널 열 (0~K-1)
    input  logic               rd_en,     // 읽기 인에이블
    output logic [7:0]         rd_data,   // INT8 signed 출력
    output logic               rd_valid   // 출력 유효 (rd_en 후 2클럭)
);

// =============================================================================
// 파라미터 검사
// =============================================================================
initial begin
    if (K < 1 || K > 7) begin
        $error("weight_buffer: K must be 1..7, got %0d", K);
        $finish;
    end
    if (C_OUT < 1 || C_OUT > 256) begin
        $error("weight_buffer: C_OUT must be 1..256, got %0d", C_OUT);
        $finish;
    end
end

// =============================================================================
// 내부 BRAM (합성 시 Xilinx BRAM36으로 추론)
// =============================================================================
logic [7:0] mem [0:DEPTH-1];

// =============================================================================
// 4D 인덱스 → 1D 주소 변환 (조합 논리)
// =============================================================================
logic [ADDR_W-1:0] rd_addr_raw;

always_comb begin
    // addr = k*(C_IN*K*K) + c*(K*K) + r*K + s
    rd_addr_raw = (ADDR_W)'(rd_k) * (ADDR_W)'(C_IN * K * K)
                + (ADDR_W)'(rd_c) * (ADDR_W)'(K * K)
                + (ADDR_W)'(rd_r) * (ADDR_W)'(K)
                + (ADDR_W)'(rd_s);
end

// =============================================================================
// Write Port: 동기 쓰기
// =============================================================================
always_ff @(posedge clk) begin
    if (wr_en) begin
        mem[wr_addr] <= wr_data;
    end
end

// =============================================================================
// Read Port: 동기 읽기 (레이턴시 2클럭)
// Xilinx BRAM SDP: 읽기 등록(registered output) 모드 → 1클럭 레이턴시
// 여기서는 안전하게 2클럭 파이프라인으로 구현
// =============================================================================
logic [7:0]         rd_data_r1;
logic               rd_valid_r1, rd_valid_r2;

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        rd_data_r1  <= '0;
        rd_valid_r1 <= 1'b0;
        rd_data     <= '0;
        rd_valid_r2 <= 1'b0;
        rd_valid    <= 1'b0;
    end else begin
        // 클럭 1: BRAM 읽기
        rd_data_r1  <= mem[rd_addr_raw];
        rd_valid_r1 <= rd_en;
        // 클럭 2: 출력 레지스터
        rd_data     <= rd_data_r1;
        rd_valid_r2 <= rd_valid_r1;
        rd_valid    <= rd_valid_r2;
    end
end

// =============================================================================
// 초기화 (시뮬레이션용 — 합성 시 COE 파일로 대체)
// =============================================================================
`ifdef SIMULATION
initial begin
    for (int i = 0; i < DEPTH; i++) begin
        mem[i] = 8'h00;
    end
end
`endif

endmodule
