/*
 * filter_gpio_ctrl.c
 * AXI GPIO로 Video Filter Enable 제어
 * 1권 Chapter 21 -- AXI4-Stream Video Filter 기본 구조
 *
 * Vivado Block Design:
 *   AXI GPIO IP (1비트) -> Video Filter의 filter_enable 포트
 *   AXI GPIO 베이스 주소: 0x41200000 (xparameters.h에서 확인)
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: xil_printf.h, xil_io.h, xparameters.h
 */

#include "xil_printf.h"
#include "xil_io.h"
#include "xparameters.h"
#include "sleep.h"

/* AXI GPIO 베이스 주소 (BSP xparameters.h에서 자동 생성) */
#ifndef XPAR_AXI_GPIO_0_BASEADDR
#define XPAR_AXI_GPIO_0_BASEADDR  0x41200000UL   /* 기본값, 실제값은 xparameters.h 확인 */
#endif

#define FILTER_GPIO_BASE   XPAR_AXI_GPIO_0_BASEADDR
#define GPIO_DATA_OFFSET   0x0000u   /* GPIO Data Register */

#define FILTER_ENABLE  1u
#define FILTER_BYPASS  0u

/*
 * set_filter_enable()
 * filter_enable 신호를 AXI GPIO로 설정한다.
 *   enable=1: 필터 처리 활성 (Grayscale 등)
 *   enable=0: Bypass (원본 픽셀 통과)
 */
void set_filter_enable(u32 enable)
{
    Xil_Out32(FILTER_GPIO_BASE + GPIO_DATA_OFFSET,
              enable ? FILTER_ENABLE : FILTER_BYPASS);
    xil_printf("[FilterCtrl] filter_enable = %u\r\n", (unsigned)enable);
}

/*
 * get_filter_enable()
 * 현재 filter_enable 상태를 읽는다.
 */
u32 get_filter_enable(void)
{
    return Xil_In32(FILTER_GPIO_BASE + GPIO_DATA_OFFSET) & 1u;
}

/*
 * main() -- 5초 Filter ON, 5초 Bypass 반복
 */
int main(void)
{
    xil_printf("\r\n=== Video Filter GPIO Control ===\r\n");
    xil_printf("GPIO Base: 0x%08X\r\n", (unsigned)FILTER_GPIO_BASE);

    while (1) {
        /* 필터 Enable */
        set_filter_enable(1);
        xil_printf("Filter ENABLED (Grayscale 출력 중)\r\n");
        sleep(5);   /* 5초 대기 */

        /* Bypass */
        set_filter_enable(0);
        xil_printf("Filter BYPASSED (원본 컬러 출력 중)\r\n");
        sleep(5);   /* 5초 대기 */
    }

    return 0;
}
