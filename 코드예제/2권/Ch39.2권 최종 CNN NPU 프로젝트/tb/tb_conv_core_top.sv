// =============================================================================
// tb_conv_core_top.sv
// Level 1: Convolution Core 단독 Testbench
// 입력: Python 생성 .mem 파일 (input_fm.mem, weight.mem, bias.mem, expected_output.mem)
// 검증: Conv + ReLU + MaxPool 출력과 Python Golden Model bit-exact 비교
// =============================================================================

`timescale 1ns / 1ps

module tb_conv_core_top;

  // -------------------------------------------------------------------------
  // 파라미터
  // -------------------------------------------------------------------------
  parameter int IMG_H       = 28;
  parameter int IMG_W       = 28;
  parameter int NUM_FILTERS = 8;
  parameter int NUM_CHANNELS = 1;
  parameter int KER_SIZE    = 3;
  parameter int CLK_PERIOD  = 10;  // 100MHz

  // MaxPooling(2x2, stride=2) 후 출력 크기 (same padding 기준)
  parameter int OUT_H = IMG_H / 2;  // 14
  parameter int OUT_W = IMG_W / 2;  // 14

  // -------------------------------------------------------------------------
  // 클럭 / 리셋
  // -------------------------------------------------------------------------
  logic clk = 0;
  logic rst_n = 0;

  always #(CLK_PERIOD / 2) clk = ~clk;

  // -------------------------------------------------------------------------
  // 메모리 배열 (Python 생성 파일 로드)
  // -------------------------------------------------------------------------
  // 입력 Feature Map: 28×28 = 784 바이트
  logic [7:0] input_fm_mem [0:IMG_H*IMG_W-1];

  // Weight: 필터×채널×커널행×커널열 = 8×1×3×3 = 72 바이트
  logic signed [7:0] weight_mem [0:NUM_FILTERS*NUM_CHANNELS*KER_SIZE*KER_SIZE-1];

  // Bias: 필터당 INT32 = 8×4 = 32 바이트 (mem 파일에 4바이트씩 저장)
  logic signed [31:0] bias_mem [0:NUM_FILTERS-1];

  // 기대 출력: MaxPool 후 14×14×8 = 1568 바이트
  logic [7:0] expected_out [0:OUT_H*OUT_W*NUM_FILTERS-1];

  // -------------------------------------------------------------------------
  // DUT 인터페이스 신호
  // -------------------------------------------------------------------------
  // 입력 픽셀 스트림 (1픽셀/클럭)
  logic signed [7:0] dut_in_pixel;
  logic              dut_in_valid;
  logic              dut_in_ready;

  // 가중치 로드 인터페이스
  logic signed [7:0]  dut_w_data;
  logic [6:0]         dut_w_addr;  // 72개 가중치 → 7bit
  logic               dut_w_wr;

  // 바이어스 로드 인터페이스
  logic signed [31:0] dut_b_data;
  logic [2:0]         dut_b_addr;  // 8개 필터 → 3bit
  logic               dut_b_wr;

  // 출력
  logic signed [7:0]  dut_out_pixel;
  logic [2:0]         dut_out_filter;  // 현재 필터 인덱스
  logic               dut_out_valid;

  // -------------------------------------------------------------------------
  // DUT 인스턴스
  // -------------------------------------------------------------------------
  conv_core_top #(
    .IMG_H        (IMG_H),
    .IMG_W        (IMG_W),
    .NUM_FILTERS  (NUM_FILTERS),
    .NUM_CHANNELS (NUM_CHANNELS),
    .KER_SIZE     (KER_SIZE)
  ) dut (
    .clk          (clk),
    .rst_n        (rst_n),
    // 입력
    .in_pixel     (dut_in_pixel),
    .in_valid     (dut_in_valid),
    .in_ready     (dut_in_ready),
    // 가중치/바이어스 로드
    .w_data       (dut_w_data),
    .w_addr       (dut_w_addr),
    .w_wr         (dut_w_wr),
    .b_data       (dut_b_data),
    .b_addr       (dut_b_addr),
    .b_wr         (dut_b_wr),
    // 출력
    .out_pixel    (dut_out_pixel),
    .out_filter   (dut_out_filter),
    .out_valid    (dut_out_valid)
  );

  // -------------------------------------------------------------------------
  // 검증 카운터
  // -------------------------------------------------------------------------
  int out_pixel_idx = 0;
  int error_count   = 0;
  int total_count   = 0;
  int lsb1_count    = 0;  // ±1 LSB 이내 오차 수

  // -------------------------------------------------------------------------
  // 초기화 및 메모리 로드
  // -------------------------------------------------------------------------
  initial begin
    // .mem 파일 로드 (경로를 실제 환경에 맞게 수정)
    $readmemh("input_fm.mem",    input_fm_mem);
    $readmemh("weight.mem",      weight_mem);
    $readmemh("bias.mem",        bias_mem);
    $readmemh("expected_out.mem",expected_out);

    $display("=== Level 1: Conv Core Testbench Start ===");
    $display("  IMG: %0dx%0d, Filters: %0d, Channels: %0d",
              IMG_H, IMG_W, NUM_FILTERS, NUM_CHANNELS);

    // 리셋
    rst_n = 0;
    dut_in_valid = 0;
    dut_w_wr     = 0;
    dut_b_wr     = 0;
    repeat(5) @(posedge clk);
    rst_n = 1;
    @(posedge clk);

    // 가중치 로드
    load_weights();

    // 바이어스 로드
    load_biases();

    // 입력 Feature Map 전송
    send_input();

    // 결과 수집은 병행 블록에서 처리
    // 모든 출력 픽셀이 수집될 때까지 대기
    wait(total_count == OUT_H * OUT_W * NUM_FILTERS);

    // 최종 결과 출력
    @(posedge clk);
    $display("=== Level 1: 검증 결과 ===");
    $display("  Total pixels checked: %0d", total_count);
    $display("  Exact match:          %0d", total_count - error_count - lsb1_count);
    $display("  ±1 LSB match:         %0d", lsb1_count);
    $display("  Error (>±1 LSB):      %0d", error_count);

    if (error_count == 0) begin
      $display("[PASS] Level 1: Conv Core bit-exact or ±1LSB PASS");
    end else begin
      $display("[FAIL] Level 1: Error count = %0d (threshold: 0)", error_count);
    end

    $finish;
  end

  // -------------------------------------------------------------------------
  // 출력 수집 및 비교 (병행 블록)
  // -------------------------------------------------------------------------
  initial begin
    @(posedge rst_n);
    forever begin
      @(posedge clk);
      if (dut_out_valid) begin
        automatic int exp = $signed({1'b0, expected_out[out_pixel_idx]});
        automatic int got = $signed(dut_out_pixel);
        automatic int diff = (got > exp) ? (got - exp) : (exp - got);

        total_count++;

        if (diff == 0) begin
          // exact match: 카운트 안 함
        end else if (diff == 1) begin
          lsb1_count++;
          if (lsb1_count <= 5) begin
            $display("  ±1 LSB @ idx[%0d]: exp=%0d got=%0d",
                      out_pixel_idx, exp, got);
          end
        end else begin
          error_count++;
          if (error_count <= 10) begin
            $display("  [ERROR] idx[%0d]: exp=%0d got=%0d diff=%0d",
                      out_pixel_idx, exp, got, diff);
          end
        end
        out_pixel_idx++;
      end
    end
  end

  // -------------------------------------------------------------------------
  // Task: 가중치 로드
  // -------------------------------------------------------------------------
  task load_weights();
    $display("[TB] Loading weights (%0d bytes)...",
              NUM_FILTERS * NUM_CHANNELS * KER_SIZE * KER_SIZE);
    for (int i = 0; i < NUM_FILTERS * NUM_CHANNELS * KER_SIZE * KER_SIZE; i++) begin
      @(posedge clk);
      dut_w_data = weight_mem[i];
      dut_w_addr = i[6:0];
      dut_w_wr   = 1;
    end
    @(posedge clk);
    dut_w_wr = 0;
    $display("[TB] Weight load done.");
  endtask

  // -------------------------------------------------------------------------
  // Task: 바이어스 로드
  // -------------------------------------------------------------------------
  task load_biases();
    $display("[TB] Loading biases (%0d INT32 values)...", NUM_FILTERS);
    for (int i = 0; i < NUM_FILTERS; i++) begin
      @(posedge clk);
      dut_b_data = bias_mem[i];
      dut_b_addr = i[2:0];
      dut_b_wr   = 1;
    end
    @(posedge clk);
    dut_b_wr = 0;
    $display("[TB] Bias load done.");
  endtask

  // -------------------------------------------------------------------------
  // Task: 입력 Feature Map 전송 (1픽셀/클럭, backpressure 지원)
  // -------------------------------------------------------------------------
  task send_input();
    $display("[TB] Sending input FM (%0d pixels)...", IMG_H * IMG_W);
    for (int i = 0; i < IMG_H * IMG_W; i++) begin
      dut_in_pixel = $signed({1'b0, input_fm_mem[i]});
      dut_in_valid = 1;
      // ready가 0이면 대기 (backpressure)
      do begin
        @(posedge clk);
      end while (!dut_in_ready);
    end
    dut_in_valid = 0;
    $display("[TB] Input FM send done.");
  endtask

  // -------------------------------------------------------------------------
  // Timeout 감시
  // -------------------------------------------------------------------------
  initial begin
    #(CLK_PERIOD * 1_000_000);  // 10ms 타임아웃
    $display("[TIMEOUT] Testbench exceeded 10ms limit.");
    $finish;
  end

endmodule
