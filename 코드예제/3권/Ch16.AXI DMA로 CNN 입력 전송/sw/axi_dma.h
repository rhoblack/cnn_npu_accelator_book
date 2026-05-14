/**
 * @file    axi_dma.h
 * @brief   AXI DMA MM2S/S2MM 드라이버 — CNN 입출력 전송
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch16. AXI DMA로 CNN 입력 전송
 */

#ifndef AXI_DMA_H
#define AXI_DMA_H

#include <stdint.h>
#include "xil_cache.h"
#include "xil_printf.h"

/* ============================================================
 *  AXI DMA 기저 주소 (Vivado Block Design에서 확인)
 * ============================================================ */
#ifndef AXI_DMA_BASE
#define AXI_DMA_BASE         0x40400000U
#endif

/* ============================================================
 *  레지스터 오프셋
 * ============================================================ */
#define MM2S_DMACR_OFFSET    0x00U
#define MM2S_DMASR_OFFSET    0x04U
#define MM2S_SA_OFFSET       0x18U
#define MM2S_LENGTH_OFFSET   0x28U
#define S2MM_DMACR_OFFSET    0x30U
#define S2MM_DMASR_OFFSET    0x34U
#define S2MM_DA_OFFSET       0x48U
#define S2MM_LENGTH_OFFSET   0x58U

/* ============================================================
 *  제어 레지스터 비트
 * ============================================================ */
#define DMA_CTRL_RUN         (1U << 0)
#define DMA_CTRL_RESET       (1U << 2)
#define DMA_CTRL_IOC_IRQEN   (1U << 12)

/* ============================================================
 *  상태 레지스터 비트
 * ============================================================ */
#define DMA_STAT_HALTED      (1U << 0)
#define DMA_STAT_IDLE        (1U << 1)
#define DMA_STAT_IOC_IRQ     (1U << 12)
#define DMA_STAT_ERR_IRQ     (1U << 14)

/* ============================================================
 *  CNN 입출력 크기 상수 (cnn_input_buf.h와 일치)
 * ============================================================ */
#ifndef CNN_INPUT_BYTES
#define CNN_INPUT_BYTES      784U
#endif
#ifndef CNN_INPUT_ALIGNED
#define CNN_INPUT_ALIGNED    832U
#endif
#ifndef CNN_OUTPUT_BUF_SIZE
#define CNN_OUTPUT_BUF_SIZE  64U   /* 10×INT32=40B, 64B 정렬 */
#endif

/* ============================================================
 *  Polling 타임아웃
 * ============================================================ */
#define DMA_POLL_TIMEOUT_US  100000U  /* 100 ms */

/* ============================================================
 *  공개 API
 * ============================================================ */

/** MM2S 채널 초기화 (리셋 후 Run) */
int dma_mm2s_init(void);

/** S2MM 채널 초기화 (리셋 후 Run) */
int dma_s2mm_init(void);

/** MM2S + S2MM 동시 초기화 */
int dma_init(void);

/** MM2S 전송 시작 */
int dma_mm2s_start(uint32_t src_addr, uint32_t length);

/** S2MM 수신 시작 */
int dma_s2mm_start(uint32_t dst_addr, uint32_t length);

/** MM2S 완료 Polling (IOC_IRQ 대기) */
int dma_mm2s_wait(void);

/** S2MM 완료 Polling (IOC_IRQ 대기) */
int dma_s2mm_wait(void);

/** Cache Flush (DMA 전송 전) */
void dma_cache_flush_before_tx(uint32_t buf_addr, uint32_t length);

/** Cache Invalidate (DMA 수신 후) */
void dma_cache_invalidate_after_rx(uint32_t buf_addr, uint32_t length);

/** CNN 입출력 전체 전송 시퀀스 (Flush→S2MM→MM2S→Wait→Invalidate) */
int dma_cnn_transfer(uint32_t src_addr, uint32_t dst_addr);

/** 레지스터 상태 덤프 (디버깅용) */
void dma_dump_registers(void);

#endif /* AXI_DMA_H */
