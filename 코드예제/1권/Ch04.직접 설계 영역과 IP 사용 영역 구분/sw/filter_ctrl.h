/* filter_ctrl.h
 * Video Filter 레지스터 접근을 위한 헤더 파일
 * 1권 Chapter 4 — 직접 설계 영역과 IP 사용 영역 구분
 *
 * 레지스터 맵 (AXI4-Lite, Base Offset 0):
 *   0x00  CTRL    [2]=ENABLE, [1:0]=MODE (00=Pass, 01=Gray, 10=Thresh, 11=Sobel)
 *   0x04  THRESH  [7:0]=threshold value (0~255, 기본 128)
 *   0x08  STATUS  [0]=frame_active (read-only), [1]=sobel_overflow
 *
 * 사용 방법:
 *   filter_set_mode(base_addr, FILTER_MODE_GRAY);
 *   filter_set_threshold(base_addr, 128);
 *   filter_enable(base_addr);
 */

#ifndef FILTER_CTRL_H
#define FILTER_CTRL_H

#include "xil_types.h"
#include "xil_io.h"

/* --------------------------------------------------------------------------
 * 레지스터 오프셋 정의
 * -------------------------------------------------------------------------- */
#define FILTER_REG_CTRL     0x00u  /* 제어 레지스터 */
#define FILTER_REG_THRESH   0x04u  /* 임계값 레지스터 */
#define FILTER_REG_STATUS   0x08u  /* 상태 레지스터 (read-only) */

/* --------------------------------------------------------------------------
 * CTRL 레지스터 비트 필드 정의
 * -------------------------------------------------------------------------- */
#define FILTER_CTRL_MODE_MASK    0x00000003u  /* [1:0] MODE 필드 마스크 */
#define FILTER_CTRL_MODE_SHIFT   0u           /* [1:0] MODE 비트 위치 */
#define FILTER_CTRL_ENABLE_MASK  0x00000004u  /* [2] ENABLE 필드 마스크 */
#define FILTER_CTRL_ENABLE_SHIFT 2u           /* [2] ENABLE 비트 위치 */

/* --------------------------------------------------------------------------
 * 필터 모드 상수
 * -------------------------------------------------------------------------- */
#define FILTER_MODE_PASS    0x0u  /* 00: Passthrough (원본 영상 통과) */
#define FILTER_MODE_GRAY    0x1u  /* 01: RGB → Grayscale 변환 */
#define FILTER_MODE_THRESH  0x2u  /* 10: Threshold 이진화 */
#define FILTER_MODE_SOBEL   0x3u  /* 11: Sobel Edge Detection */

/* --------------------------------------------------------------------------
 * THRESH 레지스터 비트 필드
 * -------------------------------------------------------------------------- */
#define FILTER_THRESH_MASK   0x000000FFu  /* [7:0] threshold value 마스크 */
#define FILTER_THRESH_MAX    255u
#define FILTER_THRESH_MIN    0u
#define FILTER_THRESH_DEFAULT 128u

/* --------------------------------------------------------------------------
 * STATUS 레지스터 비트 필드
 * -------------------------------------------------------------------------- */
#define FILTER_STATUS_FRAME_ACTIVE   0x00000001u  /* [0] 프레임 진행 중 */
#define FILTER_STATUS_SOBEL_OVERFLOW 0x00000002u  /* [1] Sobel 클리핑 발생 */

/* --------------------------------------------------------------------------
 * 레지스터 읽기 / 쓰기 인라인 함수
 * -------------------------------------------------------------------------- */

/**
 * @brief AXI4-Lite 레지스터에 32비트 값 쓰기
 * @param base_addr  Filter IP의 AXI4-Lite 기본 주소
 *                   (xparameters.h의 XPAR_VIDEO_FILTER_0_BASEADDR 사용)
 * @param offset     레지스터 오프셋 (FILTER_REG_CTRL 등)
 * @param value      쓸 값
 */
static inline void filter_write32(u32 base_addr, u32 offset, u32 value)
{
    Xil_Out32(base_addr + offset, value);
}

/**
 * @brief AXI4-Lite 레지스터에서 32비트 값 읽기
 * @param base_addr  Filter IP의 AXI4-Lite 기본 주소
 * @param offset     레지스터 오프셋
 * @return           읽은 32비트 값
 */
static inline u32 filter_read32(u32 base_addr, u32 offset)
{
    return Xil_In32(base_addr + offset);
}

/* --------------------------------------------------------------------------
 * 필터 제어 함수
 * -------------------------------------------------------------------------- */

/**
 * @brief 필터 모드 설정
 * @param base_addr  Filter IP 기본 주소
 * @param mode       FILTER_MODE_PASS / GRAY / THRESH / SOBEL
 */
static inline void filter_set_mode(u32 base_addr, u32 mode)
{
    u32 ctrl = filter_read32(base_addr, FILTER_REG_CTRL);
    ctrl &= ~FILTER_CTRL_MODE_MASK;                          /* MODE 필드 클리어 */
    ctrl |= (mode << FILTER_CTRL_MODE_SHIFT) & FILTER_CTRL_MODE_MASK;
    filter_write32(base_addr, FILTER_REG_CTRL, ctrl);
}

/**
 * @brief Threshold 값 설정 (0~255)
 * @param base_addr  Filter IP 기본 주소
 * @param thresh     임계값 (0 = 모두 검정, 255 = 모두 흰색)
 */
static inline void filter_set_threshold(u32 base_addr, u32 thresh)
{
    u32 val = thresh & FILTER_THRESH_MASK;
    filter_write32(base_addr, FILTER_REG_THRESH, val);
}

/**
 * @brief 필터 활성화 (ENABLE 비트 SET)
 * @param base_addr  Filter IP 기본 주소
 */
static inline void filter_enable(u32 base_addr)
{
    u32 ctrl = filter_read32(base_addr, FILTER_REG_CTRL);
    ctrl |= FILTER_CTRL_ENABLE_MASK;
    filter_write32(base_addr, FILTER_REG_CTRL, ctrl);
}

/**
 * @brief 필터 비활성화 (ENABLE 비트 CLR → Passthrough 모드)
 * @param base_addr  Filter IP 기본 주소
 */
static inline void filter_disable(u32 base_addr)
{
    u32 ctrl = filter_read32(base_addr, FILTER_REG_CTRL);
    ctrl &= ~FILTER_CTRL_ENABLE_MASK;
    filter_write32(base_addr, FILTER_REG_CTRL, ctrl);
}

/**
 * @brief 현재 필터 모드 읽기
 * @param base_addr  Filter IP 기본 주소
 * @return           현재 MODE 값 (FILTER_MODE_PASS 등)
 */
static inline u32 filter_get_mode(u32 base_addr)
{
    u32 ctrl = filter_read32(base_addr, FILTER_REG_CTRL);
    return (ctrl & FILTER_CTRL_MODE_MASK) >> FILTER_CTRL_MODE_SHIFT;
}

/**
 * @brief 프레임 활성 상태 읽기
 * @param base_addr  Filter IP 기본 주소
 * @return           1 = 프레임 진행 중, 0 = 프레임 없음
 */
static inline u32 filter_is_frame_active(u32 base_addr)
{
    u32 status = filter_read32(base_addr, FILTER_REG_STATUS);
    return (status & FILTER_STATUS_FRAME_ACTIVE) ? 1u : 0u;
}

#endif /* FILTER_CTRL_H */

/* --------------------------------------------------------------------------
 * 사용 예시 (main.c에서):
 *
 *   #include "filter_ctrl.h"
 *   #include "xparameters.h"
 *
 *   // Grayscale 모드로 설정하는 3줄
 *   filter_set_mode(XPAR_VIDEO_FILTER_0_BASEADDR, FILTER_MODE_GRAY);
 *   filter_set_threshold(XPAR_VIDEO_FILTER_0_BASEADDR, 128);
 *   filter_enable(XPAR_VIDEO_FILTER_0_BASEADDR);
 * -------------------------------------------------------------------------- */
