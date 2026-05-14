/*
 * pcam_hdmi_main.c
 * Pcam to HDMI Reference Design 통합 초기화 및 메인 루프
 * 1권 Chapter 15 — Pcam to HDMI Reference Design 실행
 *
 * PS 역할:
 *   1. GPIO 초기화 (MIO 버튼/LED)
 *   2. OV5640 I2C 초기화 (Ch13 ov5640_drv.c)
 *   3. AXI VDMA S2MM / MM2S 초기화 (Ch15 vdma_ctrl.c)
 *   4. 메인 루프: BTN0으로 VDMA 상태 덤프
 *
 * 하드웨어: Zybo Z7-20 + Pcam 5C + HDMI 모니터
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: vdma_ctrl.h, ov5640_drv 함수들 (같은 프로젝트에 추가)
 */

#include "xparameters.h"
#include "xil_printf.h"
#include "xgpiops.h"
#include "sleep.h"
#include "vdma_ctrl.h"    /* 같은 프로젝트의 vdma_ctrl.c/h */

/* -- ov5640_drv 함수 선언 (ov5640_drv.c에서 구현됨) -------------------------*/
extern int ov5640_i2c_init(void);
extern int ov5640_verify_chip_id(void);
extern int ov5640_init_720p_60fps(void);

/* -- MIO GPIO (PS GPIO) 핀 번호 (Zybo Z7-20 배치 기준) ----------------------*/
#define GPIO_DEV_ID    XPAR_XGPIOPS_0_DEVICE_ID
#define BTN_PIN        50u    /* MIO 50 -> BTN0 */
#define LED_PIN        7u     /* MIO  7 -> LD0  */

static XGpioPs gpio_inst;

/* -- GPIO 초기화 ------------------------------------------------------------*/
static void gpio_init(void)
{
    XGpioPs_Config *cfg = XGpioPs_LookupConfig(GPIO_DEV_ID);
    XGpioPs_CfgInitialize(&gpio_inst, cfg, cfg->BaseAddr);
    XGpioPs_SetDirectionPin(&gpio_inst, BTN_PIN, 0);   /* 입력 */
    XGpioPs_SetDirectionPin(&gpio_inst, LED_PIN, 1);   /* 출력 */
    XGpioPs_SetOutputEnablePin(&gpio_inst, LED_PIN, 1);
}

static u32 read_btn(void)
{
    return XGpioPs_ReadPin(&gpio_inst, BTN_PIN);
}

static void set_led(u32 val)
{
    XGpioPs_WritePin(&gpio_inst, LED_PIN, val & 1u);
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    xil_printf("\r\n[INFO] === Pcam to HDMI Reference Design ===\r\n");
    xil_printf("[INFO] Zybo Z7-20 | Vitis 2022.2 | Bare-metal\r\n\r\n");

    /* 1. GPIO 초기화 */
    gpio_init();
    set_led(0);   /* 초기 LED 소등 */

    /* 2. OV5640 카메라 I2C 초기화 */
    xil_printf("[INFO] OV5640 I2C 초기화...\r\n");
    if (ov5640_i2c_init() != 0) {
        xil_printf("[ERROR] I2C 초기화 실패. 정지.\r\n");
        while (1) {}
    }

    if (ov5640_verify_chip_id() != 0) {
        xil_printf("[ERROR] OV5640 미감지. FPC 케이블 방향 확인.\r\n");
        while (1) {}
    }

    if (ov5640_init_720p_60fps() != 0) {
        xil_printf("[ERROR] OV5640 720p 초기화 실패.\r\n");
        while (1) {}
    }

    /* 3. AXI VDMA 초기화 */
    xil_printf("[INFO] VDMA 초기화...\r\n");
    if (vdma_s2mm_init() != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA S2MM 초기화 실패. 정지.\r\n");
        while (1) {}
    }
    if (vdma_mm2s_init() != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA MM2S 초기화 실패. 정지.\r\n");
        while (1) {}
    }

    xil_printf("[INFO] 영상 시스템 동작 중 — BTN0: VDMA 상태 덤프\r\n");
    set_led(1);    /* 초기화 완료 표시 */

    /* 4. 메인 루프: BTN0 누를 때마다 VDMA 상태 출력 */
    u32 prev_btn  = 0u;
    u32 dump_cnt  = 0u;

    while (1) {
        u32 btn     = read_btn();
        u32 pressed = btn & ~prev_btn;   /* 상승 에지 감지 */

        if (pressed) {
            dump_cnt++;
            xil_printf("\r\n[INFO] ===== VDMA Status Dump #%u =====\r\n",
                       (unsigned)dump_cnt);
            vdma_print_status();
        }

        prev_btn = btn;
        usleep(20000u);   /* 20 ms 폴링 주기 */
    }

    return 0;
}
