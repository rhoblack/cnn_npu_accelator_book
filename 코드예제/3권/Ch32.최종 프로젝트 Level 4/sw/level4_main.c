/*
 * level4_main.c — 3권 Ch32 최종 프로젝트 Level 4
 * Pcam + CNN + HDMI Overlay 최종 통합
 *
 * 빌드: Vitis Bare-metal BSP (Zynq-7000)
 * 보드: Zybo Z7-20
 * 의존: xaxivdma, xaxidma, xiic, xuartps, xgpio, xil_cache, xtime_l
 */

#include "xparameters.h"
#include "xaxivdma.h"
#include "xaxidma.h"
#include "xuartps.h"
#include "xgpio.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "xtime_l.h"
#include <string.h>
#include <stdio.h>

/* -------------------------------------------------------
 * 메모리 맵 / 화면 크기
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
 * 색상 (RGB888)
 * ------------------------------------------------------- */
#define COLOR_GREEN     0x00FF00
#define COLOR_RED       0xFF0000
#define COLOR_YELLOW    0xFFFF00
#define COLOR_WHITE     0xFFFFFF
#define COLOR_BLACK     0x000000
#define COLOR_CYAN      0x00FFFF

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

#define LED_BASE    0x41200000UL
#define LED_DATA    (LED_BASE + 0x00)
#define LED_TRI     (LED_BASE + 0x04)

#define VDMA_BASEADDR        0x43000000UL
#define VDMA_S2MM_FRMPTR_STS (VDMA_BASEADDR + 0x270)

/* -------------------------------------------------------
 * Bitmap Font (5×8 최소 서브셋 — 숫자 0~9, 알파벳 일부)
 * 실제 폰트는 Ch21 font.h에서 참조
 * ------------------------------------------------------- */
#define FONT_W  6
#define FONT_H  8

static const uint8_t font5x8[][8] = {
    {0x7E,0x81,0x81,0x81,0x81,0x81,0x7E,0x00}, /* 0 */
    {0x00,0x82,0xFF,0x80,0x00,0x00,0x00,0x00}, /* 1 */
    {0xE2,0x91,0x91,0x91,0x91,0x89,0x86,0x00}, /* 2 */
    {0x42,0x89,0x89,0x89,0x89,0x89,0x76,0x00}, /* 3 */
    {0x30,0x28,0x24,0x22,0xFF,0x20,0x20,0x00}, /* 4 */
    {0x4F,0x89,0x89,0x89,0x89,0x89,0x71,0x00}, /* 5 */
    {0x7C,0x8A,0x89,0x89,0x89,0x89,0x72,0x00}, /* 6 */
    {0x01,0xE1,0x11,0x09,0x05,0x03,0x01,0x00}, /* 7 */
    {0x76,0x89,0x89,0x89,0x89,0x89,0x76,0x00}, /* 8 */
    {0x4E,0x91,0x91,0x91,0x91,0x89,0x7E,0x00}, /* 9 */
};

/* -------------------------------------------------------
 * 픽셀 쓰기
 * ------------------------------------------------------- */
static inline void write_pixel(u32 fb, int x, int y, u32 rgb) {
    if (x < 0 || x >= FRAME_W || y < 0 || y >= FRAME_H) return;
    volatile u8 *p = (volatile u8 *)(fb + (u32)(y * FRAME_W + x) * BYTES_PX);
    p[0] = (rgb >> 16) & 0xFF;
    p[1] = (rgb >>  8) & 0xFF;
    p[2] = (rgb      ) & 0xFF;
}

/* -------------------------------------------------------
 * ROI 박스 그리기
 * ------------------------------------------------------- */
static void draw_roi_box(u32 fb, int x, int y, int w, int h, u32 color) {
    int i;
    /* 선 두께 3픽셀 */
    for (int t = 0; t < 3; t++) {
        for (i = x; i < x + w; i++) {
            write_pixel(fb, i, y + t,         color);
            write_pixel(fb, i, y + h - 1 - t, color);
        }
        for (i = y; i < y + h; i++) {
            write_pixel(fb, x + t,         i, color);
            write_pixel(fb, x + w - 1 - t, i, color);
        }
    }
}

/* -------------------------------------------------------
 * 문자 그리기 (bitmap font, 2배 크기)
 * ------------------------------------------------------- */
static void draw_char(u32 fb, int x, int y, char ch, u32 fg) {
    int idx = -1;
    if (ch >= '0' && ch <= '9') idx = ch - '0';
    if (idx < 0) return;
    for (int row = 0; row < FONT_H; row++) {
        uint8_t bits = font5x8[idx][row];
        for (int col = 0; col < 8; col++) {
            if (bits & (0x80 >> col)) {
                write_pixel(fb, x + col * 2,     y + row * 2,     fg);
                write_pixel(fb, x + col * 2 + 1, y + row * 2,     fg);
                write_pixel(fb, x + col * 2,     y + row * 2 + 1, fg);
                write_pixel(fb, x + col * 2 + 1, y + row * 2 + 1, fg);
            }
        }
    }
}

static void draw_string(u32 fb, int x, int y, const char *s, u32 fg) {
    while (*s) { draw_char(fb, x, y, *s, fg); x += FONT_W * 2 + 2; s++; }
}

/* -------------------------------------------------------
 * Overlay 업데이트 함수
 * ------------------------------------------------------- */
static void update_overlay(u32 fb, int pred, int conf_pct,
                            u32 fps, u32 latency_ms) {
    /* ROI 박스 색상: 신뢰도 80% 이상이면 초록, 미만이면 빨강 */
    u32 box_color = (conf_pct >= 80) ? COLOR_GREEN : COLOR_RED;
    draw_roi_box(fb, ROI_X, ROI_Y, ROI_W, ROI_H, box_color);

    /* 텍스트 줄 1: Class + Score */
    char line1[32];
    snprintf(line1, sizeof(line1), "C%d S%d%%", pred, conf_pct);
    draw_string(fb, 20, FRAME_H - 60, line1, COLOR_WHITE);

    /* 텍스트 줄 2: FPS + Latency */
    char line2[32];
    snprintf(line2, sizeof(line2), "F%u L%ums", fps, latency_ms);
    draw_string(fb, 20, FRAME_H - 36, line2, COLOR_YELLOW);

    /* 캐시 플러시 (하단 Overlay 영역) */
    Xil_DCacheFlushRange(fb + (FRAME_H - 70) * FRAME_W * BYTES_PX,
                         70 * FRAME_W * BYTES_PX);
}

/* -------------------------------------------------------
 * Grayscale LUT
 * ------------------------------------------------------- */
static uint8_t lut_r[256], lut_g[256], lut_b[256];
static void build_gray_lut(void) {
    for (int i = 0; i < 256; i++) {
        lut_r[i] = (uint8_t)(i * 77  / 256);
        lut_g[i] = (uint8_t)(i * 150 / 256);
        lut_b[i] = (uint8_t)(i * 29  / 256);
    }
}

/* -------------------------------------------------------
 * 통합 전처리
 * ------------------------------------------------------- */
static void preprocess_combined(u32 fb, uint8_t *gray28) {
    for (int y = 0; y < 28; y++) {
        int sy = ROI_Y + y * ROI_H / 28;
        for (int x = 0; x < 28; x++) {
            int sx = ROI_X + x * ROI_W / 28;
            volatile uint8_t *p = (volatile uint8_t *)
                (fb + (u32)(sy * FRAME_W + sx) * BYTES_PX);
            gray28[y * 28 + x] =
                lut_r[p[0]] + lut_g[p[1]] + lut_b[p[2]];
        }
    }
}

static void quantize(const uint8_t *src, int8_t *dst, int n) {
    for (int i = 0; i < n; i++) {
        int v = (int)src[i] - 128;
        dst[i] = (int8_t)(v < -128 ? -128 : v > 127 ? 127 : v);
    }
}

/* -------------------------------------------------------
 * CNN 추론
 * ------------------------------------------------------- */
static XAxiVdma Vdma;
static XAxiDma  AxiDma;

static int run_cnn(const int8_t *input784) {
    memcpy((void *)CNN_INPUT_BASE, input784, 784);
    Xil_DCacheFlushRange(CNN_INPUT_BASE, 784);
    Xil_DCacheInvalidateRange(CNN_OUTPUT_BASE, 40);
    XAxiDma_SimpleTransfer(&AxiDma, CNN_INPUT_BASE, 784, XAXIDMA_DMA_TO_DEVICE);
    Xil_Out32(REG_CNN_CTRL, CNN_CTRL_START);
    XAxiDma_SimpleTransfer(&AxiDma, CNN_OUTPUT_BASE, 40, XAXIDMA_DEVICE_TO_DMA);
    u32 t = 5000000;
    while (!(Xil_In32(REG_CNN_STATUS) & CNN_STATUS_DONE) && t--);
    if (!t) return -1;
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DMA_TO_DEVICE) && t--);
    while (XAxiDma_Busy(&AxiDma, XAXIDMA_DEVICE_TO_DMA) && t--);
    Xil_Out32(REG_CNN_CTRL, 0);
    return 0;
}

static int cnn_argmax(void) {
    volatile int32_t *s = (volatile int32_t *)CNN_OUTPUT_BASE;
    int best = 0;
    for (int i = 1; i < 10; i++) if (s[i] > s[best]) best = i;
    return best;
}

static int calc_confidence_pct(void) {
    volatile int32_t *s = (volatile int32_t *)CNN_OUTPUT_BASE;
    int32_t max_v = s[0];
    int64_t total = 0;
    for (int i = 1; i < 10; i++) if (s[i] > max_v) max_v = s[i];
    for (int i = 0; i < 10; i++) {
        int32_t v = s[i] - max_v + 10000;
        if (v > 0) total += v;
    }
    if (total == 0) return 0;
    return (int)((int64_t)10000 * 100 / total);
}

/* -------------------------------------------------------
 * VDMA Circular + 새 프레임 감지
 * ------------------------------------------------------- */
static u32 last_s2mm_ptr = 0xFF;

static int vdma_init(void) {
    XAxiVdma_Config *cfg = XAxiVdma_LookupConfig(XPAR_AXI_VDMA_0_DEVICE_ID);
    XAxiVdma_CfgInitialize(&Vdma, cfg, cfg->BaseAddress);
    XAxiVdma_DmaSetup S2 = {0};
    S2.VertSizeInput     = FRAME_H;
    S2.HoriSizeInput     = FRAME_W * BYTES_PX;
    S2.Stride            = FRAME_W * BYTES_PX;
    S2.EnableCircularBuf = 1;
    S2.EnableSync        = 1;
    S2.FrameStoreStartAddr[0] = FB_ADDR0;
    S2.FrameStoreStartAddr[1] = FB_ADDR1;
    S2.FrameStoreStartAddr[2] = FB_ADDR2;
    XAxiVdma_DmaConfig(&Vdma, XAXIVDMA_WRITE, &S2);
    XAxiVdma_DmaSetBufferAddr(&Vdma, XAXIVDMA_WRITE, S2.FrameStoreStartAddr);
    XAxiVdma_DmaStart(&Vdma, XAXIVDMA_WRITE);

    /* MM2S (DDR → HDMI) */
    XAxiVdma_DmaSetup S3 = S2;
    XAxiVdma_DmaConfig(&Vdma, XAXIVDMA_READ, &S3);
    XAxiVdma_DmaSetBufferAddr(&Vdma, XAXIVDMA_READ, S3.FrameStoreStartAddr);
    XAxiVdma_DmaStart(&Vdma, XAXIVDMA_READ);
    return 0;
}

static int check_new_frame(u32 *addr) {
    u32 ptr = Xil_In32(VDMA_S2MM_FRMPTR_STS) & 0x1F;
    if (ptr == last_s2mm_ptr) return 0;
    last_s2mm_ptr = ptr;
    *addr = frame_addrs[(ptr + 2) % 3];
    return 1;
}

static inline u64 get_time_us(void) {
    XTime t; XTime_GetTime(&t);
    return (u64)t * 6ULL / 1000ULL;
}

/* -------------------------------------------------------
 * main
 * ------------------------------------------------------- */
int main(void) {
    Xil_ICacheEnable();
    Xil_DCacheEnable();
    build_gray_lut();

    xil_printf("\r\n========================================\r\n");
    xil_printf("  3권 최종 프로젝트 Level 4\r\n");
    xil_printf("  Pcam + CNN + HDMI Overlay\r\n");
    xil_printf("========================================\r\n");

    /* VDMA */
    if (vdma_init() != 0) { xil_printf("VDMA FAIL\r\n"); return -1; }
    xil_printf("[OK] VDMA started\r\n");

    /* AXI DMA */
    XAxiDma_Config *dc = XAxiDma_LookupConfig(XPAR_AXI_DMA_0_DEVICE_ID);
    XAxiDma_CfgInitialize(&AxiDma, dc);
    xil_printf("[OK] AXI DMA ready\r\n");

    /* CNN 설정 */
    Xil_Out32(REG_IMG_W, 28); Xil_Out32(REG_IMG_H, 28); Xil_Out32(REG_OUT_CH, 10);
    xil_printf("[OK] CNN configured\r\n");

    /* LED */
    Xil_Out32(LED_TRI, 0x00); Xil_Out32(LED_DATA, 0x00);

    xil_printf("Level 4 Running (Pcam+CNN+Overlay)...\r\n\n");

    static uint8_t gray28[784];
    static int8_t  cnn_in[784];
    u32  frame_count = 0;
    u64  last_report = get_time_us();
    int  last_pred   = 0;
    u32  last_conf   = 0;

    while (1) {
        u32 frame_addr;
        if (!check_new_frame(&frame_addr)) continue;

        Xil_DCacheInvalidateRange(frame_addr, FRAME_SIZE);

        /* 전처리 */
        u64 t0 = get_time_us();
        preprocess_combined(frame_addr, gray28);
        quantize(gray28, cnn_in, 784);
        u64 t1 = get_time_us();

        /* CNN 추론 */
        if (run_cnn(cnn_in) != 0) continue;
        u64 t2 = get_time_us();

        /* 결과 */
        int pred    = cnn_argmax();
        int conf    = calc_confidence_pct();
        u32 lat_ms  = (u32)((t2 - t0) / 1000);

        Xil_Out32(LED_DATA, (u32)(pred & 0xF));
        last_pred = pred;
        last_conf = conf;
        frame_count++;

        /* Overlay 업데이트 */
        update_overlay(frame_addr, pred, conf, frame_count, lat_ms);

        /* 1초마다 UART */
        u64 now = get_time_us();
        if (now - last_report >= 1000000ULL) {
            u32 fps = frame_count * 1000000U / (u32)(now - last_report);
            xil_printf("[L4] FPS=%u Class=%d Conf=%d%% Preproc=%llu CNN=%llu Lat=%ums\r\n",
                       fps, last_pred, last_conf,
                       t1 - t0, t2 - t1, lat_ms);
            frame_count = 0;
            last_report = now;
        }
    }
}
