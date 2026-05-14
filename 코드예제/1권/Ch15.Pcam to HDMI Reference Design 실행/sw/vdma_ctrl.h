/*
 * vdma_ctrl.h
 * AXI VDMA 제어 드라이버 헤더
 * 1권 Chapter 15 — Pcam to HDMI Reference Design 실행
 */

#ifndef VDMA_CTRL_H
#define VDMA_CTRL_H

#include "xaxivdma.h"

/* -- VDMA 하드웨어 파라미터 (Block Design 설정과 일치해야 함) ---------------*/
#define VDMA_DEV_ID       XPAR_AXI_VDMA_0_DEVICE_ID
#define FRAME_BUF_BASE    0x1A000000u    /* DDR 프레임 버퍼 시작 주소 */
#define FRAME_WIDTH       1280u
#define FRAME_HEIGHT      720u
#define BYTES_PER_PIXEL   3u             /* RGB888 */
#define STRIDE            (FRAME_WIDTH * BYTES_PER_PIXEL)    /* 3840 bytes */
#define FRAME_SIZE        (STRIDE * FRAME_HEIGHT)            /* ~2.64 MB */
#define NUM_FRAMES        3u             /* Triple-buffering */

/* -- 공개 함수 프로토타입 ---------------------------------------------------*/
int  vdma_s2mm_init(void);
int  vdma_mm2s_init(void);
void vdma_print_status(void);

#endif /* VDMA_CTRL_H */
