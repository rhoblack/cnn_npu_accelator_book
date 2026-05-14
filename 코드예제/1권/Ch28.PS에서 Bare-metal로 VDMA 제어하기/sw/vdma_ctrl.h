/*
 * vdma_ctrl.h
 * VDMA 초기화 및 제어 함수 선언
 * 1권 Chapter 28 -- PS에서 Bare-metal로 VDMA 제어하기
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: vdma_regs.h, frame_buffer.h (간접 의존)
 *
 * 사용 예:
 *   #include "vdma_ctrl.h"
 *   int rc = vdma_init(VDMA_BASE_ADDR);
 *   if (rc != 0) { // 오류 처리 }
 *   ...
 *   vdma_stop(VDMA_BASE_ADDR);
 */

#ifndef VDMA_CTRL_H
#define VDMA_CTRL_H

#include <stdint.h>

/*
 * vdma_init()
 * MM2S와 S2MM 두 채널을 모두 초기화한다.
 * 초기화 순서: Reset → CircularMode → FrameAddr → Stride → HSIZE → Run → VSIZE
 * Frame Buffer Cache Flush 포함 (xil_cache.h 필요).
 *
 * 매개변수: base — VDMA IP 기본 주소 (XPAR_AXI_VDMA_0_BASEADDR)
 * 반환값:
 *    0 = 초기화 성공
 *   -1 = Reset 타임아웃 또는 Halted 해제 실패
 */
int  vdma_init(uint32_t base);

/*
 * vdma_stop()
 * MM2S와 S2MM 두 채널의 Run bit를 0으로 클리어하여 VDMA를 정지한다.
 * 정지 후 VDMA SR의 Halted bit가 1이 될 때까지 대기하지 않으므로,
 * 즉각 정지 확인이 필요한 경우 호출 후 별도로 폴링할 것.
 *
 * 매개변수: base — VDMA IP 기본 주소
 */
void vdma_stop(uint32_t base);

#endif /* VDMA_CTRL_H */
