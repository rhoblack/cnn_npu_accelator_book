/*
 * filter_ctrl.c
 * Level 2 -- UART 키 입력으로 필터 모드를 런타임에 변경
 * 1권 Chapter 29 -- 1권 최종 프로젝트
 *
 * 빌드: Vitis 2022.1, Standalone BSP
 * 의존성: xil_io.h, xil_printf.h, xuartps.h
 *
 * AXI4-Lite 레지스터 맵:
 *   0x43C00000 + 0x00: CTRL Register   [1:0] filter_mode
 *   0x43C00000 + 0x04: THRESHOLD Register [7:0] threshold 값
 *   0x43C00000 + 0x08: STATUS Register  [31:0] 읽기 전용
 *
 * Vivado Address Editor에서 AXI4-Lite 슬레이브 기본 주소 확인 후
 * FILTER_CTRL_BASEADDR을 수정한다.
 *
 * 사용법:
 *   main()에서 filter_control_loop()를 호출한다.
 *   UART 키 입력으로 필터 모드를 전환한다.
 */

#include "xil_printf.h"
#include "xil_io.h"
#include "xuartps.h"

/* ---------------------------------------------------------------
 * AXI4-Lite 레지스터 기본 주소 (Vivado Address Editor에서 확인)
 * --------------------------------------------------------------- */
#define FILTER_CTRL_BASEADDR    0x43C00000UL
#define REG_CTRL                (FILTER_CTRL_BASEADDR + 0x00UL)
#define REG_THRESHOLD           (FILTER_CTRL_BASEADDR + 0x04UL)
#define REG_STATUS              (FILTER_CTRL_BASEADDR + 0x08UL)

/* ---------------------------------------------------------------
 * filter_mode 값 정의 (CTRL 레지스터 [1:0])
 * --------------------------------------------------------------- */
#define MODE_BYPASS     0U
#define MODE_GRAYSCALE  1U
#define MODE_THRESHOLD  2U
#define MODE_INVERT     3U

/* 현재 Threshold 값 (전역, 0~255) */
static u8 g_threshold = 128U;

/* ---------------------------------------------------------------
 * set_filter_mode()
 * 필터 모드를 CTRL 레지스터에 기록한다.
 * --------------------------------------------------------------- */
static void set_filter_mode(u32 mode)
{
    Xil_Out32(REG_CTRL, mode & 0x3UL);
}

/* ---------------------------------------------------------------
 * set_threshold()
 * Threshold 값을 레지스터에 기록하고 전역 변수를 갱신한다.
 * --------------------------------------------------------------- */
static void set_threshold(u8 val)
{
    Xil_Out32(REG_THRESHOLD, (u32)val);
    g_threshold = val;
}

/* ---------------------------------------------------------------
 * print_menu()
 * 사용 가능한 키 목록을 UART에 출력한다.
 * --------------------------------------------------------------- */
static void print_menu(void)
{
    xil_printf("\r\n--- 필터 제어 메뉴 ---\r\n");
    xil_printf("  0: 원본 (Bypass)\r\n");
    xil_printf("  1: Grayscale\r\n");
    xil_printf("  2: Threshold (현재 기준값: %d)\r\n", g_threshold);
    xil_printf("  3: Invert\r\n");
    xil_printf("  +: Threshold 값 +10 증가\r\n");
    xil_printf("  -: Threshold 값 -10 감소\r\n");
    xil_printf("  s: 현재 레지스터 상태 출력\r\n");
    xil_printf("  m: 메뉴 출력\r\n");
    xil_printf("----------------------\r\n");
}

/* ---------------------------------------------------------------
 * filter_control_loop()
 * UART 폴링 루프 — 키 입력으로 필터 제어
 * main()의 무한 루프에서 호출하거나 직접 사용한다.
 * 이 함수는 반환하지 않는다 (무한 루프).
 * --------------------------------------------------------------- */
void filter_control_loop(void)
{
    print_menu();

    while (1) {
        char key;

        if (!XUartPs_IsReceiveData(STDIN_BASEADDRESS))
            continue;

        key = (char)XUartPs_RecvByte(STDIN_BASEADDRESS);
        xil_printf("\r\n[입력] '%c'\r\n", key);

        switch (key) {
        case '0':
            set_filter_mode(MODE_BYPASS);
            xil_printf("-> 원본 영상 (Bypass)\r\n");
            break;

        case '1':
            set_filter_mode(MODE_GRAYSCALE);
            xil_printf("-> Grayscale 필터 ON\r\n");
            break;

        case '2':
            set_filter_mode(MODE_THRESHOLD);
            xil_printf("-> Threshold 필터 ON (기준: %d)\r\n", g_threshold);
            break;

        case '3':
            set_filter_mode(MODE_INVERT);
            xil_printf("-> Invert 필터 ON\r\n");
            break;

        case '+':
            if (g_threshold <= 245U) {
                set_threshold((u8)(g_threshold + 10U));
                xil_printf("-> Threshold 증가: %d\r\n", g_threshold);
            } else {
                xil_printf("-> Threshold 최대값 도달 (255)\r\n");
            }
            break;

        case '-':
            if (g_threshold >= 10U) {
                set_threshold((u8)(g_threshold - 10U));
                xil_printf("-> Threshold 감소: %d\r\n", g_threshold);
            } else {
                xil_printf("-> Threshold 최솟값 도달 (0)\r\n");
            }
            break;

        case 's':
            xil_printf("상태:\r\n");
            xil_printf("  CTRL_REG    = 0x%08X\r\n",
                       (unsigned)Xil_In32(REG_CTRL));
            xil_printf("  THRESHOLD   = %d\r\n",
                       (unsigned)(u8)Xil_In32(REG_THRESHOLD));
            xil_printf("  STATUS_REG  = 0x%08X\r\n",
                       (unsigned)Xil_In32(REG_STATUS));
            break;

        case 'm':
            print_menu();
            break;

        default:
            xil_printf("알 수 없는 키. 'm' 키로 메뉴 표시\r\n");
            break;
        }
    }
}
