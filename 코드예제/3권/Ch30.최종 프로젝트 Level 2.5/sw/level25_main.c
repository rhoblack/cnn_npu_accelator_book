/*
 * level25_main.c — 3권 Ch30 최종 프로젝트 Level 2.5
 * 카메라 단일 프레임 CNN 추론
 *
 * 빌드: Vitis Bare-metal BSP (Zynq-7000)
 * 보드: Zybo Z7-20
 * 의존: xaxivdma, xaxidma, xiic, xuartps, xil_cache, xtime_l
 */

#include "xparameters.h"
#include "xaxivdma.h"
#include "xaxidma.h"
#include "xiic.h"
#include "xuartps.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "xtime_l.h"
#include <string.h>

/* -------------------------------------------------------
 * 메모리 맵
 * ------------------------------------------------------- */
#define FRAME_BUF_CAPTURE   0x10000000UL   /* 캡처 전용 DDR 버퍼 */
#define CNN_INPUT_BASE      0x20000000UL
#define CNN_WEIGHT_BASE     0x21000000UL
#define CNN_OUTPUT_BASE     0x22000000UL

#define FRAME_W             1280
#define FRAME_H             720
#define BYTES_PER_PIX       3
#define FRAME_SIZE          (FRAME_W * FRAME_H * BYTES_PER_PIX)

#define ROI_X               ((FRAME_W - 280) / 2)   /* 500 */
#define ROI_Y               ((FRAME_H - 280) / 2)   /* 220 */
#define ROI_W               280
#define ROI_H               280

/* -------------------------------------------------------
 * CNN 레지스터
 * ------------------------------------------------------- */
#define CNN_CTRL_BASE   0x43030000UL
#define REG_CNN_CTRL    (CNN_CTRL_BASE + 0x00)
#define REG_CNN_STATUS  (CNN_CTRL_BASE + 0x04)
#define REG_IMG_W       (CNN_CTRL_BASE + 0x08)
#define REG_IMG_H       (CNN_CTRL_BASE + 0x0C)
#define REG_OUT_CH      (CNN_CTRL_BASE + 0x10)
#define CNN_CTRL_START  0x01
#define CNN_STATUS_DONE 0x02

/* -------------------------------------------------------
 * 전역 변수
 * ------------------------------------------------------- */
static XAxiVdma Vdma;
static XAxiDma  AxiDma;
static XIic     Iic;

/* CNN 입력 스택 버퍼 */
static int8_t  cnn_input_local[784];   /* 28×28 */
static uint8_t roi_buf  [280*280*3];   /* ROI RGB888 */
static uint8_t resized  [28*28*3];     /* Resize RGB888 */
static uint8_t gray_buf [28*28];       /* Grayscale */

/* -------------------------------------------------------
 * 타이머
 * ------------------------------------------------------- */
static inline u64 get_time_us(void) {
    XTime t; XTime_GetTime(&t);
    return (u64)t * 6ULL / 1000ULL;
}

/* -------------------------------------------------------
 * ROI 추출 (인라인 구현 — Ch11 roi.c 기능 포함)
 * ------------------------------------------------------- */
static void roi_extract(u32 fb_addr, int rx, int ry, int rw, int rh,
                        uint8_t *out) {
    for (int y = 0; y < rh; y++) {
        volatile uint8_t *src = (volatile uint8_t *)
            (fb_addr + (u32)((ry + y) * FRAME_W + rx) * BYTES_PER_PIX);
        uint8_t *dst = out + y * rw * BYTES_PER_PIX;
        for (int x = 0; x < rw * BYTES_PER_PIX; x++)
            dst[x] = src[x];
    }
}

/* -------------------------------------------------------
 * Nearest Neighbor Resize (인라인 구현 — Ch13 resize.c 포함)
 * ------------------------------------------------------- */
static void resize_nn(const uint8_t *src, int sw, int sh,
                      uint8_t *dst, int dw, int dh) {
    for (int y = 0; y < dh; y++) {
        int sy = y * sh / dh;
        for (int x = 0; x < dw; x++) {
            int sx = x * sw / dw;
            const uint8_t *s = src + (sy * sw + sx) * BYTES_PER_PIX;
            uint8_t       *d = dst + (y  * dw + x ) * BYTES_PER_PIX;
            d[0] = s[0]; d[1] = s[1]; d[2] = s[2];
        }
    }
}

/* -------------------------------------------------------
 * RGB → Grayscale (Ch12 grayscale.c 포함)
 * ------------------------------------------------------- */
static void rgb_to_gray(const uint8_t *rgb, uint8_t *gray, int npix) {
    for (int i = 0; i < npix; i++) {
        uint32_t r = rgb[i*3+0];
        uint32_t g = rgb[i*3+1];
        uint32_t b = rgb[i*3+2];
        gray[i] = (uint8_t)((r * 77 + g * 150 + b * 29) >> 8);
    }
}

/* -------------------------------------------------------
 * INT8 Quantization (Ch14 cnn_input_gen.c 포함)
 * ------------------------------------------------------- */
static void quantize_uint8_to_int8(const uint8_t *src, int8_t *dst,
                                   int n, uint8_t zero_point) {
    for (int i = 0; i < n; i++) {
        int32_t v = (int32_t)src[i] - (int32_t)zero_point;
        if (v >  127) v =  127;
        if (v < -128) v = -128;
        dst[i] = (int8_t)v;
    }
}

/* -------------------------------------------------------
 * VDMA Single-Shot 캡처
 * ------------------------------------------------------- */
static int vdma_capture_single_frame(void) {
    XAxiVdma_DmaSetup WriteCfg;
    memset(&WriteCfg, 0, sizeof(WriteCfg));

    WriteCfg.VertSizeInput       = FRAME_H;
    WriteCfg.HoriSizeInput       = FRAME_W * BYTES_PER_PIX;
    WriteCfg.Stride              = FRAME_W * BYTES_PER_PIX;
    WriteCfg.FrameDelay          = 0;
    WriteCfg.EnableCircularBuf   = 0;   /* Single-Shot */
    WriteCfg.EnableSync          = 1;
    WriteCfg.PointNum            = 0;
    WriteCfg.EnableFrameCounter  = 1;
    WriteCfg.FixedFrameStoreAddr = 1;
    WriteCfg.FrameStoreStartAddr[0] = FRAME_BUF_CAPTURE;

    XAxiVdma_DmaConfig(&Vdma, XAXIVDMA_WRITE, &WriteCfg);
    XAxiVdma_DmaSetBufferAddr(&Vdma, XAXIVDMA_WRITE,
                               WriteCfg.FrameStoreStartAddr);
    XAxiVdma_DmaStart(&Vdma, XAXIVDMA_WRITE);

    /* 완료 대기 */
    u32 timeout = 20000000;
    while (XAxiVdma_IsBusy(&Vdma, XAXIVDMA_WRITE) && timeout--);
    if (timeout == 0) { xil_printf("VDMA timeout!\r\n"); return -1; }

    /* 캐시 무효화 */
    Xil_DCacheInvalidateRange(FRAME_BUF_CAPTURE, FRAME_SIZE);
    xil_printf("[OK] Frame captured at 0x%08X\r\n",
               (unsigned)FRAME_BUF_CAPTURE);
    return 0;
}

/* -------------------------------------------------------
 * 전처리 파이프라인
 * ------------------------------------------------------- */
static int preprocess_frame(void) {
    /* 1. ROI 추출 */
    roi_extract(FRAME_BUF_CAPTURE, ROI_X, ROI_Y, ROI_W, ROI_H, roi_buf);
    xil_printf("[OK] ROI extracted (%d,%d,%d,%d)\r\n",
               ROI_X, ROI_Y, ROI_W, ROI_H);

    /* 2. 28×28 Resize */
    resize_nn(roi_buf, ROI_W, ROI_H, resized, 28, 28);
    xil_printf("[OK] Resized to 28x28\r\n");

    /* 3. Grayscale */
    rgb_to_gray(resized, gray_buf, 28 * 28);
    xil_printf("[OK] Grayscale converted\r\n");

    /* 4. INT8 Quantization (zero_point = 128) */
    quantize_uint8_to_int8(gray_buf, cnn_input_local, 784, 128);
    xil_printf("[OK] INT8 quantized\r\n");

    /* 5. CNN Input DDR에 복사 */
    memcpy((void *)CNN_INPUT_BASE, cnn_input_local, 784);
    Xil_DCacheFlushRange(CNN_INPUT_BASE, 784);
    return 0;
}

/* -------------------------------------------------------
 * CNN 추론 (Level 2와 동일 로직)
 * ------------------------------------------------------- */
static int run_cnn(void) {
    /* S2MM을 먼저 준비해야 CNN 출력 스트림을 놓치지 않는다. */
    Xil_DCacheInvalidateRange(CNN_OUTPUT_BASE, 10 * 4);
    XAxiDma_SimpleTransfer(&AxiDma, CNN_OUTPUT_BASE, 10 * 4,
                            XAXIDMA_DEVICE_TO_DMA);

    /* MM2S 입력 전송 준비 */
    Xil_DCacheFlushRange(CNN_INPUT_BASE, 784);
    XAxiDma_SimpleTransfer(&AxiDma, CNN_INPUT_BASE, 784,
                            XAXIDMA_DMA_TO_DEVICE);

    /* CNN START */
    Xil_Out32(REG_CNN_CTRL, CNN_CTRL_START);

    /* 완료 폴링 */
    u32 timeout = 5000000;
    while (!(Xil_In32(REG_CNN_STATUS) & CNN_STATUS_DONE) && timeout--);
    if (timeout == 0) { xil_printf("CNN TIMEOUT!\r\n"); return -1; }

    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DMA_TO_DEVICE) && timeout--);
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DEVICE_TO_DMA) && timeout--);

    Xil_Out32(REG_CNN_CTRL, 0x00);
    return 0;
}

static int cnn_argmax(void) {
    volatile int32_t *s = (volatile int32_t *)CNN_OUTPUT_BASE;
    int best = 0;
    for (int i = 1; i < 10; i++)
        if (s[i] > s[best]) best = i;
    return best;
}

/* -------------------------------------------------------
 * CNN 입력 이미지 UART 전송 (Python 비교용)
 * ------------------------------------------------------- */
static void send_cnn_input_uart(void) {
    Xil_DCacheInvalidateRange(CNN_INPUT_BASE, 784);
    volatile int8_t *buf = (volatile int8_t *)CNN_INPUT_BASE;
    xil_printf("BEGIN_IMAGE\r\n");
    for (int i = 0; i < 784; i++) {
        xil_printf("%d", (int)buf[i]);
        if (i < 783) xil_printf(",");
        if ((i + 1) % 28 == 0) xil_printf("\r\n");
    }
    xil_printf("END_IMAGE\r\n");
}

/* -------------------------------------------------------
 * main
 * ------------------------------------------------------- */
int main(void) {
    Xil_ICacheEnable();
    Xil_DCacheEnable();

    xil_printf("\r\n========================================\r\n");
    xil_printf("  3권 최종 프로젝트 Level 2.5\r\n");
    xil_printf("  카메라 단일 프레임 CNN 추론\r\n");
    xil_printf("========================================\r\n");

    /* VDMA 초기화 (기본 초기화만 수행, 실행은 'C' 명령에서) */
    XAxiVdma_Config *vcfg = XAxiVdma_LookupConfig(XPAR_AXI_VDMA_0_DEVICE_ID);
    XAxiVdma_CfgInitialize(&Vdma, vcfg, vcfg->BaseAddress);
    xil_printf("[OK] VDMA initialized\r\n");

    /* DMA 초기화 */
    XAxiDma_Config *dcfg = XAxiDma_LookupConfig(XPAR_AXI_DMA_0_DEVICE_ID);
    XAxiDma_CfgInitialize(&AxiDma, dcfg);
    xil_printf("[OK] AXI DMA initialized\r\n");

    /* CNN 설정 */
    Xil_Out32(REG_IMG_W,  28);
    Xil_Out32(REG_IMG_H,  28);
    Xil_Out32(REG_OUT_CH, 10);
    xil_printf("[OK] CNN configured\r\n");

    xil_printf("\nCommands:\r\n");
    xil_printf("  C: Capture & Infer\r\n");
    xil_printf("  S: Send image via UART\r\n");
    xil_printf("  Q: Quit\r\n\n");

    while (1) {
        if (!XUartPs_IsReceiveData(XPAR_XUARTPS_0_BASEADDR)) continue;
        char cmd = (char)XUartPs_RecvByte(XPAR_XUARTPS_0_BASEADDR);

        if (cmd == 'C' || cmd == 'c') {
            xil_printf("> C\r\n");
            u64 t0 = get_time_us();

            if (vdma_capture_single_frame() != 0) continue;
            if (preprocess_frame()          != 0) continue;

            u64 t1 = get_time_us();
            if (run_cnn() != 0) continue;
            u64 t2 = get_time_us();

            int pred = cnn_argmax();
            xil_printf("Classification: %d | Preproc=%llu us CNN=%llu us\r\n",
                       pred, t1 - t0, t2 - t1);

        } else if (cmd == 'S' || cmd == 's') {
            xil_printf("> S\r\n");
            send_cnn_input_uart();

        } else if (cmd == 'Q' || cmd == 'q') {
            xil_printf("Quit.\r\n");
            break;
        }
    }
    return 0;
}
