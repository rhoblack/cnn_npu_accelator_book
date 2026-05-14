/*
 * baremetal_main.c
 * Zynq Bare-metal 완성형 메인 루프
 * 1권 Chapter 9 — Non-OS Bare-metal 실행 구조
 *
 * 기능:
 *   - 4개 버튼(BTN0~3)으로 Video Filter 모드 변경
 *   - 4개 LED로 현재 모드 표시 (1-hot 인코딩)
 *   - UART로 상태 로그 출력
 *   - 에지 감지 + 50 ms 디바운싱 딜레이
 *
 * 하드웨어 가정:
 *   - AXI GPIO IP_0 (0x41200000):
 *       Channel 1 (오프셋 0x000) = 버튼 입력 (Active High)
 *       Channel 2 (오프셋 0x008) = LED 출력
 *   - Video Filter AXI4-Lite (0x43C00000):
 *       CTRL   (0x000) : [1:0]=MODE, [2]=ENABLE
 *       THRESH (0x004) : [7:0]=임계값
 *       STATUS (0x008) : [0]=frame_active (읽기 전용)
 *
 * 주의: GPIO_PL_BASE 와 FILTER_BASE 를 Vivado Address Editor에서
 *       확인한 실제 값으로 수정하여 사용하세요.
 *
 * BSP: Vitis 2022.2, Standalone BSP
 */

#include "xil_printf.h"
#include "xparameters.h"
#include "sleep.h"
#include "xil_io.h"
#include <stdint.h>

/* -- AXI GPIO (PL) 주소 정의 ------------------------------------------------*/
#define GPIO_PL_BASE    0x41200000UL
#define GPIO_CH1_DATA   0x000UL    /* Channel 1 데이터 (버튼: 입력) */
#define GPIO_CH2_DATA   0x008UL    /* Channel 2 데이터 (LED: 출력) */
#define GPIO_CH1_TRI    0x004UL    /* Channel 1 방향 레지스터 (1=입력) */
#define GPIO_CH2_TRI    0x00CUL    /* Channel 2 방향 레지스터 (0=출력) */

/* -- Video Filter 레지스터 주소 ---------------------------------------------*/
#define FILTER_BASE     0x43C00000UL
#define FILTER_CTRL     0x000UL
#define FILTER_THRESH   0x004UL
#define FILTER_STATUS   0x008UL

/* -- 필터 모드 상수 ----------------------------------------------------------*/
typedef enum {
    MODE_PASS   = 0,   /* 원본 그대로 출력 */
    MODE_GRAY   = 1,   /* 그레이스케일 */
    MODE_THRESH = 2,   /* 이진화 */
    MODE_SOBEL  = 3,   /* Sobel 엣지 검출 */
} filter_mode_t;

/* -- 편의 매크로 -------------------------------------------------------------*/
#define FILTER_ENABLE   (1u << 2)
#define PL_WR(base, off, val)  Xil_Out32((base) + (off), (val))
#define PL_RD(base, off)       Xil_In32((base) + (off))

/* 버튼 마스크 (AXI GPIO Channel 1, Active High) */
#define BTN0_MASK  0x01u
#define BTN1_MASK  0x02u
#define BTN2_MASK  0x04u
#define BTN3_MASK  0x08u

/* -- 전역 상태 변수 ----------------------------------------------------------*/
static filter_mode_t g_current_mode = MODE_PASS;
static uint8_t       g_threshold    = 128u;

/* -- 초기화 함수들 -----------------------------------------------------------*/

/*
 * gpio_pl_init()
 * AXI GPIO 방향 설정: CH1=입력(버튼), CH2=출력(LED)
 * Channel Tristate 레지스터: 1=입력, 0=출력
 */
void gpio_pl_init(void)
{
    PL_WR(GPIO_PL_BASE, GPIO_CH1_TRI,  0xFFFFFFFFUL); /* CH1 전체 입력 */
    PL_WR(GPIO_PL_BASE, GPIO_CH2_TRI,  0x00000000UL); /* CH2 전체 출력 */
    PL_WR(GPIO_PL_BASE, GPIO_CH2_DATA, 0x00000000UL); /* LED 초기 소등 */
    xil_printf("[GPIO] AXI GPIO 초기화 완료\r\n");
}

/*
 * filter_init()
 * Video Filter 초기 상태: 패스스루 모드 + 활성화
 */
void filter_init(void)
{
    PL_WR(FILTER_BASE, FILTER_THRESH, (uint32_t)g_threshold);
    PL_WR(FILTER_BASE, FILTER_CTRL,   FILTER_ENABLE | (uint32_t)g_current_mode);
    xil_printf("[FILTER] 초기화 완료 (모드=PASS, 임계값=%u)\r\n",
               g_threshold);
}

/* -- 런타임 제어 함수들 ------------------------------------------------------*/

/*
 * filter_set_mode()
 * PL 레지스터 쓰기로 실시간 필터 모드 변경
 */
void filter_set_mode(filter_mode_t mode)
{
    g_current_mode = mode;
    PL_WR(FILTER_BASE, FILTER_THRESH, (uint32_t)g_threshold);
    PL_WR(FILTER_BASE, FILTER_CTRL,   FILTER_ENABLE | (uint32_t)mode);

    const char *names[] = {"PASS", "GRAY", "THRESH", "SOBEL"};
    xil_printf("[FILTER] 모드 변경 -> %s\r\n",
               (mode < 4) ? names[mode] : "UNKNOWN");
}

/*
 * led_show_mode()
 * 현재 필터 모드를 LED에 1-hot 인코딩으로 표시
 *   MODE_PASS=0b0001, GRAY=0b0010, THRESH=0b0100, SOBEL=0b1000
 */
void led_show_mode(filter_mode_t mode)
{
    uint32_t led_val = (mode < 4u) ? (1u << (uint32_t)mode) : 0u;
    PL_WR(GPIO_PL_BASE, GPIO_CH2_DATA, led_val);
}

/*
 * read_buttons()
 * AXI GPIO Channel 1에서 4개 버튼 상태를 읽는다 (Active High).
 */
uint32_t read_buttons(void)
{
    return PL_RD(GPIO_PL_BASE, GPIO_CH1_DATA) & 0x0Fu;
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    xil_printf("\r\n=== Bare-metal Video Filter Controller ===\r\n");
    xil_printf("BSP UART: XPAR_PS7_UART_1_BASEADDR = 0x%08X\r\n",
               XPAR_PS7_UART_1_BASEADDR);

    /* 1단계: 하드웨어 초기화 */
    gpio_pl_init();
    filter_init();
    led_show_mode(g_current_mode);

    xil_printf("[BOOT] 시스템 준비 완료. 버튼으로 필터 모드를 변경하세요.\r\n");
    xil_printf("  BTN0=PASS  BTN1=GRAY  BTN2=THRESH  BTN3=SOBEL\r\n\r\n");

    /* 2단계: 무한 Polling 루프 */
    uint32_t prev_btn = 0u;

    while (1) {
        uint32_t btn = read_buttons();

        /* 에지 감지: 이전 상태와 비교해 새로 눌린 버튼만 추출 */
        uint32_t new_press = btn & ~prev_btn;

        if (new_press & BTN0_MASK) {
            filter_set_mode(MODE_PASS);
            led_show_mode(MODE_PASS);
        } else if (new_press & BTN1_MASK) {
            filter_set_mode(MODE_GRAY);
            led_show_mode(MODE_GRAY);
        } else if (new_press & BTN2_MASK) {
            filter_set_mode(MODE_THRESH);
            led_show_mode(MODE_THRESH);
        } else if (new_press & BTN3_MASK) {
            filter_set_mode(MODE_SOBEL);
            led_show_mode(MODE_SOBEL);
        }

        prev_btn = btn;

        /* 50 ms 딜레이 — 버튼 바운싱 방지 및 루프 속도 제한 */
        usleep(50000);
    }

    /* 도달하지 않는 코드 */
    return 0;
}
