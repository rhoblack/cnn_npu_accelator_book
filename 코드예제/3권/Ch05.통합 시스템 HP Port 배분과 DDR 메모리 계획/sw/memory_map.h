/**
 * memory_map.h
 * 3권 Ch05 — 통합 시스템 DDR 메모리 맵 정의
 *
 * Zybo Z7-20 DDR3 1GB (0x00000000 ~ 0x3FFFFFFF)
 * 컴파일: Xilinx Vitis Bare-metal BSP
 */

#ifndef MEMORY_MAP_H
#define MEMORY_MAP_H

#include <stdint.h>

/* ============================================================
 * 섹션 1. VDMA Frame Buffer (HP0 경로)
 * 해상도: 1280×720, RGB888 (3 bytes/pixel)
 * 프레임 크기: 1280×720×3 = 2,764,800 bytes = 0x2A3000
 * 트리플 버퍼링: 3 프레임 = 8,294,400 bytes (8MB 확보)
 * ============================================================ */
#define VDMA_FRAME_BASE         0x10000000UL   /* Frame Buffer 시작 */
#define VDMA_FRAME_SIZE         0x00800000UL   /* 8MB (3프레임 + 여유) */

#define FRAME_WIDTH             1280
#define FRAME_HEIGHT            720
#define FRAME_BYTES_PER_PIXEL   3              /* RGB888 */
#define FRAME_STRIDE            (FRAME_WIDTH * FRAME_BYTES_PER_PIXEL) /* 3840 bytes */
#define FRAME_SIZE_BYTES        (FRAME_STRIDE * FRAME_HEIGHT)         /* 2,764,800 */

/* 트리플 버퍼 주소 — 각 프레임 0x300000(3MB) 단위로 4KB 정렬 */
#define VDMA_FRAME0_BASE        (VDMA_FRAME_BASE)
#define VDMA_FRAME1_BASE        (VDMA_FRAME_BASE + 0x00300000UL)
#define VDMA_FRAME2_BASE        (VDMA_FRAME_BASE + 0x00600000UL)

/* ============================================================
 * 섹션 2. CNN Input Buffer (HP2 경로 — DMA MM2S 소스)
 * MNIST 28×28 INT8 (1채널)
 * 실제 크기: 784 bytes → 4KB(0x1000) 단위로 확보
 * ============================================================ */
#define CNN_INPUT_BASE          0x20000000UL   /* CNN Input Buffer 시작 */
#define CNN_INPUT_SIZE          0x00001000UL   /* 4KB */

#define CNN_INPUT_WIDTH         28
#define CNN_INPUT_HEIGHT        28
#define CNN_INPUT_CHANNELS      1
#define CNN_INPUT_BYTES         (CNN_INPUT_WIDTH * CNN_INPUT_HEIGHT * CNN_INPUT_CHANNELS)
/* = 784 bytes */

/* ============================================================
 * 섹션 3. CNN Weight Buffer (HP2 경로 — DMA MM2S 소스)
 * Conv Layer: 3×3×1×8 가중치 + 8 바이어스(INT32)
 * FC  Layer : (26×26×8) × 10 가중치 + 10 바이어스(INT32)
 * 총합 ≤ 1MB 확보
 * ============================================================ */
#define CNN_WEIGHT_BASE         0x21000000UL   /* CNN Weight Buffer 시작 */
#define CNN_WEIGHT_SIZE         0x00100000UL   /* 1MB */

/* Conv 가중치 오프셋 */
#define CONV_WEIGHT_OFFSET      0x00000000UL
#define CONV_WEIGHT_BYTES       (3 * 3 * 1 * 8)     /* 72 bytes */
#define CONV_BIAS_OFFSET        0x00000100UL
#define CONV_BIAS_BYTES         (8 * 4)              /* 32 bytes (INT32) */

/* FC 가중치 오프셋 */
#define FC_WEIGHT_OFFSET        0x00001000UL
#define FC_WEIGHT_BYTES         (26 * 26 * 8 * 10)  /* 540,800 bytes */
#define FC_BIAS_OFFSET          (FC_WEIGHT_OFFSET + FC_WEIGHT_BYTES + 0x100)
#define FC_BIAS_BYTES           (10 * 4)             /* 40 bytes */

/* ============================================================
 * 섹션 4. CNN Output Buffer (HP2 경로 — DMA S2MM 목적지)
 * Conv 출력: 26×26×8 INT16 = 10,816 bytes
 * FC 출력:  10 INT32        = 40 bytes
 * 64KB 확보
 * ============================================================ */
#define CNN_OUTPUT_BASE         0x22000000UL   /* CNN Output Buffer 시작 */
#define CNN_OUTPUT_SIZE         0x00010000UL   /* 64KB */

#define CONV_OUT_WIDTH          26
#define CONV_OUT_HEIGHT         26
#define CONV_OUT_CHANNELS       8
#define CONV_OUT_BYTES          (CONV_OUT_WIDTH * CONV_OUT_HEIGHT * CONV_OUT_CHANNELS * 2)
/* = 10,816 bytes (INT16) */

#define FC_OUT_CLASSES          10
#define FC_OUT_BASE             (CNN_OUTPUT_BASE + 0x4000UL)
#define FC_OUT_BYTES            (FC_OUT_CLASSES * 4)  /* INT32, 40 bytes */

/* ============================================================
 * 섹션 5. HDMI Overlay Buffer (HP0 경로 — VDMA MM2S)
 * 해상도: 1280×720, ARGB8888 (4 bytes/pixel)
 * 크기: 1280×720×4 = 3,686,400 bytes → 4MB 확보
 * ============================================================ */
#define OVERLAY_BASE            0x23000000UL   /* Overlay Buffer 시작 */
#define OVERLAY_SIZE            0x00400000UL   /* 4MB */
#define OVERLAY_BYTES_PER_PIXEL 4              /* ARGB8888 */
#define OVERLAY_STRIDE          (FRAME_WIDTH * OVERLAY_BYTES_PER_PIXEL)  /* 5120 bytes */

/* ============================================================
 * 섹션 6. 유효성 검사 매크로
 * ============================================================ */
/* 주소 범위 겹침 확인 — 컴파일 타임 체크 */
#define VDMA_FRAME_END    (VDMA_FRAME_BASE + VDMA_FRAME_SIZE)
#define CNN_INPUT_END     (CNN_INPUT_BASE   + CNN_INPUT_SIZE)
#define CNN_WEIGHT_END    (CNN_WEIGHT_BASE  + CNN_WEIGHT_SIZE)
#define CNN_OUTPUT_END    (CNN_OUTPUT_BASE  + CNN_OUTPUT_SIZE)
#define OVERLAY_END       (OVERLAY_BASE     + OVERLAY_SIZE)

/* 겹침 없음 검증 (컴파일 타임 assert) */
_Static_assert(VDMA_FRAME_END  <= CNN_INPUT_BASE,  "Frame/Input 겹침!");
_Static_assert(CNN_INPUT_END   <= CNN_WEIGHT_BASE, "Input/Weight 겹침!");
_Static_assert(CNN_WEIGHT_END  <= CNN_OUTPUT_BASE, "Weight/Output 겹침!");
_Static_assert(CNN_OUTPUT_END  <= OVERLAY_BASE,    "Output/Overlay 겹침!");
_Static_assert(OVERLAY_END     <= 0x40000000UL,    "Overlay DDR 초과!");

/* 4KB Alignment 검증 */
_Static_assert((VDMA_FRAME_BASE & 0xFFF) == 0, "Frame Buffer 비정렬!");
_Static_assert((CNN_INPUT_BASE  & 0xFFF) == 0, "CNN Input 비정렬!");
_Static_assert((CNN_WEIGHT_BASE & 0xFFF) == 0, "CNN Weight 비정렬!");
_Static_assert((CNN_OUTPUT_BASE & 0xFFF) == 0, "CNN Output 비정렬!");
_Static_assert((OVERLAY_BASE    & 0xFFF) == 0, "Overlay 비정렬!");

/* ============================================================
 * 섹션 7. 포인터 접근 헬퍼 매크로
 * ============================================================ */
/* Frame Buffer 픽셀 주소 계산 (RGB888) */
#define FRAME_PIXEL_ADDR(frame_base, x, y) \
    ((volatile uint8_t*)((frame_base) + (y) * FRAME_STRIDE + (x) * 3))

/* CNN 입력 바이트 주소 */
#define CNN_INPUT_ADDR(row, col) \
    ((volatile int8_t*)(CNN_INPUT_BASE + (row) * CNN_INPUT_WIDTH + (col)))

/* Conv 출력 INT16 주소 */
#define CONV_OUT_ADDR(ch, row, col) \
    ((volatile int16_t*)(CNN_OUTPUT_BASE + \
     ((ch) * CONV_OUT_HEIGHT * CONV_OUT_WIDTH + (row) * CONV_OUT_WIDTH + (col)) * 2))

/* FC 출력 INT32 주소 */
#define FC_OUT_ADDR(cls) \
    ((volatile int32_t*)(FC_OUT_BASE + (cls) * 4))

/* Overlay 픽셀 주소 (ARGB8888) */
#define OVERLAY_PIXEL_ADDR(x, y) \
    ((volatile uint32_t*)(OVERLAY_BASE + (y) * OVERLAY_STRIDE + (x) * 4))

#endif /* MEMORY_MAP_H */
