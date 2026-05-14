/**
 * memory_map_final.h
 * 3권 Ch08 — 최종 통합 Memory Map (Ch05 설계 확정판)
 *
 * 모든 DDR 버퍼 주소, 크기, 레이아웃 상수를 한 곳에 정의.
 * 컴파일 타임 정렬/겹침 검증 포함.
 * PS 코드에서 직접 주소를 쓰는 것 금지 — 반드시 이 파일의 매크로 사용.
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal BSP
 */

#ifndef MEMORY_MAP_FINAL_H
#define MEMORY_MAP_FINAL_H

#include <stdint.h>

/* ============================================================
 * 섹션 1. VDMA Frame Buffer (HP0)
 * 해상도: 1280×720 RGB888, 트리플 버퍼
 * ============================================================ */
#define VDMA_FRAME_BASE     0x10000000UL
#define VDMA_FRAME_SIZE     0x00800000UL   /* 8MB */

#define FRAME_WIDTH         1280u
#define FRAME_HEIGHT        720u
#define FRAME_BPP           3u             /* RGB888: 3 bytes/pixel */
#define FRAME_STRIDE        (FRAME_WIDTH * FRAME_BPP)    /* 3840 bytes */
#define FRAME_BYTES         (FRAME_STRIDE * FRAME_HEIGHT) /* 2,764,800 bytes */
#define FRAME_BUF_SPACING   0x00300000UL   /* 3MB per frame (2.636MB + 여유) */

#define VDMA_FRAME0_BASE    (VDMA_FRAME_BASE)
#define VDMA_FRAME1_BASE    (VDMA_FRAME_BASE + FRAME_BUF_SPACING)
#define VDMA_FRAME2_BASE    (VDMA_FRAME_BASE + FRAME_BUF_SPACING * 2)

/* ============================================================
 * 섹션 2. CNN Input Buffer (HP2)
 * MNIST 28×28 INT8 = 784 bytes → 4KB 확보
 * ============================================================ */
#define CNN_INPUT_BASE      0x20000000UL
#define CNN_INPUT_SIZE      0x00001000UL   /* 4KB */

#define CNN_INPUT_W         28u
#define CNN_INPUT_H         28u
#define CNN_INPUT_CH        1u
#define CNN_INPUT_BYTES     (CNN_INPUT_W * CNN_INPUT_H * CNN_INPUT_CH)  /* 784 */

/* ============================================================
 * 섹션 3. CNN Weight Buffer (HP2)
 * Conv(3×3×1×8 INT8) + Bias(8×INT32) + FC(26×26×8×10 INT8) + Bias(10×INT32)
 * 총 ≈528KB → 1MB 확보
 * ============================================================ */
#define CNN_WEIGHT_BASE     0x21000000UL
#define CNN_WEIGHT_SIZE     0x00100000UL   /* 1MB */

/* 가중치 레이아웃 오프셋 */
#define CONV_WEIGHT_OFS     0x00000000UL   /* Conv 가중치 (72 bytes, INT8) */
#define CONV_WEIGHT_BYTES   (3u * 3u * 1u * 8u)
#define CONV_BIAS_OFS       0x00000100UL   /* Conv 바이어스 (32 bytes, INT32) */
#define CONV_BIAS_BYTES     (8u * 4u)
#define FC_WEIGHT_OFS       0x00001000UL   /* FC 가중치 (540,800 bytes, INT8) */
#define FC_WEIGHT_BYTES     (26u * 26u * 8u * 10u)
#define FC_BIAS_OFS         (FC_WEIGHT_OFS + FC_WEIGHT_BYTES + 0x100UL)
#define FC_BIAS_BYTES       (10u * 4u)

/* 가중치 절대 주소 */
#define CONV_WEIGHT_BASE    (CNN_WEIGHT_BASE + CONV_WEIGHT_OFS)
#define CONV_BIAS_BASE      (CNN_WEIGHT_BASE + CONV_BIAS_OFS)
#define FC_WEIGHT_BASE      (CNN_WEIGHT_BASE + FC_WEIGHT_OFS)
#define FC_BIAS_BASE        (CNN_WEIGHT_BASE + FC_BIAS_OFS)

/* ============================================================
 * 섹션 4. CNN Output Buffer (HP2)
 * Conv 출력: 26×26×8 INT16 = 10,816 bytes
 * FC 출력: 10 INT32 = 40 bytes (오프셋 0x4000)
 * 64KB 확보
 * ============================================================ */
#define CNN_OUTPUT_BASE     0x22000000UL
#define CNN_OUTPUT_SIZE     0x00010000UL   /* 64KB */

#define CONV_OUT_W          26u
#define CONV_OUT_H          26u
#define CONV_OUT_CH         8u
#define CONV_OUT_BYTES      (CONV_OUT_W * CONV_OUT_H * CONV_OUT_CH * 2u)  /* INT16 */

#define FC_OUT_OFS          0x00004000UL   /* FC 출력 오프셋 */
#define FC_OUT_BASE         (CNN_OUTPUT_BASE + FC_OUT_OFS)
#define FC_OUT_CLASSES      10u
#define FC_OUT_BYTES        (FC_OUT_CLASSES * 4u)  /* INT32 */

/* ============================================================
 * 섹션 5. HDMI Overlay Buffer (HP0)
 * 1280×720 ARGB8888 = 3,686,400 bytes → 4MB
 * ============================================================ */
#define OVERLAY_BASE        0x23000000UL
#define OVERLAY_SIZE        0x00400000UL   /* 4MB */

#define OVERLAY_BPP         4u             /* ARGB8888: 4 bytes/pixel */
#define OVERLAY_STRIDE      (FRAME_WIDTH * OVERLAY_BPP)   /* 5120 bytes */
#define OVERLAY_BYTES       (OVERLAY_STRIDE * FRAME_HEIGHT)  /* 3,686,400 bytes */

/* ============================================================
 * 섹션 6. 컴파일 타임 유효성 검증
 * ============================================================ */
/* 4KB 정렬 검사 */
_Static_assert((VDMA_FRAME_BASE  & 0xFFFUL) == 0UL, "Frame Buffer 비정렬");
_Static_assert((CNN_INPUT_BASE   & 0xFFFUL) == 0UL, "CNN Input 비정렬");
_Static_assert((CNN_WEIGHT_BASE  & 0xFFFUL) == 0UL, "CNN Weight 비정렬");
_Static_assert((CNN_OUTPUT_BASE  & 0xFFFUL) == 0UL, "CNN Output 비정렬");
_Static_assert((OVERLAY_BASE     & 0xFFFUL) == 0UL, "Overlay 비정렬");

/* 주소 겹침 없음 검사 */
_Static_assert(VDMA_FRAME_BASE + VDMA_FRAME_SIZE  <= CNN_INPUT_BASE,
               "Frame Buffer / CNN Input 겹침");
_Static_assert(CNN_INPUT_BASE  + CNN_INPUT_SIZE    <= CNN_WEIGHT_BASE,
               "CNN Input / CNN Weight 겹침");
_Static_assert(CNN_WEIGHT_BASE + CNN_WEIGHT_SIZE   <= CNN_OUTPUT_BASE,
               "CNN Weight / CNN Output 겹침");
_Static_assert(CNN_OUTPUT_BASE + CNN_OUTPUT_SIZE   <= OVERLAY_BASE,
               "CNN Output / Overlay 겹침");
_Static_assert(OVERLAY_BASE    + OVERLAY_SIZE      <= 0x40000000UL,
               "Overlay DDR 범위 초과 (1GB 이상)");

/* 가중치 버퍼 내 오프셋 겹침 없음 */
_Static_assert(CONV_BIAS_OFS  >= CONV_WEIGHT_OFS  + CONV_WEIGHT_BYTES,
               "Conv Weight/Bias 겹침");
_Static_assert(FC_WEIGHT_OFS  >= CONV_BIAS_OFS    + CONV_BIAS_BYTES,
               "Conv Bias/FC Weight 겹침");
_Static_assert(FC_BIAS_OFS    >= FC_WEIGHT_OFS    + FC_WEIGHT_BYTES,
               "FC Weight/Bias 겹침");
_Static_assert(FC_BIAS_OFS    + FC_BIAS_BYTES     <= CNN_WEIGHT_SIZE,
               "Weight Buffer 크기 초과");

/* ============================================================
 * 섹션 7. 포인터 접근 헬퍼 매크로
 * ============================================================ */

/* Frame Buffer 픽셀 포인터 (RGB888) */
#define FRAME_PIXEL_PTR(base, x, y) \
    ((volatile uint8_t*)((base) + (uint32_t)(y) * FRAME_STRIDE + (uint32_t)(x) * 3u))

/* Frame Buffer 픽셀 구성 요소 직접 읽기 */
#define FRAME_R(base, x, y)  (FRAME_PIXEL_PTR(base, x, y)[0])
#define FRAME_G(base, x, y)  (FRAME_PIXEL_PTR(base, x, y)[1])
#define FRAME_B(base, x, y)  (FRAME_PIXEL_PTR(base, x, y)[2])

/* CNN Input Buffer (row, col) → int8 포인터 */
#define CNN_INPUT_PTR(row, col) \
    ((volatile int8_t*)(CNN_INPUT_BASE + \
     (uint32_t)(row) * CNN_INPUT_W + (uint32_t)(col)))

/* Conv Output (ch, row, col) → int16 포인터 */
#define CONV_OUT_PTR(ch, row, col) \
    ((volatile int16_t*)(CNN_OUTPUT_BASE + \
     ((uint32_t)(ch) * CONV_OUT_H * CONV_OUT_W + \
      (uint32_t)(row) * CONV_OUT_W + (uint32_t)(col)) * 2u))

/* FC Output 클래스 스코어 → int32 포인터 */
#define FC_SCORE_PTR(cls) \
    ((volatile int32_t*)(FC_OUT_BASE + (uint32_t)(cls) * 4u))

/* Overlay Buffer (x, y) ARGB 포인터 */
#define OVERLAY_PIX_PTR(x, y) \
    ((volatile uint32_t*)(OVERLAY_BASE + \
     (uint32_t)(y) * OVERLAY_STRIDE + (uint32_t)(x) * 4u))

/* Overlay 픽셀 설정 */
#define OVERLAY_SET_PIX(x, y, argb) \
    (*OVERLAY_PIX_PTR(x, y) = (uint32_t)(argb))

/* ARGB 조합 매크로 */
#define ARGB(a, r, g, b) \
    (((uint32_t)(a) << 24) | ((uint32_t)(r) << 16) | \
     ((uint32_t)(g) << 8)  | (uint32_t)(b))

#define ARGB_TRANSPARENT  ARGB(0x00, 0, 0, 0)
#define ARGB_GREEN        ARGB(0xFF, 0, 255, 0)
#define ARGB_RED          ARGB(0xFF, 255, 0, 0)
#define ARGB_YELLOW       ARGB(0xFF, 255, 255, 0)
#define ARGB_WHITE        ARGB(0xFF, 255, 255, 255)
#define ARGB_BLACK        ARGB(0xFF, 0, 0, 0)

#endif /* MEMORY_MAP_FINAL_H */
