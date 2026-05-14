/*
 * level1_main.c — 3권 Ch28 최종 프로젝트 Level 1
 * Pcam to HDMI 기본 영상 시스템
 *
 * 빌드: Vitis Bare-metal BSP (Zynq-7000)
 * 보드: Zybo Z7-20
 * 의존: xaxivdma, xiic, xuartps
 */

#include "xparameters.h"
#include "xaxivdma.h"
#include "xiic.h"
#include "xuartps.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "sleep.h"

/* -------------------------------------------------------
 * Memory Map
 * ------------------------------------------------------- */
#define FRAME_BUF_BASE      0x10000000UL   /* DDR Frame Buffer 시작 */
#define FRAME_W             1280
#define FRAME_H             720
#define BYTES_PER_PIX       3              /* RGB888 */
#define STRIDE              (FRAME_W * BYTES_PER_PIX)
#define FRAME_SIZE          (STRIDE * FRAME_H)

#define FB_ADDR0            (FRAME_BUF_BASE)
#define FB_ADDR1            (FRAME_BUF_BASE + FRAME_SIZE)
#define FB_ADDR2            (FRAME_BUF_BASE + FRAME_SIZE * 2)

/* -------------------------------------------------------
 * AXI-Lite 레지스터 주소
 * ------------------------------------------------------- */
#define FILTER_CTRL_BASE    0x43010000UL
#define REG_FILTER_MODE     (FILTER_CTRL_BASE + 0x00)

#define OVERLAY_CTRL_BASE   0x43020000UL
#define REG_OVL_ENABLE      (OVERLAY_CTRL_BASE + 0x00)
#define REG_OVL_ROI_X       (OVERLAY_CTRL_BASE + 0x04)
#define REG_OVL_ROI_Y       (OVERLAY_CTRL_BASE + 0x08)
#define REG_OVL_ROI_W       (OVERLAY_CTRL_BASE + 0x0C)
#define REG_OVL_ROI_H       (OVERLAY_CTRL_BASE + 0x10)
#define REG_OVL_COLOR       (OVERLAY_CTRL_BASE + 0x14)

/* -------------------------------------------------------
 * Filter 모드
 * ------------------------------------------------------- */
#define FILTER_BYPASS       0x00
#define FILTER_GRAYSCALE    0x01
#define FILTER_THRESHOLD    0x02
#define FILTER_SOBEL        0x03
#define FILTER_INVERT       0x04

/* -------------------------------------------------------
 * ROI 기본값 (화면 중앙 280×280)
 * ------------------------------------------------------- */
#define ROI_X   ((FRAME_W - 280) / 2)  /* 500 */
#define ROI_Y   ((FRAME_H - 280) / 2)  /* 220 */
#define ROI_W   280
#define ROI_H   280

/* -------------------------------------------------------
 * 색상 정의 (RGB888)
 * ------------------------------------------------------- */
#define COLOR_GREEN     0x00FF00
#define COLOR_RED       0xFF0000
#define COLOR_YELLOW    0xFFFF00
#define COLOR_WHITE     0xFFFFFF
#define COLOR_BLACK     0x000000

/* -------------------------------------------------------
 * 전역 변수
 * ------------------------------------------------------- */
static XAxiVdma Vdma;
static XIic     Iic;
static u32      g_current_filter = FILTER_BYPASS;
static u32      g_frame_count    = 0;

/* -------------------------------------------------------
 * 타이머 (TTC0 사용 — us 단위)
 * ------------------------------------------------------- */
#define TTC0_BASEADDR   0xF8001000UL
#define TTC_CLK_CTRL    0x00
#define TTC_CNT_CTRL    0x0C
#define TTC_CNT_VAL     0x18

static void timer_init(void) {
    Xil_Out32(TTC0_BASEADDR + TTC_CLK_CTRL, 0x00); /* 분주 없음 */
    Xil_Out32(TTC0_BASEADDR + TTC_CNT_CTRL, 0x10); /* reset */
    Xil_Out32(TTC0_BASEADDR + TTC_CNT_CTRL, 0x00); /* DIS=0, count-up 시작 */
}

static u32 get_timer_us(void) {
    /* TTC는 16-bit counter이므로 약 0.59ms마다 wrap된다.
     * 긴 구간/FPS 측정은 Global Timer 또는 prescaler 사용을 권장한다. */
    return Xil_In32(TTC0_BASEADDR + TTC_CNT_VAL) / 111;
}

/* -------------------------------------------------------
 * Pixel Write
 * ------------------------------------------------------- */
static inline void write_pixel(u32 fb, int x, int y, u32 rgb) {
    u32 off = (u32)(y * FRAME_W + x) * BYTES_PER_PIX;
    volatile u8 *p = (volatile u8 *)(fb + off);
    p[0] = (rgb >> 16) & 0xFF; /* R */
    p[1] = (rgb >>  8) & 0xFF; /* G */
    p[2] = (rgb      ) & 0xFF; /* B */
}

/* -------------------------------------------------------
 * ROI 박스 그리기
 * ------------------------------------------------------- */
static void draw_roi_box(u32 fb, int x, int y, int w, int h, u32 color) {
    int px, py;
    /* 상/하 가로선 */
    for (px = x; px < x + w; px++) {
        write_pixel(fb, px, y,         color);
        write_pixel(fb, px, y + h - 1, color);
    }
    /* 좌/우 세로선 */
    for (py = y + 1; py < y + h - 1; py++) {
        write_pixel(fb, x,         py, color);
        write_pixel(fb, x + w - 1, py, color);
    }
    Xil_DCacheFlushRange(fb + (u32)(y * FRAME_W * BYTES_PER_PIX),
                         (u32)(h * FRAME_W * BYTES_PER_PIX));
}

/* -------------------------------------------------------
 * 필터 제어
 * ------------------------------------------------------- */
static void filter_set_mode(u32 mode) {
    Xil_Out32(REG_FILTER_MODE, mode);
    g_current_filter = mode;
}

/* -------------------------------------------------------
 * UART 명령 처리
 * ------------------------------------------------------- */
static void handle_uart_cmd(char cmd) {
    switch (cmd) {
        case '0':
            filter_set_mode(FILTER_BYPASS);
            xil_printf("[CMD] Filter: BYPASS\r\n");
            break;
        case '1':
            filter_set_mode(FILTER_GRAYSCALE);
            xil_printf("[CMD] Filter: GRAYSCALE\r\n");
            break;
        case '2':
            filter_set_mode(FILTER_THRESHOLD);
            xil_printf("[CMD] Filter: THRESHOLD\r\n");
            break;
        case '3':
            filter_set_mode(FILTER_SOBEL);
            xil_printf("[CMD] Filter: SOBEL\r\n");
            break;
        case '4':
            filter_set_mode(FILTER_INVERT);
            xil_printf("[CMD] Filter: INVERT\r\n");
            break;
        case 'r':
        case 'R':
            /* ROI 박스 재그리기 */
            draw_roi_box(FB_ADDR0, ROI_X, ROI_Y, ROI_W, ROI_H, COLOR_GREEN);
            xil_printf("[CMD] ROI box redrawn\r\n");
            break;
        default:
            break;
    }
}

/* -------------------------------------------------------
 * VDMA 초기화
 * ------------------------------------------------------- */
static int vdma_init(void) {
    XAxiVdma_Config *cfg;
    XAxiVdma_DmaSetup WriteCfg, ReadCfg;
    int ret;

    cfg = XAxiVdma_LookupConfig(XPAR_AXI_VDMA_0_DEVICE_ID);
    if (!cfg) return -1;

    ret = XAxiVdma_CfgInitialize(&Vdma, cfg, cfg->BaseAddress);
    if (ret != XST_SUCCESS) return -2;

    /* S2MM (카메라 → DDR) */
    WriteCfg.VertSizeInput       = FRAME_H;
    WriteCfg.HoriSizeInput       = STRIDE;
    WriteCfg.Stride              = STRIDE;
    WriteCfg.FrameDelay          = 0;
    WriteCfg.EnableCircularBuf   = 1;
    WriteCfg.EnableSync          = 1;
    WriteCfg.PointNum            = 0;
    WriteCfg.EnableFrameCounter  = 0;
    WriteCfg.FixedFrameStoreAddr = 0;
    WriteCfg.FrameStoreStartAddr[0] = FB_ADDR0;
    WriteCfg.FrameStoreStartAddr[1] = FB_ADDR1;
    WriteCfg.FrameStoreStartAddr[2] = FB_ADDR2;

    XAxiVdma_DmaConfig(&Vdma, XAXIVDMA_WRITE, &WriteCfg);
    XAxiVdma_DmaSetBufferAddr(&Vdma, XAXIVDMA_WRITE,
                               WriteCfg.FrameStoreStartAddr);
    XAxiVdma_DmaStart(&Vdma, XAXIVDMA_WRITE);

    /* MM2S (DDR → HDMI) */
    ReadCfg = WriteCfg;
    XAxiVdma_DmaConfig(&Vdma, XAXIVDMA_READ, &ReadCfg);
    XAxiVdma_DmaSetBufferAddr(&Vdma, XAXIVDMA_READ,
                               ReadCfg.FrameStoreStartAddr);
    XAxiVdma_DmaStart(&Vdma, XAXIVDMA_READ);

    return 0;
}

/* -------------------------------------------------------
 * Pcam OV5640 I2C 초기화 (간략 버전)
 * ------------------------------------------------------- */
#define PCAM_I2C_ADDR   0x3C  /* 7-bit */

/* OV5640 720p30 최소 초기화 시퀀스 (레지스터 주소 2바이트 + 값 1바이트) */
static const u16 ov5640_init_seq[][2] = {
    {0x3103, 0x11}, /* SCCB root divider */
    {0x3008, 0x82}, /* Software reset */
    /* ... (실제 전체 시퀀스는 OV5640 데이터시트 참조) */
    {0x3008, 0x02}, /* Start streaming */
    {0xFFFF, 0xFF}  /* End marker */
};

static int pcam_init(void) {
    XIic_Config *iic_cfg;
    int ret, i;
    u8 buf[3];

    iic_cfg = XIic_LookupConfig(XPAR_IIC_0_DEVICE_ID);
    if (!iic_cfg) return -1;

    ret = XIic_CfgInitialize(&Iic, iic_cfg, iic_cfg->BaseAddress);
    if (ret != XST_SUCCESS) return -2;

    XIic_SetAddress(&Iic, XII_ADDR_TO_SEND_TYPE, PCAM_I2C_ADDR);

    /* Chip ID 확인 */
    buf[0] = 0x30; buf[1] = 0x0A; /* High register */
    XIic_Send(Iic.BaseAddress, PCAM_I2C_ADDR, buf, 2, XIIC_STOP);
    XIic_Recv(Iic.BaseAddress, PCAM_I2C_ADDR, buf, 1, XIIC_STOP);
    xil_printf("OV5640 Chip ID High: 0x%02X (expect 0x56)\r\n", buf[0]);

    /* 초기화 시퀀스 전송 */
    for (i = 0; ov5640_init_seq[i][0] != 0xFFFF; i++) {
        buf[0] = (ov5640_init_seq[i][0] >> 8) & 0xFF;
        buf[1] = (ov5640_init_seq[i][0]     ) & 0xFF;
        buf[2] = (u8)ov5640_init_seq[i][1];
        XIic_Send(Iic.BaseAddress, PCAM_I2C_ADDR, buf, 3, XIIC_STOP);
        usleep(100);
    }
    xil_printf("Pcam OV5640 initialized\r\n");
    return 0;
}

/* -------------------------------------------------------
 * main
 * ------------------------------------------------------- */
int main(void) {
    Xil_ICacheEnable();
    Xil_DCacheEnable();
    timer_init();

    xil_printf("\r\n========================================\r\n");
    xil_printf("  3권 최종 프로젝트 Level 1\r\n");
    xil_printf("  Pcam to HDMI 기본 영상 시스템\r\n");
    xil_printf("========================================\r\n");

    /* VDMA 초기화 */
    if (vdma_init() != 0) {
        xil_printf("ERROR: VDMA init failed!\r\n");
        return -1;
    }
    xil_printf("[OK] VDMA initialized\r\n");

    /* Pcam 초기화 */
    if (pcam_init() != 0) {
        xil_printf("ERROR: Pcam init failed! Check cable & I2C\r\n");
        return -2;
    }
    xil_printf("[OK] Pcam initialized\r\n");

    /* 초기 필터: Bypass */
    filter_set_mode(FILTER_BYPASS);
    xil_printf("[OK] Filter set: BYPASS\r\n");

    /* 초기 ROI 박스 그리기 */
    draw_roi_box(FB_ADDR0, ROI_X, ROI_Y, ROI_W, ROI_H, COLOR_GREEN);
    xil_printf("[OK] ROI box drawn (%d,%d,%d,%d)\r\n",
               ROI_X, ROI_Y, ROI_W, ROI_H);

    xil_printf("\r\nCommands:\r\n");
    xil_printf("  0: Bypass  1: Grayscale  2: Threshold\r\n");
    xil_printf("  3: Sobel   4: Invert     r: Redraw ROI\r\n");
    xil_printf("System running...\r\n\r\n");

    u32 last_time = get_timer_us();
    g_frame_count = 0;

    while (1) {
        /* UART 명령 폴링 */
        if (XUartPs_IsReceiveData(XPAR_XUARTPS_0_BASEADDR)) {
            char cmd = (char)XUartPs_RecvByte(XPAR_XUARTPS_0_BASEADDR);
            handle_uart_cmd(cmd);
        }

        /* FPS 출력 (1초마다) */
        g_frame_count++;
        u32 now = get_timer_us();
        if (now - last_time >= 1000000U) {
            u32 elapsed = now - last_time;
            u32 fps = g_frame_count * 1000000U / elapsed;

            xil_printf("FPS: %3u | Filter: %u | ROI: (%d,%d,%d,%d)\r\n",
                       fps, g_current_filter,
                       ROI_X, ROI_Y, ROI_W, ROI_H);

            g_frame_count = 0;
            last_time     = now;
        }
    }
}
