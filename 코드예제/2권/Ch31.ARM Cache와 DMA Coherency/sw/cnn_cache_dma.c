/**
 * cnn_cache_dma.c
 * Chapter 31 — Cache Flush/Invalidate + DMA 전송 안전 래퍼
 *
 * ARM Cortex-A9 Cache Coherency 문제를 방지하는
 * CNN 가속기용 DMA 전송 래퍼 함수 모음.
 *
 * 빌드: Xilinx SDK / Vitis 에서 BSP 포함 후 컴파일
 * 의존성: xil_cache.h, xaxidma.h, xparameters.h
 */

#include "xil_cache.h"
#include "xaxidma.h"
#include "xparameters.h"
#include <stdint.h>
#include <string.h>

/* --------------------------------------------------------
 * 메모리 맵 설정 (Vivado Address Editor 값에 맞게 수정)
 * -------------------------------------------------------- */
#define CNN_ACCEL_BASE   0x43C00000U  /* AXI4-Lite Slave Base */

/* CNN 가속기 레지스터 오프셋 */
#define REG_CTRL         0x00U   /* [0]: Start, [1]: Reset */
#define REG_INPUT_ADDR   0x04U   /* 입력 Feature Map 주소 */
#define REG_WEIGHT_ADDR  0x08U   /* Weight 주소 */
#define REG_OUTPUT_ADDR  0x0CU   /* 출력 Feature Map 주소 */
#define REG_STATUS       0x10U   /* [0]: Done, [1]: Busy, [2]: Error */
#define REG_SIZE         0x14U   /* [15:8]: H, [7:0]: W */

/* DDR 버퍼 크기 (28×28×1 INT8 = 784 바이트, 32B 정렬 → 800) */
#define INPUT_BUF_SIZE   800U
#define OUTPUT_BUF_SIZE  512U    /* 출력 Feature Map 크기 */

/* 캐시 라인 크기 (ARM Cortex-A9: 32 바이트) */
#define CACHE_LINE_SIZE  32U

/* --------------------------------------------------------
 * 32바이트 정렬 버퍼 선언 (DDR에 위치)
 * -------------------------------------------------------- */
static uint8_t  input_buf[INPUT_BUF_SIZE]  __attribute__((aligned(CACHE_LINE_SIZE)));
static uint8_t  output_buf[OUTPUT_BUF_SIZE] __attribute__((aligned(CACHE_LINE_SIZE)));

/* --------------------------------------------------------
 * 레지스터 접근 매크로
 * -------------------------------------------------------- */
#define CNN_REG_WR(offset, val) \
    (*(volatile uint32_t *)(CNN_ACCEL_BASE + (offset)) = (val))

#define CNN_REG_RD(offset) \
    (*(volatile uint32_t *)(CNN_ACCEL_BASE + (offset)))

/* --------------------------------------------------------
 * 크기를 캐시 라인 크기로 올림 (Round up)
 * -------------------------------------------------------- */
static inline uint32_t align_up(uint32_t size, uint32_t align) {
    return (size + align - 1U) & ~(align - 1U);
}

/* --------------------------------------------------------
 * cnn_dma_send_input()
 * DMA MM2S: DDR → CNN Accelerator
 * Cache Flush 수행 후 DMA 전송 시작
 * -------------------------------------------------------- */
int cnn_dma_send_input(XAxiDma *dma_inst,
                       const uint8_t *src,
                       uint32_t size)
{
    int status;
    uint32_t aligned_size = align_up(size, CACHE_LINE_SIZE);

    /* [필수] DMA 전송 전 Cache Flush
     * 목적: Write-back 캐시의 더티 데이터를 DDR에 반영 */
    Xil_DCacheFlushRange((INTPTR)src, aligned_size);

    /* DMA MM2S 전송 시작 */
    status = XAxiDma_SimpleTransfer(dma_inst,
                                    (UINTPTR)src,
                                    size,
                                    XAXIDMA_DMA_TO_DEVICE);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] DMA MM2S transfer failed: %d\r\n", status);
        return -1;
    }

    /* DMA 완료 대기 (폴링 방식) */
    while (XAxiDma_Busy(dma_inst, XAXIDMA_DMA_TO_DEVICE)) {
        /* 타임아웃 카운터 추가 권장 (Ch36에서 상세 구현) */
    }

    return 0;
}

/* --------------------------------------------------------
 * cnn_dma_recv_output()
 * DMA S2MM: CNN Accelerator → DDR
 * DMA 전송 완료 후 Cache Invalidate 수행
 * -------------------------------------------------------- */
int cnn_dma_recv_output(XAxiDma *dma_inst,
                        uint8_t *dst,
                        uint32_t size)
{
    int status;
    uint32_t aligned_size = align_up(size, CACHE_LINE_SIZE);

    /* S2MM 수신 시작 */
    status = XAxiDma_SimpleTransfer(dma_inst,
                                    (UINTPTR)dst,
                                    size,
                                    XAXIDMA_DEVICE_TO_DMA);
    if (status != XST_SUCCESS) {
        xil_printf("[ERROR] DMA S2MM transfer failed: %d\r\n", status);
        return -1;
    }

    /* DMA 완료 대기 */
    while (XAxiDma_Busy(dma_inst, XAXIDMA_DEVICE_TO_DMA)) {
        /* 폴링 */
    }

    /* [필수] DMA 수신 후 Cache Invalidate
     * 목적: 캐시의 오래된 데이터를 무효화 → CPU가 DDR 최신 데이터 읽음 */
    Xil_DCacheInvalidateRange((INTPTR)dst, aligned_size);

    return 0;
}

/* --------------------------------------------------------
 * cnn_run_inference()
 * CNN 추론 1회 실행 전체 흐름:
 *   1. 입력 버퍼 복사
 *   2. Cache Flush
 *   3. AXI4-Lite 레지스터 설정
 *   4. DMA MM2S 전송
 *   5. DMA S2MM 전송
 *   6. Cache Invalidate
 * -------------------------------------------------------- */
int cnn_run_inference(XAxiDma *dma_inst,
                      const uint8_t *input_data,
                      uint32_t input_size,
                      uint8_t *result,
                      uint32_t output_size)
{
    int ret;

    /* 1. 입력 데이터를 정렬된 버퍼에 복사 */
    if (input_size > INPUT_BUF_SIZE) {
        xil_printf("[ERROR] Input size %u exceeds buffer %u\r\n",
                   input_size, INPUT_BUF_SIZE);
        return -1;
    }
    memcpy(input_buf, input_data, input_size);

    /* 2. AXI4-Lite: 출력 주소 레지스터 설정 */
    CNN_REG_WR(REG_OUTPUT_ADDR, (uint32_t)(uintptr_t)output_buf);
    CNN_REG_WR(REG_SIZE, ((28U << 8) | 28U)); /* H=28, W=28 */

    /* 3. Cache Flush + DMA MM2S 전송 */
    ret = cnn_dma_send_input(dma_inst, input_buf, input_size);
    if (ret != 0) return ret;

    /* 4. DMA S2MM 수신 + Cache Invalidate */
    ret = cnn_dma_recv_output(dma_inst, output_buf, output_size);
    if (ret != 0) return ret;

    /* 5. 출력 버퍼 → 결과 복사 */
    if (output_size > OUTPUT_BUF_SIZE) output_size = OUTPUT_BUF_SIZE;
    memcpy(result, output_buf, output_size);

    /* 6. CNN 가속기 상태 확인 */
    uint32_t status = CNN_REG_RD(REG_STATUS);
    if (status & 0x4U) { /* Error 비트 */
        xil_printf("[ERROR] CNN Accel reported error, status=0x%08X\r\n", status);
        return -2;
    }

    return 0;
}

/* --------------------------------------------------------
 * cache_coherency_demo()
 * 캐시 문제 재현 및 Flush/Invalidate 효과 시연 (교육용)
 * -------------------------------------------------------- */
void cache_coherency_demo(void) {
    static uint8_t demo_buf[64] __attribute__((aligned(32)));
    uint32_t i;

    /* CPU가 버퍼에 패턴 쓰기 (캐시에만 존재할 가능성) */
    for (i = 0; i < 64; i++) {
        demo_buf[i] = (uint8_t)(i * 3 + 7);
    }

    xil_printf("[DEMO] Before Flush: demo_buf[0] = %u\r\n", demo_buf[0]);

    /* Flush: 캐시 → DDR 반영 */
    Xil_DCacheFlushRange((INTPTR)demo_buf, 64);
    xil_printf("[DEMO] After Flush: DDR should now match cache.\r\n");

    /* 외부에서 DMA로 버퍼를 덮어썼다고 가정 (시뮬레이션) */
    /* 실제로는 DMA가 다른 값을 DDR에 써넣는 상황 */
    /* 여기서는 직접 DDR을 건드려 캐시-DDR 불일치 생성 */
    /* (교육 목적: 캐시를 우회하여 DDR 직접 접근) */
    /* 실습에서는 DMA 전송 시나리오로 대체 */

    /* Invalidate: 캐시 무효화 → 다음 읽기 시 DDR에서 최신값 로드 */
    Xil_DCacheInvalidateRange((INTPTR)demo_buf, 64);
    xil_printf("[DEMO] After Invalidate: CPU will read from DDR next access.\r\n");
}
