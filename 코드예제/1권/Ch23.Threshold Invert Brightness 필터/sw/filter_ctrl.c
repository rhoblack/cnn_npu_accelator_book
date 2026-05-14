/*
 * filter_ctrl.c
 * Threshold / Invert / Brightness 필터 PS 제어 코드
 * 1권 Chapter 23 -- Threshold / Invert / Brightness 필터
 *
 * 하드웨어 연결:
 *   AXI GPIO (32비트 출력, 단방향) → video_threshold_filter 포트
 *   gpio_out[2:0]   → filter_sel       (필터 선택: 0~4)
 *   gpio_out[15:8]  → threshold_val    (Threshold 임계값: 0~255)
 *   gpio_out[23:16] → brightness_off   (Brightness 오프셋: -128~127, 부호 있는 8비트)
 *
 * Vivado Address Editor에서 AXI GPIO 베이스 주소 확인:
 *   BSP xparameters.h: XPAR_AXI_GPIO_0_BASEADDR
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: xil_printf.h, xil_io.h, xparameters.h, sleep.h
 */

#include "xil_printf.h"
#include "xil_io.h"
#include "xparameters.h"
#include "sleep.h"
#include <stdint.h>

/* AXI GPIO 베이스 주소 */
#ifndef XPAR_AXI_GPIO_0_BASEADDR
#define XPAR_AXI_GPIO_0_BASEADDR  0x41200000UL
#endif

#define FILTER_GPIO_BASE   XPAR_AXI_GPIO_0_BASEADDR
#define GPIO_DATA_OFFSET   0x0000u   /* GPIO Data Register */
#define GPIO_TRI_OFFSET    0x0004u   /* GPIO Tri-State Register (0=출력) */

/* 필터 선택 코드 (filter_sel[2:0]) */
#define FILTER_BYPASS      0u   /* 원본 RGB 통과 */
#define FILTER_THRESHOLD   1u   /* Threshold 이진화 */
#define FILTER_INVERT      2u   /* Invert 반전 */
#define FILTER_BRIGHTNESS  3u   /* Brightness 밝기 조정 */
#define FILTER_GRAYSCALE   4u   /* Grayscale 변환 */

/*
 * make_ctrl_reg()
 * 32비트 AXI GPIO 제어 레지스터 값을 생성한다.
 *   [2:0]   filter_sel:    필터 선택 코드
 *   [15:8]  threshold_val: 이진화 임계값 (0~255)
 *   [23:16] bright_off:    밝기 오프셋 (부호 있는 8비트 → uint8로 전달)
 */
static uint32_t make_ctrl_reg(uint32_t sel, uint32_t thresh, int8_t bright)
{
    return ((uint32_t)((uint8_t)bright) << 16)
         | ((uint32_t)(thresh & 0xFFu) << 8)
         | ((uint32_t)(sel    & 0x07u));
}

/*
 * filter_gpio_init()
 * AXI GPIO 방향 레지스터를 0(모두 출력)으로 설정한다.
 * 애플리케이션 시작 시 1회 호출.
 */
void filter_gpio_init(void)
{
    Xil_Out32(FILTER_GPIO_BASE + GPIO_TRI_OFFSET, 0x00000000UL);
    xil_printf("[FilterCtrl] GPIO initialized (all output)\r\n");
}

/*
 * set_filter()
 * 필터 모드와 파라미터를 AXI GPIO로 설정한다.
 *   sel:    필터 선택 (FILTER_BYPASS ~ FILTER_GRAYSCALE)
 *   thresh: Threshold 임계값 (0~255, sel != FILTER_THRESHOLD 이면 무시)
 *   bright: Brightness 오프셋 (-128~127, sel != FILTER_BRIGHTNESS 이면 무시)
 */
void set_filter(uint32_t sel, uint32_t thresh, int8_t bright)
{
    uint32_t ctrl = make_ctrl_reg(sel, thresh, bright);
    Xil_Out32(FILTER_GPIO_BASE + GPIO_DATA_OFFSET, ctrl);
    xil_printf("[FilterCtrl] sel=%u thresh=%u bright=%d ctrl=0x%08X\r\n",
               (unsigned)sel, (unsigned)thresh, (int)bright, (unsigned)ctrl);
}

/*
 * get_filter_sel()
 * 현재 filter_sel 값을 읽는다.
 */
uint32_t get_filter_sel(void)
{
    return Xil_In32(FILTER_GPIO_BASE + GPIO_DATA_OFFSET) & 0x07u;
}

/* 필터 모드 정보 구조체 */
typedef struct {
    uint32_t    sel;
    uint32_t    thresh;
    int8_t      bright;
    const char *name;
} FilterMode;

/* 데모 시퀀스 — 7가지 모드 3초씩 순환 */
static const FilterMode demo_modes[] = {
    { FILTER_BYPASS,     0,    0, "BYPASS        (원본 RGB)"     },
    { FILTER_GRAYSCALE,  0,    0, "GRAYSCALE     (BT.601)"       },
    { FILTER_THRESHOLD, 128,   0, "THRESHOLD=128 (밝은 부분=흰색)" },
    { FILTER_THRESHOLD,  64,   0, "THRESHOLD=64  (더 많은 흰색)"  },
    { FILTER_INVERT,     0,    0, "INVERT        (반전)"          },
    { FILTER_BRIGHTNESS, 0,   50, "BRIGHTNESS+50 (밝기 증가)"     },
    { FILTER_BRIGHTNESS, 0,  -50, "BRIGHTNESS-50 (밝기 감소)"     },
};
static const int N_DEMO_MODES = (int)(sizeof(demo_modes) / sizeof(demo_modes[0]));

/*
 * run_demo()
 * 7가지 필터 모드를 3초씩 순환하는 데모 루프.
 */
void run_demo(void)
{
    int idx = 0;
    xil_printf("\r\n=== Video Filter Demo Start ===\r\n");
    xil_printf("  %d modes, 3 seconds each\r\n", N_DEMO_MODES);

    while (1) {
        const FilterMode *m = &demo_modes[idx];
        xil_printf("[Mode %d/%d] %s\r\n",
                   idx + 1, N_DEMO_MODES, m->name);
        set_filter(m->sel, m->thresh, m->bright);
        sleep(3);
        idx = (idx + 1) % N_DEMO_MODES;
    }
}

/*
 * threshold_sweep()
 * Threshold 임계값을 64→192, 32씩 증가하며 최적값 탐색.
 * 각 값에서 1초 대기.
 */
void threshold_sweep(void)
{
    xil_printf("\r\n=== Threshold Sweep ===\r\n");
    for (int thresh = 64; thresh <= 192; thresh += 32) {
        xil_printf("  Threshold = %d\r\n", thresh);
        set_filter(FILTER_THRESHOLD, (uint32_t)thresh, 0);
        sleep(1);
    }
    xil_printf("  Sweep done. Setting Bypass.\r\n");
    set_filter(FILTER_BYPASS, 0, 0);
}

/*
 * main()
 */
int main(void)
{
    xil_printf("\r\n=== Ch23 Video Filter Controller ===\r\n");
    xil_printf("GPIO Base: 0x%08X\r\n", (unsigned)FILTER_GPIO_BASE);

    filter_gpio_init();

    /* Threshold 스윕 실행 후 데모 루프 진입 */
    threshold_sweep();
    run_demo();  /* 무한 루프 */

    return 0;
}
