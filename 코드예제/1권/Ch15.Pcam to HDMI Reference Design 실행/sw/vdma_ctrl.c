/*
 * vdma_ctrl.c
 * AXI VDMA S2MM / MM2S 초기화 및 상태 출력
 * 1권 Chapter 15 — Pcam to HDMI Reference Design 실행
 *
 * DDR Frame Buffer Triple-Buffering:
 *   Buffer 0: FRAME_BUF_BASE + 0 * FRAME_SIZE
 *   Buffer 1: FRAME_BUF_BASE + 1 * FRAME_SIZE
 *   Buffer 2: FRAME_BUF_BASE + 2 * FRAME_SIZE
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: xaxivdma.h (Standalone BSP 포함)
 */

#include "vdma_ctrl.h"
#include "xparameters.h"
#include "xil_printf.h"
#include <string.h>

/* -- 전역 VDMA 인스턴스 -----------------------------------------------------*/
static XAxiVdma vdma_inst;

/* -- S2MM 초기화 (카메라 -> DDR) --------------------------------------------*/
int vdma_s2mm_init(void)
{
    XAxiVdma_Config *cfg;
    XAxiVdma_DmaSetup setup;
    UINTPTR frame_addrs[NUM_FRAMES];
    int status;

    /* 1) 드라이버 설정 로드 */
    cfg = XAxiVdma_LookupConfig(VDMA_DEV_ID);
    if (!cfg) {
        xil_printf("[ERROR] VDMA config not found\r\n");
        return XST_FAILURE;
    }

    /* 2) 드라이버 초기화 */
    status = XAxiVdma_CfgInitialize(&vdma_inst, cfg, cfg->BaseAddress);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA init failed: %d\r\n", status);
        return status;
    }

    /* 3) S2MM 설정 구조체 초기화 */
    memset(&setup, 0, sizeof(setup));
    setup.VertSizeInput       = FRAME_HEIGHT;
    setup.HoriSizeInput       = STRIDE;       /* bytes per line */
    setup.Stride              = STRIDE;
    setup.FrameDelay          = 0;
    setup.EnableCircularBuf   = 1;            /* Circular 모드: 자동 순환 */
    setup.EnableSync          = 0;
    setup.PointNum            = 0;
    setup.EnableFrameCounter  = 0;
    setup.FixedFrameStoreAddr = 0;

    status = XAxiVdma_DmaConfig(&vdma_inst, XAXIVDMA_WRITE, &setup);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA S2MM config failed: %d\r\n", status);
        return status;
    }

    /* 4) 프레임 버퍼 주소 3개 등록 */
    for (u32 i = 0; i < NUM_FRAMES; i++) {
        UINTPTR addr = FRAME_BUF_BASE + i * FRAME_SIZE;
        frame_addrs[i] = addr;
        xil_printf("[INFO] VDMA S2MM buf[%u] = 0x%08X\r\n",
                   (unsigned)i, (unsigned)addr);
    }
    status = XAxiVdma_DmaSetBufferAddr(&vdma_inst, XAXIVDMA_WRITE, frame_addrs);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA S2MM buffer address setup failed\r\n");
        return status;
    }

    /* 5) S2MM DMA 시작 */
    status = XAxiVdma_DmaStart(&vdma_inst, XAXIVDMA_WRITE);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA S2MM start failed: %d\r\n", status);
        return status;
    }

    xil_printf("[INFO] VDMA S2MM init done  (%ux%u, stride=%u, %u bufs)\r\n",
               (unsigned)FRAME_WIDTH, (unsigned)FRAME_HEIGHT,
               (unsigned)STRIDE, (unsigned)NUM_FRAMES);
    return XST_SUCCESS;
}

/* -- MM2S 초기화 (DDR -> 디스플레이) ----------------------------------------*/
int vdma_mm2s_init(void)
{
    XAxiVdma_DmaSetup setup;
    UINTPTR frame_addrs[NUM_FRAMES];
    int status;

    memset(&setup, 0, sizeof(setup));
    setup.VertSizeInput       = FRAME_HEIGHT;
    setup.HoriSizeInput       = STRIDE;
    setup.Stride              = STRIDE;
    setup.FrameDelay          = 1;            /* S2MM보다 1프레임 지연: 테어링 방지 */
    setup.EnableCircularBuf   = 1;
    setup.EnableSync          = 0;
    setup.PointNum            = 0;
    setup.EnableFrameCounter  = 0;
    setup.FixedFrameStoreAddr = 0;

    status = XAxiVdma_DmaConfig(&vdma_inst, XAXIVDMA_READ, &setup);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA MM2S config failed: %d\r\n", status);
        return status;
    }

    /* S2MM과 동일한 버퍼 주소 사용 (카메라가 쓴 데이터를 디스플레이가 읽음) */
    for (u32 i = 0; i < NUM_FRAMES; i++) {
        frame_addrs[i] = FRAME_BUF_BASE + i * FRAME_SIZE;
    }
    status = XAxiVdma_DmaSetBufferAddr(&vdma_inst, XAXIVDMA_READ, frame_addrs);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA MM2S buffer address setup failed\r\n");
        return status;
    }

    status = XAxiVdma_DmaStart(&vdma_inst, XAXIVDMA_READ);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA MM2S start failed: %d\r\n", status);
        return status;
    }

    xil_printf("[INFO] VDMA MM2S init done  (FrameDelay=%d)\r\n",
               setup.FrameDelay);
    return XST_SUCCESS;
}

/* -- 상태 출력 (디버깅용) ---------------------------------------------------*/
void vdma_print_status(void)
{
    /* S2MM_VDMASR: 오프셋 0x34, MM2S_VDMASR: 오프셋 0x04 (PG020 기준) */
    u32 s2mm_sr = XAxiVdma_ReadReg(vdma_inst.BaseAddr, 0x34u);
    u32 mm2s_sr = XAxiVdma_ReadReg(vdma_inst.BaseAddr, 0x04u);

    xil_printf("[DBG] S2MM_SR=0x%08X  MM2S_SR=0x%08X\r\n",
               (unsigned)s2mm_sr, (unsigned)mm2s_sr);

    /* 에러 비트 체크 (PG020 Table 2-7) */
    if (s2mm_sr & (1u << 4)) xil_printf("[WARN] S2MM: Decode Error\r\n");
    if (s2mm_sr & (1u << 5)) xil_printf("[WARN] S2MM: Slave Error\r\n");
    if (s2mm_sr & (1u << 6)) xil_printf("[WARN] S2MM: Internal Error\r\n");
    if (mm2s_sr & (1u << 4)) xil_printf("[WARN] MM2S: Decode Error\r\n");
    if (mm2s_sr & (1u << 5)) xil_printf("[WARN] MM2S: Slave Error\r\n");
    if (mm2s_sr & (1u << 6)) xil_printf("[WARN] MM2S: Internal Error\r\n");

    if (!((s2mm_sr | mm2s_sr) & 0x70u)) {
        xil_printf("[INFO] VDMA 에러 없음 (정상 동작 중)\r\n");
    }
}
