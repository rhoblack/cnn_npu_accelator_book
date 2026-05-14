/*
 * vdma_ctrl.c
 * AXI VDMA Bare-metal 초기화 및 제어 함수
 * 1권 Chapter 28 -- PS에서 Bare-metal로 VDMA 제어하기
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: vdma_regs.h, vdma_ctrl.h, frame_buffer.h, xil_printf.h, xil_cache.h
 *
 * 초기화 순서 (MM2S / S2MM 공통):
 *   1. Soft Reset
 *   2. Circular Mode 설정
 *   3. Frame Buffer 주소 설정 (START_ADDR 레지스터)
 *   4. Stride 설정 (FRMDLY_STRIDE 레지스터)
 *   5. HSIZE 설정
 *   6. Run bit 설정 (VDMACR_RS | VDMACR_Circular_Park)
 *   7. VSIZE 설정 ← 전송 시작 트리거 (반드시 마지막)
 *   8. Halted 비트 해제 확인
 */

#include "vdma_regs.h"
#include "vdma_ctrl.h"
#include "frame_buffer.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include <stdbool.h>
#include <stdint.h>

/* ---------------------------------------------------------------
 * 내부 상수
 * --------------------------------------------------------------- */
#define VDMA_RESET_TIMEOUT_MS   100u   /* Reset 완료 대기 최대 시간 */
#define VDMA_HALT_TIMEOUT_MS    200u   /* Halted 해제 대기 최대 시간 */
#define LOOPS_PER_MS            200000u  /* 200MHz PS 기준 — 실측 후 조정 */

/* ---------------------------------------------------------------
 * vdma_reset_channel()  [내부 함수]
 * 지정된 채널을 소프트 리셋하고 완료까지 대기한다.
 *
 * 매개변수:
 *   base    — VDMA IP 기본 주소
 *   cr_off  — Control Register 오프셋 (MM2S=0x00, S2MM=0x30)
 *
 * 반환값: 0 = 성공, -1 = 타임아웃
 * --------------------------------------------------------------- */
static int vdma_reset_channel(uint32_t base, uint32_t cr_off)
{
    uint32_t timeout = 0u;
    const uint32_t max_loops = VDMA_RESET_TIMEOUT_MS * LOOPS_PER_MS;

    /* Reset bit 설정 */
    VDMA_REG_WRITE(base, cr_off, VDMACR_Reset);

    /* Reset bit가 자동으로 0이 될 때까지 대기 */
    while (timeout < max_loops) {
        uint32_t cr = VDMA_REG_READ(base, cr_off);
        if (!(cr & VDMACR_Reset)) {
            return 0;   /* 리셋 완료 */
        }
        timeout++;
    }

    xil_printf("[VDMA] ERROR: Reset 타임아웃 (CR offset 0x%02X)\r\n",
               (unsigned)cr_off);
    return -1;
}

/* ---------------------------------------------------------------
 * vdma_init_mm2s()  [내부 함수]
 * MM2S(DDR Read → AXI4-Stream 출력) 채널 초기화
 * --------------------------------------------------------------- */
static int vdma_init_mm2s(uint32_t base)
{
    uint32_t i;
    uint32_t timeout = 0u;
    const uint32_t max_loops = VDMA_HALT_TIMEOUT_MS * LOOPS_PER_MS;

    xil_printf("[VDMA] MM2S 초기화 시작...\r\n");

    /* Step 1. Soft Reset */
    if (vdma_reset_channel(base, MM2S_VDMACR) != 0) {
        return -1;
    }

    /* Step 2. Circular Mode 설정 (Run bit는 Step 6에서 설정) */
    VDMA_REG_WRITE(base, MM2S_VDMACR, VDMACR_Circular_Park);

    /* Step 3. Frame Buffer 주소 설정 */
    for (i = 0u; i < (uint32_t)FB_NUM_FRAMES; i++) {
        VDMA_REG_WRITE(base, MM2S_START_ADDR(i), FB_ADDRS[i]);
        xil_printf("[VDMA]   MM2S Frame%u Addr = 0x%08X\r\n",
                   (unsigned)i, (unsigned)FB_ADDRS[i]);
    }

    /* Step 4. Stride 설정 (Frame Delay=0, Stride=FB_STRIDE) */
    VDMA_REG_WRITE(base, MM2S_FRMDLY_STRIDE,
                   (0u << FRMDLY_SHIFT) | ((uint32_t)FB_STRIDE & STRIDE_MASK));

    /* Step 5. HSIZE 설정 (bytes/line = 픽셀 수 × bytes/pixel) */
    VDMA_REG_WRITE(base, MM2S_HSIZE, (uint32_t)FB_HSIZE);

    /* Step 6. Run bit 설정 */
    VDMA_REG_WRITE(base, MM2S_VDMACR, VDMACR_RS | VDMACR_Circular_Park);

    /* Step 7. VSIZE 설정 — 이 쓰기가 전송 트리거 (반드시 마지막) */
    VDMA_REG_WRITE(base, MM2S_VSIZE, (uint32_t)FB_VSIZE);

    /* Step 8. Halted 비트 해제 확인 */
    while (timeout < max_loops) {
        uint32_t sr = VDMA_REG_READ(base, MM2S_VDMASR);
        if (!(sr & VDMASR_Halted)) {
            xil_printf("[VDMA] MM2S 초기화 완료 (SR=0x%08X)\r\n",
                       (unsigned)sr);
            return 0;
        }
        if (sr & VDMASR_ERR_MASK) {
            xil_printf("[VDMA] MM2S 오류 감지 (SR=0x%08X)\r\n",
                       (unsigned)sr);
            return -1;
        }
        timeout++;
    }

    xil_printf("[VDMA] MM2S Halted 해제 타임아웃 (%u ms)\r\n",
               (unsigned)VDMA_HALT_TIMEOUT_MS);
    return -1;
}

/* ---------------------------------------------------------------
 * vdma_init_s2mm()  [내부 함수]
 * S2MM(AXI4-Stream 입력 → DDR Write) 채널 초기화
 * 구조는 MM2S와 동일하며 레지스터 오프셋만 다름
 * --------------------------------------------------------------- */
static int vdma_init_s2mm(uint32_t base)
{
    uint32_t i;
    uint32_t timeout = 0u;
    const uint32_t max_loops = VDMA_HALT_TIMEOUT_MS * LOOPS_PER_MS;

    xil_printf("[VDMA] S2MM 초기화 시작...\r\n");

    /* Step 1. Soft Reset */
    if (vdma_reset_channel(base, S2MM_VDMACR) != 0) {
        return -1;
    }

    /* Step 2. Circular Mode 설정 */
    VDMA_REG_WRITE(base, S2MM_VDMACR, VDMACR_Circular_Park);

    /* Step 3. Frame Buffer 주소 설정 */
    for (i = 0u; i < (uint32_t)FB_NUM_FRAMES; i++) {
        VDMA_REG_WRITE(base, S2MM_START_ADDR(i), FB_ADDRS[i]);
        xil_printf("[VDMA]   S2MM Frame%u Addr = 0x%08X\r\n",
                   (unsigned)i, (unsigned)FB_ADDRS[i]);
    }

    /* Step 4. Stride 설정 */
    VDMA_REG_WRITE(base, S2MM_FRMDLY_STRIDE,
                   (0u << FRMDLY_SHIFT) | ((uint32_t)FB_STRIDE & STRIDE_MASK));

    /* Step 5. HSIZE 설정 */
    VDMA_REG_WRITE(base, S2MM_HSIZE, (uint32_t)FB_HSIZE);

    /* Step 6. Run bit 설정 */
    VDMA_REG_WRITE(base, S2MM_VDMACR, VDMACR_RS | VDMACR_Circular_Park);

    /* Step 7. VSIZE 설정 — 전송 트리거 */
    VDMA_REG_WRITE(base, S2MM_VSIZE, (uint32_t)FB_VSIZE);

    /* Step 8. Halted 비트 해제 확인 */
    while (timeout < max_loops) {
        uint32_t sr = VDMA_REG_READ(base, S2MM_VDMASR);
        if (!(sr & VDMASR_Halted)) {
            xil_printf("[VDMA] S2MM 초기화 완료 (SR=0x%08X)\r\n",
                       (unsigned)sr);
            return 0;
        }
        if (sr & VDMASR_ERR_MASK) {
            xil_printf("[VDMA] S2MM 오류 감지 (SR=0x%08X)\r\n",
                       (unsigned)sr);
            return -1;
        }
        timeout++;
    }

    xil_printf("[VDMA] S2MM Halted 해제 타임아웃 (%u ms)\r\n",
               (unsigned)VDMA_HALT_TIMEOUT_MS);
    return -1;
}

/* ---------------------------------------------------------------
 * vdma_init()
 * MM2S와 S2MM 두 채널을 모두 초기화한다.
 * 초기화 전 Frame Buffer 영역 Cache Flush 포함.
 *
 * 매개변수: base — VDMA IP 기본 주소
 * 반환값:
 *    0 = 초기화 성공
 *   -1 = 오류 (Reset 타임아웃, Halted 미해제, 오류 감지)
 * --------------------------------------------------------------- */
int vdma_init(uint32_t base)
{
    int ret;

    xil_printf("\r\n[VDMA] ===== VDMA 초기화 시작 =====\r\n");
    xil_printf("[VDMA] Base=0x%08X, %ux%u, HSIZE=%u, STRIDE=%u, %u Frames\r\n",
               (unsigned)base,
               (unsigned)FB_WIDTH, (unsigned)FB_HEIGHT,
               (unsigned)FB_HSIZE, (unsigned)FB_STRIDE,
               (unsigned)FB_NUM_FRAMES);

    /* Frame Buffer 영역 Cache Flush
     * PS 초기화 코드가 해당 영역을 접근한 경우 캐시 데이터가 DDR에
     * 반영되지 않았을 수 있으므로 VDMA가 DDR을 읽기 전에 플러시한다. */
    xil_printf("[VDMA] Frame Buffer 캐시 플러시 중...\r\n");
    Xil_DCacheFlushRange((UINTPTR)FB_BASE_ADDR,
                         (u32)FB_NUM_FRAMES * (u32)FB_FRAME_OFFSET);

    /* MM2S 채널 초기화 */
    ret = vdma_init_mm2s(base);
    if (ret != 0) {
        xil_printf("[VDMA] ERROR: MM2S 초기화 실패\r\n");
        return -1;
    }

    /* S2MM 채널 초기화 */
    ret = vdma_init_s2mm(base);
    if (ret != 0) {
        xil_printf("[VDMA] ERROR: S2MM 초기화 실패\r\n");
        return -1;
    }

    xil_printf("[VDMA] ===== VDMA 초기화 완료 =====\r\n\r\n");
    return 0;
}

/* ---------------------------------------------------------------
 * vdma_stop()
 * MM2S와 S2MM 두 채널의 Run bit를 0으로 클리어한다.
 * 채널이 완전히 정지(Halted=1)될 때까지 대기하지 않는다.
 *
 * 매개변수: base — VDMA IP 기본 주소
 * --------------------------------------------------------------- */
void vdma_stop(uint32_t base)
{
    VDMA_REG_WRITE(base, MM2S_VDMACR, 0u);   /* Run = 0 */
    VDMA_REG_WRITE(base, S2MM_VDMACR, 0u);
    xil_printf("[VDMA] MM2S, S2MM 정지 명령 전송 (Run=0)\r\n");
}
