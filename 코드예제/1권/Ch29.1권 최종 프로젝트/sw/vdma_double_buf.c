/*
 * vdma_double_buf.c
 * Level 4 -- VDMA Double Buffering 초기화
 * 1권 Chapter 29 -- 1권 최종 프로젝트
 *
 * 빌드: Vitis 2022.1, Standalone BSP
 * 의존성: xaxivdma.h, xil_printf.h, xil_cache.h
 *
 * Double Buffering 구성:
 *   Buffer A: 0x10000000
 *   Buffer B: 0x10000000 + FRAME_SIZE = 0x102A3000
 *   S2MM: Buffer A → Buffer B → Buffer A ... (순환)
 *   MM2S: FrameDelay=1 설정으로 항상 직전 완성 프레임 읽기
 *
 * 주의: XAxiVdma 드라이버 사용 (BSP의 xaxivdma.h)
 *       직접 레지스터 접근 방식은 Ch28 vdma_ctrl.c 참조
 */

#include "xaxivdma.h"
#include "xil_printf.h"
#include "xil_cache.h"

/* ---------------------------------------------------------------
 * Frame Buffer 주소 및 크기 상수
 * --------------------------------------------------------------- */
#define FRAME_BASE_ADDR     0x10000000UL
#define FRAME_WIDTH_PX      1280
#define FRAME_HEIGHT_PX     720
#define BYTES_PER_PIXEL     3
#define FRAME_STRIDE        (FRAME_WIDTH_PX * BYTES_PER_PIXEL)   /* 3840 */
#define FRAME_SIZE          (FRAME_STRIDE * FRAME_HEIGHT_PX)     /* 2,764,800 */

/* Buffer A: 첫 번째 Frame Buffer */
#define BUFFER_A_ADDR       (FRAME_BASE_ADDR)
/* Buffer B: 두 번째 Frame Buffer (Frame 크기만큼 오프셋) */
#define BUFFER_B_ADDR       (FRAME_BASE_ADDR + FRAME_SIZE)

/* 64바이트 정렬 확인 매크로 (AXI VDMA 요구 사항) */
#define IS_ALIGNED_64(addr) (((addr) & 0x3FUL) == 0UL)

/* ---------------------------------------------------------------
 * vdma_init_double_buf()
 * VDMA를 Double Buffering 모드로 초기화한다.
 *
 * 매개변수:
 *   vdma  — XAxiVdma 인스턴스 포인터 (호출 측에서 선언)
 *
 * 반환값:
 *   XST_SUCCESS = 초기화 성공
 *   XST_FAILURE = 초기화 실패
 * --------------------------------------------------------------- */
int vdma_init_double_buf(XAxiVdma *vdma)
{
    XAxiVdma_Config  *cfg;
    XAxiVdma_DmaSetup s2mm_cfg, mm2s_cfg;
    u32 buf_addrs_s2mm[2];
    u32 buf_addrs_mm2s[2];
    int status;

    /* 주소 64바이트 정렬 확인 */
    if (!IS_ALIGNED_64(BUFFER_A_ADDR) || !IS_ALIGNED_64(BUFFER_B_ADDR)) {
        xil_printf("[ERROR] Frame Buffer 주소가 64바이트 정렬되지 않음\r\n");
        return XST_FAILURE;
    }

    xil_printf("[VDMA] Double Buffering 초기화\r\n");
    xil_printf("  Buffer A: 0x%08X\r\n", (unsigned)BUFFER_A_ADDR);
    xil_printf("  Buffer B: 0x%08X\r\n", (unsigned)BUFFER_B_ADDR);
    xil_printf("  Frame Size: %u bytes (%.1f KB)\r\n",
               (unsigned)FRAME_SIZE, (float)FRAME_SIZE / 1024.0f);

    /* VDMA 드라이버 초기화 */
    cfg = XAxiVdma_LookupConfig(XPAR_AXI_VDMA_0_DEVICE_ID);
    if (cfg == NULL) {
        xil_printf("[ERROR] VDMA Config를 찾을 수 없음\r\n");
        return XST_FAILURE;
    }

    status = XAxiVdma_CfgInitialize(vdma, cfg, cfg->BaseAddress);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] VDMA 초기화 실패 (%d)\r\n", status);
        return status;
    }

    /* -------------------------------------------------------
     * S2MM (카메라 -> DDR 쓰기) Double Buffer 설정
     * ------------------------------------------------------- */
    s2mm_cfg.VertSizeInput       = FRAME_HEIGHT_PX;
    s2mm_cfg.HoriSizeInput       = FRAME_STRIDE;     /* 바이트 단위 */
    s2mm_cfg.Stride              = FRAME_STRIDE;
    s2mm_cfg.FrameDelay          = 0;                /* 지연 없음 */
    s2mm_cfg.EnableCircularBuf   = 1;                /* 순환 버퍼 활성화 */
    s2mm_cfg.EnableSync          = 0;
    s2mm_cfg.PointNum            = 0;
    s2mm_cfg.EnableFrameCounter  = 0;
    s2mm_cfg.FixedFrameStoreAddr = 0;

    /* S2MM 버퍼 주소 배열 */
    buf_addrs_s2mm[0] = BUFFER_A_ADDR;
    buf_addrs_s2mm[1] = BUFFER_B_ADDR;
    s2mm_cfg.FrameStoreStartAddr[0] = buf_addrs_s2mm[0];
    s2mm_cfg.FrameStoreStartAddr[1] = buf_addrs_s2mm[1];

    status = XAxiVdma_DmaConfig(vdma, XAXIVDMA_WRITE, &s2mm_cfg);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] S2MM DmaConfig 실패 (%d)\r\n", status);
        return status;
    }

    status = XAxiVdma_DmaSetBufferAddr(vdma, XAXIVDMA_WRITE, buf_addrs_s2mm);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] S2MM 버퍼 주소 설정 실패 (%d)\r\n", status);
        return status;
    }

    /* -------------------------------------------------------
     * MM2S (DDR -> HDMI 읽기) Double Buffer 설정
     * FrameDelay=1: 항상 이전 완성 프레임을 읽어 Tearing 방지
     * ------------------------------------------------------- */
    mm2s_cfg.VertSizeInput       = FRAME_HEIGHT_PX;
    mm2s_cfg.HoriSizeInput       = FRAME_STRIDE;
    mm2s_cfg.Stride              = FRAME_STRIDE;
    mm2s_cfg.FrameDelay          = 1;                /* 1프레임 지연 */
    mm2s_cfg.EnableCircularBuf   = 1;
    mm2s_cfg.EnableSync          = 0;
    mm2s_cfg.PointNum            = 0;
    mm2s_cfg.EnableFrameCounter  = 0;
    mm2s_cfg.FixedFrameStoreAddr = 0;

    /* MM2S 버퍼 주소 -- S2MM와 동일한 주소 참조 */
    buf_addrs_mm2s[0] = BUFFER_A_ADDR;
    buf_addrs_mm2s[1] = BUFFER_B_ADDR;
    mm2s_cfg.FrameStoreStartAddr[0] = buf_addrs_mm2s[0];
    mm2s_cfg.FrameStoreStartAddr[1] = buf_addrs_mm2s[1];

    status = XAxiVdma_DmaConfig(vdma, XAXIVDMA_READ, &mm2s_cfg);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] MM2S DmaConfig 실패 (%d)\r\n", status);
        return status;
    }

    status = XAxiVdma_DmaSetBufferAddr(vdma, XAXIVDMA_READ, buf_addrs_mm2s);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] MM2S 버퍼 주소 설정 실패 (%d)\r\n", status);
        return status;
    }

    /* Frame Buffer 영역 Cache Flush
     * PS가 해당 영역을 이전에 접근했을 경우를 대비 */
    Xil_DCacheFlushRange((UINTPTR)BUFFER_A_ADDR, (u32)FRAME_SIZE);
    Xil_DCacheFlushRange((UINTPTR)BUFFER_B_ADDR, (u32)FRAME_SIZE);

    /* VDMA 시작 (S2MM 먼저 -- 쓰기 채널 준비 후 읽기 채널 시작) */
    status = XAxiVdma_DmaStart(vdma, XAXIVDMA_WRITE);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] S2MM Start 실패 (%d)\r\n", status);
        return status;
    }

    status = XAxiVdma_DmaStart(vdma, XAXIVDMA_READ);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] MM2S Start 실패 (%d)\r\n", status);
        return status;
    }

    xil_printf("  VDMA Double Buffering 시작 완료\r\n");
    return XST_SUCCESS;
}

/* ---------------------------------------------------------------
 * vdma_print_status()
 * VDMA 현재 상태를 UART에 출력한다 (디버깅용).
 *
 * 매개변수: vdma — XAxiVdma 인스턴스 포인터
 * --------------------------------------------------------------- */
void vdma_print_status(XAxiVdma *vdma)
{
    u32 s2mm_status = XAxiVdma_GetStatus(vdma, XAXIVDMA_WRITE);
    u32 mm2s_status = XAxiVdma_GetStatus(vdma, XAXIVDMA_READ);

    xil_printf("\r\n--- VDMA 상태 ---\r\n");
    xil_printf("  S2MM Status: 0x%08X", (unsigned)s2mm_status);
    if (s2mm_status & XAXIVDMA_SR_HALTED_MASK)  xil_printf(" [HALTED]");
    if (s2mm_status & XAXIVDMA_SR_IDLE_MASK)    xil_printf(" [IDLE]");
    if (s2mm_status & XAXIVDMA_SR_ERR_ALL_MASK) xil_printf(" [ERROR]");
    xil_printf("\r\n");

    xil_printf("  MM2S Status: 0x%08X", (unsigned)mm2s_status);
    if (mm2s_status & XAXIVDMA_SR_HALTED_MASK)  xil_printf(" [HALTED]");
    if (mm2s_status & XAXIVDMA_SR_IDLE_MASK)    xil_printf(" [IDLE]");
    if (mm2s_status & XAXIVDMA_SR_ERR_ALL_MASK) xil_printf(" [ERROR]");
    xil_printf("\r\n");
}
