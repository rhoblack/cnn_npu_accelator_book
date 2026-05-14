/*
 * vitis_project_template.c
 * Vitis Bare-metal 프로젝트 템플릿
 * 1권 Chapter 10 — Vitis Bare-metal 프로젝트 작성
 *
 * 이 파일이 시연하는 것:
 *   1) BSP 헤더 포함 순서와 용도
 *   2) DEBUG_MODE 조건부 컴파일 디버깅 매크로
 *   3) 오류 처리 패턴 (return 코드 + 로그)
 *   4) xparameters.h를 통한 XSA 주소 매크로 사용
 *   5) XTime_GetTime을 이용한 타이밍 측정
 *   6) 읽백(Readback) 검증으로 AXI 연결 오류 즉시 감지
 *   7) Timeout 폴링 패턴 (무한 대기 방지)
 *
 * 하드웨어 가정:
 *   - AXI GPIO IP (XPAR_AXI_GPIO_0_DEVICE_ID):
 *       Channel 1 = 버튼 입력, Channel 2 = LED 출력
 *   - Video Filter AXI4-Lite (0x43C00000):
 *       CTRL(0x000), THRESH(0x004), STATUS(0x008)
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 디버깅 매크로 활성화: Project Properties -> C/C++ Build -> Settings
 *                       -> ARM gcc compiler -> Symbols -> Add "-DDEBUG_MODE"
 */

/* -- BSP 헤더 포함 (순서: 표준 C -> Xilinx 공통 -> 드라이버 -> 사용자) ------*/
#include <stdint.h>
#include <string.h>            /* memset */

#include "xparameters.h"       /* 자동 생성: 베이스 주소, 클록 등 */
#include "xil_printf.h"        /* xil_printf (경량 printf) */
#include "xil_io.h"            /* Xil_Out32, Xil_In32 */
#include "xil_cache.h"         /* Xil_DCacheFlushRange 등 */
#include "xtime_l.h"           /* XTime_GetTime: 타이밍 측정 */
#include "sleep.h"             /* usleep, sleep */
#include "xgpio.h"             /* AXI GPIO 드라이버 */

/* -- 조건부 컴파일 디버깅 매크로 --------------------------------------------
 * 빌드 시 -DDEBUG_MODE 플래그를 추가하면 활성화됨.
 * Release 빌드에서는 코드가 아예 컴파일되지 않아 코드 크기 절감.
 * ------------------------------------------------------------------------ */
#ifdef DEBUG_MODE
  #define DBG(fmt, ...)    xil_printf("[DBG] " fmt "\r\n", ##__VA_ARGS__)
  #define DBG_REG(name, addr) \
      xil_printf("[REG] %-20s = 0x%08X  (addr=0x%08X)\r\n", \
                 (name), Xil_In32(addr), (uint32_t)(addr))
#else
  #define DBG(fmt, ...)    do {} while (0)
  #define DBG_REG(n, a)    do {} while (0)
#endif

/* -- 오류 코드 정의 ----------------------------------------------------------*/
#define ERR_OK          0
#define ERR_GPIO_INIT   (-1)
#define ERR_FILTER_INIT (-2)
#define ERR_TIMEOUT     (-3)

/* -- 하드웨어 주소 ----------------------------------------------------------
 * 실제 프로젝트에서는 XPAR_* 매크로를 사용한다.
 * GPIO_DEV_ID는 BSP가 xparameters.h에 자동으로 생성한다.
 * FILTER_BASE는 Vivado Address Editor에서 확인한 값으로 수정 필요.
 * ------------------------------------------------------------------------ */
#define GPIO_DEV_ID     XPAR_AXI_GPIO_0_DEVICE_ID   /* BSP 자동 생성 */
#define FILTER_BASE     0x43C00000UL
#define FILTER_CTRL     0x000UL
#define FILTER_THRESH   0x004UL
#define FILTER_STATUS   0x008UL
#define FILTER_ENABLE   (1u << 2)

/* -- 전역 드라이버 인스턴스 --------------------------------------------------*/
static XGpio gpio_inst;   /* AXI GPIO 드라이버 인스턴스 */

/* -- 타이밍 유틸리티 --------------------------------------------------------
 * XTime_GetTime()은 Cortex-A9 Global Timer 64비트 카운터를 반환한다.
 * 동작 클록: CPU 클록의 절반 = 667 / 2 ~ 333 MHz, 1 카운트 ~ 3 ns
 * ------------------------------------------------------------------------ */
static XTime g_t_start;

static inline void timer_start(void)
{
    XTime_GetTime(&g_t_start);
}

static inline uint32_t timer_elapsed_us(void)
{
    XTime t_now;
    XTime_GetTime(&t_now);
    /* COUNTS_PER_USECOND = CPU_CLOCK / 2 / 1e6 */
    return (uint32_t)((t_now - g_t_start) /
           (XPAR_CPU_CORTEXA9_CORE_CLOCK_FREQ_HZ / 2 / 1000000ULL));
}

/* -- 초기화 함수들 -----------------------------------------------------------*/

/*
 * gpio_init()
 * XGpio 드라이버로 AXI GPIO 초기화.
 * CH1 = 전체 입력(버튼), CH2 = 전체 출력(LED)
 */
int gpio_init(void)
{
    int status = XGpio_Initialize(&gpio_inst, GPIO_DEV_ID);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] XGpio_Initialize 실패 (status=%d)\r\n", status);
        return ERR_GPIO_INIT;
    }
    XGpio_SetDataDirection(&gpio_inst, 1, 0xFFFFFFFFU);  /* CH1 전체 입력 */
    XGpio_SetDataDirection(&gpio_inst, 2, 0x00000000U);  /* CH2 전체 출력 */
    DBG("GPIO 초기화 완료 (DeviceID=0x%04X)", GPIO_DEV_ID);
    return ERR_OK;
}

/*
 * filter_init()
 * Video Filter 초기화: 비활성화 -> 임계값 설정 -> 패스스루 + 활성화.
 * 읽백 검증으로 AXI 연결 오류를 즉시 감지한다.
 */
int filter_init(uint8_t init_thresh)
{
    /* 1) 필터 비활성화 (글리치 방지) */
    Xil_Out32(FILTER_BASE + FILTER_CTRL, 0);
    usleep(10);

    /* 2) 임계값 설정 */
    Xil_Out32(FILTER_BASE + FILTER_THRESH, (uint32_t)init_thresh);

    /* 3) 패스스루 모드 + 활성화 */
    Xil_Out32(FILTER_BASE + FILTER_CTRL, FILTER_ENABLE | 0u);

    /* 4) 읽백 검증 — 쓴 값과 읽은 값이 다르면 AXI 또는 주소 문제 */
    uint32_t rb_ctrl   = Xil_In32(FILTER_BASE + FILTER_CTRL);
    uint32_t rb_thresh = Xil_In32(FILTER_BASE + FILTER_THRESH);

    DBG_REG("FILTER_CTRL",   FILTER_BASE + FILTER_CTRL);
    DBG_REG("FILTER_THRESH", FILTER_BASE + FILTER_THRESH);

    if ((rb_ctrl != (FILTER_ENABLE | 0u)) ||
        (rb_thresh != (uint32_t)init_thresh)) {
        xil_printf("[ERROR] Filter readback mismatch! "
                   "ctrl=0x%08X thresh=0x%08X\r\n",
                   rb_ctrl, rb_thresh);
        return ERR_FILTER_INIT;
    }
    xil_printf("[FILTER] 초기화 완료 (임계값=%u)\r\n", init_thresh);
    return ERR_OK;
}

/*
 * filter_wait_frame_active()
 * STATUS 레지스터의 frame_active 비트가 1이 될 때까지 폴링.
 * timeout_ms 이내에 신호가 없으면 ERR_TIMEOUT 반환.
 */
int filter_wait_frame_active(uint32_t timeout_ms)
{
    timer_start();
    while (!(Xil_In32(FILTER_BASE + FILTER_STATUS) & 0x1u)) {
        if (timer_elapsed_us() > timeout_ms * 1000u) {
            xil_printf("[ERROR] frame_active timeout (%u ms)\r\n", timeout_ms);
            return ERR_TIMEOUT;
        }
    }
    DBG("frame_active 확인 (%u us 소요)", timer_elapsed_us());
    return ERR_OK;
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    xil_printf("\r\n=== Vitis Project Template ===\r\n");
    xil_printf("CPU Clock: %u Hz\r\n",
               XPAR_CPU_CORTEXA9_CORE_CLOCK_FREQ_HZ);

    /* 초기화 — 오류 발생 시 즉시 중단 */
    timer_start();

    if (gpio_init() != ERR_OK) {
        xil_printf("[FATAL] GPIO 초기화 실패. 정지.\r\n");
        while (1);
    }

    if (filter_init(128) != ERR_OK) {
        xil_printf("[FATAL] Filter 초기화 실패.\r\n");
        xil_printf("[HINT] Vivado Address Editor에서 Filter 베이스 주소 확인: "
                   "현재 0x%08X\r\n", (uint32_t)FILTER_BASE);
        while (1);
    }

    xil_printf("[BOOT] 초기화 완료  소요 시간: %u us\r\n",
               timer_elapsed_us());

    /* frame_active 폴링 (최대 1초 대기) */
    if (filter_wait_frame_active(1000) != ERR_OK) {
        xil_printf("[WARN] 카메라 프레임이 들어오지 않습니다.\r\n");
    }

    /* 메인 루프: 버튼으로 필터 모드 전환 */
    uint32_t loop_cnt = 0u;
    const char *mode_names[] = {"PASS", "GRAY", "THRESH", "SOBEL"};

    while (1) {
        uint32_t btn = XGpio_DiscreteRead(&gpio_inst, 1) & 0xFu;

        if (btn) {
            uint32_t new_mode;
            if      (btn & 0x1u) new_mode = 0u;
            else if (btn & 0x2u) new_mode = 1u;
            else if (btn & 0x4u) new_mode = 2u;
            else                 new_mode = 3u;

            Xil_Out32(FILTER_BASE + FILTER_CTRL, FILTER_ENABLE | new_mode);
            XGpio_DiscreteWrite(&gpio_inst, 2, 1u << new_mode);

            xil_printf("[MODE] %s  (loop=%u)\r\n",
                       mode_names[new_mode], loop_cnt);
        }

        loop_cnt++;
        usleep(50000);   /* 50 ms */
    }

    return 0;
}
