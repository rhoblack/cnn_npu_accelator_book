/*
 * main.c
 * 1권 Part 6 최종 실습 -- VDMA 기반 Pcam to HDMI
 * 1권 Chapter 28 -- PS에서 Bare-metal로 VDMA 제어하기
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성:
 *   frame_buffer.h / frame_buffer.c  (Ch26)
 *   vdma_regs.h                      (Ch27)
 *   vdma_debug.h / vdma_debug.c      (Ch27)
 *   vdma_ctrl.h  / vdma_ctrl.c       (이 챕터)
 *   platform.h (BSP 자동 생성)
 *
 * 시스템 구성:
 *   Pcam 5C → MIPI CSI-2 RX → VDMA S2MM → DDR Triple Frame Buffer
 *                                    ↑↓
 *                             VDMA MM2S → HDMI TX → HDMI Monitor
 *
 * UART 설정: 115200 baud, 8N1
 */

#include "platform.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "frame_buffer.h"
#include "vdma_regs.h"
#include "vdma_ctrl.h"
#include "vdma_debug.h"

/* ---------------------------------------------------------------
 * 시스템 상수
 * --------------------------------------------------------------- */
/* VDMA IP 기본 주소 (Vivado Address Editor에서 확인 후 일치 여부 검증)
 * BSP 자동 생성 시: XPAR_AXI_VDMA_0_BASEADDR (xparameters.h)
 * 수동 설정 시 vdma_regs.h의 VDMA_BASE_ADDR를 수정한다. */
#define VDMA_BASE   VDMA_BASE_ADDR

/* ---------------------------------------------------------------
 * 간단한 바쁨 대기 (Busy-Wait)
 * 정밀 타이밍 불필요 — 표시 목적 대기에만 사용할 것
 * 200MHz PS 기준, 보드 실측 후 LOOPS_PER_MS 조정
 * --------------------------------------------------------------- */
static void busy_wait_ms(uint32_t ms)
{
    volatile uint32_t cnt;
    for (cnt = 0u; cnt < ms * 200000u; cnt++) {
        /* intentionally empty */
    }
}

/* ---------------------------------------------------------------
 * main()
 * 전체 초기화 → 메인 루프(상태 1초 주기 출력) → 오류 시 정지
 * --------------------------------------------------------------- */
int main(void)
{
    int ret;

    init_platform();

    xil_printf("\r\n");
    xil_printf("======================================\r\n");
    xil_printf("  1권 Part 6: VDMA Frame Buffer 실습  \r\n");
    xil_printf("======================================\r\n\r\n");

    /* ---- 1. Frame Buffer 주소 유효성 검사 ---- */
    ret = fb_init_check();
    if (ret != 0) {
        xil_printf("[MAIN] Frame Buffer 주소 오류 -- 중단\r\n");
        goto error_exit;
    }

    /* ---- 2. VDMA 초기화 전 상태 확인 ---- */
    xil_printf("[MAIN] 초기화 전 VDMA 상태:\r\n");
    vdma_dump_status(VDMA_BASE);

    /* ---- 3. VDMA 초기화 ---- */
    ret = vdma_init(VDMA_BASE);
    if (ret != 0) {
        xil_printf("[MAIN] VDMA 초기화 실패 -- 중단\r\n");
        goto error_exit;
    }

    /* ---- 4. VDMA 초기화 후 상태 확인 ---- */
    xil_printf("[MAIN] 초기화 후 VDMA 상태:\r\n");
    vdma_dump_status(VDMA_BASE);

    /* ---- 5. 메인 루프 ---- */
    xil_printf("[MAIN] VDMA 동작 중 -- HDMI 모니터를 확인하세요\r\n");
    xil_printf("[MAIN] (1초마다 상태 출력)\r\n\r\n");

    while (1) {
        uint32_t mm2s_sr, s2mm_sr;

        /* 1초 대기 */
        busy_wait_ms(1000u);

        /* 간단 상태 폴링 */
        mm2s_sr = VDMA_REG_READ(VDMA_BASE, MM2S_VDMASR);
        s2mm_sr = VDMA_REG_READ(VDMA_BASE, S2MM_VDMASR);

        xil_printf("[STATUS] MM2S SR=0x%08X (%s)  S2MM SR=0x%08X (%s)\r\n",
                   (unsigned)mm2s_sr,
                   (mm2s_sr & VDMASR_Halted) ? "HALTED!" : "running",
                   (unsigned)s2mm_sr,
                   (s2mm_sr & VDMASR_Halted) ? "HALTED!" : "running");

        /* 오류 감지 시 상세 덤프 후 루프 탈출 */
        if ((mm2s_sr & VDMASR_ERR_MASK) || (s2mm_sr & VDMASR_ERR_MASK)) {
            xil_printf("[MAIN] 오류 감지! 상세 상태:\r\n");
            vdma_dump_status(VDMA_BASE);
            break;
        }
    }

    /* ---- 6. 정지 ---- */
    xil_printf("[MAIN] VDMA 정지 중...\r\n");
    vdma_stop(VDMA_BASE);

    /* 정지 후 Frame Buffer 캐시 무효화
     * VDMA가 DDR에 기록한 데이터를 PS가 읽으려면 캐시를 무효화해야 한다. */
    Xil_DCacheInvalidateRange((UINTPTR)FB_BASE_ADDR,
                              (u32)FB_NUM_FRAMES * (u32)FB_FRAME_OFFSET);
    xil_printf("[MAIN] Frame Buffer 캐시 무효화 완료\r\n");

error_exit:
    cleanup_platform();
    return 0;
}
