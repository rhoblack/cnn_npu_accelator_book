/*
 * level2_main.c — 3권 Ch29 최종 프로젝트 Level 2
 * CNN Accelerator 단독 실행 검증
 *
 * 빌드: Vitis Bare-metal BSP (Zynq-7000)
 * 보드: Zybo Z7-20
 * 의존: xaxidma, xuartps, xil_io, xil_cache
 */

#include "xparameters.h"
#include "xaxidma.h"
#include "xuartps.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "xtime_l.h"
#include <string.h>

/* -------------------------------------------------------
 * Memory Map (Ch05/Ch08 기준)
 * ------------------------------------------------------- */
#define CNN_INPUT_BASE   0x20000000UL  /* 28×28 × 1 byte = 784 bytes */
#define CNN_WEIGHT_BASE  0x21000000UL  /* Conv weights + FC weights */
#define CNN_OUTPUT_BASE  0x22000000UL  /* 10 class scores × 4 bytes */

#define INPUT_BYTES      784           /* 28 × 28 INT8 */
#define OUTPUT_BYTES     (10 * 4)      /* 10 × INT32 */
#define NUM_CLASSES      10

/* -------------------------------------------------------
 * CNN AXI4-Lite 레지스터
 * ------------------------------------------------------- */
#define CNN_CTRL_BASE   0x43030000UL
#define REG_CNN_CTRL    (CNN_CTRL_BASE + 0x00)
#define REG_CNN_STATUS  (CNN_CTRL_BASE + 0x04)
#define REG_IMG_W       (CNN_CTRL_BASE + 0x08)
#define REG_IMG_H       (CNN_CTRL_BASE + 0x0C)
#define REG_OUT_CH      (CNN_CTRL_BASE + 0x10)
#define REG_IN_ADDR     (CNN_CTRL_BASE + 0x14)
#define REG_WT_ADDR     (CNN_CTRL_BASE + 0x18)
#define REG_OUT_ADDR    (CNN_CTRL_BASE + 0x1C)

#define CNN_CTRL_START  0x01
#define CNN_STATUS_DONE 0x02
#define CNN_STATUS_BUSY 0x01

/* -------------------------------------------------------
 * 테스트 이미지 (MNIST 샘플 10장 — Python gen_test_vectors.py 출력)
 * 간략화: 784 bytes 배열, 실제는 Python으로 생성 후 교체
 * ------------------------------------------------------- */
static const int8_t test_images[10][784] = {
    /* image 0 — digit 7 (zeroes with diagonal stroke) */
    { [0 ... 783] = 0 },  /* 실제 MNIST 데이터로 교체 필요 */
};
static const int true_labels[10] = {7, 2, 1, 0, 4, 1, 4, 9, 5, 9};

/* -------------------------------------------------------
 * 전역 변수
 * ------------------------------------------------------- */
static XAxiDma AxiDma;

/* -------------------------------------------------------
 * 타이머 (XTime — Zynq Global Timer)
 * ------------------------------------------------------- */
static inline u64 get_time_us(void) {
    XTime t;
    XTime_GetTime(&t);
    /* CPU_3x2x (333 MHz) / 2 = 166.67 MHz → 1 tick = 6 ns */
    return (u64)(t) * 6ULL / 1000ULL;  /* us */
}

/* -------------------------------------------------------
 * AXI DMA 초기화
 * ------------------------------------------------------- */
static int dma_init(void) {
    XAxiDma_Config *cfg;
    int ret;

    cfg = XAxiDma_LookupConfig(XPAR_AXI_DMA_0_DEVICE_ID);
    if (!cfg) { xil_printf("DMA config not found\r\n"); return -1; }

    ret = XAxiDma_CfgInitialize(&AxiDma, cfg);
    if (ret != XST_SUCCESS) { xil_printf("DMA init failed\r\n"); return -2; }

    /* SG 모드 비활성화 (Simple DMA) */
    if (XAxiDma_HasSg(&AxiDma)) {
        xil_printf("ERROR: SG mode not supported in Level 2\r\n");
        return -3;
    }
    return 0;
}

/* -------------------------------------------------------
 * CNN 설정 레지스터 쓰기
 * ------------------------------------------------------- */
static void cnn_configure(void) {
    Xil_Out32(REG_IMG_W,    28);
    Xil_Out32(REG_IMG_H,    28);
    Xil_Out32(REG_OUT_CH,   NUM_CLASSES);
    Xil_Out32(REG_IN_ADDR,  CNN_INPUT_BASE);
    Xil_Out32(REG_WT_ADDR,  CNN_WEIGHT_BASE);
    Xil_Out32(REG_OUT_ADDR, CNN_OUTPUT_BASE);
}

/* -------------------------------------------------------
 * DMA 전송 + CNN 실행 (단일 이미지)
 * ------------------------------------------------------- */
static int run_cnn_inference(const int8_t *image_data) {
    /* 1. 이미지를 DDR에 복사 */
    memcpy((void *)CNN_INPUT_BASE, image_data, INPUT_BYTES);
    Xil_DCacheFlushRange(CNN_INPUT_BASE, INPUT_BYTES);

    /* 2. Output 영역 캐시 무효화 */
    Xil_DCacheInvalidateRange(CNN_OUTPUT_BASE, OUTPUT_BYTES);

    /* 3. DMA MM2S (DDR → CNN) */
    int ret = XAxiDma_SimpleTransfer(&AxiDma,
                                      CNN_INPUT_BASE,
                                      INPUT_BYTES,
                                      XAXIDMA_DMA_TO_DEVICE);
    if (ret != XST_SUCCESS) { xil_printf("MM2S start failed\r\n"); return -1; }

    /* 4. CNN START */
    Xil_Out32(REG_CNN_CTRL, CNN_CTRL_START);

    /* 5. DMA S2MM (CNN → DDR Output) */
    ret = XAxiDma_SimpleTransfer(&AxiDma,
                                  CNN_OUTPUT_BASE,
                                  OUTPUT_BYTES,
                                  XAXIDMA_DEVICE_TO_DMA);
    if (ret != XST_SUCCESS) { xil_printf("S2MM start failed\r\n"); return -2; }

    /* 6. 완료 폴링 */
    u32 timeout = 5000000;
    while (timeout--) {
        u32 status = Xil_In32(REG_CNN_STATUS);
        if (status & CNN_STATUS_DONE) break;
        if (timeout == 0) { xil_printf("CNN TIMEOUT\r\n"); return -3; }
    }

    /* 7. DMA 완료 확인 */
    timeout = 1000000;
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DMA_TO_DEVICE)  && timeout--);
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DEVICE_TO_DMA)  && timeout--);
    if (timeout == 0) { xil_printf("DMA TIMEOUT\r\n"); return -4; }

    /* 8. CNN CTRL 클리어 */
    Xil_Out32(REG_CNN_CTRL, 0x00);
    return 0;
}

/* -------------------------------------------------------
 * Argmax
 * ------------------------------------------------------- */
static int cnn_argmax(void) {
    volatile int32_t *scores = (volatile int32_t *)CNN_OUTPUT_BASE;
    int     best_class = 0;
    int32_t best_score = scores[0];

    for (int i = 1; i < NUM_CLASSES; i++) {
        if (scores[i] > best_score) {
            best_score = scores[i];
            best_class = i;
        }
    }
    return best_class;
}

/* -------------------------------------------------------
 * main
 * ------------------------------------------------------- */
int main(void) {
    Xil_ICacheEnable();
    Xil_DCacheEnable();

    xil_printf("\r\n========================================\r\n");
    xil_printf("  3권 최종 프로젝트 Level 2\r\n");
    xil_printf("  CNN Accelerator 단독 실행 검증\r\n");
    xil_printf("========================================\r\n");

    /* DMA 초기화 */
    if (dma_init() != 0) { xil_printf("DMA INIT FAIL\r\n"); return -1; }
    xil_printf("[OK] AXI DMA initialized\r\n");

    /* CNN 설정 */
    cnn_configure();
    xil_printf("[OK] CNN configured (28x28, 10 classes)\r\n");

    xil_printf("\nRunning inference on %d test images...\r\n\n", 10);

    int  correct = 0;
    u64  total_latency_us = 0;

    for (int i = 0; i < 10; i++) {
        u64 t0 = get_time_us();

        int ret = run_cnn_inference(test_images[i]);
        if (ret != 0) {
            xil_printf("[IMG %2d] INFERENCE ERROR (code=%d)\r\n", i, ret);
            continue;
        }

        u64 t1      = get_time_us();
        u64 lat_us  = t1 - t0;

        int pred = cnn_argmax();
        int truth = true_labels[i];
        const char *status = (pred == truth) ? "CORRECT" : "WRONG  ";

        xil_printf("[IMG %2d] Pred=%d True=%d %s | Latency=%llu us\r\n",
                   i, pred, truth, status, lat_us);

        if (pred == truth) correct++;
        total_latency_us += lat_us;
    }

    xil_printf("\n--- Summary ---\r\n");
    xil_printf("Correct: %d/10 (%.1f%%)\r\n",
               correct, (float)correct * 10.0f);
    xil_printf("Avg Latency: %llu us\r\n", total_latency_us / 10);

    if (correct >= 9)
        xil_printf("Level 2: PASS (>=90%%)\r\n");
    else
        xil_printf("Level 2: FAIL (<%d/10 correct)\r\n", 9);

    return 0;
}
