/*
 * debug_main.c
 * 단계별 초기화 상태 머신 + 체계적 오류 보고
 * 1권 Chapter 16 — Pcam to HDMI 디버깅 체크리스트
 *
 * 각 초기화 단계를 명시적 enum 상태로 관리하여
 * 오류 발생 시 어느 단계에서 실패했는지 UART로 즉시 보고한다.
 *
 * 하드웨어: Zybo Z7-20 + Pcam 5C + HDMI 모니터
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: vdma_ctrl.h (Ch15), ov5640_drv.h (Ch13)
 */

#include "xparameters.h"
#include "xil_printf.h"
#include "xtime_l.h"
#include "sleep.h"
#include "xgpiops.h"
#include "ov5640_drv.h"
#include "vdma_ctrl.h"

/* -------- 타임스탬프 로그 매크로 -------- */
static XTime _t0;

static void log_timer_reset(void) { XTime_GetTime(&_t0); }

static u32 log_elapsed_ms(void) {
    XTime now;
    XTime_GetTime(&now);
    return (u32)((now - _t0) / (XPAR_CPU_CORTEXA9_CORE_CLOCK_FREQ_HZ / 2 / 1000));
}

#define LOGI(fmt, ...)  xil_printf("[%5u ms][INFO ] " fmt "\r\n", log_elapsed_ms(), ##__VA_ARGS__)
#define LOGW(fmt, ...)  xil_printf("[%5u ms][WARN ] " fmt "\r\n", log_elapsed_ms(), ##__VA_ARGS__)
#define LOGE(fmt, ...)  xil_printf("[%5u ms][ERROR] " fmt "\r\n", log_elapsed_ms(), ##__VA_ARGS__)
#define LOGD(fmt, ...)  xil_printf("[%5u ms][DEBUG] " fmt "\r\n", log_elapsed_ms(), ##__VA_ARGS__)

/* -------- 초기화 단계 정의 -------- */
typedef enum {
    INIT_IDLE       = 0,
    INIT_GPIO       = 1,
    INIT_I2C        = 2,
    INIT_CAM_ID     = 3,
    INIT_CAM_REGS   = 4,
    INIT_VDMA_S2MM  = 5,
    INIT_VDMA_MM2S  = 6,
    INIT_DONE       = 7,
    INIT_FAIL       = 0xFF
} InitStage;

static const char *STAGE_NAME[] = {
    "IDLE", "GPIO", "I2C",
    "CAM_ID", "CAM_REGS",
    "VDMA_S2MM", "VDMA_MM2S",
    "DONE", [0xFF] = "FAIL"
};

/* -------- GPIO (PS GPIO) 설정 -------- */
#define GPIO_DEV_ID  XPAR_XGPIOPS_0_DEVICE_ID
#define LED_PIN      7u
#define BTN_PIN      50u
static XGpioPs gpio_ps;

static int stage_gpio_init(void) {
    XGpioPs_Config *cfg = XGpioPs_LookupConfig(GPIO_DEV_ID);
    if (!cfg) return XST_FAILURE;
    int rc = XGpioPs_CfgInitialize(&gpio_ps, cfg, cfg->BaseAddr);
    if (rc != XST_SUCCESS) return rc;
    XGpioPs_SetDirectionPin(&gpio_ps, LED_PIN, 1);
    XGpioPs_SetOutputEnablePin(&gpio_ps, LED_PIN, 1);
    XGpioPs_SetDirectionPin(&gpio_ps, BTN_PIN, 0);
    XGpioPs_WritePin(&gpio_ps, LED_PIN, 0);
    return XST_SUCCESS;
}

/* -------- LED: 단계 표시 (하위 1비트) -------- */
static void led_stage(InitStage s) {
    XGpioPs_WritePin(&gpio_ps, LED_PIN, (s & 1u));
}

/* -------- 초기화 실행 함수 -------- */
static InitStage run_init_sequence(void) {
    InitStage cur = INIT_IDLE;

    /* 1. GPIO */
    cur = INIT_GPIO;
    LOGI("Stage %d: %s", cur, STAGE_NAME[cur]);
    if (stage_gpio_init() != XST_SUCCESS) {
        LOGE("GPIO init failed");
        return INIT_FAIL;
    }
    led_stage(cur);

    /* 2. I2C */
    cur = INIT_I2C;
    LOGI("Stage %d: %s", cur, STAGE_NAME[cur]);
    if (ov5640_i2c_init() != XST_SUCCESS) {
        LOGE("I2C init failed -- check BSP xiicps library");
        return INIT_FAIL;
    }
    led_stage(cur);

    /* 3. 카메라 ID 확인 */
    cur = INIT_CAM_ID;
    LOGI("Stage %d: %s", cur, STAGE_NAME[cur]);
    if (ov5640_verify_chip_id() != XST_SUCCESS) {
        LOGE("OV5640 not detected -- check FPC cable orientation");
        LOGE("Expected ID=0x5640, got 0x0000 or 0xFFFF");
        return INIT_FAIL;
    }
    LOGI("OV5640 device ID = 0x5640  OK");
    led_stage(cur);

    /* 4. 카메라 레지스터 설정 */
    cur = INIT_CAM_REGS;
    LOGI("Stage %d: %s  (720p 60fps)", cur, STAGE_NAME[cur]);
    if (ov5640_init_720p_60fps() != XST_SUCCESS) {
        LOGE("OV5640 register init failed");
        return INIT_FAIL;
    }
    LOGI("OV5640 register init done");
    led_stage(cur);

    /* 5. VDMA S2MM */
    cur = INIT_VDMA_S2MM;
    LOGI("Stage %d: %s", cur, STAGE_NAME[cur]);
    if (vdma_s2mm_init() != XST_SUCCESS) {
        LOGE("VDMA S2MM init failed -- check frame buffer address");
        vdma_print_status();
        return INIT_FAIL;
    }
    led_stage(cur);

    /* 6. VDMA MM2S */
    cur = INIT_VDMA_MM2S;
    LOGI("Stage %d: %s", cur, STAGE_NAME[cur]);
    if (vdma_mm2s_init() != XST_SUCCESS) {
        LOGE("VDMA MM2S init failed");
        vdma_print_status();
        return INIT_FAIL;
    }
    led_stage(cur);

    cur = INIT_DONE;
    return cur;
}

/* -------- 메인 -------- */
int main(void) {
    log_timer_reset();
    xil_printf("\r\n[=== Pcam to HDMI Debug Build ===]\r\n");
    xil_printf("Zybo Z7-20 | Vitis 2022.2 | Bare-metal Debug\r\n\r\n");

    InitStage result = run_init_sequence();

    if (result == INIT_DONE) {
        LOGI("All stages complete -- video system running");
        XGpioPs_WritePin(&gpio_ps, LED_PIN, 1);
    } else {
        LOGE("Init failed at stage [%d: %s]",
             (int)result, result < 8u ? STAGE_NAME[(int)result] : "FAIL");
        LOGE("System halted. Check UART log above for details.");
        /* 실패 LED: 빠른 점멸 */
        while (1) {
            XGpioPs_WritePin(&gpio_ps, LED_PIN, 1);
            usleep(200000u);
            XGpioPs_WritePin(&gpio_ps, LED_PIN, 0);
            usleep(200000u);
        }
    }

    /* 정상 동작 루프: BTN0으로 VDMA 상태 덤프 */
    u32 prev_btn = 0u;
    while (1) {
        u32 btn = XGpioPs_ReadPin(&gpio_ps, BTN_PIN);
        if ((btn & ~prev_btn) & 1u) {
            LOGD("=== VDMA Status Dump ===");
            vdma_print_status();
        }
        prev_btn = btn;
        usleep(20000u);
    }

    return 0;
}
