/*
 * level3_main.c — 3권 Ch31 최종 프로젝트 Level 3
 * 실시간 Pcam CNN 추론 (30fps 실시간)
 *
 * 빌드: Vitis Bare-metal BSP (Zynq-7000)
 * 보드: Zybo Z7-20
 * 의존: xaxivdma, xaxidma, xiic, xuartps, xil_cache, xtime_l, xgpio
 */

#include "xparameters.h"
#include "xaxivdma.h"
#include "xaxidma.h"
#include "xiic.h"
#include "xgpio.h"
#include "xuartps.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "xtime_l.h"
#include <string.h>

/* -------------------------------------------------------
 * 메모리 맵
 * ------------------------------------------------------- */
#define FRAME_W         1280
#define FRAME_H         720
#define BYTES_PX        3
#define FRAME_SIZE      (FRAME_W * FRAME_H * BYTES_PX)

#define FB_ADDR0        0x10000000UL
#define FB_ADDR1        (FB_ADDR0 + FRAME_SIZE)
#define FB_ADDR2        (FB_ADDR0 + FRAME_SIZE * 2)

#define CNN_INPUT_BASE  0x20000000UL
#define CNN_OUTPUT_BASE 0x22000000UL

static const u32 frame_addrs[3] = {FB_ADDR0, FB_ADDR1, FB_ADDR2};

#define ROI_X   ((FRAME_W - 280) / 2)
#define ROI_Y   ((FRAME_H - 280) / 2)
#define ROI_W   280
#define ROI_H   280

/* -------------------------------------------------------
 * CNN / LED 레지스터
 * ------------------------------------------------------- */
#define CNN_CTRL_BASE   0x43030000UL
#define REG_CNN_CTRL    (CNN_CTRL_BASE + 0x00)
#define REG_CNN_STATUS  (CNN_CTRL_BASE + 0x04)
#define REG_IMG_W       (CNN_CTRL_BASE + 0x08)
#define REG_IMG_H       (CNN_CTRL_BASE + 0x0C)
#define REG_OUT_CH      (CNN_CTRL_BASE + 0x10)
#define CNN_CTRL_START  0x01
#define CNN_STATUS_DONE 0x02

#define LED_BASE        0x41200000UL
#define LED_DATA        (LED_BASE + 0x00)
#define LED_TRI         (LED_BASE + 0x04)

/* VDMA S2MM 프레임 포인터 상태 레지스터 */
#define VDMA_BASEADDR           0x43000000UL
#define VDMA_S2MM_FRMPTR_STS    (VDMA_BASEADDR + 0x270)

/* -------------------------------------------------------
 * 전역 변수
 * ------------------------------------------------------- */
static XAxiVdma Vdma;
static XAxiDma  AxiDma;
static XIic     Iic;

/* Grayscale LUT */
static uint8_t lut_r[256], lut_g[256], lut_b[256];

/* CNN 결과 */
static volatile int  g_latest_class = -1;
static volatile u32  g_frame_count  = 0;

/* -------------------------------------------------------
 * 타이머
 * ------------------------------------------------------- */
static inline u64 get_time_us(void) {
    XTime t; XTime_GetTime(&t);
    return (u64)t * 6ULL / 1000ULL;
}

/* -------------------------------------------------------
 * Grayscale LUT 초기화
 * ------------------------------------------------------- */
static void build_gray_lut(void) {
    for (int i = 0; i < 256; i++) {
        lut_r[i] = (uint8_t)(i * 77  / 256);
        lut_g[i] = (uint8_t)(i * 150 / 256);
        lut_b[i] = (uint8_t)(i * 29  / 256);
    }
}

/* -------------------------------------------------------
 * 통합 전처리: ROI + Resize + Grayscale (1루프)
 * ------------------------------------------------------- */
static void preprocess_combined(u32 fb_addr, uint8_t *gray28) {
    for (int y = 0; y < 28; y++) {
        int sy = ROI_Y + y * ROI_H / 28;
        for (int x = 0; x < 28; x++) {
            int sx = ROI_X + x * ROI_W / 28;
            volatile uint8_t *p = (volatile uint8_t *)
                (fb_addr + (u32)(sy * FRAME_W + sx) * BYTES_PX);
            gray28[y * 28 + x] =
                lut_r[p[0]] + lut_g[p[1]] + lut_b[p[2]];
        }
    }
}

/* -------------------------------------------------------
 * INT8 Quantization
 * ------------------------------------------------------- */
static void quantize(const uint8_t *src, int8_t *dst, int n) {
    for (int i = 0; i < n; i++) {
        int32_t v = (int32_t)src[i] - 128;
        dst[i] = (int8_t)(v < -128 ? -128 : v > 127 ? 127 : v);
    }
}

/* -------------------------------------------------------
 * CNN 추론
 * ------------------------------------------------------- */
static int run_cnn(const int8_t *input784) {
    /* Input → DDR */
    memcpy((void *)CNN_INPUT_BASE, input784, 784);
    Xil_DCacheFlushRange(CNN_INPUT_BASE, 784);
    Xil_DCacheInvalidateRange(CNN_OUTPUT_BASE, 40);

    /* DMA MM2S */
    XAxiDma_SimpleTransfer(&AxiDma, CNN_INPUT_BASE, 784,
                            XAXIDMA_DMA_TO_DEVICE);
    /* CNN START */
    Xil_Out32(REG_CNN_CTRL, CNN_CTRL_START);
    /* DMA S2MM */
    XAxiDma_SimpleTransfer(&AxiDma, CNN_OUTPUT_BASE, 40,
                            XAXIDMA_DEVICE_TO_DMA);
    /* 완료 대기 */
    u32 t = 5000000;
    while (!(Xil_In32(REG_CNN_STATUS) & CNN_STATUS_DONE) && t--);
    if (!t) return -1;
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DMA_TO_DEVICE) && t--);
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DEVICE_TO_DMA) && t--);
    Xil_Out32(REG_CNN_CTRL, 0);
    return 0;
}

/* -------------------------------------------------------
 * Argmax
 * ------------------------------------------------------- */
static int cnn_argmax(void) {
    volatile int32_t *s = (volatile int32_t *)CNN_OUTPUT_BASE;
    int best = 0;
    for (int i = 1; i < 10; i++)
        if (s[i] > s[best]) best = i;
    return best;
}

/* -------------------------------------------------------
 * LED 출력
 * ------------------------------------------------------- */
static void update_led(int cls) {
    Xil_Out32(LED_TRI,  0x00);  /* 출력 방향 */
    Xil_Out32(LED_DATA, (u32)(cls & 0x0F));
}

/* -------------------------------------------------------
 * VDMA Circular Buffer 초기화
 * ------------------------------------------------------- */
static int vdma_init_circular(void) {
    XAxiVdma_Config *cfg =
        XAxiVdma_LookupConfig(XPAR_AXI_VDMA_0_DEVICE_ID);
    if (!cfg) return -1;
    XAxiVdma_CfgInitialize(&Vdma, cfg, cfg->BaseAddress);

    XAxiVdma_DmaSetup S2MMCfg = {0};
    S2MMCfg.VertSizeInput      = FRAME_H;
    S2MMCfg.HoriSizeInput      = FRAME_W * BYTES_PX;
    S2MMCfg.Stride             = FRAME_W * BYTES_PX;
    S2MMCfg.FrameDelay         = 0;
    S2MMCfg.EnableCircularBuf  = 1;  /* 실시간 Circular */
    S2MMCfg.EnableSync         = 1;
    S2MMCfg.FrameStoreStartAddr[0] = FB_ADDR0;
    S2MMCfg.FrameStoreStartAddr[1] = FB_ADDR1;
    S2MMCfg.FrameStoreStartAddr[2] = FB_ADDR2;

    XAxiVdma_DmaConfig(&Vdma, XAXIVDMA_WRITE, &S2MMCfg);
    XAxiVdma_DmaSetBufferAddr(&Vdma, XAXIVDMA_WRITE,
                               S2MMCfg.FrameStoreStartAddr);
    XAxiVdma_DmaStart(&Vdma, XAXIVDMA_WRITE);
    return 0;
}

/* -------------------------------------------------------
 * 새 프레임 확인
 * ------------------------------------------------------- */
static u32 last_s2mm_ptr = 0xFF;
static int check_new_frame(u32 *out_addr) {
    u32 ptr = Xil_In32(VDMA_S2MM_FRMPTR_STS) & 0x1F;
    if (ptr == last_s2mm_ptr) return 0;
    last_s2mm_ptr = ptr;
    u32 done_idx = (ptr + 2) % 3;
    *out_addr = frame_addrs[done_idx];
    return 1;
}

/* -------------------------------------------------------
 * main
 * ------------------------------------------------------- */
int main(void) {
    Xil_ICacheEnable();
    Xil_DCacheEnable();
    build_gray_lut();

    xil_printf("\r\n========================================\r\n");
    xil_printf("  3권 최종 프로젝트 Level 3\r\n");
    xil_printf("  실시간 Pcam CNN 추론 (30fps)\r\n");
    xil_printf("========================================\r\n");

    /* VDMA */
    if (vdma_init_circular() != 0) {
        xil_printf("VDMA FAIL\r\n"); return -1;
    }
    xil_printf("[OK] VDMA Circular started\r\n");

    /* AXI DMA */
    XAxiDma_Config *dcfg = XAxiDma_LookupConfig(XPAR_AXI_DMA_0_DEVICE_ID);
    XAxiDma_CfgInitialize(&AxiDma, dcfg);
    xil_printf("[OK] AXI DMA initialized\r\n");

    /* CNN 설정 */
    Xil_Out32(REG_IMG_W,  28);
    Xil_Out32(REG_IMG_H,  28);
    Xil_Out32(REG_OUT_CH, 10);
    xil_printf("[OK] CNN configured\r\n");

    /* LED 초기화 */
    Xil_Out32(LED_TRI, 0x00);
    Xil_Out32(LED_DATA, 0x00);

    xil_printf("System running (real-time)...\r\n\n");

    static uint8_t gray28[784];
    static int8_t  cnn_in[784];
    u32 frame_count = 0;
    u64 last_report = get_time_us();

    while (1) {
        u32 frame_addr;
        if (!check_new_frame(&frame_addr)) continue;

        /* 캐시 무효화 */
        Xil_DCacheInvalidateRange(frame_addr, FRAME_SIZE);

        /* 전처리 + CNN */
        preprocess_combined(frame_addr, gray28);
        quantize(gray28, cnn_in, 784);
        if (run_cnn(cnn_in) != 0) continue;

        int pred = cnn_argmax();
        update_led(pred);
        g_latest_class = pred;
        frame_count++;

        /* 1초마다 UART 출력 */
        u64 now = get_time_us();
        if (now - last_report >= 1000000ULL) {
            u32 fps = frame_count * 1000000U / (u32)(now - last_report);
            xil_printf("[Realtime] FPS=%u | Class=%d | LED=0x%X\r\n",
                       fps, pred, pred & 0xF);
            frame_count = 0;
            last_report = now;
        }
    }
}
