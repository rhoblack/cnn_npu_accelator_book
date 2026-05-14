/*
 * video_debug.h
 * Zybo Z7-20 영상 시스템 디버깅 유틸리티 헤더
 * 1권 Chapter 19 -- Video Stream 관찰과 ILA 디버깅
 */

#ifndef VIDEO_DEBUG_H
#define VIDEO_DEBUG_H

#include "xil_types.h"

/* VDMA 상태 출력 (MM2S + S2MM) */
void print_vdma_status(u32 vdma_base_addr);

/* VDMA 전체 보고 + ILA 진단 가이드 출력 */
void vdma_debug_full_report(u32 vdma_base_addr);

#endif /* VIDEO_DEBUG_H */
