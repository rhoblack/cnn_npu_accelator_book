/*
 * ps_pl_axi_access.c
 * Zynq Bare-metal: PS에서 PL AXI4-Lite 레지스터 읽기/쓰기 예제
 * 1권 Chapter 7 — Zynq Processing System 이해
 *
 * 가정:
 *   - PL에 video_filter_top 모듈이 있고 AXI4-Lite 베이스 주소는 0x43C00000
 *   - 레지스터 맵:
 *       0x43C00000  CTRL    [2]=ENABLE, [1:0]=MODE
 *       0x43C00004  THRESH  [7:0]=임계값
 *       0x43C00008  STATUS  [0]=frame_active, [1]=sobel_overflow (읽기 전용)
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 주의: FILTER_BASEADDR는 Vivado Address Editor에서 확인한 실제 값으로 수정 필요
 */

#include "xil_io.h"        /* Xil_Out32, Xil_In32 */
#include "xil_printf.h"    /* xil_printf */
#include "sleep.h"         /* usleep, sleep */
#include "xil_types.h"     /* u8, u16, u32 */

/* AXI4-Lite 베이스 주소 — Vivado Address Editor에서 확인한 값 */
#define FILTER_BASEADDR   0x43C00000UL

/* 레지스터 오프셋 */
#define REG_CTRL          0x00
#define REG_THRESH        0x04
#define REG_STATUS        0x08

/* CTRL 비트 필드 */
#define CTRL_ENABLE       (1u << 2)
#define CTRL_MODE_PASS    0u
#define CTRL_MODE_GRAY    1u
#define CTRL_MODE_THRESH  2u
#define CTRL_MODE_SOBEL   3u

/* 편의 매크로: 베이스 + 오프셋 주소 계산 */
#define FILTER_REG(ofs)   (FILTER_BASEADDR + (ofs))

/* -----------------------------------------------------------------------
 * 방법 1: Xil_Out32 / Xil_In32 사용 (권장)
 * Xil_Out32(addr, value) — 32비트 쓰기 (write barrier 포함)
 * Xil_In32(addr)         — 32비트 읽기
 * ----------------------------------------------------------------------- */
void filter_set_mode_xil(u32 mode, u8 thresh)
{
    u32 ctrl_val;

    /* 1) 필터 비활성화 후 모드 변경 (글리치 방지) */
    Xil_Out32(FILTER_REG(REG_CTRL), 0);
    usleep(10);  /* 10 µs 대기: PL 파이프라인 플러시 */

    /* 2) 임계값 레지스터 설정 */
    Xil_Out32(FILTER_REG(REG_THRESH), (u32)thresh);

    /* 3) CTRL 레지스터: ENABLE | MODE 동시에 쓰기 */
    ctrl_val = CTRL_ENABLE | (mode & 0x3u);
    Xil_Out32(FILTER_REG(REG_CTRL), ctrl_val);

    xil_printf("[filter] mode=%u, thresh=%u, ctrl_reg=0x%08X\r\n",
               mode, thresh, ctrl_val);
}

/* -----------------------------------------------------------------------
 * 방법 2: 직접 포인터 캐스팅 (Memory-mapped I/O 원리 이해용)
 * volatile 키워드: 컴파일러가 레지스터 접근을 최적화하지 못하게 함
 * ----------------------------------------------------------------------- */
void filter_set_mode_ptr(u32 mode, u8 thresh)
{
    volatile u32 *p_ctrl   = (volatile u32 *)FILTER_REG(REG_CTRL);
    volatile u32 *p_thresh = (volatile u32 *)FILTER_REG(REG_THRESH);

    /* 포인터 역참조로 레지스터 직접 쓰기 */
    *p_ctrl   = 0;                          /* 먼저 비활성화 */
    *p_thresh = (u32)thresh;
    *p_ctrl   = CTRL_ENABLE | (mode & 0x3u);
}

/* 상태 레지스터 읽기 */
u32 filter_read_status(void)
{
    u32 status = Xil_In32(FILTER_REG(REG_STATUS));
    xil_printf("[filter] STATUS=0x%08X  frame_active=%u  sobel_ovf=%u\r\n",
               status,
               (status >> 0) & 1u,
               (status >> 1) & 1u);
    return status;
}

/* -----------------------------------------------------------------------
 * main: 4가지 모드를 순서대로 테스트
 * ----------------------------------------------------------------------- */
int main(void)
{
    xil_printf("=== PS-PL AXI4-Lite Register Access Demo ===\r\n");

    /* 패스스루 모드 — 원본 영상 출력 */
    filter_set_mode_xil(CTRL_MODE_PASS, 0);
    filter_read_status();
    sleep(2);

    /* 그레이스케일 모드 */
    filter_set_mode_xil(CTRL_MODE_GRAY, 0);
    filter_read_status();
    sleep(2);

    /* 이진화(Threshold) 모드, 임계값 128 */
    filter_set_mode_xil(CTRL_MODE_THRESH, 128);
    filter_read_status();
    sleep(2);

    /* Sobel 엣지 검출 모드 */
    filter_set_mode_xil(CTRL_MODE_SOBEL, 0);
    filter_read_status();

    xil_printf("=== Demo Done ===\r\n");
    return 0;
}
