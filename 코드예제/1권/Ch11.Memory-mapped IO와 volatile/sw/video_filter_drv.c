/*
 * video_filter_drv.c
 * Video Filter AXI4-Lite 드라이버 구현 — MMIO 패턴 종합 예제
 * 1권 Chapter 11 — Memory-mapped I/O와 volatile
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: xil_io.h, xil_printf.h, xtime_l.h (Standalone BSP 기본 포함)
 */

#include "video_filter_drv.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xtime_l.h"

/* -- 내부 읽기/쓰기 래퍼 ----------------------------------------------------
 * Xil_Out32/In32는 내부적으로 volatile 접근 + 메모리 배리어를 수행한다.
 * 직접 포인터 방식도 동일하게 동작하지만, 래퍼를 사용하면 일관성이 유지된다.
 * ------------------------------------------------------------------------ */
static inline void vf_wr(uint32_t off, uint32_t val)
{
    Xil_Out32(VF_BASE_ADDR + off, val);
}

static inline uint32_t vf_rd(uint32_t off)
{
    return Xil_In32(VF_BASE_ADDR + off);
}

/* -- 공개 API 구현 -----------------------------------------------------------*/

/*
 * vf_init()
 * 필터 초기화: 비활성화 → 임계값 설정 → 패스스루 + 활성화 → 읽백 검증
 * Returns 0 on success, -1 on readback mismatch.
 */
int vf_init(uint8_t init_thresh)
{
    /* 1) 필터 비활성화 (글리치 방지) */
    vf_wr(VF_CTRL_OFF, 0);

    /* 2) 임계값 설정 */
    vf_wr(VF_THRESH_OFF, (uint32_t)init_thresh);

    /* 3) 패스스루 모드 + 활성화 */
    vf_wr(VF_CTRL_OFF, VF_ENABLE_BIT | VF_MODE_PASS);

    /* 4) 읽백 검증: 쓴 값이 실제로 반영됐는지 확인 */
    uint32_t ctrl_rb   = vf_rd(VF_CTRL_OFF);
    uint32_t thresh_rb = vf_rd(VF_THRESH_OFF);
    uint32_t expected  = VF_ENABLE_BIT | VF_MODE_PASS;

    if (ctrl_rb != expected || thresh_rb != (uint32_t)init_thresh) {
        xil_printf("[VF] 초기화 실패: ctrl=0x%08X(기대 0x%08X) "
                   "thresh=0x%08X(기대 0x%08X)\r\n",
                   ctrl_rb, expected, thresh_rb, (uint32_t)init_thresh);
        return -1;
    }

    xil_printf("[VF] 초기화 완료 (thresh=%u)\r\n", init_thresh);
    return 0;
}

/*
 * vf_enable()
 * RMW: ENABLE 비트만 세트, MODE 비트는 기존 값 보존
 */
void vf_enable(void)
{
    uint32_t ctrl = vf_rd(VF_CTRL_OFF);
    ctrl |= VF_ENABLE_BIT;
    vf_wr(VF_CTRL_OFF, ctrl);
}

/*
 * vf_disable()
 * RMW: ENABLE 비트만 클리어, MODE 비트는 기존 값 보존
 */
void vf_disable(void)
{
    uint32_t ctrl = vf_rd(VF_CTRL_OFF);
    ctrl &= ~VF_ENABLE_BIT;
    vf_wr(VF_CTRL_OFF, ctrl);
}

/*
 * vf_set_mode()
 * RMW: MODE 비트[1:0]만 변경, ENABLE 비트는 기존 값 보존
 */
void vf_set_mode(vf_mode_t mode)
{
    uint32_t ctrl = vf_rd(VF_CTRL_OFF);
    ctrl &= ~VF_MODE_MASK;                                  /* MODE 비트 클리어 */
    ctrl |= ((uint32_t)mode << VF_MODE_SHIFT) & VF_MODE_MASK; /* 새 모드 설정 */
    vf_wr(VF_CTRL_OFF, ctrl);

    const char *names[] = {"PASS", "GRAY", "THRESH", "SOBEL"};
    xil_printf("[VF] 모드 -> %s  ctrl=0x%08X\r\n",
               names[mode & 0x3u], vf_rd(VF_CTRL_OFF));
}

/*
 * vf_set_threshold()
 * 임계값 설정 (이진화 모드에서 사용). 단순 쓰기 (RMW 불필요).
 */
void vf_set_threshold(uint8_t thresh)
{
    vf_wr(VF_THRESH_OFF, (uint32_t)thresh);
}

/*
 * vf_wait_frame_active()
 * STATUS 레지스터의 frame_active 비트(bit 0)가 1이 될 때까지 폴링.
 * XTime 기반 타임아웃으로 무한 대기를 방지한다.
 * Returns 0 on success, -1 on timeout.
 */
int vf_wait_frame_active(uint32_t timeout_ms)
{
    XTime t_start, t_now;
    XTime_GetTime(&t_start);

    /* volatile 접근 보장: Xil_In32는 내부적으로 volatile 접근 수행 */
    while (!(vf_rd(VF_STATUS_OFF) & VF_FRAME_ACTIVE)) {
        XTime_GetTime(&t_now);
        uint64_t elapsed_ms = (t_now - t_start) * 1000ULL / COUNTS_PER_SECOND;
        if (elapsed_ms >= (uint64_t)timeout_ms) {
            xil_printf("[VF] frame_active 타임아웃 (%u ms)\r\n", timeout_ms);
            return -1;
        }
    }
    return 0;
}

/*
 * vf_print_status()
 * CTRL, THRESH, STATUS 레지스터를 읽어 현재 상태를 UART로 출력한다.
 * 디버깅 목적으로 사용한다.
 */
void vf_print_status(void)
{
    uint32_t ctrl   = vf_rd(VF_CTRL_OFF);
    uint32_t thresh = vf_rd(VF_THRESH_OFF);
    uint32_t status = vf_rd(VF_STATUS_OFF);
    const char *mode_names[] = {"PASS", "GRAY", "THRESH", "SOBEL"};

    xil_printf("[VF STATUS]\r\n");
    xil_printf("  CTRL   = 0x%08X  enable=%u  mode=%s\r\n",
               ctrl,
               GET_BITS(ctrl, 4, 4),
               mode_names[GET_BITS(ctrl, 0, 1)]);
    xil_printf("  THRESH = %u\r\n", thresh & 0xFFu);
    xil_printf("  STATUS = 0x%08X  frame_active=%u  sobel_ovf=%u\r\n",
               status,
               GET_BITS(status, 0, 0),
               GET_BITS(status, 1, 1));
}
