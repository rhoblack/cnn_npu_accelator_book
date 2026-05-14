// =============================================================================
// conv_core_3x3.sv
// 3×3 Convolution Core — 2권 Chapter 23
//
// 기능:
//   - Ch22 line_window_top이 공급하는 3×3 Window 픽셀 9개를 받아
//     9개 MAC 병렬 연산 + Adder Tree + Bias + Saturation으로 INT8 1픽셀 출력
//
// 파이프라인 구조:
//   Stage 0: 9× Signed Multiply (8b × 8b → 16b) [조합 논리]
//   Stage 1: MREG — 곱셈 결과 레지스터 (clk)
//   Stage 2: Adder 9→5 (17b) + 레지스터
//   Stage 3: Adder 5→3 (18b) + 레지스터
//   Stage 4: Adder 3→1 (20b) + 레지스터
//   Stage 5: Bias 덧셈 + Saturation → INT8 출력 레지스터
//
// 총 Latency: 5 클럭 (win_valid → out_valid)
// Throughput: 1 pixel/cycle (파이프라인 포화 후)
//
// 파라미터:
//   DATA_W    : 입력/출력 데이터 비트폭 (기본 8)
//   WEIGHT_W  : 가중치 비트폭 (기본 8)
//   BIAS_W    : Bias 비트폭 (기본 32)
//   SHIFT_BITS: Re-quantization 우측 시프트량 (기본 8)
//
// 검증: tb_conv_core.sv + conv_core_golden.py (File I/O 자동 Pass/Fail)
// =============================================================================

module conv_core_3x3 #(
  parameter int DATA_W    = 8,
  parameter int WEIGHT_W  = 8,
  parameter int BIAS_W    = 32,
  parameter int SHIFT_BITS = 8
) (
  input  logic                       clk,
  input  logic                       rst_n,

  // ---- Window 입력 (Ch22 line_window_top 출력) ----
  // win[0..2] : 행 0 (가장 오래된 행)
  // win[3..5] : 행 1 (중간 행)
  // win[6..8] : 행 2 (현재 행)
  input  logic signed [DATA_W-1:0]   win    [0:8],
  input  logic                       win_valid,

  // ---- 가중치 입력 (Layer Controller / BRAM 공급) ----
  input  logic signed [WEIGHT_W-1:0] wt     [0:8],

  // ---- Bias 입력 (채널당 1개 INT32) ----
  input  logic signed [BIAS_W-1:0]   bias,

  // ---- 출력 ----
  output logic signed [DATA_W-1:0]   out_data,
  output logic                       out_valid
);

  // =========================================================================
  // Stage 0: 9개 병렬 곱셈 (조합 논리 → DSP48E1 Inference)
  // =========================================================================
  logic signed [15:0] prod [0:8];

  genvar gi;
  generate
    for (gi = 0; gi < 9; gi++) begin : gen_mul
      // 8비트 × 8비트 Signed → 16비트 결과
      // Vivado는 이 패턴을 DSP48E1 Multiplier로 자동 추론한다.
      assign prod[gi] = $signed(win[gi]) * $signed(wt[gi]);
    end
  endgenerate

  // =========================================================================
  // Stage 1: MREG — 곱셈 결과 파이프라인 레지스터
  //          DSP48E1의 MREG에 해당; 합성 후 DSP 내부에 흡수됨
  // =========================================================================
  logic signed [15:0] prod_r [0:8];
  logic               valid_d1;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      foreach (prod_r[i]) prod_r[i] <= '0;
      valid_d1 <= 1'b0;
    end else begin
      foreach (prod_r[i]) prod_r[i] <= prod[i];
      valid_d1 <= win_valid;
    end
  end

  // =========================================================================
  // Stage 2: Adder Tree — 9→5 합산 (17비트)
  //
  //  pair_a[0] = prod_r[0] + prod_r[1]
  //  pair_a[1] = prod_r[2] + prod_r[3]
  //  pair_a[2] = prod_r[4] + prod_r[5]
  //  pair_a[3] = prod_r[6] + prod_r[7]
  //  pair_a[4] = prod_r[8]             (부호 확장)
  // =========================================================================
  logic signed [16:0] pair_a [0:4];
  logic               valid_d2;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      foreach (pair_a[i]) pair_a[i] <= '0;
      valid_d2 <= 1'b0;
    end else begin
      // 16비트 signed + 16비트 signed = 17비트 signed (오버플로 방지)
      pair_a[0] <= $signed({prod_r[0][15], prod_r[0]}) +
                   $signed({prod_r[1][15], prod_r[1]});
      pair_a[1] <= $signed({prod_r[2][15], prod_r[2]}) +
                   $signed({prod_r[3][15], prod_r[3]});
      pair_a[2] <= $signed({prod_r[4][15], prod_r[4]}) +
                   $signed({prod_r[5][15], prod_r[5]});
      pair_a[3] <= $signed({prod_r[6][15], prod_r[6]}) +
                   $signed({prod_r[7][15], prod_r[7]});
      pair_a[4] <= $signed({prod_r[8][15], prod_r[8]});   // 부호 확장만
      valid_d2  <= valid_d1;
    end
  end

  // =========================================================================
  // Stage 3: Adder Tree — 5→3 합산 (18비트)
  //
  //  pair_b[0] = pair_a[0] + pair_a[1]
  //  pair_b[1] = pair_a[2] + pair_a[3]
  //  pair_b[2] = pair_a[4]             (부호 확장)
  // =========================================================================
  logic signed [17:0] pair_b [0:2];
  logic               valid_d3;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      foreach (pair_b[i]) pair_b[i] <= '0;
      valid_d3 <= 1'b0;
    end else begin
      // 17비트 + 17비트 = 18비트
      pair_b[0] <= $signed({pair_a[0][16], pair_a[0]}) +
                   $signed({pair_a[1][16], pair_a[1]});
      pair_b[1] <= $signed({pair_a[2][16], pair_a[2]}) +
                   $signed({pair_a[3][16], pair_a[3]});
      pair_b[2] <= $signed({pair_a[4][16], pair_a[4]});   // 부호 확장만
      valid_d3  <= valid_d2;
    end
  end

  // =========================================================================
  // Stage 4: Adder Tree — 3→1 합산 (20비트)
  //
  //  sum_c = pair_b[0] + pair_b[1] + pair_b[2]
  //
  //  구현: (pair_b[0] + pair_b[1]) + pair_b[2]
  //  18 + 18 = 19비트, 19 + 18 = 20비트
  // =========================================================================
  logic signed [19:0] sum_c;
  logic               valid_d4;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      sum_c   <= '0;
      valid_d4 <= 1'b0;
    end else begin
      // 3개를 한 번에 더하면 합성 도구가 최적화 (캐리 저장 덧셈기 활용)
      sum_c <= $signed({pair_b[0][17], pair_b[0][17], pair_b[0]}) +
               $signed({pair_b[1][17], pair_b[1][17], pair_b[1]}) +
               $signed({pair_b[2][17], pair_b[2][17], pair_b[2]});
      valid_d4 <= valid_d3;
    end
  end

  // =========================================================================
  // Stage 5: Bias 덧셈 + Re-quantization + INT8 Saturation
  //
  //  1. sum_c (20비트) → 32비트 부호 확장
  //  2. + bias (32비트 INT32)
  //  3. >>> SHIFT_BITS (산술 우측 시프트, Re-quantization)
  //  4. Saturate to INT8 범위 [-128, +127]
  // =========================================================================
  logic signed [31:0] sum_32;
  logic signed [31:0] sum_bias_s;
  logic signed [31:0] sum_shifted;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      out_data  <= '0;
      out_valid <= 1'b0;
    end else begin
      // 20비트 → 32비트 부호 확장
      sum_32     = {{12{sum_c[19]}}, sum_c};
      // Bias 덧셈
      sum_bias_s = sum_32 + bias;
      // Re-quantization: 산술 우측 시프트
      sum_shifted = sum_bias_s >>> SHIFT_BITS;
      // INT8 Saturation: [-128, +127]
      if      (sum_shifted > 32'sh0000007F) out_data <= 8'sh7F;   // +127 클리핑
      else if (sum_shifted < 32'shFFFFFF80) out_data <= 8'sh80;   // -128 클리핑
      else                                  out_data <= sum_shifted[7:0];
      out_valid <= valid_d4;
    end
  end

endmodule
// =============================================================================
// End of conv_core_3x3.sv
// =============================================================================
