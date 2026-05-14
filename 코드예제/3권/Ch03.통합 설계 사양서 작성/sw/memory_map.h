/**
 * memory_map.h
 * -------------
 * 3권 Chapter 3 — 통합 시스템 DDR Memory Map 상수 정의
 *
 * 이 파일은 3권 통합 시스템에서 사용하는 모든 DDR 버퍼의
 * 베이스 주소와 크기를 정의합니다.
 *
 * 주의:
 *   - 이 주소들은 Ch.05에서 최종 확정됩니다. (Chapter 3은 설계 초안)
 *   - Vivado Address Editor와 일치하는지 반드시 확인하세요.
 *   - DMA 버퍼는 64바이트 정렬이 보장되는 주소를 사용하세요.
 *
 * 사용 환경: Xilinx Vitis Bare-metal (Zynq-7020)
 */

#ifndef MEMORY_MAP_H
#define MEMORY_MAP_H

#include <stdint.h>

/* ============================================================
 * 1. 영상 시스템 — VDMA Frame Buffer
 * ============================================================
 * 1권 시스템에서 사용하던 주소를 그대로 유지합니다.
 * 3권 Block Design에서 VDMA HP Port가 HP0에 연결됩니다.
 * ============================================================ */

/** Frame Buffer 베이스 주소 (Triple Buffering) */
#define FRAME_BUF_0_ADDR    0x10000000UL   /* Frame Buffer 슬롯 0 */
#define FRAME_BUF_1_ADDR    0x10400000UL   /* Frame Buffer 슬롯 1 */
#define FRAME_BUF_2_ADDR    0x10800000UL   /* Frame Buffer 슬롯 2 */

/** Frame Buffer 단일 프레임 크기 */
#define FRAME_WIDTH         1280
#define FRAME_HEIGHT        720
#define FRAME_BPP           4              /* Bytes Per Pixel (RGB888 + 패딩) */
#define FRAME_STRIDE        (FRAME_WIDTH * FRAME_BPP)   /* 라인 당 바이트 */
#define FRAME_BUF_SIZE      (FRAME_STRIDE * FRAME_HEIGHT)  /* 3,686,400 bytes */

/** Frame Buffer 전체 영역 (Cache 관리에 사용) */
#define FRAME_BUF_TOTAL_START   FRAME_BUF_0_ADDR
#define FRAME_BUF_TOTAL_SIZE    (FRAME_BUF_SIZE * 3)


/* ============================================================
 * 2. CNN 시스템 — 입력/가중치/출력 버퍼
 * ============================================================
 * AXI DMA HP Port가 HP2에 연결됩니다.
 * 모든 CNN 버퍼는 64바이트 정렬이 되어 있습니다.
 * ============================================================ */

/** CNN Input Buffer — PS가 전처리 결과를 저장, DMA가 읽어감 */
#define CNN_INPUT_ADDR      0x20000000UL
#define CNN_INPUT_WIDTH     28
#define CNN_INPUT_HEIGHT    28
#define CNN_INPUT_CHANNELS  1
#define CNN_INPUT_SIZE      (CNN_INPUT_WIDTH * CNN_INPUT_HEIGHT * CNN_INPUT_CHANNELS)
/* = 784 bytes. DMA 전송은 4바이트 정렬이므로 784/4=196 words */

/** CNN Weight Buffer — 학습된 가중치 저장 (선택적, ROM 고정 시 미사용) */
#define CNN_WEIGHT_ADDR     0x21000000UL
#define CNN_WEIGHT_CONV_SIZE    (3*3*1*8)    /* Conv 가중치: 72 bytes */
#define CNN_WEIGHT_CONV_BIAS    (8*4)         /* Conv 편향: 32 bytes (INT32) */
#define CNN_WEIGHT_DENSE_SIZE   (8*10)        /* Dense 가중치: 80 bytes */
#define CNN_WEIGHT_DENSE_BIAS   (10*4)        /* Dense 편향: 40 bytes (INT32) */
#define CNN_WEIGHT_TOTAL_SIZE   (CNN_WEIGHT_CONV_SIZE + CNN_WEIGHT_CONV_BIAS + \
                                  CNN_WEIGHT_DENSE_SIZE + CNN_WEIGHT_DENSE_BIAS)
/* = 224 bytes (64바이트 정렬 → 256바이트 할당) */

/** CNN Output Buffer — DMA가 Conv 결과를 저장, PS가 읽음 */
#define CNN_OUTPUT_ADDR     0x22000000UL
#define CNN_OUTPUT_WIDTH    26           /* (28 - 3 + 1) = 26 */
#define CNN_OUTPUT_HEIGHT   26
#define CNN_OUTPUT_CHANNELS 8
#define CNN_OUTPUT_SIZE     (CNN_OUTPUT_WIDTH * CNN_OUTPUT_HEIGHT * CNN_OUTPUT_CHANNELS)
/* = 5408 bytes. DMA 전송은 4바이트 정렬 → 5408/4=1352 words */


/* ============================================================
 * 3. 주소 유효성 검사 매크로
 * ============================================================ */

/** 주소가 64바이트 정렬인지 확인 */
#define IS_64B_ALIGNED(addr)    (((addr) & 0x3F) == 0)

/** 주소가 유효한 DDR 범위 내인지 확인 (Zybo Z7-20: 1GB) */
#define IS_VALID_DDR(addr)      ((addr) >= 0x00100000UL && (addr) < 0x40000000UL)

/** CNN 버퍼 주소 검증 컴파일 타임 체크 */
#if (CNN_INPUT_ADDR & 0x3F)
  #error "CNN_INPUT_ADDR must be 64-byte aligned"
#endif
#if (CNN_OUTPUT_ADDR & 0x3F)
  #error "CNN_OUTPUT_ADDR must be 64-byte aligned"
#endif


/* ============================================================
 * 4. DMA 전송 길이 계산
 * ============================================================
 * AXI DMA LENGTH 레지스터에 쓸 값 (bytes 단위)
 * ============================================================ */

/** MM2S 전송: CNN Input Buffer → CNN Accelerator */
#define DMA_MM2S_LENGTH     CNN_INPUT_SIZE      /* 784 bytes */

/** S2MM 전송: CNN Accelerator → CNN Output Buffer */
#define DMA_S2MM_LENGTH     CNN_OUTPUT_SIZE     /* 5408 bytes */


/* ============================================================
 * 5. 픽셀 주소 계산 헬퍼 매크로
 * ============================================================ */

/**
 * PIXEL_ADDR - Frame Buffer에서 픽셀 주소 계산
 * @base: 버퍼 베이스 주소
 * @x:    열 인덱스 (0 ~ FRAME_WIDTH-1)
 * @y:    행 인덱스 (0 ~ FRAME_HEIGHT-1)
 * 반환: uint32_t 포인터 주소
 */
#define PIXEL_ADDR(base, x, y) \
    ((volatile uint32_t *)((base) + (y) * FRAME_STRIDE + (x) * FRAME_BPP))

/**
 * CNN_INPUT_IDX - CNN Input Buffer 1D 인덱스
 * @x: 열 (0~27), @y: 행 (0~27)
 */
#define CNN_INPUT_IDX(x, y)     ((y) * CNN_INPUT_WIDTH + (x))

/**
 * CNN_OUTPUT_IDX - CNN Output Buffer 1D 인덱스 (HWC 순서)
 * @x: 열 (0~25), @y: 행 (0~25), @c: 채널 (0~7)
 */
#define CNN_OUTPUT_IDX(x, y, c) \
    (((y) * CNN_OUTPUT_WIDTH + (x)) * CNN_OUTPUT_CHANNELS + (c))


#endif /* MEMORY_MAP_H */
