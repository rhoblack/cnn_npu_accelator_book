/*
 * vdma_debug.h
 * VDMA 디버그 유틸리티 함수 선언
 * 1권 Chapter 28 -- PS에서 Bare-metal로 VDMA 제어하기
 *
 * 구현: Ch27 코드예제 sw/vdma_debug.c 참조
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: vdma_regs.h, xil_printf.h
 */

#ifndef VDMA_DEBUG_H
#define VDMA_DEBUG_H

#include <stdint.h>

/*
 * vdma_dump_status()
 * MM2S와 S2MM 두 채널의 CR, SR, HSIZE, VSIZE, Stride,
 * Frame 주소(최대 3개)를 UART에 출력한다.
 *
 * 매개변수: vdma_base — VDMA IP 기본 주소
 */
void vdma_dump_status(uint32_t vdma_base);

/*
 * vdma_wait_halted_clear()
 * Halted 비트가 0이 될 때까지 최대 timeout_ms 밀리초 대기한다.
 *
 * 매개변수:
 *   vdma_base   — VDMA IP 기본 주소
 *   sr_offset   — 확인할 Status Register 오프셋
 *   timeout_ms  — 최대 대기 시간 (밀리초)
 *
 * 반환값:
 *    0 = Halted 해제 성공
 *   -1 = 타임아웃 또는 오류 감지
 */
int vdma_wait_halted_clear(uint32_t vdma_base, uint32_t sr_offset,
                            uint32_t timeout_ms);

/*
 * vdma_soft_reset()
 * SW Reset을 수행하고 완료를 대기한다.
 *
 * 매개변수:
 *   vdma_base — VDMA IP 기본 주소
 *   channel   — 0 = MM2S, 1 = S2MM
 *
 * 반환값:
 *    0 = Reset 완료
 *   -1 = 타임아웃
 */
int vdma_soft_reset(uint32_t vdma_base, int channel);

#endif /* VDMA_DEBUG_H */
