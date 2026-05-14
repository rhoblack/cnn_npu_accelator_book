/*
 * main_filter_ctrl.c
 * UART 인터랙티브 필터 제어 Bare-metal C
 * 1권 Chapter 25 -- 영상 필터 통합 실습
 *
 * 기능:
 *   - UART 키보드 입력으로 실시간 필터 모드 전환
 *   - filter_sel 0~5: Bypass, Grayscale, Threshold, Sobel, Invert, Brightness
 *   - '+'/'-' 키: Threshold 임계값 실시간 조정 (±10)
 *   - 'r' 키: 기본값 리셋
 *
 * 제어 레지스터 (AXI GPIO 32비트):
 *   [2:0]   filter_sel:    필터 선택
 *   [15:8]  threshold_val: 이진화 임계값 (0~255)
 *   [23:16] brightness_off: 밝기 오프셋 (-128~127, 부호 있는 8비트)
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: xil_io.h, xil_printf.h, xparameters.h, xuartps.h
 *
 * UART 설정: 115200 bps, 8N1
 * 터미널: TeraTerm 또는 PuTTY
 */

#include "xil_io.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "xuartps.h"
#include <stdint.h>

/* AXI GPIO 베이스 주소 (BSP xparameters.h에서 자동 생성됨) */
#ifndef XPAR_AXI_GPIO_0_BASEADDR
#define XPAR_AXI_GPIO_0_BASEADDR  0x41200000UL
#endif

#define FILTER_GPIO_BASE   XPAR_AXI_GPIO_0_BASEADDR
#define GPIO_DATA_OFFSET   0x0000u   /* GPIO Data Register */
#define GPIO_TRI_OFFSET    0x0004u   /* GPIO Direction Register (0=출력) */

/* 필터 선택 코드 (filter_sel[2:0]) */
#define SEL_BYPASS         0u
#define SEL_GRAYSCALE      1u
#define SEL_THRESHOLD      2u
#define SEL_SOBEL          3u
#define SEL_INVERT         4u
#define SEL_BRIGHTNESS     5u

/* 필터 이름 표 */
static const char* const FILTER_NAMES[] = {
    "BYPASS",
    "GRAYSCALE",
    "THRESHOLD",
    "SOBEL",
    "INVERT",
    "BRIGHTNESS"
};
#define N_FILTERS  6

/* 현재 설정 */
static uint32_t g_filter_sel  = SEL_BYPASS;
static int      g_threshold   = 128;    /* Threshold 임계값 (0~255) */
static int      g_brightness  = 50;     /* Brightness 오프셋 (-128~127) */

/*
 * gpio_init()
 * AXI GPIO 방향 레지스터를 0(모두 출력)으로 설정한다.
 */
static void gpio_init(void)
{
    Xil_Out32(FILTER_GPIO_BASE + GPIO_TRI_OFFSET, 0x00000000UL);
}

/*
 * apply_filter()
 * 현재 설정을 AXI GPIO에 기록한다.
 *   ctrl[2:0]   = filter_sel
 *   ctrl[15:8]  = threshold_val
 *   ctrl[23:16] = brightness_off (2의 보수 8비트)
 */
static void apply_filter(void)
{
    uint32_t ctrl = 0;
    ctrl |= (g_filter_sel          & 0x07u);
    ctrl |= ((uint32_t)(g_threshold & 0xFF) << 8);
    ctrl |= ((uint32_t)(g_brightness & 0xFF) << 16);
    Xil_Out32(FILTER_GPIO_BASE + GPIO_DATA_OFFSET, ctrl);
}

/*
 * print_status()
 * 현재 필터 설정을 UART에 출력한다.
 */
static void print_status(void)
{
    const char *name = (g_filter_sel < N_FILTERS)
                     ? FILTER_NAMES[g_filter_sel] : "UNKNOWN";
    xil_printf("[ Filter: %-12s | Thresh: %3d | Bright: %+4d ]\r\n",
               name, g_threshold, g_brightness);
}

/*
 * print_menu()
 * 키 맵 도움말을 UART에 출력한다.
 */
static void print_menu(void)
{
    xil_printf("\r\n=== Part 5 Video Filter Control ===\r\n");
    xil_printf("  0: Bypass         1: Grayscale\r\n");
    xil_printf("  2: Threshold      3: Sobel\r\n");
    xil_printf("  4: Invert         5: Brightness\r\n");
    xil_printf("  +: Threshold+10   -: Threshold-10\r\n");
    xil_printf("  b: Bright+10      d: Bright-10\r\n");
    xil_printf("  r: Reset          h: Help\r\n");
    xil_printf("===================================\r\n");
}

/*
 * main()
 * UART 폴링 루프로 필터 실시간 제어.
 */
int main(void)
{
    uint8_t ch;

    xil_printf("\r\n=== Ch25 Part 5 Video Filter Demo ===\r\n");
    xil_printf("  Zybo Z7-20 Bare-metal | Vitis 2022.2\r\n");
    xil_printf("  GPIO: 0x%08X\r\n\r\n", (unsigned)FILTER_GPIO_BASE);

    /* 초기화 */
    gpio_init();
    apply_filter();
    print_menu();
    print_status();

    while (1) {
        /* UART 수신 대기 (블로킹 폴링) */
        ch = (uint8_t)XUartPs_RecvByte(STDIN_BASEADDRESS);

        switch ((char)ch) {
        /* 필터 선택 */
        case '0': g_filter_sel = SEL_BYPASS;     break;
        case '1': g_filter_sel = SEL_GRAYSCALE;  break;
        case '2': g_filter_sel = SEL_THRESHOLD;  break;
        case '3': g_filter_sel = SEL_SOBEL;      break;
        case '4': g_filter_sel = SEL_INVERT;     break;
        case '5': g_filter_sel = SEL_BRIGHTNESS; break;

        /* Threshold 조정 */
        case '+':
        case '=':   /* '+' 키를 Shift 없이 눌렀을 때 '=' */
            g_threshold = (g_threshold + 10 > 255) ? 255 : g_threshold + 10;
            break;
        case '-':
            g_threshold = (g_threshold - 10 < 0) ? 0 : g_threshold - 10;
            break;

        /* Brightness 조정 */
        case 'b':
            g_brightness = (g_brightness + 10 > 127) ? 127 : g_brightness + 10;
            break;
        case 'd':
            g_brightness = (g_brightness - 10 < -128) ? -128 : g_brightness - 10;
            break;

        /* 리셋 */
        case 'r':
        case 'R':
            g_filter_sel = SEL_BYPASS;
            g_threshold  = 128;
            g_brightness = 0;
            xil_printf("  [Reset] Default values restored.\r\n");
            break;

        /* 도움말 */
        case 'h':
        case 'H':
        case '?':
            print_menu();
            break;

        default:
            /* 알 수 없는 키: 무시 */
            continue;
        }

        /* 새 설정 적용 */
        apply_filter();
        print_status();
    }

    return 0;   /* 도달 불가 */
}
