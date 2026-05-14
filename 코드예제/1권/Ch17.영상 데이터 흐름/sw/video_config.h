/*
 * video_config.h
 * Zybo Z7-20 영상처리 시스템 설정 파라미터
 * 1권 Chapter 17 -- 영상 데이터 흐름
 *
 * 사용 방법:
 *   #include "video_config.h"
 *   해상도 선택: VIDEO_VGA / VIDEO_HD / VIDEO_FHD 중 하나를 #define
 *
 * 기본값: VIDEO_HD (1280x720 @ 60Hz)
 */

#ifndef VIDEO_CONFIG_H
#define VIDEO_CONFIG_H

#include <stdint.h>

/* ──────────────────────────────────────────────
 * 해상도 설정 (하나만 활성화)
 * ────────────────────────────────────────────── */
/* #define VIDEO_VGA  */  /* 640x480  @ 60Hz */
#define   VIDEO_HD        /* 1280x720 @ 60Hz (기본) */
/* #define VIDEO_FHD  */  /* 1920x1080 @ 60Hz */

#ifdef VIDEO_VGA
  #define VID_H_ACTIVE   640
  #define VID_V_ACTIVE   480
  #define VID_PIXEL_CLK  25200000UL   /* 25.2 MHz */
#elif defined(VIDEO_HD)
  #define VID_H_ACTIVE   1280
  #define VID_V_ACTIVE   720
  #define VID_PIXEL_CLK  74250000UL   /* 74.25 MHz */
#elif defined(VIDEO_FHD)
  #define VID_H_ACTIVE   1920
  #define VID_V_ACTIVE   1080
  #define VID_PIXEL_CLK  148500000UL  /* 148.5 MHz */
#else
  #error "해상도 정의 없음: VIDEO_VGA / VIDEO_HD / VIDEO_FHD 중 하나를 선택하세요."
#endif

/* 픽셀 형식 */
#define VID_BYTES_PER_PIXEL   3       /* RGB888 */
#define VID_BITS_PER_CHANNEL  8

/* 프레임 크기 계산 (바이트) */
#define VID_FRAME_BYTES  \
    ((uint32_t)VID_H_ACTIVE * VID_V_ACTIVE * VID_BYTES_PER_PIXEL)

/* 초당 데이터량 (bytes/sec, 60fps 기준) */
#define VID_BANDWIDTH_BPS \
    ((uint64_t)VID_H_ACTIVE * VID_V_ACTIVE * 60ULL * VID_BYTES_PER_PIXEL)

/* ──────────────────────────────────────────────
 * DDR Frame Buffer 기본 주소 (PS 메모리 맵 기준)
 * 256MB 위치 이상에 배치하여 PS 코드/데이터와 충돌 방지
 * ────────────────────────────────────────────── */
#define FRAME_BUF_BASE_0   0x10000000UL   /* 프레임 버퍼 0 */
#define FRAME_BUF_BASE_1   (FRAME_BUF_BASE_0 + VID_FRAME_BYTES + 0x1000UL)

#endif /* VIDEO_CONFIG_H */
