/*
 * video_filter_drv.h
 * Video Filter AXI4-Lite 드라이버 헤더 — MMIO 패턴 종합 예제
 * 1권 Chapter 11 — Memory-mapped I/O와 volatile
 *
 * 레지스터 맵 (베이스: VF_BASE_ADDR = 0x43C00000):
 *   0x00  CTRL   [4]=ENABLE, [1:0]=MODE (0=PASS,1=GRAY,2=THRESH,3=SOBEL)
 *   0x04  THRESH [7:0]=threshold value
 *   0x08  STATUS [1]=sobel_ovf(R), [0]=frame_active(R)
 *
 * 설계 원칙:
 *   - 모든 MMIO 포인터에 volatile 사용 (Xil_In32/Out32 내부 보장)
 *   - 비트 마스크와 오프셋은 매크로로 정의
 *   - Polling에 타이머 기반 Timeout 추가 (XTime)
 *   - Read-Modify-Write로 ENABLE 비트 보존
 */

#ifndef VIDEO_FILTER_DRV_H
#define VIDEO_FILTER_DRV_H

#include <stdint.h>

/* -- 베이스 주소 (Vivado Address Editor에서 확인 후 수정) --------------------*/
#define VF_BASE_ADDR    0x43C00000UL

/* -- 레지스터 오프셋 ----------------------------------------------------------*/
#define VF_CTRL_OFF     0x00UL
#define VF_THRESH_OFF   0x04UL
#define VF_STATUS_OFF   0x08UL

/* -- CTRL 비트 필드 ----------------------------------------------------------*/
#define VF_ENABLE_BIT   (1u << 4)    /* 비트 4: 필터 활성화 */
#define VF_MODE_MASK    (0x3u << 0)  /* 비트 [1:0]: 필터 모드 */
#define VF_MODE_SHIFT   0

/* -- STATUS 비트 필드 (읽기 전용) --------------------------------------------*/
#define VF_FRAME_ACTIVE (1u << 0)    /* 비트 0: 프레임 입력 활성 */
#define VF_SOBEL_OVF    (1u << 1)    /* 비트 1: Sobel 연산 오버플로 */

/* -- 비트 필드 추출 매크로 ---------------------------------------------------*/
#define GET_BITS(reg, start, end) \
    (((reg) >> (start)) & ((1U << ((end) - (start) + 1U)) - 1U))

/* -- 필터 모드 열거형 --------------------------------------------------------*/
typedef enum {
    VF_MODE_PASS   = 0,   /* 패스스루 (원본 출력) */
    VF_MODE_GRAY   = 1,   /* 그레이스케일 변환 */
    VF_MODE_THRESH = 2,   /* 이진화 (임계값 적용) */
    VF_MODE_SOBEL  = 3,   /* Sobel 엣지 검출 */
} vf_mode_t;

/* -- 함수 프로토타입 ----------------------------------------------------------*/
int  vf_init(uint8_t init_thresh);
void vf_enable(void);
void vf_disable(void);
void vf_set_mode(vf_mode_t mode);
void vf_set_threshold(uint8_t thresh);
int  vf_wait_frame_active(uint32_t timeout_ms);
void vf_print_status(void);

#endif /* VIDEO_FILTER_DRV_H */
