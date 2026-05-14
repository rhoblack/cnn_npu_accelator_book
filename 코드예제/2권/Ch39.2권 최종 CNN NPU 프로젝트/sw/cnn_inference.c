// =============================================================================
// cnn_inference.c
// Level 3: DDR → DMA → CNN Accelerator → DMA → DDR 전체 추론 실행
// Zybo Z7-20, Xilinx SDK (Vitis) Bare-metal
// =============================================================================

#include "xaxidma.h"
#include "xparameters.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "xtime_l.h"
#include "cnn_driver.h"
#include "fc_layer.h"    // FC Layer 헤더 (Ch34에서 작성)
#include "softmax.h"     // Softmax/Argmax 헤더 (Ch34에서 작성)

// =============================================================================
// DMA 디바이스 ID (xparameters.h에서 자동 정의)
// =============================================================================
#define DMA_DEV_ID          XPAR_AXIDMA_0_DEVICE_ID

// =============================================================================
// DDR 버퍼 주소 (4KB 정렬 필수)
// =============================================================================
#define INPUT_DDR_ADDR      0x00100000UL   // 입력 Feature Map (784 bytes)
#define WEIGHT_DDR_ADDR     0x00200000UL   // Conv Weight (72 bytes)
#define BIAS_DDR_ADDR       0x00201000UL   // Conv Bias (32 bytes)
#define OUTPUT_DDR_ADDR     0x00300000UL   // Conv 출력 (1568 bytes, same pad)
#define FC_WEIGHT_DDR_ADDR  0x00400000UL   // FC Weight (8320 bytes)
#define FC_OUTPUT_DDR_ADDR  0x00500000UL   // FC 출력 (40 bytes = 10×INT32)

// =============================================================================
// 크기 정의 (4바이트 정렬)
// =============================================================================
#define INPUT_SIZE_BYTES    784            // 28×28×1 INT8
#define WEIGHT_SIZE_BYTES   72             // 8×1×3×3 INT8
#define BIAS_SIZE_BYTES     32             // 8×INT32
#define OUTPUT_SIZE_BYTES   1568           // 14×14×8 INT8 (same padding)
#define FC_WEIGHT_SIZE      8320           // 640×10 INT8 + 패딩
#define FC_CLASSES          10

// =============================================================================
// 전역 변수
// =============================================================================
static XAxiDma  g_dma;
static CnnConfig g_cnn_cfg;

// =============================================================================
// 함수 프로토타입
// =============================================================================
static int  dma_init(void);
static int  dma_send(u32 src_addr, u32 len_bytes);
static int  dma_recv(u32 dst_addr, u32 len_bytes);
static void load_test_image(u32 addr, int digit);
static void load_weights_to_ddr(void);
static int  run_inference(int digit_idx);

// =============================================================================
// 테스트용 하드코딩 이미지 (MNIST 숫자 '5' 예시, 28×28 INT8)
// 실제로는 UART나 SPI Flash에서 로드
// =============================================================================
static const s8 test_image_digit5[784] = {
    // 28×28 INT8 픽셀값 (0~127 범위, INT8 quantized)
    // 여기서는 예시로 0으로 초기화, 실제는 MNIST 데이터로 채워야 함
    [0 ... 783] = 0
};

// =============================================================================
// main 함수
// =============================================================================
int main(void) {
    int ret;
    int prediction;
    XTime t_start, t_end;

    xil_printf("\r\n=== CNN NPU Level 3: Full Inference Test ===\r\n");

    // -------------------------------------------------------------------------
    // Step 1: DMA 초기화
    // -------------------------------------------------------------------------
    ret = dma_init();
    if (ret != XST_SUCCESS) {
        xil_printf("[ERROR] DMA init failed: %d\r\n", ret);
        return -1;
    }
    xil_printf("[OK] DMA initialized.\r\n");

    // -------------------------------------------------------------------------
    // Step 2: CNN Accelerator 드라이버 초기화
    // -------------------------------------------------------------------------
    g_cnn_cfg.base_addr    = CNN_ACCEL_BASEADDR;
    g_cnn_cfg.input_addr   = INPUT_DDR_ADDR;
    g_cnn_cfg.weight_addr  = WEIGHT_DDR_ADDR;
    g_cnn_cfg.output_addr  = OUTPUT_DDR_ADDR;
    g_cnn_cfg.img_h        = CNN_IMG_H;
    g_cnn_cfg.img_w        = CNN_IMG_W;
    g_cnn_cfg.num_channels = CNN_NUM_CHANNELS;
    g_cnn_cfg.num_filters  = CNN_NUM_FILTERS;

    ret = cnn_init(&g_cnn_cfg);
    if (ret != CNN_OK) {
        xil_printf("[ERROR] CNN init failed: %d\r\n", ret);
        return -1;
    }

    // -------------------------------------------------------------------------
    // Step 3: Weight/Bias를 DDR에 로드 (한 번만)
    // -------------------------------------------------------------------------
    load_weights_to_ddr();

    // -------------------------------------------------------------------------
    // Step 4: 테스트 이미지 추론 (10개 테스트 이미지)
    // -------------------------------------------------------------------------
    for (int digit = 0; digit < 10; digit++) {
        xil_printf("\r\n[TEST] Digit %d\r\n", digit);

        XTime_GetTime(&t_start);
        prediction = run_inference(digit);
        XTime_GetTime(&t_end);

        u32 elapsed_us = (u32)((t_end - t_start) * 1000000ULL / COUNTS_PER_SECOND);
        xil_printf("[RESULT] Input digit: %d  Prediction: %d  Time: %u us  %s\r\n",
                   digit, prediction, elapsed_us,
                   (prediction == digit) ? "CORRECT" : "WRONG");
    }

    xil_printf("\r\n=== Level 3 Test Complete ===\r\n");
    return 0;
}

// =============================================================================
// run_inference: 단일 이미지 추론 실행 (전체 파이프라인)
// =============================================================================
static int run_inference(int digit_idx) {
    CnnStatus cnn_ret;
    s8  *output_buf  = (s8  *)OUTPUT_DDR_ADDR;
    s32 *fc_out_buf  = (s32 *)FC_OUTPUT_DDR_ADDR;
    float prob[FC_CLASSES];
    int prediction;

    // -------------------------------------------------------------------------
    // Phase 1: 입력 이미지 DDR 복사
    // -------------------------------------------------------------------------
    load_test_image(INPUT_DDR_ADDR, digit_idx);

    // -------------------------------------------------------------------------
    // Phase 2: Cache Flush (DMA 전 필수 — CPU 캐시를 DDR에 쓰기)
    // -------------------------------------------------------------------------
    Xil_DCacheFlushRange((UINTPTR)INPUT_DDR_ADDR,   INPUT_SIZE_BYTES);
    Xil_DCacheFlushRange((UINTPTR)WEIGHT_DDR_ADDR,  WEIGHT_SIZE_BYTES);
    Xil_DCacheFlushRange((UINTPTR)BIAS_DDR_ADDR,    BIAS_SIZE_BYTES);
    xil_printf("[CACHE] Flush done.\r\n");

    // -------------------------------------------------------------------------
    // Phase 3: CNN Accelerator 레지스터 설정
    // -------------------------------------------------------------------------
    cnn_configure(&g_cnn_cfg);

    // -------------------------------------------------------------------------
    // Phase 4: DMA S2MM 수신을 먼저 준비 (CNN AXI Stream → DDR)
    // -------------------------------------------------------------------------
    int ret = dma_recv(OUTPUT_DDR_ADDR, OUTPUT_SIZE_BYTES);
    if (ret != XST_SUCCESS) {
        xil_printf("[ERROR] DMA S2MM recv failed.\r\n");
        return -1;
    }

    // -------------------------------------------------------------------------
    // Phase 5: CNN Accelerator 시작
    // -------------------------------------------------------------------------
    cnn_ret = cnn_start(&g_cnn_cfg);
    if (cnn_ret != CNN_OK) {
        xil_printf("[ERROR] CNN start failed.\r\n");
        return -1;
    }

    // -------------------------------------------------------------------------
    // Phase 6: DMA MM2S 전송 시작 (DDR → CNN AXI Stream)
    // -------------------------------------------------------------------------
    ret = dma_send(INPUT_DDR_ADDR, INPUT_SIZE_BYTES);
    if (ret != XST_SUCCESS) {
        xil_printf("[ERROR] DMA MM2S send failed.\r\n");
        return -1;
    }

    // -------------------------------------------------------------------------
    // Phase 7: DMA/CNN 완료 대기
    // -------------------------------------------------------------------------
    while (XAxiDma_Busy(&g_dma, XAXIDMA_DMA_TO_DEVICE)) {
        // 폴링 대기
    }
    while (XAxiDma_Busy(&g_dma, XAXIDMA_DEVICE_TO_DMA)) {
        // 폴링 대기
    }

    cnn_ret = cnn_wait_done(&g_cnn_cfg);
    if (cnn_ret != CNN_OK) {
        xil_printf("[ERROR] CNN wait failed: %d\r\n", cnn_ret);
        return -1;
    }

    // -------------------------------------------------------------------------
    // Phase 8: Cache Invalidate (DMA 수신 후 필수 — DDR 최신값을 CPU가 읽도록)
    // -------------------------------------------------------------------------
    Xil_DCacheInvalidateRange((UINTPTR)OUTPUT_DDR_ADDR, OUTPUT_SIZE_BYTES);
    xil_printf("[CACHE] Invalidate done. Conv output ready.\r\n");

    // -------------------------------------------------------------------------
    // Phase 9: FC Layer (PS Bare-metal)
    // input:  output_buf (14×14×8 = 1568 INT8)
    // output: fc_out_buf (10 INT32 클래스 점수)
    // -------------------------------------------------------------------------
    fc_forward(output_buf, fc_out_buf);  // fc_layer.c 구현 필요
    xil_printf("[FC] FC layer done.\r\n");

    // -------------------------------------------------------------------------
    // Phase 10: Softmax + Argmax
    // -------------------------------------------------------------------------
    softmax_f32(fc_out_buf, prob, FC_CLASSES);
    prediction = argmax_f32(prob, FC_CLASSES);

    // 확률 출력 (디버깅)
    xil_printf("[PROB] ");
    for (int i = 0; i < FC_CLASSES; i++) {
        xil_printf("%d:%.3f ", i, (double)prob[i]);
    }
    xil_printf("\r\n");

    return prediction;
}

// =============================================================================
// dma_init: XAxiDma 초기화 (Simple Mode)
// =============================================================================
static int dma_init(void) {
    XAxiDma_Config *dma_cfg;
    int ret;

    dma_cfg = XAxiDma_LookupConfig(DMA_DEV_ID);
    if (!dma_cfg) {
        xil_printf("[ERROR] XAxiDma_LookupConfig failed.\r\n");
        return XST_FAILURE;
    }

    ret = XAxiDma_CfgInitialize(&g_dma, dma_cfg);
    if (ret != XST_SUCCESS) {
        xil_printf("[ERROR] XAxiDma_CfgInitialize failed: %d\r\n", ret);
        return ret;
    }

    // Scatter-Gather 비활성화 확인 (Simple Mode 전용)
    if (XAxiDma_HasSg(&g_dma)) {
        xil_printf("[ERROR] DMA is in SG mode. Configure for Simple mode.\r\n");
        return XST_FAILURE;
    }

    xil_printf("[DMA] Simple mode OK. MM2S+S2MM enabled.\r\n");
    return XST_SUCCESS;
}

// =============================================================================
// dma_send: MM2S 전송 (DDR → AXI Stream)
// =============================================================================
static int dma_send(u32 src_addr, u32 len_bytes) {
    int ret;
    // 4바이트 정렬 확인
    if (len_bytes % 4 != 0) {
        len_bytes = (len_bytes + 3) & ~3;
    }
    ret = XAxiDma_SimpleTransfer(&g_dma, (UINTPTR)src_addr,
                                  len_bytes, XAXIDMA_DMA_TO_DEVICE);
    if (ret != XST_SUCCESS) {
        xil_printf("[DMA] MM2S transfer failed: %d\r\n", ret);
        return ret;
    }
    // 완료 대기는 호출자가 S2MM과 함께 처리한다.
    return XST_SUCCESS;
}

// =============================================================================
// dma_recv: S2MM 전송 (AXI Stream → DDR)
// =============================================================================
static int dma_recv(u32 dst_addr, u32 len_bytes) {
    int ret;
    if (len_bytes % 4 != 0) {
        len_bytes = (len_bytes + 3) & ~3;
    }
    ret = XAxiDma_SimpleTransfer(&g_dma, (UINTPTR)dst_addr,
                                  len_bytes, XAXIDMA_DEVICE_TO_DMA);
    if (ret != XST_SUCCESS) {
        xil_printf("[DMA] S2MM transfer failed: %d\r\n", ret);
        return ret;
    }
    // 호출자가 완료 대기 (논블로킹 반환)
    return XST_SUCCESS;
}

// =============================================================================
// load_test_image: 테스트 이미지를 DDR에 복사
// =============================================================================
static void load_test_image(u32 addr, int digit) {
    s8 *dst = (s8 *)addr;
    // 실제 구현에서는 MNIST 데이터셋에서 해당 숫자의 이미지를 가져옴
    // 여기서는 간단히 테스트 패턴 사용
    for (int i = 0; i < 784; i++) {
        dst[i] = test_image_digit5[i];
    }
    xil_printf("[DATA] Test image (digit=%d) loaded to 0x%08X\r\n", digit, addr);
}

// =============================================================================
// load_weights_to_ddr: 가중치/바이어스를 DDR에 복사 (부팅 시 1회)
// =============================================================================
static void load_weights_to_ddr(void) {
    // 실제 구현에서는 SPI Flash에서 가중치를 읽어오거나
    // 컴파일 시점에 배열로 포함 (xilinx bsp 방식)
    // 여기서는 더미 가중치 (0) 복사
    s8  *w_dst = (s8  *)WEIGHT_DDR_ADDR;
    s32 *b_dst = (s32 *)BIAS_DDR_ADDR;

    for (int i = 0; i < WEIGHT_SIZE_BYTES; i++) w_dst[i] = 0;
    for (int i = 0; i < 8; i++)                b_dst[i] = 0;

    Xil_DCacheFlushRange((UINTPTR)WEIGHT_DDR_ADDR, WEIGHT_SIZE_BYTES);
    Xil_DCacheFlushRange((UINTPTR)BIAS_DDR_ADDR,   BIAS_SIZE_BYTES);

    xil_printf("[DATA] Weights loaded to DDR. (dummy — replace with real weights)\r\n");
}
