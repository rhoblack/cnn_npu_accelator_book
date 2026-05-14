/*
 * tpg_hdmi_ctrl.c
 * Xilinx Video Test Pattern Generator + HDMI 출력 제어
 * 1권 Chapter 14 — HDMI 출력과 TMDS 구조
 *
 * 기능:
 *   - TPG 초기화 (해상도, 패턴 설정)
 *   - 버튼으로 패턴 순환 (Color Bars -> H_RAMP -> V_RAMP -> ... -> Color Bars)
 *   - BTN1: Color Bars로 즉시 리셋
 *   - UART로 Pixel Clock 및 TMDS 비트레이트 정보 출력
 *
 * 하드웨어 가정:
 *   - Xilinx Video TPG IP (PG103 v8.0): 베이스 주소 0x43C00000
 *   - AXI GPIO (버튼 4개 입력): 베이스 주소 0x41200000
 *   - rgb2dvi IP가 Block Design에서 TPG 출력에 연결됨
 *   - MMCM: PixelClk 74.25 MHz, SerialClk 371.25 MHz (720p 60fps 기준)
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 주의: TPG_BASE를 Vivado Address Editor에서 확인한 실제 값으로 수정 필요
 */

#include "xil_io.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "sleep.h"
#include <stdint.h>

/* -- TPG 레지스터 오프셋 (Xilinx TPG v8.0, PG103) ---------------------------*/
#define TPG_BASE              0x43C00000UL

#define TPG_OFF_CTRL          0x00   /* [7]=auto_restart, [0]=ap_start */
#define TPG_OFF_ACTIVE_SIZE   0x20   /* [28:16]=cols(width), [12:0]=rows(height) */
#define TPG_OFF_PATTERN_CTRL  0x28   /* [3:0]=pattern_select */

/* TPG 패턴 코드 (PG103 Table 2-8) */
#define TPG_PAT_PASSTHROUGH   0x00
#define TPG_PAT_H_RAMP        0x01
#define TPG_PAT_V_RAMP        0x02
#define TPG_PAT_TEMPORAL_RAMP 0x03
#define TPG_PAT_SOLID_RED     0x04
#define TPG_PAT_SOLID_GREEN   0x05
#define TPG_PAT_SOLID_BLUE    0x06
#define TPG_PAT_COLOR_BARS    0x08
#define TPG_PAT_ZONE_PLATE    0x09
#define TPG_PAT_CHECKER       0x0A

/* -- AXI GPIO (버튼 입력) 주소 -----------------------------------------------*/
#define GPIO_BASE   0x41200000UL
#define GPIO_DATA   0x00UL
#define GPIO_TRI    0x04UL

/* -- 내부 헬퍼 ---------------------------------------------------------------*/
#define TPG_WR(off, val)   Xil_Out32(TPG_BASE + (off), (val))
#define TPG_RD(off)        Xil_In32(TPG_BASE + (off))
#define GPIO_RD_BTN()      (Xil_In32(GPIO_BASE + GPIO_DATA) & 0xFu)

/* -- TPG 초기화 --------------------------------------------------------------*/
void tpg_init(uint16_t width, uint16_t height, uint8_t pattern)
{
    /* 1) 먼저 TPG 정지 */
    TPG_WR(TPG_OFF_CTRL, 0x00);

    /* 2) 해상도 설정: cols[28:16] = width, rows[12:0] = height */
    uint32_t size_val = ((uint32_t)width << 16) | (uint32_t)height;
    TPG_WR(TPG_OFF_ACTIVE_SIZE, size_val);

    /* 3) 패턴 선택 */
    TPG_WR(TPG_OFF_PATTERN_CTRL, (uint32_t)pattern);

    /* 4) auto_restart(bit7) + ap_start(bit0) = 0x81 -> 연속 출력 */
    TPG_WR(TPG_OFF_CTRL, 0x81u);

    xil_printf("[TPG] 초기화 완료 (%u x %u, 패턴=0x%02X)\r\n",
               width, height, pattern);
}

/* -- 패턴 전환 (TPG 실행 중에도 즉시 적용) -----------------------------------*/
void tpg_set_pattern(uint8_t pattern)
{
    TPG_WR(TPG_OFF_PATTERN_CTRL, (uint32_t)pattern);

    const char *names[] = {
        "PASSTHROUGH", "H_RAMP",  "V_RAMP",   "TEMPORAL",
        "SOLID_RED",   "SOLID_GREEN", "SOLID_BLUE", "?",
        "COLOR_BARS",  "ZONE_PLATE",  "CHECKER"
    };
    const char *pname = (pattern <= 0x0Au) ? names[pattern] : "UNKNOWN";
    xil_printf("[TPG] 패턴 변경 -> %s (0x%02X)\r\n", pname, pattern);
}

/* -- HDMI 비디오 타이밍 정보 출력 -------------------------------------------*/
void print_video_timing(uint16_t width, uint16_t height, uint8_t fps,
                        uint16_t h_total, uint16_t v_total)
{
    /* Pixel Clock (Hz) = H_total * V_total * fps */
    uint64_t pclk_hz = (uint64_t)h_total * v_total * fps;
    /* TMDS 비트레이트/채널 (Mbps) = Pixel Clock * 10 */
    uint64_t tmds_mbps = (pclk_hz * 10ULL) / 1000000ULL;

    xil_printf("[HDMI 타이밍] %u x %u @ %u fps\r\n", width, height, fps);
    xil_printf("  H_total = %u  V_total = %u\r\n", h_total, v_total);
    xil_printf("  Pixel Clock = %llu Hz (%llu.%02llu MHz)\r\n",
               pclk_hz,
               pclk_hz / 1000000ULL,
               (pclk_hz % 1000000ULL) / 10000ULL);
    xil_printf("  TMDS bit rate (채널당) = %llu Mbps\r\n", tmds_mbps);
    xil_printf("  SerialClk = %llu MHz (PixelClk x 5)\r\n",
               (pclk_hz * 5ULL) / 1000000ULL);
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    xil_printf("\r\n=== TPG + HDMI 출력 테스트 ===\r\n");

    /* GPIO 초기화: 버튼 전체를 입력으로 설정 */
    Xil_Out32(GPIO_BASE + GPIO_TRI, 0x0Fu);

    /* 720p 60fps 비디오 타이밍 정보 출력
     * CEA-861: H_total=1650, V_total=750 -> PixelClk=74.25 MHz */
    print_video_timing(1280, 720, 60, 1650, 750);

    /* TPG 초기화: 1280x720, Color Bars */
    tpg_init(1280, 720, TPG_PAT_COLOR_BARS);
    xil_printf("[INFO] HDMI 모니터에 Color Bars 패턴이 표시되어야 합니다.\r\n");
    xil_printf("[INFO] BTN0=다음 패턴, BTN1=Color Bars 리셋\r\n");

    /* 패턴 순환 목록 */
    const uint8_t pattern_list[] = {
        TPG_PAT_COLOR_BARS,
        TPG_PAT_H_RAMP,
        TPG_PAT_V_RAMP,
        TPG_PAT_CHECKER,
        TPG_PAT_SOLID_RED,
        TPG_PAT_SOLID_GREEN,
        TPG_PAT_SOLID_BLUE,
    };
    const int pattern_cnt = (int)(sizeof(pattern_list) / sizeof(pattern_list[0]));
    int pat_idx = 0;

    uint32_t btn_prev = 0u;

    while (1) {
        uint32_t btn     = GPIO_RD_BTN();
        uint32_t pressed = btn & ~btn_prev;
        btn_prev = btn;

        /* BTN0: 다음 패턴으로 순환 */
        if (pressed & 0x1u) {
            pat_idx = (pat_idx + 1) % pattern_cnt;
            tpg_set_pattern(pattern_list[pat_idx]);
        }

        /* BTN1: Color Bars로 즉시 리셋 */
        if (pressed & 0x2u) {
            pat_idx = 0;
            tpg_set_pattern(TPG_PAT_COLOR_BARS);
        }

        usleep(50000u);   /* 50 ms 루프 주기 */
    }

    return 0;
}
