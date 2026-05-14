/**
 * main_integration.c
 * Chapter 37 — DDR ↔ DMA ↔ CNN Accelerator 전체 통합 메인
 *
 * 전체 추론 파이프라인:
 *   1. DMA 초기화
 *   2. 입력 이미지 DDR 배치
 *   3. Weight DDR 배치
 *   4. Cache Flush
 *   5. CNN 가속기 레지스터 설정
 *   6. DMA MM2S + S2MM 동시 시작
 *   7. DONE 폴링
 *   8. Cache Invalidate
 *   9. FC + Softmax + Argmax (PS 소프트웨어)
 *  10. UART 결과 출력
 *
 * 빌드: Xilinx Vitis / SDK
 */

#include "xaxidma.h"
#include "xparameters.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "sleep.h"
#include <stdint.h>
#include <string.h>
#include <math.h>

/* =========================================================
 * 레지스터 맵 (Ch32 기준)
 * ========================================================= */
#define CNN_BASE        0x43C00000U
#define REG_CTRL        0x00U
#define REG_INPUT_ADDR  0x04U
#define REG_WEIGHT_ADDR 0x08U
#define REG_OUTPUT_ADDR 0x0CU
#define REG_STATUS      0x10U
#define REG_SIZE        0x14U
#define STATUS_DONE     (1U << 0)
#define STATUS_ERROR    (1U << 2)
#define CNN_REG_WR(o,v) (*(volatile uint32_t*)(CNN_BASE+(o)) = (v))
#define CNN_REG_RD(o)   (*(volatile uint32_t*)(CNN_BASE+(o)))

/* =========================================================
 * DDR 버퍼 (64바이트 정렬)
 * ========================================================= */
#define INPUT_SIZE   784U   /* 28×28 INT8 */
#define WEIGHT_SIZE  72U    /* 3×3×1×8 INT8 */
#define OUTPUT_SIZE  1352U  /* 13×13×8 INT8 (MaxPool 후) */
#define IN_FEATURES  1352U
#define NUM_CLASSES  10U

static uint8_t  input_buf [INPUT_SIZE]  __attribute__((aligned(64)));
static int8_t   weight_buf[WEIGHT_SIZE] __attribute__((aligned(64)));
static uint8_t  output_buf[OUTPUT_SIZE] __attribute__((aligned(64)));
/* FC Layer 가중치/편향 (훈련된 모델에서 로드) */
static int8_t   fc_W[NUM_CLASSES * IN_FEATURES] __attribute__((aligned(64)));
static int32_t  fc_b[NUM_CLASSES] = {0};

/* =========================================================
 * 테스트 이미지 (숫자 '3' 예시 — 실제 데이터로 교체)
 * ========================================================= */
static const uint8_t test_image[INPUT_SIZE] = {
    /* 28×28 픽셀, INT8, 실제 MNIST 데이터로 교체 */
    0
};

/* =========================================================
 * FC + Softmax + Argmax (Ch34)
 * ========================================================= */
static uint32_t inference_classify(const uint8_t *pool_out) {
    int32_t logits[NUM_CLASSES] = {0};
    float   probs[NUM_CLASSES];
    /* FC Layer */
    for (uint32_t i = 0; i < NUM_CLASSES; i++) {
        int32_t acc = fc_b[i];
        for (uint32_t j = 0; j < IN_FEATURES; j++)
            acc += (int32_t)fc_W[i * IN_FEATURES + j] * (int32_t)(int8_t)pool_out[j];
        logits[i] = acc;
    }
    /* Softmax */
    int32_t max_l = logits[0];
    for (uint32_t i = 1; i < NUM_CLASSES; i++)
        if (logits[i] > max_l) max_l = logits[i];
    float sum = 0.0f;
    for (uint32_t i = 0; i < NUM_CLASSES; i++) {
        probs[i] = expf((float)(logits[i] - max_l));
        sum += probs[i];
    }
    for (uint32_t i = 0; i < NUM_CLASSES; i++) probs[i] /= sum;
    /* Argmax */
    uint32_t pred = 0;
    for (uint32_t i = 1; i < NUM_CLASSES; i++)
        if (probs[i] > probs[pred]) pred = i;
    /* 결과 출력 */
    xil_printf("[PS] Logits : ");
    for (uint32_t i = 0; i < NUM_CLASSES; i++) xil_printf("%d ", (int)logits[i]);
    xil_printf("\r\n[PS] Prediction: %u (%.1f%%)\r\n",
               pred, (double)(probs[pred] * 100.0f));
    return pred;
}

/* =========================================================
 * 메인 함수
 * ========================================================= */
int main(void) {
    XAxiDma dma;
    XAxiDma_Config *cfg;
    uint32_t timeout, status;
    uint32_t predicted_class;

    xil_printf("\r\n====================================\r\n");
    xil_printf("CNN Accelerator Integration Test\r\n");
    xil_printf("====================================\r\n");

    /* -----------------------------------------------
     * 1. AXI DMA 초기화
     * ----------------------------------------------- */
    cfg = XAxiDma_LookupConfig(XPAR_AXIDMA_0_DEVICE_ID);
    if (!cfg || XAxiDma_CfgInitialize(&dma, cfg) != XST_SUCCESS) {
        xil_printf("[ERROR] DMA init failed\r\n");
        return -1;
    }
    XAxiDma_IntrDisable(&dma, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DMA_TO_DEVICE);
    XAxiDma_IntrDisable(&dma, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DEVICE_TO_DMA);
    xil_printf("[OK] DMA initialized\r\n");

    /* -----------------------------------------------
     * 2. 입력 이미지 → DDR 버퍼 복사
     * ----------------------------------------------- */
    memcpy(input_buf, test_image, INPUT_SIZE);
    /* Weight는 사전에 로드된 상태 (실제 구현: SD카드 또는 BRAM에서 로드) */
    xil_printf("[OK] Input and Weight loaded to DDR\r\n");

    /* -----------------------------------------------
     * 3. Cache Flush: 입력/Weight DDR 반영
     * ----------------------------------------------- */
    Xil_DCacheFlushRange((INTPTR)input_buf,  ((INPUT_SIZE  + 63) & ~63));
    Xil_DCacheFlushRange((INTPTR)weight_buf, ((WEIGHT_SIZE + 63) & ~63));
    xil_printf("[OK] Cache flushed\r\n");

    /* -----------------------------------------------
     * 4. CNN 가속기 레지스터 설정
     * ----------------------------------------------- */
    CNN_REG_WR(REG_INPUT_ADDR,  (uint32_t)(uintptr_t)input_buf);
    CNN_REG_WR(REG_WEIGHT_ADDR, (uint32_t)(uintptr_t)weight_buf);
    CNN_REG_WR(REG_OUTPUT_ADDR, (uint32_t)(uintptr_t)output_buf);
    CNN_REG_WR(REG_SIZE,        (28U << 8) | 28U);
    xil_printf("[OK] CNN registers set\r\n");
    xil_printf("     Input  addr: 0x%08X\r\n", (uint32_t)(uintptr_t)input_buf);
    xil_printf("     Output addr: 0x%08X\r\n", (uint32_t)(uintptr_t)output_buf);

    /* -----------------------------------------------
     * 5. DMA S2MM 수신 먼저 준비
     * ----------------------------------------------- */
    if (XAxiDma_SimpleTransfer(&dma, (UINTPTR)output_buf, OUTPUT_SIZE,
                               XAXIDMA_DEVICE_TO_DMA) != XST_SUCCESS) {
        xil_printf("[ERROR] S2MM start failed\r\n");
        return -1;
    }

    /* -----------------------------------------------
     * 6. CNN START + DMA MM2S
     * ----------------------------------------------- */
    CNN_REG_WR(REG_CTRL, 0x1U); /* START */
    if (XAxiDma_SimpleTransfer(&dma, (UINTPTR)input_buf, INPUT_SIZE,
                               XAXIDMA_DMA_TO_DEVICE) != XST_SUCCESS) {
        xil_printf("[ERROR] MM2S start failed\r\n");
        return -1;
    }
    xil_printf("[OK] CNN started, DMA MM2S running\r\n");

    /* -----------------------------------------------
     * 7. DMA 완료 + CNN DONE 폴링
     * ----------------------------------------------- */
    timeout = 1000000U;
    while (XAxiDma_Busy(&dma, XAXIDMA_DMA_TO_DEVICE) ||
           XAxiDma_Busy(&dma, XAXIDMA_DEVICE_TO_DMA)) {
        if (--timeout == 0) {
            xil_printf("[ERROR] DMA TIMEOUT\r\n");
            return -1;
        }
    }
    /* CNN DONE 확인 */
    status = CNN_REG_RD(REG_STATUS);
    if (status & STATUS_ERROR) {
        xil_printf("[ERROR] CNN error, status=0x%08X\r\n", status);
        return -1;
    }
    xil_printf("[OK] DMA complete, CNN status=0x%08X\r\n", status);

    /* -----------------------------------------------
     * 8. Cache Invalidate: 출력 버퍼 최신화
     * ----------------------------------------------- */
    Xil_DCacheInvalidateRange((INTPTR)output_buf, ((OUTPUT_SIZE + 63) & ~63));
    xil_printf("[OK] Cache invalidated\r\n");

    /* -----------------------------------------------
     * 9. FC + Softmax + Argmax
     * ----------------------------------------------- */
    predicted_class = inference_classify(output_buf);

    /* -----------------------------------------------
     * 10. UART 출력 (Python 비교용)
     * ----------------------------------------------- */
    xil_printf("[RESULT] Predicted digit: %u\r\n", predicted_class);
    xil_printf("[OUTPUT] ");
    for (uint32_t i = 0; i < OUTPUT_SIZE && i < 16; i++) {
        xil_printf("%02X ", output_buf[i]);
    }
    xil_printf("...\r\n");

    xil_printf("====================================\r\n");
    xil_printf("Test Complete!\r\n");
    return 0;
}
