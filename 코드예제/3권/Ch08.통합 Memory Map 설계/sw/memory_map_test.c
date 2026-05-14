/**
 * memory_map_test.c
 * 3권 Ch08 — Memory Map 유효성 테스트
 *
 * 시스템 초기화 후, Main Loop 시작 전에 1회 실행.
 * 각 DDR 버퍼에 테스트 패턴을 쓰고 읽어 접근 가능 여부 확인.
 * 모든 버퍼가 PASS이어야 Main Loop를 시작한다.
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal BSP
 */

#include "memory_map_final.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "xstatus.h"

/* ============================================================
 * 단일 버퍼 테스트
 * 패턴: 각 4바이트 워드 = (base_addr XOR 0xA5A5A5A5)
 * ============================================================ */
static int test_buf(uint32_t base, uint32_t size, const char *name) {
    volatile uint32_t *p = (volatile uint32_t*)base;
    uint32_t count = size / 4;

    /* 쓰기 */
    for (uint32_t i = 0; i < count; i++) {
        p[i] = (base + i * 4u) ^ 0xA5A5A5A5UL;
    }
    /* Cache Flush */
    Xil_DCacheFlushRange(base, size);
    /* Cache Invalidate */
    Xil_DCacheInvalidateRange(base, size);

    /* 읽기 및 비교 */
    for (uint32_t i = 0; i < count; i++) {
        uint32_t exp = (base + i * 4u) ^ 0xA5A5A5A5UL;
        if (p[i] != exp) {
            xil_printf("  [FAIL] %-22s @ 0x%08X: exp=0x%08X got=0x%08X\r\n",
                       name, base + i * 4u, exp, p[i]);
            return XST_FAILURE;
        }
    }
    xil_printf("  [PASS] %-22s base=0x%08X size=%u KB\r\n",
               name, base, size / 1024u);
    return XST_SUCCESS;
}

/* ============================================================
 * 포인터 매크로 접근 테스트
 * ============================================================ */
static int test_pointer_macros(void) {
    int pass = 1;

    /* CNN Input 포인터 테스트 */
    volatile int8_t *p_in = CNN_INPUT_PTR(0, 0);
    *p_in = -42;
    Xil_DCacheFlushRange(CNN_INPUT_BASE, 4);
    Xil_DCacheInvalidateRange(CNN_INPUT_BASE, 4);
    if (*p_in != -42) {
        xil_printf("  [FAIL] CNN_INPUT_PTR 접근 오류\r\n");
        pass = 0;
    } else {
        xil_printf("  [PASS] CNN_INPUT_PTR(0,0) 접근\r\n");
    }

    /* Overlay 포인터 테스트 */
    OVERLAY_SET_PIX(0, 0, ARGB_GREEN);
    Xil_DCacheFlushRange(OVERLAY_BASE, 4);
    Xil_DCacheInvalidateRange(OVERLAY_BASE, 4);
    if (*OVERLAY_PIX_PTR(0, 0) != ARGB_GREEN) {
        xil_printf("  [FAIL] OVERLAY_SET_PIX 접근 오류\r\n");
        pass = 0;
    } else {
        xil_printf("  [PASS] OVERLAY_SET_PIX(0,0,GREEN) 접근\r\n");
    }
    /* Overlay 클리어 */
    OVERLAY_SET_PIX(0, 0, ARGB_TRANSPARENT);

    /* FC Score 포인터 테스트 */
    volatile int32_t *fc = FC_SCORE_PTR(0);
    *fc = 12345;
    Xil_DCacheFlushRange(FC_OUT_BASE, 4);
    Xil_DCacheInvalidateRange(FC_OUT_BASE, 4);
    if (*fc != 12345) {
        xil_printf("  [FAIL] FC_SCORE_PTR 접근 오류\r\n");
        pass = 0;
    } else {
        xil_printf("  [PASS] FC_SCORE_PTR(0) 접근\r\n");
    }
    *fc = 0;

    return pass ? XST_SUCCESS : XST_FAILURE;
}

/* ============================================================
 * 전체 Memory Map 유효성 테스트 (외부 호출 함수)
 * ============================================================ */
int memory_map_test_all(void) {
    int all_pass = 1;

    xil_printf("\r\n");
    xil_printf("========================================\r\n");
    xil_printf("  Memory Map 유효성 테스트\r\n");
    xil_printf("========================================\r\n");

    /* 각 버퍼 1KB 범위만 테스트 (전체 클리어 시간 절약) */
    if (test_buf(VDMA_FRAME0_BASE, 0x1000, "Frame0 (1KB)") != XST_SUCCESS) all_pass = 0;
    if (test_buf(VDMA_FRAME1_BASE, 0x1000, "Frame1 (1KB)") != XST_SUCCESS) all_pass = 0;
    if (test_buf(VDMA_FRAME2_BASE, 0x1000, "Frame2 (1KB)") != XST_SUCCESS) all_pass = 0;
    if (test_buf(CNN_INPUT_BASE,   CNN_INPUT_SIZE,  "CNN Input")  != XST_SUCCESS) all_pass = 0;
    if (test_buf(CNN_WEIGHT_BASE,  0x1000, "CNN Weight (1KB)") != XST_SUCCESS) all_pass = 0;
    if (test_buf(CNN_OUTPUT_BASE,  0x1000, "CNN Output (1KB)") != XST_SUCCESS) all_pass = 0;
    if (test_buf(OVERLAY_BASE,     0x1000, "Overlay (1KB)")    != XST_SUCCESS) all_pass = 0;

    xil_printf("\r\n[포인터 매크로 접근 테스트]\r\n");
    if (test_pointer_macros() != XST_SUCCESS) all_pass = 0;

    xil_printf("\r\n[주소 정보 요약]\r\n");
    xil_printf("  VDMA Frame0:   0x%08X\r\n", VDMA_FRAME0_BASE);
    xil_printf("  VDMA Frame1:   0x%08X\r\n", VDMA_FRAME1_BASE);
    xil_printf("  VDMA Frame2:   0x%08X\r\n", VDMA_FRAME2_BASE);
    xil_printf("  CNN Input:     0x%08X (%u bytes)\r\n", CNN_INPUT_BASE, CNN_INPUT_BYTES);
    xil_printf("  CNN Weight:    0x%08X (1MB)\r\n", CNN_WEIGHT_BASE);
    xil_printf("  CNN Output:    0x%08X (%u bytes)\r\n", CNN_OUTPUT_BASE, CONV_OUT_BYTES);
    xil_printf("  FC Output:     0x%08X (%u bytes)\r\n", FC_OUT_BASE, FC_OUT_BYTES);
    xil_printf("  Overlay:       0x%08X (4MB)\r\n", OVERLAY_BASE);

    xil_printf("========================================\r\n");
    if (all_pass) {
        xil_printf("  결과: 전체 PASS — Main Loop 시작 가능\r\n");
    } else {
        xil_printf("  결과: 일부 FAIL — 주소 설정 및 Block Design 확인 필요\r\n");
    }
    xil_printf("========================================\r\n");

    return all_pass ? XST_SUCCESS : XST_FAILURE;
}
