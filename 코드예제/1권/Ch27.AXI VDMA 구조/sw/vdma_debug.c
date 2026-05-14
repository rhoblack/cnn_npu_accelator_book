/*
 * vdma_debug.c
 * VDMA 상태 레지스터 UART 덤프 유틸리티
 * 1권 Chapter 27 -- AXI VDMA 구조
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: vdma_regs.h, xil_printf.h
 *
 * 사용 예:
 *   vdma_dump_status(VDMA_BASE_ADDR);        // 상태 전체 덤프
 *   vdma_wait_halted_clear(VDMA_BASE_ADDR,   // Halted 해제 대기
 *                          MM2S_VDMASR, 100);
 */

#include "vdma_regs.h"
#include "xil_printf.h"
#include <stdbool.h>
#include <stdint.h>

/* ---------------------------------------------------------------
 * 내부 헬퍼: 단일 VDMASR 값 분석 출력
 * --------------------------------------------------------------- */
static void vdma_print_sr(uint32_t sr, const char *ch_name)
{
    xil_printf("[VDMA] %s SR = 0x%08X\r\n", ch_name, (unsigned)sr);
    xil_printf("  Halted      : %s\r\n",
               (sr & VDMASR_Halted)     ? "YES !!!" : "no");
    xil_printf("  Idle        : %s\r\n",
               (sr & VDMASR_Idle)       ? "yes (완료)" : "no (실행 중)");
    xil_printf("  VDMAIntErr  : %s\r\n",
               (sr & VDMASR_VDMAIntErr) ? "ERROR! (Stride 설정 확인)" : "ok");
    xil_printf("  VDMASlvErr  : %s\r\n",
               (sr & VDMASR_VDMASlvErr) ? "ERROR! (AXI Slave)" : "ok");
    xil_printf("  VDMADecErr  : %s\r\n",
               (sr & VDMASR_VDMADecErr) ? "ERROR! (주소 범위 확인)" : "ok");
    xil_printf("  SOFEarlyErr : %s\r\n",
               (sr & VDMASR_SOFEarlyErr)? "WARN! (SOF 너무 일찍)" : "ok");
    xil_printf("  EOLEarlyErr : %s\r\n",
               (sr & VDMASR_EOLEarlyErr)? "WARN! (EOL 너무 일찍)" : "ok");
    xil_printf("  ErrIntr     : %s\r\n",
               (sr & VDMASR_ErrIntr)    ? "asserted" : "clear");

    /* 오류 종합 판정 */
    if (sr & VDMASR_ERR_MASK) {
        xil_printf("  [!] 오류 감지 — VDMA Reset 후 재초기화 필요\r\n");
    } else if (!(sr & VDMASR_Halted)) {
        xil_printf("  [OK] 채널 정상 동작 중\r\n");
    } else {
        xil_printf("  [--] 채널 정지 상태 (Run bit 미설정)\r\n");
    }
}

/* ---------------------------------------------------------------
 * vdma_dump_status()
 * MM2S와 S2MM 두 채널의 상태 레지스터 및 Frame 주소를 UART 출력
 *
 * 매개변수: vdma_base — VDMA IP 기본 주소
 * --------------------------------------------------------------- */
void vdma_dump_status(uint32_t vdma_base)
{
    uint32_t mm2s_cr, mm2s_sr;
    uint32_t s2mm_cr, s2mm_sr;
    uint32_t mm2s_hsize, mm2s_vsize, mm2s_stride;
    uint32_t s2mm_hsize, s2mm_vsize, s2mm_stride;

    xil_printf("\r\n[VDMA] ===== VDMA 상태 덤프 (BASE=0x%08X) =====\r\n",
               (unsigned)vdma_base);

    /* ---- MM2S 채널 ---- */
    mm2s_cr     = VDMA_REG_READ(vdma_base, MM2S_VDMACR);
    mm2s_sr     = VDMA_REG_READ(vdma_base, MM2S_VDMASR);
    mm2s_hsize  = VDMA_REG_READ(vdma_base, MM2S_HSIZE);
    mm2s_vsize  = VDMA_REG_READ(vdma_base, MM2S_VSIZE);
    mm2s_stride = VDMA_REG_READ(vdma_base, MM2S_FRMDLY_STRIDE) & STRIDE_MASK;

    xil_printf("[VDMA] MM2S CR = 0x%08X  Run=%u  CircMode=%u\r\n",
               (unsigned)mm2s_cr,
               (mm2s_cr & VDMACR_RS)             ? 1u : 0u,
               (mm2s_cr & VDMACR_Circular_Park)  ? 1u : 0u);
    xil_printf("[VDMA] MM2S HSIZE=%u  VSIZE=%u  Stride=%u\r\n",
               (unsigned)mm2s_hsize, (unsigned)mm2s_vsize, (unsigned)mm2s_stride);

    /* Frame 주소 출력 (최대 3개) */
    for (int i = 0; i < 3; i++) {
        xil_printf("[VDMA] MM2S Frame%d Addr = 0x%08X\r\n",
                   i, (unsigned)VDMA_REG_READ(vdma_base, MM2S_START_ADDR(i)));
    }
    vdma_print_sr(mm2s_sr, "MM2S");

    xil_printf("[VDMA] ---\r\n");

    /* ---- S2MM 채널 ---- */
    s2mm_cr     = VDMA_REG_READ(vdma_base, S2MM_VDMACR);
    s2mm_sr     = VDMA_REG_READ(vdma_base, S2MM_VDMASR);
    s2mm_hsize  = VDMA_REG_READ(vdma_base, S2MM_HSIZE);
    s2mm_vsize  = VDMA_REG_READ(vdma_base, S2MM_VSIZE);
    s2mm_stride = VDMA_REG_READ(vdma_base, S2MM_FRMDLY_STRIDE) & STRIDE_MASK;

    xil_printf("[VDMA] S2MM CR = 0x%08X  Run=%u  CircMode=%u\r\n",
               (unsigned)s2mm_cr,
               (s2mm_cr & VDMACR_RS)             ? 1u : 0u,
               (s2mm_cr & VDMACR_Circular_Park)  ? 1u : 0u);
    xil_printf("[VDMA] S2MM HSIZE=%u  VSIZE=%u  Stride=%u\r\n",
               (unsigned)s2mm_hsize, (unsigned)s2mm_vsize, (unsigned)s2mm_stride);

    for (int i = 0; i < 3; i++) {
        xil_printf("[VDMA] S2MM Frame%d Addr = 0x%08X\r\n",
                   i, (unsigned)VDMA_REG_READ(vdma_base, S2MM_START_ADDR(i)));
    }
    vdma_print_sr(s2mm_sr, "S2MM");

    xil_printf("[VDMA] ==========================================\r\n\r\n");
}

/* ---------------------------------------------------------------
 * vdma_wait_halted_clear()
 * Halted 비트가 0이 될 때까지 최대 timeout_ms 밀리초 대기
 *
 * 매개변수:
 *   vdma_base   — VDMA IP 기본 주소
 *   sr_offset   — 확인할 Status Register 오프셋 (MM2S_VDMASR 또는 S2MM_VDMASR)
 *   timeout_ms  — 최대 대기 시간 (밀리초)
 *
 * 반환값:
 *    0 = 성공 (Halted 해제)
 *   -1 = 타임아웃 또는 오류 감지
 * --------------------------------------------------------------- */
int vdma_wait_halted_clear(uint32_t vdma_base, uint32_t sr_offset,
                           uint32_t timeout_ms)
{
    /* 1ms 루프 근사 (200MHz PS 기준, 보드 실측 후 조정) */
    const uint32_t loops_per_ms = 200000u;
    uint32_t total_loops = timeout_ms * loops_per_ms;

    for (uint32_t i = 0u; i < total_loops; i++) {
        uint32_t sr = VDMA_REG_READ(vdma_base, sr_offset);

        if (!(sr & VDMASR_Halted)) {
            return 0;   /* Halted 해제 확인 */
        }

        /* 오류 비트 감지 시 즉시 실패 */
        if (sr & VDMASR_ERR_MASK) {
            xil_printf("[VDMA] ERROR 감지 (SR=0x%08X, offset=0x%02X)\r\n",
                       (unsigned)sr, (unsigned)sr_offset);
            return -1;
        }
    }

    xil_printf("[VDMA] 타임아웃: Halted 비트가 %u ms 내에 해제되지 않음\r\n",
               (unsigned)timeout_ms);
    return -1;
}

/* ---------------------------------------------------------------
 * vdma_soft_reset()
 * SW Reset을 수행하고 완료를 대기한다.
 * Reset 비트는 완료 후 자동으로 클리어된다.
 *
 * 매개변수:
 *   vdma_base — VDMA IP 기본 주소
 *   channel   — 0 = MM2S, 1 = S2MM
 *
 * 반환값:
 *    0 = Reset 완료
 *   -1 = 타임아웃
 * --------------------------------------------------------------- */
int vdma_soft_reset(uint32_t vdma_base, int channel)
{
    uint32_t cr_offset = (channel == 0) ? MM2S_VDMACR : S2MM_VDMACR;
    uint32_t sr_offset = (channel == 0) ? MM2S_VDMASR : S2MM_VDMASR;
    const uint32_t RESET_TIMEOUT = 10000u;

    /* Reset 비트 Set */
    VDMA_REG_WRITE(vdma_base, cr_offset, VDMACR_Reset);

    /* Reset 완료 대기 (Reset 비트가 자동 클리어될 때까지) */
    for (uint32_t i = 0u; i < RESET_TIMEOUT; i++) {
        uint32_t cr = VDMA_REG_READ(vdma_base, cr_offset);
        if (!(cr & VDMACR_Reset)) {
            xil_printf("[VDMA] %s Reset 완료\r\n",
                       (channel == 0) ? "MM2S" : "S2MM");
            return 0;
        }
        (void)sr_offset;   /* 미사용 경고 방지 */
    }

    xil_printf("[VDMA] %s Reset 타임아웃!\r\n",
               (channel == 0) ? "MM2S" : "S2MM");
    return -1;
}
