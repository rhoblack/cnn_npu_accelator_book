// =============================================================================
// tb_conv_core.sv
// conv_core_3x3 Testbench — 2권 Chapter 23
//
// 검증 방법:
//   1. conv_core_golden.py가 생성한 파일에서 입력/기대출력 읽기
//      - input_pixels.txt  : 픽셀 스트림 (8×8 이미지, 행 우선)
//      - weights.txt       : 9개 가중치 (3×3 커널)
//      - bias.txt          : 1개 INT32 Bias
//      - expected_output.txt: 기대 출력 (6×6 유효 출력 픽셀)
//
//   2. DUT(conv_core_3x3)에 픽셀 스트림 주입
//      - Line Buffer 역할을 Testbench에서 직접 수행 (단순화)
//      - 한 클럭에 1픽셀씩 win[0..8] 완성하여 공급
//
//   3. 출력 캡처 및 비교
//      - out_valid 상승 엣지마다 out_data를 expected와 비교
//      - 불일치 시 FAIL 출력, 전체 통과 시 PASS 출력
//
// 시뮬레이션 실행:
//   Vivado Simulator:
//     xvlog --sv conv_core_3x3.sv tb_conv_core.sv
//     xelab -debug all tb_conv_core -s sim
//     xsim sim -tclbatch run.tcl
//
//   ModelSim/Questa:
//     vlog -sv conv_core_3x3.sv tb_conv_core.sv
//     vsim tb_conv_core
// =============================================================================

`timescale 1ns / 1ps

module tb_conv_core;

  // =========================================================================
  // 파라미터
  // =========================================================================
  parameter int CLK_PERIOD  = 10;    // 100 MHz
  parameter int DATA_W      = 8;
  parameter int WEIGHT_W    = 8;
  parameter int BIAS_W      = 32;
  parameter int SHIFT_BITS  = 8;
  parameter int IMG_H       = 8;
  parameter int IMG_W       = 8;
  // 유효 출력 크기: (IMG_H - 2) × (IMG_W - 2) = 6×6 = 36픽셀
  parameter int OUT_H       = IMG_H - 2;
  parameter int OUT_W       = IMG_W - 2;
  parameter int N_PIXELS    = IMG_H * IMG_W;
  parameter int N_OUT       = OUT_H * OUT_W;
  parameter int PIPELINE_LAT = 5;   // 파이프라인 총 지연 클럭

  // =========================================================================
  // DUT 신호
  // =========================================================================
  logic                      clk;
  logic                      rst_n;
  logic signed [7:0]         win    [0:8];
  logic                      win_valid;
  logic signed [7:0]         wt     [0:8];
  logic signed [31:0]        bias;
  logic signed [7:0]         out_data;
  logic                      out_valid;

  // =========================================================================
  // DUT 인스턴스
  // =========================================================================
  conv_core_3x3 #(
    .DATA_W    (DATA_W),
    .WEIGHT_W  (WEIGHT_W),
    .BIAS_W    (BIAS_W),
    .SHIFT_BITS(SHIFT_BITS)
  ) dut (
    .clk      (clk),
    .rst_n    (rst_n),
    .win      (win),
    .win_valid(win_valid),
    .wt       (wt),
    .bias     (bias),
    .out_data (out_data),
    .out_valid(out_valid)
  );

  // =========================================================================
  // 클럭 생성
  // =========================================================================
  initial clk = 1'b0;
  always #(CLK_PERIOD/2) clk = ~clk;

  // =========================================================================
  // 데이터 배열
  // =========================================================================
  // 픽셀 이미지 (8×8)
  logic signed [7:0]  pixels [0:N_PIXELS-1];
  // 가중치 (3×3 = 9개)
  logic signed [7:0]  weights[0:8];
  // Bias
  logic signed [31:0] bias_val;
  // 기대 출력
  logic signed [7:0]  expected[0:N_OUT-1];

  // =========================================================================
  // File I/O — 입력 데이터 로드
  // =========================================================================
  integer fd;
  integer scan_ret;
  integer tmp;

  task load_files();
    int i;
    // --- 픽셀 파일 로드 ---
    fd = $fopen("../python/input_pixels.txt", "r");
    if (fd == 0) begin
      $fatal(1, "[TB] Cannot open input_pixels.txt — run conv_core_golden.py first");
    end
    for (i = 0; i < N_PIXELS; i++) begin
      scan_ret = $fscanf(fd, "%d\n", tmp);
      pixels[i] = $signed(tmp[7:0]);
    end
    $fclose(fd);

    // --- 가중치 파일 로드 ---
    fd = $fopen("../python/weights.txt", "r");
    if (fd == 0) begin
      $fatal(1, "[TB] Cannot open weights.txt");
    end
    for (i = 0; i < 9; i++) begin
      scan_ret = $fscanf(fd, "%d\n", tmp);
      weights[i] = $signed(tmp[7:0]);
    end
    $fclose(fd);

    // --- Bias 파일 로드 ---
    fd = $fopen("../python/bias.txt", "r");
    if (fd == 0) begin
      $fatal(1, "[TB] Cannot open bias.txt");
    end
    scan_ret = $fscanf(fd, "%d\n", tmp);
    bias_val = $signed(tmp);
    $fclose(fd);

    // --- 기대 출력 파일 로드 ---
    fd = $fopen("../python/expected_output.txt", "r");
    if (fd == 0) begin
      $fatal(1, "[TB] Cannot open expected_output.txt");
    end
    for (i = 0; i < N_OUT; i++) begin
      scan_ret = $fscanf(fd, "%d\n", tmp);
      expected[i] = $signed(tmp[7:0]);
    end
    $fclose(fd);

    $display("[TB] Files loaded. %0d pixels, 9 weights, bias=%0d, %0d expected outputs",
             N_PIXELS, bias_val, N_OUT);
  endtask

  // =========================================================================
  // 3×3 Window 추출 Task
  // 이미지 배열에서 (row, col) 위치의 3×3 윈도우를 win[]에 설정
  // win_valid는 row >= 2 && col >= 2 일 때 유효 (경계 제외)
  // =========================================================================
  task set_window(input int row, input int col);
    int r, c, idx;
    if (row >= 2 && col >= 2) begin
      // 유효 윈도우 — 3×3 픽셀 할당
      for (r = 0; r < 3; r++) begin
        for (c = 0; c < 3; c++) begin
          idx = r * 3 + c;
          win[idx] = pixels[(row - 2 + r) * IMG_W + (col - 2 + c)];
        end
      end
      win_valid = 1'b1;
    end else begin
      // 경계 영역 — 0으로 채움 (Zero Padding 없이 경계 무효)
      foreach (win[i]) win[i] = '0;
      win_valid = 1'b0;
    end
  endtask

  // =========================================================================
  // 출력 캡처 프로세스
  // =========================================================================
  int out_cnt;
  int fail_cnt;
  int pass_cnt;

  always @(posedge clk) begin
    if (out_valid) begin
      if (out_cnt < N_OUT) begin
        if (out_data !== expected[out_cnt]) begin
          $display("[FAIL] pixel[%0d]: got=%0d, expected=%0d",
                   out_cnt, out_data, expected[out_cnt]);
          fail_cnt++;
        end else begin
          pass_cnt++;
        end
        out_cnt++;
      end
    end
  end

  // =========================================================================
  // 메인 테스트 흐름
  // =========================================================================
  initial begin
    // 초기화
    rst_n    = 1'b0;
    win_valid = 1'b0;
    foreach (win[i])  win[i]  = '0;
    foreach (wt[i])   wt[i]   = '0;
    bias     = '0;
    out_cnt  = 0;
    fail_cnt = 0;
    pass_cnt = 0;

    // 파일 로드
    load_files();

    // 가중치 & Bias 설정 (테스트 전 고정)
    foreach (wt[i])  wt[i]  = weights[i];
    bias = bias_val;

    // 리셋 해제
    repeat (4) @(posedge clk);
    rst_n = 1'b1;
    @(posedge clk);

    $display("[TB] Reset released. Starting pixel stream...");

    // -----------------------------------------------------------------------
    // 픽셀 스트림 주입
    // IMG_H × IMG_W 모든 픽셀 위치를 래스터 스캔 순서로 처리
    // -----------------------------------------------------------------------
    for (int row = 0; row < IMG_H; row++) begin
      for (int col = 0; col < IMG_W; col++) begin
        @(posedge clk);
        #1;  // 클럭 후 셋업
        set_window(row, col);
      end
    end

    // 파이프라인 플러시 — 마지막 유효 픽셀 이후 PIPELINE_LAT 클럭 대기
    win_valid = 1'b0;
    foreach (win[i]) win[i] = '0;
    repeat (PIPELINE_LAT + 2) @(posedge clk);

    // -----------------------------------------------------------------------
    // 최종 결과 출력
    // -----------------------------------------------------------------------
    $display("[TB] ============================================");
    $display("[TB] Total expected outputs : %0d", N_OUT);
    $display("[TB] Captured outputs       : %0d", out_cnt);
    $display("[TB] Pass                   : %0d", pass_cnt);
    $display("[TB] Fail                   : %0d", fail_cnt);

    if (fail_cnt == 0 && out_cnt == N_OUT)
      $display("[TB] [PASS] All %0d pixels match the Python golden model.", N_OUT);
    else if (fail_cnt > 0)
      $display("[TB] [FAIL] %0d mismatches found.", fail_cnt);
    else
      $display("[TB] [WARN] Output count mismatch: expected %0d, got %0d", N_OUT, out_cnt);

    $display("[TB] ============================================");
    $finish;
  end

  // =========================================================================
  // Timeout Watchdog
  // =========================================================================
  initial begin
    #(CLK_PERIOD * (N_PIXELS + 50) * 2);
    $display("[TB] [ERROR] Simulation timeout!");
    $finish;
  end

  // =========================================================================
  // VCD 파형 덤프 (선택적)
  // =========================================================================
  initial begin
    $dumpfile("tb_conv_core.vcd");
    $dumpvars(0, tb_conv_core);
  end

endmodule
// =============================================================================
// End of tb_conv_core.sv
// =============================================================================
