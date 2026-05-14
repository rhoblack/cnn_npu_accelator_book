/*
 * part2_capstone.c
 * Part 2 캡스톤 프로젝트 — PS-PL 완전 제어 시스템
 * 1권 Chapter 12 — PS에서 PL 제어하기
 *
 * 기능:
 *   [하드웨어 제어]
 *   - SW0/SW1로 필터 모드 선택 (4가지: PASS/GRAY/THRESH/SOBEL)
 *   - BTN0으로 Start/Done 핸드셰이크 트리거 (단일 프레임 처리)
 *   - BTN1으로 이진화 임계값 +16 조정
 *   - LED: 현재 모드 1-hot 표시 + BUSY 비트[4]
 *
 *   [소프트웨어 패턴]
 *   - XGpio 드라이버 기반 GPIO 제어 (AXI GPIO IP)
 *   - Xil_Out32/In32 기반 Custom 레지스터 읽기/쓰기
 *   - XTime 기반 타이머 측정 (ms 단위)
 *   - 로그 레벨 매크로 (LOG_INFO/WARN/ERROR/DEBUG)
 *   - Timeout 폴링 (Start/Done Handshake)
 *   - RMW (Read-Modify-Write) 패턴으로 비트 필드 독립 제어
 *
 * 필요한 Vivado Block Design:
 *   - AXI GPIO 0: CH1=LED 4-bit(출력), CH2=BTN 4-bit(입력), Dual Channel
 *   - AXI GPIO 1: CH1=SW 4-bit(입력)
 *   - Custom Filter IP (AXI4-Lite): 0x43C00000
 *     레지스터 맵:
 *       0x000 CTRL   : [8]=START, [4]=ENABLE, [1:0]=MODE
 *       0x004 THRESH : [7:0]=threshold
 *       0x008 STATUS : [2]=DONE, [1]=BUSY, [0]=frame_active
 *       0x00C VERSION: 하드웨어 버전 (읽기 전용, 예: 0x00010000)
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * DEBUG_MODE: Project Properties -> C/C++ Build -> Symbols -> -DDEBUG_MODE
 */

#include <stdint.h>
#include "xparameters.h"
#include "xil_printf.h"
#include "xil_io.h"
#include "xgpio.h"
#include "xtime_l.h"
#include "sleep.h"

/* -- 로그 매크로 -------------------------------------------------------------*/
#define LOG_INFO(fmt, ...)  xil_printf("[INFO]  " fmt "\r\n", ##__VA_ARGS__)
#define LOG_WARN(fmt, ...)  xil_printf("[WARN]  " fmt "\r\n", ##__VA_ARGS__)
#define LOG_ERROR(fmt, ...) xil_printf("[ERROR] " fmt "\r\n", ##__VA_ARGS__)
#ifdef DEBUG_MODE
  #define LOG_DEBUG(fmt, ...) xil_printf("[DEBUG] " fmt "\r\n", ##__VA_ARGS__)
#else
  #define LOG_DEBUG(fmt, ...) do {} while (0)
#endif

/* -- 하드웨어 주소 및 상수 ---------------------------------------------------*/
#define GPIO0_DEV_ID    XPAR_AXI_GPIO_0_DEVICE_ID  /* LED(CH1) + BTN(CH2) */
#define GPIO1_DEV_ID    XPAR_AXI_GPIO_1_DEVICE_ID  /* SW(CH1) */

#define FILTER_BASE     0x43C00000UL
#define REG_CTRL        0x000UL   /* RW: [8]=START, [4]=ENABLE, [1:0]=MODE */
#define REG_THRESH      0x004UL   /* RW: [7:0]=threshold */
#define REG_STATUS      0x008UL   /* R:  [2]=DONE, [1]=BUSY, [0]=frame_active */
#define REG_VERSION     0x00CUL   /* R:  하드웨어 버전 */

/* CTRL 비트 */
#define CTRL_MODE_MASK  0x3u
#define CTRL_ENABLE     (1u << 4)
#define CTRL_START      (1u << 8)   /* 단일 프레임 처리 시작 */

/* STATUS 비트 */
#define STAT_FRAME_ACT  (1u << 0)
#define STAT_SOBEL_OVF  (1u << 1)
#define STAT_DONE       (1u << 2)   /* 단일 프레임 처리 완료 */

/* 필터 모드 */
typedef enum { MODE_PASS=0, MODE_GRAY=1, MODE_THRESH=2, MODE_SOBEL=3 } mode_t;

/* -- 전역 인스턴스 -----------------------------------------------------------*/
static XGpio g_gpio0, g_gpio1;

/* -- 내부 헬퍼 ---------------------------------------------------------------*/
static inline void     flt_wr(uint32_t off, uint32_t v) { Xil_Out32(FILTER_BASE+off, v); }
static inline uint32_t flt_rd(uint32_t off)             { return Xil_In32(FILTER_BASE+off); }

/* -- XTime 기반 타이머 -------------------------------------------------------*/
static XTime g_t0;

static void timer_reset(void) { XTime_GetTime(&g_t0); }

static uint32_t timer_ms(void)
{
    XTime t;
    XTime_GetTime(&t);
    return (uint32_t)((t - g_t0) * 1000ULL / COUNTS_PER_SECOND);
}

/* -- 하드웨어 초기화 ----------------------------------------------------------*/
static int hw_init(void)
{
    /* GPIO 0: CH1=LED(출력), CH2=BTN(입력) */
    if (XGpio_Initialize(&g_gpio0, GPIO0_DEV_ID) != XST_SUCCESS) {
        LOG_ERROR("GPIO0 init 실패");
        return -1;
    }
    XGpio_SetDataDirection(&g_gpio0, 1, 0x00000000u);  /* CH1 전체 출력 (LED) */
    XGpio_SetDataDirection(&g_gpio0, 2, 0x0000000Fu);  /* CH2 전체 입력 (BTN) */
    XGpio_DiscreteWrite(&g_gpio0, 1, 0);               /* LED 초기 소등 */

    /* GPIO 1: CH1=SW(입력) */
    if (XGpio_Initialize(&g_gpio1, GPIO1_DEV_ID) != XST_SUCCESS) {
        LOG_ERROR("GPIO1 init 실패");
        return -2;
    }
    XGpio_SetDataDirection(&g_gpio1, 1, 0x0000000Fu);  /* CH1 전체 입력 (SW) */

    /* Filter 초기화: 비활성화 → 임계값 → 패스스루 + 활성화 */
    flt_wr(REG_CTRL,   0);
    flt_wr(REG_THRESH, 128u);
    flt_wr(REG_CTRL,   CTRL_ENABLE | MODE_PASS);

    uint32_t ver = flt_rd(REG_VERSION);
    LOG_INFO("Filter IP 버전: 0x%08X", ver);
    LOG_DEBUG("CTRL readback = 0x%08X", flt_rd(REG_CTRL));

    return 0;
}

/* -- 필터 모드 변경 (RMW 패턴) -----------------------------------------------*/
static void filter_set_mode(mode_t m, uint8_t thresh)
{
    /* RMW: ENABLE 비트 보존하면서 MODE 비트[1:0]만 변경 */
    uint32_t ctrl = flt_rd(REG_CTRL);
    ctrl &= ~CTRL_MODE_MASK;
    ctrl |= (uint32_t)m & CTRL_MODE_MASK;
    flt_wr(REG_THRESH, thresh);
    flt_wr(REG_CTRL,   ctrl);

    const char *names[] = {"PASS", "GRAY", "THRESH", "SOBEL"};
    LOG_INFO("모드: %s  임계값: %u", names[m & 3u], thresh);
}

/* -- Start/Done 핸드셰이크 ---------------------------------------------------*/
static int trigger_single_frame(uint32_t timeout_ms)
{
    /* START 비트 세트 */
    uint32_t ctrl = flt_rd(REG_CTRL) | CTRL_START;
    flt_wr(REG_CTRL, ctrl);
    LOG_DEBUG("START 비트 세트: CTRL=0x%08X", ctrl);

    /* DONE 폴링 + Timeout */
    timer_reset();
    while (!(flt_rd(REG_STATUS) & STAT_DONE)) {
        if (timer_ms() >= timeout_ms) {
            LOG_ERROR("프레임 처리 타임아웃 (%u ms)", timeout_ms);
            flt_wr(REG_CTRL, flt_rd(REG_CTRL) & ~CTRL_START); /* START 클리어 */
            return -1;
        }
    }

    uint32_t elapsed = timer_ms();
    LOG_DEBUG("DONE 확인 (%u ms 소요)", elapsed);

    /* START 비트 클리어 — PL FSM이 IDLE로 복귀 */
    flt_wr(REG_CTRL, flt_rd(REG_CTRL) & ~CTRL_START);
    return 0;
}

/* -- LED 상태 표시 -----------------------------------------------------------*/
static void led_show(mode_t m, int busy)
{
    /* 비트[3:0]: mode 1-hot, 비트[4]: busy 표시 */
    uint32_t pat = (1u << (uint32_t)m) | ((uint32_t)busy << 4u);
    XGpio_DiscreteWrite(&g_gpio0, 1, pat);
}

/* -- 부팅 시 LED 순차 점등 --------------------------------------------------*/
static void led_startup_test(void)
{
    for (int i = 0; i < 4; i++) {
        XGpio_DiscreteWrite(&g_gpio0, 1, 1u << i);
        usleep(150000);   /* 150 ms */
    }
    XGpio_DiscreteWrite(&g_gpio0, 1, 0xFu);
    usleep(300000);        /* 300 ms 전체 점등 */
    XGpio_DiscreteWrite(&g_gpio0, 1, 0x0u);
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    LOG_INFO("=== Part 2 Capstone: PS-PL 완전 제어 시스템 ===");
    LOG_INFO("CPU 클록: %u Hz", XPAR_CPU_CORTEXA9_CORE_CLOCK_FREQ_HZ);

    if (hw_init() != 0) {
        LOG_ERROR("하드웨어 초기화 실패. 정지.");
        while (1);
    }

    led_startup_test();
    LOG_INFO("초기화 완료. SW0/SW1=모드선택, BTN0=단일프레임, BTN1=임계값+16");

    uint32_t btn_prev  = 0u;
    uint32_t loop_cnt  = 0u;
    mode_t   cur_mode  = MODE_PASS;
    uint8_t  threshold = 128u;

    while (1) {
        /* SW 읽기 → 필터 모드 선택 (SW0=bit0, SW1=bit1 → 0~3) */
        uint32_t sw      = XGpio_DiscreteRead(&g_gpio1, 1) & 0x3u;
        mode_t   new_mode = (mode_t)sw;
        if (new_mode != cur_mode) {
            cur_mode = new_mode;
            filter_set_mode(cur_mode, threshold);
        }

        /* BTN 읽기 → 에지 감지 (Rising Edge: 새로 눌린 버튼만 처리) */
        uint32_t btn     = XGpio_DiscreteRead(&g_gpio0, 2) & 0xFu;
        uint32_t pressed = btn & ~btn_prev;
        btn_prev = btn;

        /* BTN0: 단일 프레임 처리 트리거 */
        if (pressed & 0x1u) {
            LOG_INFO("BTN0: 단일 프레임 처리 시작");
            led_show(cur_mode, 1);   /* BUSY LED 켜기 */
            if (trigger_single_frame(1000) == 0) {
                LOG_INFO("단일 프레임 처리 완료");
            }
            led_show(cur_mode, 0);   /* BUSY LED 끄기 */
        }

        /* BTN1: 임계값 +16 (0~255 범위에서 순환) */
        if (pressed & 0x2u) {
            threshold = (threshold + 16u) & 0xFFu;
            flt_wr(REG_THRESH, threshold);
            LOG_INFO("BTN1: 임계값 -> %u", threshold);
        }

        /* LED: 현재 모드 1-hot 표시 */
        led_show(cur_mode, 0);

        /* 5초마다 (100 * 50ms = 5000ms) 상태 덤프 */
        if (++loop_cnt >= 100u) {
            loop_cnt = 0u;
            uint32_t stat = flt_rd(REG_STATUS);
            LOG_DEBUG("STATUS=0x%08X frame_act=%u sobel_ovf=%u  "
                      "SW=0x%X BTN=0x%X",
                      stat,
                      (stat & STAT_FRAME_ACT) ? 1u : 0u,
                      (stat & STAT_SOBEL_OVF) ? 1u : 0u,
                      (unsigned)sw, (unsigned)btn);
        }

        usleep(50000u);   /* 50 ms 루프 주기 (버튼 디바운싱 포함) */
    }

    return 0;
}
