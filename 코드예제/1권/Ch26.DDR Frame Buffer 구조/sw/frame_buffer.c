/*
 * frame_buffer.c
 * Frame Buffer 초기화 및 유효성 검사 유틸리티
 * 1권 Chapter 26 -- DDR Frame Buffer 구조
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: frame_buffer.h, xil_printf.h
 *
 * 사용 예:
 *   int rc = fb_init_check();
 *   if (rc != 0) { // 에러 처리: 루프 또는 assert }
 */

#include "frame_buffer.h"
#include "xil_printf.h"
#include <stdbool.h>
#include <stdint.h>

/* ---------------------------------------------------------------
 * fb_check_addr_valid()
 * 주어진 Frame Buffer 시작 주소의 유효성을 검사한다.
 *
 * 검사 항목:
 *   1. 주소가 DDR 물리 주소 범위 내에 있는지
 *   2. 프레임 전체(시작~끝)가 DDR 범위를 벗어나지 않는지
 *   3. AXI 버스 정렬 (16 bytes) 충족 여부 (경고)
 *   4. 권장 1MB 정렬 여부 (정보)
 *
 * 매개변수:
 *   addr  : 검사할 Frame Buffer 시작 주소
 *   label : UART 출력에 표시할 식별 문자열 ("Frame0" 등)
 *
 * 반환값:
 *   true  = 유효 (DDR 범위 내, 오버플로 없음)
 *   false = 오류 (DDR 범위 밖 또는 프레임 끝이 초과)
 * --------------------------------------------------------------- */
bool fb_check_addr_valid(uint32_t addr, const char *label)
{
    bool ok = true;

    /* ---- 1. DDR 범위 확인 ---- */
    if (addr < DDR_BASE_ADDR || addr > DDR_END_ADDR) {
        xil_printf("[FB] ERROR: %s 주소 0x%08X가 DDR 범위(0x%08X~0x%08X) 밖\r\n",
                   label, (unsigned)addr,
                   (unsigned)DDR_BASE_ADDR, (unsigned)DDR_END_ADDR);
        ok = false;
    }

    /* ---- 2. 프레임 끝 주소 DDR 범위 확인 ----
     * 64-bit 연산: 32-bit addr + FB_FRAME_BYTES가 0x3FFF_FFFF 초과 가능 */
    {
        uint64_t frame_end = (uint64_t)addr + (uint64_t)FB_FRAME_BYTES - 1ULL;
        if (frame_end > (uint64_t)DDR_END_ADDR) {
            xil_printf("[FB] ERROR: %s 프레임 끝 주소 0x%09llX가 DDR 밖\r\n",
                       label, (unsigned long long)frame_end);
            ok = false;
        }
    }

    /* ---- 3. AXI 정렬 확인 (경고, 에러 아님) ---- */
    if (addr % (uint32_t)AXI_BUS_ALIGN != 0UL) {
        xil_printf("[FB] WARN : %s 주소 0x%08X가 %u-byte 정렬 미충족\r\n",
                   label, (unsigned)addr, (unsigned)AXI_BUS_ALIGN);
    }

    /* ---- 4. 1MB 정렬 정보 ---- */
    if (addr % 0x00100000UL != 0UL) {
        xil_printf("[FB] INFO : %s 0x%08X — 1MB(0x100000) 정렬 권장\r\n",
                   label, (unsigned)addr);
    }

    /* ---- 최종 출력 ---- */
    if (ok) {
        xil_printf("[FB] OK   : %-8s 0x%08X  (%.2f MB / frame)\r\n",
                   label,
                   (unsigned)addr,
                   (float)FB_FRAME_BYTES / (1024.0f * 1024.0f));
    }

    return ok;
}

/* ---------------------------------------------------------------
 * fb_init_check()
 * 정의된 모든 Frame Buffer 주소를 한꺼번에 검사한다.
 * VDMA 초기화 전에 반드시 호출하여 잘못된 주소를 조기에 탐지한다.
 *
 * 반환값:
 *    0 = 모든 주소 유효
 *   -1 = 하나 이상 오류 발견
 * --------------------------------------------------------------- */
int fb_init_check(void)
{
    /* 레이블 배열 (FB_NUM_FRAMES 개수에 맞게 유지) */
    static const char * const labels[3] = { "Frame0", "Frame1", "Frame2" };
    int result = 0;

    xil_printf("[FB] === Frame Buffer 주소 유효성 검사 ===\r\n");
    xil_printf("[FB] 해상도 : %u x %u pixels\r\n",
               (unsigned)FB_WIDTH, (unsigned)FB_HEIGHT);
    xil_printf("[FB] 포맷   : %u bytes/pixel  HSIZE=%u  VSIZE=%u  Stride=%u\r\n",
               (unsigned)FB_BYTES_PER_PIXEL,
               (unsigned)FB_HSIZE,
               (unsigned)FB_VSIZE,
               (unsigned)FB_STRIDE);
    xil_printf("[FB] Frame  : %u bytes (%.2f MB)\r\n",
               (unsigned)FB_FRAME_BYTES,
               (float)FB_FRAME_BYTES / (1024.0f * 1024.0f));
    xil_printf("[FB] Buffers: %u (Double=%s, Triple=%s)\r\n",
               (unsigned)FB_NUM_FRAMES,
               (FB_NUM_FRAMES >= 2) ? "YES" : "NO",
               (FB_NUM_FRAMES >= 3) ? "YES" : "NO");
    xil_printf("[FB] ---\r\n");

    for (uint32_t i = 0U; i < FB_NUM_FRAMES && i < 3U; i++) {
        if (!fb_check_addr_valid(FB_ADDRS[i], labels[i])) {
            result = -1;
        }
    }

    xil_printf("[FB] ---\r\n");
    if (result == 0) {
        xil_printf("[FB] 결과   : 모든 Frame Buffer 주소 유효. VDMA 초기화 진행.\r\n");
    } else {
        xil_printf("[FB] 결과   : 주소 오류 발견! VDMA 초기화를 중단하십시오.\r\n");
    }
    xil_printf("[FB] ========================================\r\n");

    return result;
}
