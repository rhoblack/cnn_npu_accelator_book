/**
 * hdmi_overlay_manager.h
 * CNN 결과 HDMI Overlay 통합 관리자 헤더
 * Zybo Z7-20 Bare-metal 환경
 */

#ifndef HDMI_OVERLAY_MANAGER_H
#define HDMI_OVERLAY_MANAGER_H

#include <stdint.h>
#include "overlay.h"   /* COLOR_*, FB_WIDTH, FB_HEIGHT */
#include "font.h"      /* font_draw_string() */

/* ── 시스템 상태 코드 ────────────────────────────────────── */
typedef enum {
    SYS_OK          = 0,  /* 정상 (신뢰도 ≥ 70%) */
    SYS_LOW_CONF    = 1,  /* 경고 (신뢰도 < 70%) */
    SYS_DMA_ERR     = 2,  /* DMA 오류 */
    SYS_CNN_TIMEOUT = 3,  /* CNN 타임아웃 */
    SYS_WAIT        = 4   /* 대기 중 */
} sys_status_t;

/* ── CNN 결과 구조체 ─────────────────────────────────────── */
typedef struct {
    int     class_id;       /* 분류 클래스 (0~9)        */
    float   confidence;     /* 최대 Softmax (0.0~1.0)   */
    int     raw_score[10];  /* 모든 클래스 원시 점수     */
    uint32_t latency_us;    /* CNN 처리 시간 (us)        */
} cnn_result_t;

/* ── 처리 시간 구조체 ────────────────────────────────────── */
typedef struct {
    uint32_t cnn_us;    /* CNN Accelerator 실행 시간 (us) */
    uint32_t dma_us;    /* AXI DMA 전송 시간 (us)         */
    uint32_t total_us;  /* 전체 파이프라인 시간 (us)       */
    /* Zynq Global Timer 타임스탬프 (내부용) */
    uint64_t t_preproc_start;
    uint64_t t_preproc_end;
    uint64_t t_cnn_start;
    uint64_t t_cnn_end;
} timing_t;

/* ── FPS 카운터 구조체 ───────────────────────────────────── */
typedef struct {
    uint64_t last_time;    /* 직전 프레임 타임스탬프    */
    float    fps;          /* 현재 FPS (이동 평균)      */
    int      frame_count;  /* 누적 프레임 수            */
} fps_counter_t;

/* ── ROI 구조체 (Ch11과 동일) ─────────────────────────────── */
typedef struct {
    uint32_t x, y, w, h;
} roi_t;

/* ── Overlay 상태 ────────────────────────────────────────── */
typedef struct {
    sys_status_t status;
    int          class_id;
    float        confidence;
} overlay_state_t;

/* ── 공개 함수 ───────────────────────────────────────────── */

/** 초기화 */
void overlay_manager_init(uint32_t fb_base);

/** FPS 카운터 초기화/업데이트 */
void  fps_counter_init(fps_counter_t *fc);
float fps_update(fps_counter_t *fc);

/** 코너 마커 그리기 (arm_len=0이면 ROI 크기의 20% 자동 설정) */
void overlay_draw_corner_markers(int x, int y, int w, int h,
                                 uint32_t color, int arm_len);

/** 시스템 상태 표시 */
void overlay_update_status(sys_status_t status, const char *detail_msg);

/** 처리 시간 패널 표시 */
void overlay_draw_processing_time(const timing_t *t);

/** FPS 표시 (하단 좌측) */
void overlay_draw_fps(float fps);

/** Top-3 클래스 리스트 표시 (우측 패널) */
void overlay_draw_top3(const cnn_result_t *result);

/** 전체 Overlay 갱신 (매 프레임 호출) */
void overlay_update_full(const roi_t *roi,
                         const cnn_result_t *result,
                         const timing_t *timing,
                         float fps);

#endif /* HDMI_OVERLAY_MANAGER_H */
