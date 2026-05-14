// =============================================================================
// tb_conv_layer.sv
// Conv Layer 통합 테스트벤치
//
// 교재: 2권 Chapter 26. Multi-channel과 Multiple Filter
// 섹션: 26.7 Multi-channel 검증, 26.8 Multiple Filter 검증
//
// 검증 시나리오:
//   시나리오 1: C_in=1, C_out=1 (단일 채널, 단일 필터) — 기본 동작 확인
//   시나리오 2: C_in=3, C_out=1 (RGB 입력, 단일 출력) — 채널 누산 검증
//   시나리오 3: C_in=1, C_out=4 (Grayscale 입력, 다중 출력) — 출력 채널 루프
//   시나리오 4: C_in=8, C_out=8 (대표 레이어) — 전체 동작
//
// 실행 방법:
//   vsim -voptargs=+acc tb_conv_layer -GSIM_SCENARIO=1
//   (SIM_SCENARIO: 1~4)
//
// Python Golden Model:
//   conv_layer_golden.py 실행 후 생성된 .hex 파일을 사용
//   python conv_layer_golden.py --scenario 1
// =============================================================================

`timescale 1ns/1ps

module tb_conv_layer;

// =============================================================================
// 파라미터 (시나리오 1 기본값)
// =============================================================================
parameter int C_IN    = 1;
parameter int C_OUT   = 1;
parameter int H_IN    = 8;    // 시뮬레이션 속도를 위해 28 대신 8 사용
parameter int W_IN    = 8;
parameter int K       = 3;
parameter int STRIDE  = 1;
parameter int PAD     = 1;

localparam int H_OUT      = (H_IN + 2*PAD - K) / STRIDE + 1;
localparam int W_OUT      = (W_IN + 2*PAD - K) / STRIDE + 1;
localparam int FMAP_DEPTH = C_IN * H_IN * W_IN;
localparam int WBUF_DEPTH = C_OUT * C_IN * K * K;
localparam int OUT_DEPTH  = C_OUT * H_OUT * W_OUT;
localparam int FMAP_AW    = $clog2(FMAP_DEPTH);
localparam int WBUF_AW    = $clog2(WBUF_DEPTH);
localparam int OUT_AW     = $clog2(OUT_DEPTH);
localparam int BIAS_AW    = (C_OUT > 1) ? $clog2(C_OUT) : 1;
localparam int COUT_W     = (C_OUT > 1) ? $clog2(C_OUT) : 1;
localparam int CIN_W      = (C_IN  > 1) ? $clog2(C_IN)  : 1;

// =============================================================================
// 클럭 및 리셋
// =============================================================================
logic clk  = 1'b0;
logic rst_n;

always #5 clk = ~clk;   // 100MHz

initial begin
    rst_n = 1'b0;
    repeat(5) @(posedge clk);
    rst_n = 1'b1;
end

// =============================================================================
// DUT 포트 신호
// =============================================================================
logic               start;
logic               done;
logic               fmap_rd_en;
logic [FMAP_AW-1:0] fmap_rd_addr;
logic signed [7:0]  fmap_rd_data;
logic               wbuf_wr_en;
logic [WBUF_AW-1:0] wbuf_wr_addr;
logic [7:0]         wbuf_wr_data;
logic [BIAS_AW-1:0] bias_addr;
logic signed [15:0] bias_data;
logic               out_wen;
logic [OUT_AW-1:0]  out_addr;
logic signed [7:0]  out_wdata;

// =============================================================================
// 내부 메모리 (테스트벤치 모델)
// =============================================================================
logic signed [7:0]  fmap_mem  [0:FMAP_DEPTH-1];
logic signed [7:0]  weight_mem[0:WBUF_DEPTH-1];
logic signed [15:0] bias_mem  [0:C_OUT-1];
logic signed [7:0]  out_mem   [0:OUT_DEPTH-1];      // DUT 출력 저장
logic signed [7:0]  golden_mem[0:OUT_DEPTH-1];      // Python Golden 기대값

// Feature Map 및 Weight 읽기 응답 모델
always_ff @(posedge clk) begin
    if (fmap_rd_en)
        fmap_rd_data <= fmap_mem[fmap_rd_addr];
    else
        fmap_rd_data <= 8'sh0;
end

always_comb begin
    bias_data = bias_mem[bias_addr];
end

// Output 캡처
always_ff @(posedge clk) begin
    if (out_wen) begin
        out_mem[out_addr] <= out_wdata;
    end
end

// =============================================================================
// DUT 인스턴스
// =============================================================================
`define SIMULATION
conv_layer #(
    .C_IN   (C_IN),
    .C_OUT  (C_OUT),
    .H_IN   (H_IN),
    .W_IN   (W_IN),
    .K      (K),
    .STRIDE (STRIDE),
    .PAD    (PAD)
) u_dut (
    .clk          (clk),
    .rst_n        (rst_n),
    .start        (start),
    .done         (done),
    .fmap_rd_en   (fmap_rd_en),
    .fmap_rd_addr (fmap_rd_addr),
    .fmap_rd_data (fmap_rd_data),
    .wbuf_wr_en   (wbuf_wr_en),
    .wbuf_wr_addr (wbuf_wr_addr),
    .wbuf_wr_data (wbuf_wr_data),
    .bias_addr    (bias_addr),
    .bias_data    (bias_data),
    .out_wen      (out_wen),
    .out_addr     (out_addr),
    .out_wdata    (out_wdata)
);

// =============================================================================
// 태스크: Weight 로딩
// =============================================================================
task automatic load_weights();
    for (int i = 0; i < WBUF_DEPTH; i++) begin
        @(posedge clk);
        wbuf_wr_en   <= 1'b1;
        wbuf_wr_addr <= WBUF_AW'(i);
        wbuf_wr_data <= weight_mem[i];
    end
    @(posedge clk);
    wbuf_wr_en <= 1'b0;
    $display("[TB] Weight 로딩 완료 (%0d개)", WBUF_DEPTH);
endtask

// =============================================================================
// 태스크: 시나리오 1 — C_in=1, C_out=1 단순 테스트
//   3×3 Identity 필터: 중앙 픽셀만 통과
// =============================================================================
task automatic scenario1_setup();
    // Feature Map: 순차값 (h*W_IN + w + 1)
    for (int c = 0; c < C_IN; c++) begin
        for (int h = 0; h < H_IN; h++) begin
            for (int w = 0; w < W_IN; w++) begin
                int idx = c * H_IN * W_IN + h * W_IN + w;
                fmap_mem[idx] = signed'(8'((h * W_IN + w + 1) % 128));
            end
        end
    end
    // Weight: Identity (중앙만 1, 나머지 0)
    for (int i = 0; i < WBUF_DEPTH; i++) weight_mem[i] = 8'sh0;
    weight_mem[4] = 8'sh1;  // K=3 기준 중앙 = r=1, s=1 → 인덱스 1*3+1=4
    // Bias: 0
    for (int k = 0; k < C_OUT; k++) bias_mem[k] = 16'sh0;
    $display("[TB] 시나리오 1 설정 완료 (Identity 필터)");
endtask

// =============================================================================
// 태스크: Golden 출력 파일 로드
// =============================================================================
task automatic load_golden(string filename);
    $readmemh(filename, golden_mem);
    $display("[TB] Golden 파일 로드: %s", filename);
endtask

// =============================================================================
// 태스크: 출력 비교
// =============================================================================
int pass_cnt, fail_cnt;

task automatic compare_output();
    pass_cnt = 0;
    fail_cnt = 0;
    for (int i = 0; i < OUT_DEPTH; i++) begin
        if (out_mem[i] === golden_mem[i]) begin
            pass_cnt++;
        end else begin
            fail_cnt++;
            if (fail_cnt <= 10) begin
                $display("[FAIL] idx=%0d: RTL=%0d, Golden=%0d",
                         i, $signed(out_mem[i]), $signed(golden_mem[i]));
            end
        end
    end
    if (fail_cnt == 0) begin
        $display("[PASS] 모든 픽셀 일치 (%0d개)", OUT_DEPTH);
    end else begin
        $display("[FAIL] %0d개 불일치 / 전체 %0d개", fail_cnt, OUT_DEPTH);
    end
endtask

// =============================================================================
// 메인 테스트 시퀀스
// =============================================================================
int timeout_cnt;
localparam int TIMEOUT = 1_000_000;   // 10ms @ 100MHz

initial begin
    // 초기화
    start        = 1'b0;
    wbuf_wr_en   = 1'b0;
    wbuf_wr_addr = '0;
    wbuf_wr_data = '0;

    // 리셋 해제 대기
    wait(rst_n == 1'b1);
    @(posedge clk);

    // ─────────────────────────────────────────────
    // 시나리오 1 실행
    // ─────────────────────────────────────────────
    $display("\n========================================");
    $display("시나리오 1: C_in=%0d, C_out=%0d, H=%0d×%0d, K=%0d",
             C_IN, C_OUT, H_IN, W_IN, K);
    $display("========================================");

    scenario1_setup();
    load_weights();

    // Golden 파일 시도 (없으면 비교 생략)
    if ($test$plusargs("golden"))
        load_golden("golden_scenario1.hex");

    // 시작
    @(posedge clk);
    start <= 1'b1;
    @(posedge clk);
    start <= 1'b0;

    // 완료 대기
    timeout_cnt = 0;
    while (!done && timeout_cnt < TIMEOUT) begin
        @(posedge clk);
        timeout_cnt++;
    end

    if (timeout_cnt >= TIMEOUT) begin
        $display("[ERROR] Timeout — done 신호 미수신");
        $finish;
    end

    $display("[TB] 레이어 완료 (소요 클럭: %0d)", timeout_cnt);

    // 비교 (Golden 파일이 있을 때만)
    if ($test$plusargs("golden"))
        compare_output();

    // ─────────────────────────────────────────────
    // 수동 출력 덤프 (첫 16픽셀)
    // ─────────────────────────────────────────────
    $display("\n출력 Feature Map (첫 %0d픽셀):", (OUT_DEPTH < 16) ? OUT_DEPTH : 16);
    for (int i = 0; i < ((OUT_DEPTH < 16) ? OUT_DEPTH : 16); i++) begin
        $write("%4d ", $signed(out_mem[i]));
        if ((i+1) % W_OUT == 0) $write("\n");
    end

    @(posedge clk);
    $display("\n[TB] 테스트 완료");
    $finish;
end

// =============================================================================
// Timeout Watchdog
// =============================================================================
initial begin
    #(TIMEOUT * 10);  // 최대 10ms
    $display("[ERROR] Global Timeout");
    $finish;
end

// =============================================================================
// 파형 덤프 (Vivado Simulator)
// =============================================================================
initial begin
    $dumpfile("tb_conv_layer.vcd");
    $dumpvars(0, tb_conv_layer);
end

endmodule


// =============================================================================
// Conv Core 3x3 BFM (Bus Functional Model)
// 실제 conv_core_3x3.sv를 대체하는 동작 모델
// 시뮬레이션 전용 — 합성 불가
// =============================================================================
`ifdef SIMULATION
module conv_core_3x3_bfm #(
    parameter int C_IN   = 1,
    parameter int H_IN   = 8,
    parameter int W_IN   = 8,
    parameter int K      = 3,
    parameter int PAD    = 1,
    parameter int STRIDE = 1,
    parameter int H_OUT  = (H_IN + 2*PAD - K) / STRIDE + 1,
    parameter int W_OUT  = (W_IN + 2*PAD - K) / STRIDE + 1,
    parameter int CIN_W  = (C_IN > 1) ? $clog2(C_IN) : 1,
    parameter int FMAP_AW = $clog2(C_IN * H_IN * W_IN),
    parameter int COUT_W = 1
) (
    input  logic               clk,
    input  logic               rst_n,
    input  logic               start,
    input  logic [CIN_W-1:0]   ch_sel,
    output logic [FMAP_AW-1:0] fmap_addr,
    input  logic signed [7:0]  fmap_data,
    output logic [COUT_W-1:0]  wbuf_k,
    output logic [CIN_W-1:0]   wbuf_c,
    output logic [1:0]         wbuf_r,
    output logic [1:0]         wbuf_s,
    input  logic signed [7:0]  wbuf_data,
    output logic               pix_valid,
    output logic signed [23:0] pix_data,
    output logic               done
);

// 동작 모델: start 후 H_OUT*W_OUT 클럭에 걸쳐 pix_valid를 어서트
// 실제 값은 0으로 출력 (테스트벤치 검증 시 실제 conv_core로 교체 필요)
logic running;
int   pix_cnt;

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        running   <= 1'b0;
        pix_cnt   <= 0;
        pix_valid <= 1'b0;
        pix_data  <= '0;
        done      <= 1'b0;
    end else begin
        done <= 1'b0;
        if (start) begin
            running <= 1'b1;
            pix_cnt <= 0;
        end
        if (running) begin
            pix_valid <= 1'b1;
            pix_data  <= 24'sh0;  // BFM: 0 출력 (실제 conv 계산 생략)
            if (pix_cnt >= H_OUT * W_OUT - 1) begin
                running   <= 1'b0;
                pix_valid <= 1'b0;
                done      <= 1'b1;
                pix_cnt   <= 0;
            end else begin
                pix_cnt <= pix_cnt + 1;
            end
        end
    end
end

assign fmap_addr = FMAP_AW'(ch_sel) * FMAP_AW'(H_IN * W_IN) + FMAP_AW'(pix_cnt);
assign wbuf_c    = ch_sel;
assign wbuf_k    = '0;
assign wbuf_r    = 2'(pix_cnt % K);
assign wbuf_s    = 2'(pix_cnt / K % K);

endmodule
`endif
