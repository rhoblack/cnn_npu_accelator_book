/*
 * frame_buffer.h
 * Zybo Z7-20 / 720p RGB888 Frame Buffer 메모리 맵 상수
 * 1권 Chapter 26 -- DDR Frame Buffer 구조
 *
 * 사용 방법:
 *   Vitis 프로젝트 src/ 에 복사하여 #include "frame_buffer.h" 로 사용
 *   해상도/픽셀포맷 변경 시 아래 파라미터만 수정하면 된다.
 *
 * 메모리 맵 (Zybo Z7-20, DDR3L 512MB):
 *   0x0000_0000 ~ 0x0FFF_FFFF : PS 코드/데이터/스택 (Linker Script 기준)
 *   0x1000_0000                : Frame Buffer 0 (S2MM Write)
 *   0x1030_0000                : Frame Buffer 1 (MM2S Read)
 *   0x1060_0000                : Frame Buffer 2 (Triple용)
 *   0x1090_0000 ~              : 여유 공간
 *
 * Ch27~Ch28에서 VDMA 레지스터 설정 시 이 헤더의 상수를 사용한다.
 */

#ifndef FRAME_BUFFER_H
#define FRAME_BUFFER_H

#include <stdint.h>
#include <stdbool.h>

/* ---------------------------------------------------------------
 * 해상도 파라미터
 * 다른 해상도로 변경 시 이 세 값만 수정한다.
 * --------------------------------------------------------------- */
#define FB_WIDTH              1280u          /* 픽셀 수 (수평, Horizontal) */
#define FB_HEIGHT             720u           /* 라인 수 (수직, Vertical) */
#define FB_BYTES_PER_PIXEL    3u             /* RGB888 = 3 bytes/pixel */

/* ---------------------------------------------------------------
 * VDMA 파라미터 (해상도에서 자동 계산)
 * --------------------------------------------------------------- */
/* HSIZE: 한 라인의 바이트 수 (AXI VDMA MM2S/S2MM HSIZE 레지스터) */
#define FB_HSIZE              (FB_WIDTH * FB_BYTES_PER_PIXEL)   /* 3840 */

/* VSIZE: 라인 수 (AXI VDMA VSIZE 레지스터) */
#define FB_VSIZE              FB_HEIGHT                          /* 720  */

/* Stride: 한 라인 시작에서 다음 라인 시작까지의 바이트 수
 * 패딩 없음: Stride = HSIZE (가장 단순한 설정)
 * 2^12 정렬: Stride = 4096 (HSIZE=3840 + 256 padding)
 * 이 실습에서는 패딩 없는 설정을 기본으로 사용한다. */
#define FB_STRIDE             FB_HSIZE                           /* 3840 */

/* 한 프레임 총 바이트 수 */
#define FB_FRAME_BYTES        ((uint32_t)(FB_STRIDE) * (uint32_t)(FB_VSIZE))
/* = 3840 × 720 = 2,764,800 bytes ≈ 2.64 MB */

/* ---------------------------------------------------------------
 * Frame Buffer 기본 주소 (DDR 물리 주소)
 * PS 코드/스택 영역(~0x0FFF_FFFF)과 겹치지 않는 위치 선택
 * --------------------------------------------------------------- */
#define FB_BASE_ADDR          0x10000000UL   /* Frame Buffer 영역 시작 */

/* 프레임 간격: Frame 크기보다 크고 1MB 정렬
 * FB_FRAME_BYTES = 2,764,800 bytes < 3,145,728 bytes (3MB) */
#define FB_FRAME_OFFSET       0x00300000UL   /* 3 MB = 3,145,728 bytes */

/* 개별 프레임 시작 주소 */
#define FB_ADDR_0             (FB_BASE_ADDR + 0UL * FB_FRAME_OFFSET)  /* 0x10000000 */
#define FB_ADDR_1             (FB_BASE_ADDR + 1UL * FB_FRAME_OFFSET)  /* 0x10300000 */
#define FB_ADDR_2             (FB_BASE_ADDR + 2UL * FB_FRAME_OFFSET)  /* 0x10600000 */

/* 사용할 Frame Buffer 수 (2 = Double Buffering, 3 = Triple Buffering) */
#define FB_NUM_FRAMES         3u

/* Frame Buffer 주소 배열 (VDMA 초기화 코드에서 사용) */
static const uint32_t FB_ADDRS[FB_NUM_FRAMES] = {
    FB_ADDR_0,
    FB_ADDR_1,
    FB_ADDR_2
};

/* ---------------------------------------------------------------
 * 픽셀 주소 계산 매크로
 * FB_PIXEL_ADDR(frame_idx, row, col): 특정 픽셀의 시작 바이트 주소
 *   frame_idx: 0, 1, 2
 *   row:       0 ~ FB_HEIGHT-1
 *   col:       0 ~ FB_WIDTH-1
 *
 * RGB888 채널 바이트 오프셋:
 *   R = FB_PIXEL_ADDR(...) + 0
 *   G = FB_PIXEL_ADDR(...) + 1
 *   B = FB_PIXEL_ADDR(...) + 2
 * --------------------------------------------------------------- */
#define FB_PIXEL_ADDR(frame_idx, row, col)              \
    (FB_ADDRS[(uint32_t)(frame_idx)]                    \
     + (uint32_t)(row) * (uint32_t)(FB_STRIDE)          \
     + (uint32_t)(col) * (uint32_t)(FB_BYTES_PER_PIXEL))

/* ---------------------------------------------------------------
 * Zybo Z7-20 DDR3L 물리 주소 범위
 * --------------------------------------------------------------- */
#define DDR_BASE_ADDR         0x00000000UL
#define DDR_END_ADDR          0x1FFFFFFFUL   /* 512 MB */

/* AXI 버스 정렬 요건: 16 bytes (128-bit 버스 기준) */
#define AXI_BUS_ALIGN         16UL

/* 함수 선언 (frame_buffer.c에 구현) */
bool     fb_check_addr_valid(uint32_t addr, const char *label);
int      fb_init_check(void);

#endif /* FRAME_BUFFER_H */
