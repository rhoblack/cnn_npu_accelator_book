/**
 * dma_driver.c
 * Chapter 36 — AXI DMA Simple Mode 완전 드라이버
 *
 * MM2S(DDR→Stream)와 S2MM(Stream→DDR) 전송 초기화,
 * 완료 폴링, 에러 처리를 포함하는 교육용 DMA 드라이버.
 *
 * 빌드: Xilinx Vitis / SDK + Zynq-7020 BSP
 * 의존성: xaxidma.h, xparameters.h, xil_cache.h
 */

#include "xaxidma.h"
#include "xparameters.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include <stdint.h>
#include <string.h>

/* =========================================================
 * 설정 (Vivado Address Editor 값에 맞게 수정 필요)
 * ========================================================= */
#define DMA_DEV_ID      XPAR_AXIDMA_0_DEVICE_ID
#define DDR_BASE        0x00100000UL  /* 입력 버퍼 시작 주소 */

/* 버퍼 정렬 (AXI DMA: 64바이트, Cache: 32바이트 → 64 사용) */
#define BUF_ALIGN       64U
#define MAX_TRANSFER    (28 * 28)    /* 최대 전송 크기 (바이트) */

/* 타임아웃 (폴링 최대 사이클) */
#define DMA_TIMEOUT_CNT 1000000U

/* =========================================================
 * 64바이트 정렬 버퍼 (DDR 고정 주소 또는 BSS에 배치)
 * ========================================================= */
static uint8_t tx_buf[MAX_TRANSFER] __attribute__((aligned(BUF_ALIGN)));
static uint8_t rx_buf[MAX_TRANSFER] __attribute__((aligned(BUF_ALIGN)));

/* =========================================================
 * DMA 초기화
 * ========================================================= */
/**
 * dma_init() — XAxiDma 초기화
 * @inst: XAxiDma 인스턴스 포인터
 * 반환: 0(성공), -1(실패)
 */
int dma_init(XAxiDma *inst) {
    XAxiDma_Config *cfg;
    int status;

    /* 디바이스 설정 검색 */
    cfg = XAxiDma_LookupConfig(DMA_DEV_ID);
    if (cfg == NULL) {
        xil_printf("[DMA] Config not found for DMA ID=%d\r\n", DMA_DEV_ID);
        return -1;
    }

    /* 초기화 */
    status = XAxiDma_CfgInitialize(inst, cfg);
    if (status != XST_SUCCESS) {
        xil_printf("[DMA] Init failed: %d\r\n", status);
        return -1;
    }

    /* Simple Mode 확인 (Scatter-Gather 모드가 아닌지 확인) */
    if (XAxiDma_HasSg(inst)) {
        xil_printf("[DMA] ERROR: Scatter-Gather mode not supported here\r\n");
        return -1;
    }

    /* 인터럽트 비활성화 (폴링 모드 사용) */
    XAxiDma_IntrDisable(inst, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DMA_TO_DEVICE);
    XAxiDma_IntrDisable(inst, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DEVICE_TO_DMA);

    xil_printf("[DMA] Initialized: Device ID=%d, Simple Mode\r\n", DMA_DEV_ID);
    return 0;
}

/* =========================================================
 * MM2S 전송: DDR → CNN Accel (Stream)
 * ========================================================= */
/**
 * dma_mm2s_transfer() — MM2S 전송
 * @inst: XAxiDma 인스턴스
 * @src:  소스 버퍼 (DDR 내 정렬된 주소)
 * @size: 전송 크기 (바이트)
 * 반환: 0(성공), -1(실패/타임아웃)
 */
int dma_mm2s_transfer(XAxiDma *inst, const uint8_t *src, uint32_t size) {
    int status;
    uint32_t timeout;

    if (size == 0 || src == NULL) {
        xil_printf("[DMA] MM2S: invalid parameters\r\n");
        return -1;
    }

    /* [필수] Cache Flush: CPU 캐시 → DDR 반영 */
    Xil_DCacheFlushRange((INTPTR)src,
                         (size + 31U) & ~31U); /* 32바이트 정렬 올림 */

    /* MM2S 전송 시작 */
    status = XAxiDma_SimpleTransfer(inst,
                                    (UINTPTR)src,
                                    size,
                                    XAXIDMA_DMA_TO_DEVICE);
    if (status != XST_SUCCESS) {
        xil_printf("[DMA] MM2S transfer start failed: %d\r\n", status);
        return -1;
    }

    /* 완료 폴링 */
    timeout = DMA_TIMEOUT_CNT;
    while (XAxiDma_Busy(inst, XAXIDMA_DMA_TO_DEVICE)) {
        if (--timeout == 0) {
            xil_printf("[DMA] MM2S TIMEOUT!\r\n");
            return -1;
        }
    }

    xil_printf("[DMA] MM2S done: %u bytes from 0x%08X\r\n",
               size, (uint32_t)(uintptr_t)src);
    return 0;
}

/* =========================================================
 * S2MM 수신: CNN Accel (Stream) → DDR
 * ========================================================= */
/**
 * dma_s2mm_receive() — S2MM 수신
 * @inst: XAxiDma 인스턴스
 * @dst:  목적지 버퍼 (DDR 내 정렬된 주소)
 * @size: 최대 수신 크기 (바이트)
 * 반환: 0(성공), -1(실패/타임아웃)
 */
int dma_s2mm_receive(XAxiDma *inst, uint8_t *dst, uint32_t size) {
    int status;
    uint32_t timeout;

    if (size == 0 || dst == NULL) {
        xil_printf("[DMA] S2MM: invalid parameters\r\n");
        return -1;
    }

    /* S2MM 수신 시작 */
    status = XAxiDma_SimpleTransfer(inst,
                                    (UINTPTR)dst,
                                    size,
                                    XAXIDMA_DEVICE_TO_DMA);
    if (status != XST_SUCCESS) {
        xil_printf("[DMA] S2MM receive start failed: %d\r\n", status);
        return -1;
    }

    /* 완료 폴링 */
    timeout = DMA_TIMEOUT_CNT;
    while (XAxiDma_Busy(inst, XAXIDMA_DEVICE_TO_DMA)) {
        if (--timeout == 0) {
            xil_printf("[DMA] S2MM TIMEOUT!\r\n");
            return -1;
        }
    }

    /* [필수] Cache Invalidate: DDR 최신 데이터를 캐시에 반영 */
    Xil_DCacheInvalidateRange((INTPTR)dst,
                              (size + 31U) & ~31U);

    xil_printf("[DMA] S2MM done: %u bytes to 0x%08X\r\n",
               size, (uint32_t)(uintptr_t)dst);
    return 0;
}

/* =========================================================
 * 양방향 전송 (CNN 추론용)
 * ========================================================= */
/**
 * dma_bidirectional_transfer() — MM2S + S2MM 동시 전송
 * CNN 가속기: 입력을 받으면서 출력을 즉시 스트림으로 내보내므로
 * MM2S와 S2MM을 동시에 시작하면 처리 시간을 단축할 수 있음.
 *
 * 주의: S2MM 먼저 시작 → MM2S 시작 순서로 해야 함
 *       (역순이면 S2MM이 준비 안 된 상태에서 데이터가 들어올 수 있음)
 */
int dma_bidirectional_transfer(XAxiDma *inst,
                                const uint8_t *src, uint32_t tx_size,
                                uint8_t *dst, uint32_t rx_size)
{
    int status;
    uint32_t timeout;

    /* Cache Flush (입력) */
    Xil_DCacheFlushRange((INTPTR)src, (tx_size + 31U) & ~31U);

    /* 1. S2MM 수신 먼저 준비 */
    status = XAxiDma_SimpleTransfer(inst,
                                    (UINTPTR)dst, rx_size,
                                    XAXIDMA_DEVICE_TO_DMA);
    if (status != XST_SUCCESS) {
        xil_printf("[DMA] S2MM start failed: %d\r\n", status);
        return -1;
    }

    /* 2. MM2S 전송 시작 */
    status = XAxiDma_SimpleTransfer(inst,
                                    (UINTPTR)src, tx_size,
                                    XAXIDMA_DMA_TO_DEVICE);
    if (status != XST_SUCCESS) {
        xil_printf("[DMA] MM2S start failed: %d\r\n", status);
        return -1;
    }

    /* 3. 양방향 완료 폴링 */
    timeout = DMA_TIMEOUT_CNT;
    while (XAxiDma_Busy(inst, XAXIDMA_DMA_TO_DEVICE) ||
           XAxiDma_Busy(inst, XAXIDMA_DEVICE_TO_DMA)) {
        if (--timeout == 0) {
            xil_printf("[DMA] Bidirectional TIMEOUT!\r\n");
            return -1;
        }
    }

    /* Cache Invalidate (출력) */
    Xil_DCacheInvalidateRange((INTPTR)dst, (rx_size + 31U) & ~31U);

    return 0;
}

/* =========================================================
 * DMA 상태 출력 (디버깅용)
 * ========================================================= */
void dma_print_status(XAxiDma *inst) {
    uint32_t mm2s_stat = XAxiDma_ReadReg(inst->RegBase, XAXIDMA_SR_OFFSET);
    uint32_t s2mm_stat = XAxiDma_ReadReg(inst->RegBase,
                                          XAXIDMA_RX_OFFSET + XAXIDMA_SR_OFFSET);
    xil_printf("[DMA] MM2S Status: 0x%08X\r\n", mm2s_stat);
    xil_printf("[DMA] S2MM Status: 0x%08X\r\n", s2mm_stat);
    xil_printf("[DMA] MM2S Busy: %d, S2MM Busy: %d\r\n",
               XAxiDma_Busy(inst, XAXIDMA_DMA_TO_DEVICE),
               XAxiDma_Busy(inst, XAXIDMA_DEVICE_TO_DMA));
}
