/**
 * performance_timer.h
 * Ch23. 성능 측정 — Zynq-7020 타이머 기반 성능 측정 헤더
 *
 * 사용 방법:
 *   #include "performance_timer.h"
 *   perf_timer_init();
 *   PERF_START(0);
 *   // ... 측정 대상 코드 ...
 *   PERF_STOP(0);
 *   perf_print_report();
 */

#ifndef PERFORMANCE_TIMER_H
#define PERFORMANCE_TIMER_H

#include "xtime_l.h"
#include "xil_printf.h"
#include "xil_cache.h"

/* ─── 측정 채널 정의 ───────────────────────────────────────── */
#define PERF_CH_FRAME_TOTAL  0   /* 전체 Frame Latency */
#define PERF_CH_ROI          1   /* ROI + Resize + Quantization */
#define PERF_CH_DMA_IN       2   /* Input DMA (MM2S) */
#define PERF_CH_CNN_CORE     3   /* CNN Core 실행 */
#define PERF_CH_DMA_OUT      4   /* Output DMA (S2MM) */
#define PERF_CH_OVERLAY      5   /* Overlay 업데이트 */
#define PERF_CH_VDMA_FRAME   6   /* VDMA 프레임 간격 */
#define PERF_NUM_CHANNELS    7

/* ─── 통계 구조체 ──────────────────────────────────────────── */
typedef struct {
    double sum_us;       /* 누적합 (마이크로초) */
    double min_us;       /* 최솟값 */
    double max_us;       /* 최댓값 */
    u32    count;        /* 샘플 수 */
    XTime  t_start;      /* 시작 타임스탬프 (내부용) */
} PerfChannel;

/* ─── 전역 성능 데이터 ─────────────────────────────────────── */
typedef struct {
    PerfChannel ch[PERF_NUM_CHANNELS];
    u32  processed_frames;  /* 처리된 프레임 수 */
    u32  skipped_frames;    /* 건너뛴 프레임 수 */
    double actual_fps;      /* 실측 FPS */
} PerfData;

extern PerfData g_perf;

/* ─── 매크로 ───────────────────────────────────────────────── */
#define PERF_START(ch) XTime_GetTime(&g_perf.ch[ch].t_start)

#define PERF_STOP(ch) do { \
    XTime _t_end; \
    XTime_GetTime(&_t_end); \
    double _elapsed = (double)(_t_end - g_perf.ch[ch].t_start) \
                      / ((double)COUNTS_PER_SECOND / 1e6); \
    g_perf.ch[ch].sum_us += _elapsed; \
    if (_elapsed < g_perf.ch[ch].min_us) g_perf.ch[ch].min_us = _elapsed; \
    if (_elapsed > g_perf.ch[ch].max_us) g_perf.ch[ch].max_us = _elapsed; \
    g_perf.ch[ch].count++; \
} while(0)

/* ─── 함수 선언 ────────────────────────────────────────────── */
void perf_timer_init(void);
void perf_reset_channel(int ch);
void perf_reset_all(void);
double perf_get_avg_us(int ch);
double perf_get_last_us(int ch);
void perf_print_channel(int ch, const char* name);
void perf_print_report(void);
void perf_measure_dma_bandwidth(u32 base_addr, u32 max_size);

#endif /* PERFORMANCE_TIMER_H */
