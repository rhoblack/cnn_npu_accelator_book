/**
 * thermal_monitor.c
 * Ch27. 전원, 발열, 보드 안정화 — XADC 기반 온도 모니터링
 *
 * Zynq-7020 XADC를 사용하여 칩 접합 온도를 실시간 측정하고
 * 온도 기반 시스템 안전 제어를 구현한다.
 *
 * 빌드 요구사항:
 *   - Xilinx Standalone BSP (xadcps.h, xil_printf.h)
 *   - Vivado/Vitis 2020.2 이상
 */

#include "xadcps.h"
#include "xil_printf.h"
#include "xtime_l.h"

/* ─── XADC 설정 ────────────────────────────────────────────── */
#define XADC_DEVICE_ID   0   /* XADCPS 디바이스 ID (기본 0) */

/* ─── 온도 임계값 (°C) ─────────────────────────────────────── */
#define TEMP_LOG_INTERVAL_S  300    /* 온도 로그 출력 간격 (5분 = 300초) */
#define TEMP_WARNING_C        80.0f /* 경고 온도 */
#define TEMP_SHUTDOWN_C       95.0f /* 강제 중지 온도 */
#define TEMP_CRITICAL_C      100.0f /* 위험 온도 (데이터시트 절대 최대: 125 °C) */

/* ─── LED 주소 (Zybo Z7-20 기본 4개 LED) ───────────────────── */
#define LED_BASE 0x41200000  /* AXI GPIO LED 베이스 주소 (Block Design에 따라 변경) */
#define LED_REG  (*(volatile unsigned int*)(LED_BASE + 0x0))

/* ─── 전역 변수 ─────────────────────────────────────────────── */
static XAdcPs g_xadc;
static int    g_xadc_initialized = 0;

/* 온도 통계 */
static float g_temp_min   =  200.0f;
static float g_temp_max   = -100.0f;
static float g_temp_sum   =    0.0f;
static unsigned int g_temp_count = 0;

/* 열 제어 상태 */
typedef enum {
    THERMAL_NORMAL   = 0,
    THERMAL_WARNING  = 1,
    THERMAL_SHUTDOWN = 2
} ThermalState;

static ThermalState g_thermal_state = THERMAL_NORMAL;

/* ─── XADC 초기화 ────────────────────────────────────────────── */
int thermal_monitor_init(void) {
    XAdcPs_Config* cfg = XAdcPs_LookupConfig(XADC_DEVICE_ID);
    if (!cfg) {
        xil_printf("[THERMAL] ERROR: XADC config not found\r\n");
        return -1;
    }

    int ret = XAdcPs_CfgInitialize(&g_xadc, cfg, cfg->BaseAddress);
    if (ret != XST_SUCCESS) {
        xil_printf("[THERMAL] ERROR: XADC init failed (%d)\r\n", ret);
        return -1;
    }

    /* 자가 진단 */
    ret = XAdcPs_SelfTest(&g_xadc);
    if (ret != XST_SUCCESS) {
        xil_printf("[THERMAL] WARNING: XADC self-test failed\r\n");
        /* 비치명적 오류: 계속 진행 */
    }

    /* 단극 모드 설정 */
    XAdcPs_SetSequencerMode(&g_xadc, XADCPS_SEQ_MODE_SINGCHAN);
    XAdcPs_SetAlarmEnables(&g_xadc, 0x0);  /* 알람 비활성화 (폴링 방식 사용) */

    g_xadc_initialized = 1;
    xil_printf("[THERMAL] XADC initialized. Temperature monitoring active.\r\n");
    return 0;
}

/* ─── 온도 읽기 ─────────────────────────────────────────────── */
/**
 * thermal_read_celsius
 *   XADC에서 접합 온도를 °C로 반환한다.
 *   XADC 초기화 전에 호출하면 -273.15f (절대 영도) 반환.
 */
float thermal_read_celsius(void) {
    if (!g_xadc_initialized) {
        return -273.15f;
    }

    /* XADC ADC 코드 읽기 */
    u32 raw = XAdcPs_GetAdcData(&g_xadc, XADCPS_CH_TEMP);

    /*
     * 온도 변환 공식 (Zynq-7000 TRM Table: XADC Temperature Conversion):
     *   T(°C) = (ADC_code × 503.975 / 4096) - 273.15
     *
     * ADC 코드는 상위 12비트 (XAdcPs_RawToTemperature 함수도 동일 계산)
     */
    float temp = XAdcPs_RawToTemperature(raw);
    return temp;
}

/* ─── 온도 통계 업데이트 ─────────────────────────────────────── */
static void update_temp_stats(float temp) {
    g_temp_sum += temp;
    g_temp_count++;
    if (temp < g_temp_min) g_temp_min = temp;
    if (temp > g_temp_max) g_temp_max = temp;
}

/* ─── 열 상태 기반 LED 표시 ─────────────────────────────────── */
static void update_thermal_led(ThermalState state) {
    switch (state) {
    case THERMAL_NORMAL:
        LED_REG = 0x1;  /* LED0 ON: 정상 */
        break;
    case THERMAL_WARNING:
        LED_REG = 0x3;  /* LED0+1 ON: 경고 */
        break;
    case THERMAL_SHUTDOWN:
        LED_REG = 0xF;  /* 전체 ON: 긴급 */
        break;
    }
}

/* ─── 외부 콜백 함수 (시스템 통합용) ────────────────────────── */
/* 실제 프로젝트에서 cnn_stop, vdma_stop 등을 연결 */
__attribute__((weak)) void on_thermal_warning(float temp) {
    xil_printf("[THERMAL] WARNING hook: %.1fC (override me)\r\n", temp);
}

__attribute__((weak)) void on_thermal_shutdown(float temp) {
    xil_printf("[THERMAL] SHUTDOWN hook: %.1fC (override me)\r\n", temp);
}

/* ─── 메인 열 관리 루프 (매 프레임 호출) ────────────────────── */
/**
 * thermal_management_loop
 *   매 프레임 처리 루프에서 호출한다.
 *   온도를 읽고 임계값에 따라 경고/중지 조치를 취한다.
 *
 *   반환값:
 *     0: 정상 (계속 실행 가능)
 *     1: 경고 (계속 가능하나 주의)
 *    -1: 강제 중지 필요 (CNN/VDMA 중지 요망)
 */
int thermal_management_loop(void) {
    static unsigned int call_count = 0;
    static XTime last_log_time = 0;
    call_count++;

    /* XADC 미초기화 시 스킵 */
    if (!g_xadc_initialized) return 0;

    /* 매 30번 호출마다 온도 샘플링 (30fps 기준: 1초마다) */
    if (call_count % 30 != 0) return (int)g_thermal_state;

    float temp = thermal_read_celsius();
    update_temp_stats(temp);

    /* 상태 전환 */
    ThermalState prev_state = g_thermal_state;

    if (temp >= TEMP_SHUTDOWN_C) {
        g_thermal_state = THERMAL_SHUTDOWN;
        if (prev_state != THERMAL_SHUTDOWN) {
            xil_printf("\r\n[THERMAL] !!! CRITICAL: %.1fC >= %.0fC !!!\r\n",
                       temp, TEMP_SHUTDOWN_C);
            xil_printf("[THERMAL] Stopping CNN and VDMA for safety.\r\n");
            on_thermal_shutdown(temp);
        }
        update_thermal_led(THERMAL_SHUTDOWN);
        return -1;

    } else if (temp >= TEMP_WARNING_C) {
        g_thermal_state = THERMAL_WARNING;
        if (prev_state == THERMAL_NORMAL) {
            xil_printf("[THERMAL] WARNING: %.1fC >= %.0fC. Monitor closely.\r\n",
                       temp, TEMP_WARNING_C);
            on_thermal_warning(temp);
        }
        update_thermal_led(THERMAL_WARNING);
        return 1;

    } else {
        g_thermal_state = THERMAL_NORMAL;
        update_thermal_led(THERMAL_NORMAL);
    }

    /* 정기 로그 출력 (5분마다) */
    XTime now;
    XTime_GetTime(&now);
    double elapsed_s = (double)(now - last_log_time) / (double)COUNTS_PER_SECOND;
    if (last_log_time == 0 || elapsed_s >= TEMP_LOG_INTERVAL_S) {
        float avg = (g_temp_count > 0) ? (g_temp_sum / (float)g_temp_count) : temp;
        xil_printf("[THERMAL] OK: cur=%.1fC avg=%.1fC min=%.1fC max=%.1fC\r\n",
                   temp, avg, g_temp_min, g_temp_max);
        last_log_time = now;
    }

    return 0;
}

/* ─── 온도 통계 출력 ─────────────────────────────────────────── */
void thermal_print_stats(void) {
    if (g_temp_count == 0) {
        xil_printf("[THERMAL] No temperature data collected.\r\n");
        return;
    }
    float avg = g_temp_sum / (float)g_temp_count;
    xil_printf("[THERMAL] Temperature Statistics:\r\n");
    xil_printf("  Samples: %u\r\n", g_temp_count);
    xil_printf("  Average: %.1f C\r\n", avg);
    xil_printf("  Minimum: %.1f C\r\n", g_temp_min);
    xil_printf("  Maximum: %.1f C\r\n", g_temp_max);
    xil_printf("  Current State: %s\r\n",
        g_thermal_state == THERMAL_NORMAL   ? "NORMAL" :
        g_thermal_state == THERMAL_WARNING  ? "WARNING" :
                                              "SHUTDOWN");
}
