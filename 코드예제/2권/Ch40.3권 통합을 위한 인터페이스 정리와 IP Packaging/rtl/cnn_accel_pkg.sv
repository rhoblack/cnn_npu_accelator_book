// =============================================================================
// cnn_accel_pkg.sv
// CNN Accelerator 공통 파라미터 패키지
// 3권 통합 시 이 파일의 파라미터를 그대로 재사용
// =============================================================================

package cnn_accel_pkg;

  // -------------------------------------------------------------------------
  // 교육용 CNN 모델 파라미터 (MNIST)
  // -------------------------------------------------------------------------
  parameter int IMG_H         = 28;      // 입력 이미지 높이
  parameter int IMG_W         = 28;      // 입력 이미지 너비
  parameter int NUM_CHANNELS  = 1;       // 입력 채널 수 (Grayscale)
  parameter int NUM_FILTERS   = 8;       // Conv 필터 수
  parameter int KER_SIZE      = 3;       // 컨볼루션 커널 크기 (3×3)
  parameter int POOL_SIZE     = 2;       // MaxPooling 윈도우 크기 (2×2)

  // -------------------------------------------------------------------------
  // 출력 크기 (same padding + MaxPooling 기준)
  // -------------------------------------------------------------------------
  parameter int OUT_H         = IMG_H / POOL_SIZE;  // 14
  parameter int OUT_W         = IMG_W / POOL_SIZE;  // 14
  parameter int OUT_PIXELS    = OUT_H * OUT_W * NUM_FILTERS;  // 1568

  // -------------------------------------------------------------------------
  // 데이터 비트폭
  // -------------------------------------------------------------------------
  parameter int DATA_W        = 8;   // 입력/가중치 INT8
  parameter int ACC_W         = 32;  // 누산기 INT32
  parameter int TDATA_W       = 32;  // AXI4-Stream TDATA (4픽셀 패킹)
  parameter int TKEEP_W       = 4;   // TKEEP (4바이트)

  // -------------------------------------------------------------------------
  // Re-quantization
  // -------------------------------------------------------------------------
  parameter int SCALE_SHIFT   = 8;   // INT32 >> 8 = INT8 (Python과 일치 필수)

  // -------------------------------------------------------------------------
  // AXI4-Lite 레지스터 주소 (오프셋)
  // -------------------------------------------------------------------------
  parameter logic [6:0] REG_CTRL        = 7'h00;
  parameter logic [6:0] REG_STATUS      = 7'h04;
  parameter logic [6:0] REG_INPUT_ADDR  = 7'h08;
  parameter logic [6:0] REG_WEIGHT_ADDR = 7'h0C;
  parameter logic [6:0] REG_OUTPUT_ADDR = 7'h10;
  parameter logic [6:0] REG_SIZE_CFG    = 7'h14;
  parameter logic [6:0] REG_FILTER_CFG  = 7'h18;
  parameter logic [6:0] REG_DEBUG_CNT   = 7'h1C;

  // -------------------------------------------------------------------------
  // STATUS 비트 마스크
  // -------------------------------------------------------------------------
  parameter logic [31:0] STATUS_BUSY  = 32'h00000001;
  parameter logic [31:0] STATUS_DONE  = 32'h00000002;
  parameter logic [31:0] STATUS_ERROR = 32'h00000004;

  // -------------------------------------------------------------------------
  // Layer Controller FSM 상태
  // -------------------------------------------------------------------------
  typedef enum logic [3:0] {
    IDLE      = 4'd0,
    LOAD_W    = 4'd1,   // Weight BRAM 로드
    LOAD_B    = 4'd2,   // Bias BRAM 로드
    WAIT_DMA  = 4'd3,   // DMA MM2S 대기
    CONV_RUN  = 4'd4,   // Conv 실행 중
    POOL_RUN  = 4'd5,   // MaxPool 실행 중
    OUT_SEND  = 4'd6,   // DMA S2MM 전송
    DONE      = 4'd7,   // 완료
    ERROR     = 4'd15   // 오류
  } layer_state_t;

  // -------------------------------------------------------------------------
  // 메모리 맵 (DDR 물리 주소)
  // -------------------------------------------------------------------------
  parameter logic [31:0] DDR_INPUT_BASE  = 32'h0010_0000;
  parameter logic [31:0] DDR_WEIGHT_BASE = 32'h0020_0000;
  parameter logic [31:0] DDR_BIAS_BASE   = 32'h0020_1000;
  parameter logic [31:0] DDR_OUTPUT_BASE = 32'h0030_0000;

endpackage
