/**
 * register_map_verify.c
 * 3권 Ch09 — Register Map 검증 구현
 *
 * 1. IP 베이스 주소 일치 확인 (xparameters.h vs register_map.h)
 * 2. 읽기/쓰기 가능 레지스터 R/W 테스트
 * 3. CNN Accelerator 레지스터 덤프
 * 4. 오류 상태 보고
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal BSP
 */

#include "register_map.h"
#include "memory_map_final.h"
#include "xil_printf.h"
#include "xstatus.h"

/* ============================================================
 * 전역 오류 상태 인스턴스
 * ============================================================ */
SystemErrorStatus g_sys_err = {0};

/* ============================================================
 * CNN Accelerator 레지스터 덤프
 * ============================================================ */
void cnn_reg_dump(void) {
    uint32_t img  = CNN_READ(CNN_REG_IMG_SIZE);
    uint32_t cfg  = CNN_READ(CNN_REG_CONFIG);

    xil_printf("[CNN Accelerator 레지스터 덤프]\r\n");
    xil_printf("  STATUS:      0x%08X  busy=%d done=%d err=%d\r\n",
               CNN_READ(CNN_REG_STATUS),
               (CNN_READ(CNN_REG_STATUS) >> 0) & 1,
               (CNN_READ(CNN_REG_STATUS) >> 1) & 1,
               (CNN_READ(CNN_REG_STATUS) >> 2) & 1);
    xil_printf("  INPUT_ADDR:  0x%08X\r\n", CNN_READ(CNN_REG_INPUT_ADDR));
    xil_printf("  WEIGHT_ADDR: 0x%08X\r\n", CNN_READ(CNN_REG_WEIGHT_ADDR));
    xil_printf("  OUTPUT_ADDR: 0x%08X\r\n", CNN_READ(CNN_REG_OUTPUT_ADDR));
    xil_printf("  IMG_SIZE:    H=%u W=%u\r\n",
               (img >> 8) & 0xFF, img & 0xFF);
    xil_printf("  CONFIG:      OutCh=%u InCh=%u\r\n",
               (cfg >> 8) & 0xFF, cfg & 0xFF);
    xil_printf("  LATENCY:     %u cycles\r\n", CNN_READ(CNN_REG_LATENCY));
    xil_printf("  VERSION:     0x%08X\r\n",    CNN_READ(CNN_REG_VERSION));
}

/* ============================================================
 * CNN Accelerator R/W 레지스터 검증
 * ============================================================ */
static int verify_cnn_rw(void) {
    const struct {
        uint32_t ofs;
        uint32_t val;
        const char *name;
    } tests[] = {
        { CNN_REG_INPUT_ADDR,  CNN_INPUT_BASE,  "INPUT_ADDR"  },
        { CNN_REG_WEIGHT_ADDR, CNN_WEIGHT_BASE, "WEIGHT_ADDR" },
        { CNN_REG_OUTPUT_ADDR, CNN_OUTPUT_BASE, "OUTPUT_ADDR" },
        { CNN_REG_IMG_SIZE,    CNN_IMG_SIZE(28, 28), "IMG_SIZE" },
        { CNN_REG_CONFIG,      CNN_CONFIG(8, 1),     "CONFIG"  },
    };
    int n = sizeof(tests) / sizeof(tests[0]);
    int pass = 1;

    /* 소프트 리셋 후 테스트 */
    cnn_soft_reset();

    for (int i = 0; i < n; i++) {
        CNN_WRITE(tests[i].ofs, tests[i].val);
        uint32_t rd = CNN_READ(tests[i].ofs);
        if (rd == tests[i].val) {
            xil_printf("  [PASS] CNN %-12s = 0x%08X\r\n",
                       tests[i].name, rd);
        } else {
            xil_printf("  [FAIL] CNN %-12s: wrote=0x%08X read=0x%08X\r\n",
                       tests[i].name, tests[i].val, rd);
            pass = 0;
        }
    }
    return pass;
}

/* ============================================================
 * 영상 필터 R/W 레지스터 검증
 * ============================================================ */
static int verify_vfilter_rw(void) {
    int pass = 1;

    /* Grayscale 모드 설정 후 읽기 */
    VF_WRITE(VF_CTRL_OFS, VF_MODE_GRAYSCALE);
    uint32_t rd = VF_READ(VF_CTRL_OFS);
    if (rd == VF_MODE_GRAYSCALE) {
        xil_printf("  [PASS] VF CTRL = 0x%02X (Grayscale)\r\n", rd);
    } else {
        xil_printf("  [FAIL] VF CTRL: wrote=0x%02X read=0x%08X\r\n",
                   VF_MODE_GRAYSCALE, rd);
        pass = 0;
    }

    /* Threshold 설정 */
    VF_WRITE(VF_THRESHOLD_OFS, 128);
    rd = VF_READ(VF_THRESHOLD_OFS);
    if ((rd & 0xFF) == 128) {
        xil_printf("  [PASS] VF THRESHOLD = %u\r\n", rd & 0xFF);
    } else {
        xil_printf("  [FAIL] VF THRESHOLD: wrote=128 read=%u\r\n", rd & 0xFF);
        pass = 0;
    }

    /* Bypass로 복원 */
    VF_WRITE(VF_CTRL_OFS, VF_MODE_BYPASS);
    return pass;
}

/* ============================================================
 * 주소 일치 검증
 * ============================================================ */
static int verify_base_addresses(void) {
    int pass = 1;

    xil_printf("[IP 베이스 주소 확인]\r\n");

    /* CNN Accelerator */
    if (CNN_ACCEL_BASE == (uint32_t)XPAR_CNN_ACCEL_0_BASEADDR) {
        xil_printf("  [PASS] CNN_ACCEL_BASE = 0x%08X\r\n", CNN_ACCEL_BASE);
    } else {
        xil_printf("  [FAIL] CNN_ACCEL_BASE mismatch: "
                   "register_map=0x%08X xparameters=0x%08X\r\n",
                   CNN_ACCEL_BASE, (uint32_t)XPAR_CNN_ACCEL_0_BASEADDR);
        pass = 0;
    }

    /* 영상 필터 */
    if (VF_BASE == (uint32_t)XPAR_VIDEO_FILTER_0_BASEADDR) {
        xil_printf("  [PASS] VF_BASE = 0x%08X\r\n", VF_BASE);
    } else {
        xil_printf("  [FAIL] VF_BASE mismatch: "
                   "register_map=0x%08X xparameters=0x%08X\r\n",
                   VF_BASE, (uint32_t)XPAR_VIDEO_FILTER_0_BASEADDR);
        pass = 0;
    }

    return pass;
}

/* ============================================================
 * 전체 Register Map 검증 (외부 호출 함수)
 * ============================================================ */
int register_map_verify_all(void) {
    int all_pass = 1;

    xil_printf("\r\n");
    xil_printf("========================================\r\n");
    xil_printf("  Register Map 검증\r\n");
    xil_printf("========================================\r\n");

    /* 1. 주소 일치 확인 */
    if (!verify_base_addresses()) all_pass = 0;

    /* 2. CNN Accelerator R/W 테스트 */
    xil_printf("\r\n[CNN Accelerator 레지스터 R/W 테스트]\r\n");
    if (!verify_cnn_rw()) all_pass = 0;

    /* 3. 영상 필터 R/W 테스트 */
    xil_printf("\r\n[영상 필터 레지스터 R/W 테스트]\r\n");
    if (!verify_vfilter_rw()) all_pass = 0;

    /* 4. CNN 레지스터 덤프 */
    xil_printf("\r\n");
    cnn_reg_dump();

    xil_printf("\r\n========================================\r\n");
    xil_printf("  결과: %s\r\n", all_pass ? "전체 PASS" : "일부 FAIL");
    xil_printf("========================================\r\n");

    return all_pass ? XST_SUCCESS : XST_FAILURE;
}

/* ============================================================
 * 오류 상태 UART 출력
 * ============================================================ */
void print_error_status(void) {
    xil_printf("[시스템 오류 상태]\r\n");
    xil_printf("  총 프레임: %u / 오류 프레임: %u\r\n",
               g_sys_err.total_frames, g_sys_err.error_frames);
    xil_printf("  CNN 타임아웃: %u회  HW 오류: %u회\r\n",
               g_sys_err.cnn_timeout, g_sys_err.cnn_error);
    xil_printf("  DMA MM2S: %u회  S2MM: %u회\r\n",
               g_sys_err.dma_mm2s_err, g_sys_err.dma_s2mm_err);
    xil_printf("  Pcam: %u회  VDMA: %u회\r\n",
               g_sys_err.pcam_err, g_sys_err.vdma_err);
}
