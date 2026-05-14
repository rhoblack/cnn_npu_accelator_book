/**
 * hdmi_overlay_manager.c
 * CNN 결과 HDMI Overlay 통합 관리자
 * Zybo Z7-20 Bare-metal 환경
 *
 * 의존성:
 *   - overlay.h/c  (Ch20: draw_box, fill_rect, flush)
 *   - font.h/c     (Ch21: draw_char, draw_string, int_to_str)
 *   - text_overlay.c (Ch21: draw_class_label, draw_fps)
 *   - xtime_l.h    (Xilinx Timer)
 */

#include "hdmi_overlay_manager.h"
#include "overlay.h"
#include "font.h"
#include "xtime_l.h"
#include <string.h>

/* ── 내부 상태 ───────────────────────────────────────────── */
static overlay_state_t g_state;          /* 현재 Overlay 상태  */
static fps_counter_t   g_fps;            /* FPS 카운터         */
static int             g_initialized = 0;/* 초기화 플래그      */

/* ── 초기화 ──────────────────────────────────────────────── */

void overlay_manager_init(uint32_t fb_base)
{
    overlay_init(fb_base);
    memset(&g_state, 0, sizeof(g_state));
    memset(&g_fps,   0, sizeof(g_fps));
    g_state.status = SYS_WAIT;
    g_initialized  = 1;
    /* 시작 화면: 검정 배경 + 버전 정보 */
    overlay_fill_rect(0, 0, FB_WIDTH, FB_HEIGHT, COLOR_BLACK);
    font_draw_string(10, 10, "CNN Demo v1.0  Zybo Z7-20",
                     COLOR_WHITE, 0, 1);
    overlay_flush();
}

/* ── FPS 카운터 ──────────────────────────────────────────── */

void fps_counter_init(fps_counter_t *fc)
{
    if (!fc) return;
    XTime_GetTime(&fc->last_time);
    fc->fps         = 0.0f;
    fc->frame_count = 0;
}

float fps_update(fps_counter_t *fc)
{
    if (!fc) return 0.0f;

    XTime now;
    XTime_GetTime(&now);

    if (fc->frame_count > 0) {
        /* 경과 시간 (us) */
        float dt_us = (float)(now - fc->last_time)
                    * 1000000.0f / (float)COUNTS_PER_SECOND;
        if (dt_us > 0.0f) {
            float inst = 1000000.0f / dt_us;
            /* 이동 평균 (alpha=0.1: 급격한 변동 완화) */
            fc->fps = (fc->frame_count == 1)
                    ? inst
                    : fc->fps * 0.9f + inst * 0.1f;
        }
    }

    fc->last_time = now;
    fc->frame_count++;
    return fc->fps;
}

/* ── 신뢰도 색상 ─────────────────────────────────────────── */

static uint32_t conf_color(float conf)
{
    if      (conf >= 0.90f) return COLOR_GREEN;
    else if (conf >= 0.70f) return COLOR_YELLOW;
    else                    return COLOR_RED;
}

/* ── 코너 마커 그리기 ────────────────────────────────────── */

void overlay_draw_corner_markers(int x, int y, int w, int h,
                                 uint32_t color, int arm_len)
{
    int x1 = x + w - 1;
    int y1 = y + h - 1;

    /* arm_len이 0이면 ROI 크기의 20%로 자동 설정 */
    if (arm_len <= 0) {
        arm_len = (w < h ? w : h) / 5;
        if (arm_len < 10) arm_len = 10;
    }

    /* 좌상단 */
    overlay_draw_hline(x,            x + arm_len, y,  color, 2);
    overlay_draw_vline(x,            y,  y + arm_len, color, 2);
    /* 우상단 */
    overlay_draw_hline(x1 - arm_len, x1,          y,  color, 2);
    overlay_draw_vline(x1,           y,  y + arm_len, color, 2);
    /* 좌하단 */
    overlay_draw_hline(x,            x + arm_len, y1, color, 2);
    overlay_draw_vline(x,  y1 - arm_len,          y1, color, 2);
    /* 우하단 */
    overlay_draw_hline(x1 - arm_len, x1,          y1, color, 2);
    overlay_draw_vline(x1, y1 - arm_len,           y1, color, 2);
}

/* ── 상태 표시 ───────────────────────────────────────────── */

void overlay_update_status(sys_status_t status,
                           const char *detail_msg)
{
    static const char *msgs[] = {
        "STATUS: OK", "CONF LOW",
        "DMA ERR",    "CNN TIMEOUT", "WAITING"
    };
    static const uint32_t colors[] = {
        0x0000FF00UL, 0x00FFFF00UL,
        0x00FF0000UL, 0x00FF0000UL, 0x00FFFFFFUL
    };

    if ((unsigned)status >= 5) status = SYS_WAIT;

    int bar_y = FB_HEIGHT - 24;
    int rx    = FB_WIDTH - 100;

    /* 이전 상태 지우기 */
    overlay_clear_region(rx, bar_y, 100, 24);

    /* 상태 문자열 */
    font_draw_string(rx, bar_y + 4,
                     msgs[status], colors[status], 0, 1);

    /* 상세 메시지 (오류 시, 두 번째 줄) */
    if (status != SYS_OK && detail_msg) {
        font_draw_string(rx, bar_y + 14,
                         detail_msg, 0x00FF4444UL, 0, 1);
    }
}

/* ── 처리 시간 표시 ──────────────────────────────────────── */

void overlay_draw_processing_time(const timing_t *t)
{
    if (!t) return;

    char buf[8];
    int x   = FB_WIDTH - 135;
    int y   = 80;
    int box_h = 65;

    /* 배경 박스 */
    overlay_fill_rect(x, y, 130, box_h, 0x00101820UL);
    overlay_draw_box(x, y, 130, box_h, 0x00555555UL, 1);

    /* 제목 */
    font_draw_string(x + 3, y + 3, "Processing:", COLOR_WHITE, 0, 1);

    /* CNN 시간 */
    uint32_t cnn_ms = t->cnn_us / 1000;
    int_to_str((int)cnn_ms, buf, sizeof(buf));
    font_draw_string(x + 3,  y + 15, "CNN:", COLOR_CYAN, 0, 1);
    font_draw_string(x + 43, y + 15, buf,    COLOR_WHITE, 0, 1);
    font_draw_string(x + 75, y + 15, "ms",   COLOR_WHITE, 0, 1);

    /* DMA 시간 */
    uint32_t dma_ms = t->dma_us / 1000;
    int_to_str((int)dma_ms, buf, sizeof(buf));
    font_draw_string(x + 3,  y + 26, "DMA:", COLOR_CYAN, 0, 1);
    font_draw_string(x + 43, y + 26, buf,    COLOR_WHITE, 0, 1);
    font_draw_string(x + 75, y + 26, "ms",   COLOR_WHITE, 0, 1);

    /* 총 시간 */
    uint32_t total_ms = (t->total_us) / 1000;
    int_to_str((int)total_ms, buf, sizeof(buf));
    font_draw_string(x + 3,  y + 37, "Total:", COLOR_YELLOW, 0, 1);
    font_draw_string(x + 55, y + 37, buf,      COLOR_YELLOW, 0, 1);
    font_draw_string(x + 87, y + 37, "ms",     COLOR_YELLOW, 0, 1);
}

/* ── FPS 표시 ────────────────────────────────────────────── */

void overlay_draw_fps(float fps)
{
    char buf[8];
    int fps_int = (int)(fps + 0.5f);
    if (fps_int < 0)   fps_int = 0;
    if (fps_int > 999) fps_int = 999;

    int_to_str(fps_int, buf, sizeof(buf));

    /* 하단 좌측 */
    int bar_y = FB_HEIGHT - 24;
    overlay_clear_region(0, bar_y, 90, 24);
    overlay_fill_rect(0, bar_y, 90, 24, 0x00101820UL);
    font_draw_string(4,  bar_y + 4, "FPS:", COLOR_CYAN, 0, 1);
    font_draw_string(40, bar_y + 4, buf,    COLOR_WHITE, 0, 1);
}

/* ── Top-3 클래스 리스트 표시 ────────────────────────────── */

void overlay_draw_top3(const cnn_result_t *result)
{
    if (!result) return;

    int x = FB_WIDTH - 135;
    int y = 155;
    int box_h = 58;

    /* 배경 */
    overlay_fill_rect(x, y, 130, box_h, 0x00101820UL);
    overlay_draw_box(x, y, 130, box_h, 0x00555555UL, 1);
    font_draw_string(x + 3, y + 3, "Top-3:", COLOR_WHITE, 0, 1);

    /* 상위 3개 클래스 정렬 (간단 버전: raw_score 최대 3개 찾기) */
    int top3[3] = {-1, -1, -1};
    int top3_val[3] = {-999, -999, -999};

    for (int c = 0; c < 10; c++) {
        int s = result->raw_score[c];
        if (s > top3_val[0]) {
            top3_val[2]=top3_val[1]; top3[2]=top3[1];
            top3_val[1]=top3_val[0]; top3[1]=top3[0];
            top3_val[0]=s;           top3[0]=c;
        } else if (s > top3_val[1]) {
            top3_val[2]=top3_val[1]; top3[2]=top3[1];
            top3_val[1]=s;           top3[1]=c;
        } else if (s > top3_val[2]) {
            top3_val[2]=s;           top3[2]=c;
        }
    }

    /* Top-3 표시 */
    static const uint32_t rank_colors[3] = {
        0x0000FF00UL,   /* 1위: 초록 */
        0x00FFFF00UL,   /* 2위: 노랑 */
        0x00888888UL    /* 3위: 회색 */
    };
    static const char *rank_prefix[3] = { "1.", "2.", "3." };

    for (int r = 0; r < 3; r++) {
        if (top3[r] < 0) continue;
        char line[20];
        /* "1.7: 98%" 형태 */
        char pct[6];
        int raw_pct = (top3_val[r] + 128) * 100 / 255;
        if (raw_pct < 0)   raw_pct = 0;
        if (raw_pct > 100) raw_pct = 100;
        int_to_str(raw_pct, pct, sizeof(pct));

        int idx = 0;
        for (int i = 0; rank_prefix[r][i]; i++) line[idx++] = rank_prefix[r][i];
        line[idx++] = '0' + top3[r];
        line[idx++] = ':'; line[idx++] = ' ';
        for (int i = 0; pct[i]; i++) line[idx++] = pct[i];
        line[idx++] = '%'; line[idx] = '\0';

        font_draw_string(x + 3, y + 14 + r * 13,
                         line, rank_colors[r], 0, 1);
    }
}

/* ── 전체 Overlay 갱신 ───────────────────────────────────── */

void overlay_update_full(const roi_t *roi,
                         const cnn_result_t *result,
                         const timing_t *timing,
                         float fps)
{
    if (!g_initialized || !roi || !result) return;

    /* 1. 이전 ROI 주변 영역 지우기 */
    /* ROI 박스 영역 + 아래 레이블 영역 */
    overlay_clear_region(roi->x - 4, roi->y - 4,
                         roi->w + 8, roi->h + 35);

    /* 2. ROI 박스 (코너 마커 방식) */
    uint32_t box_color = conf_color(result->confidence);
    overlay_draw_corner_markers((int)roi->x, (int)roi->y,
                                (int)roi->w, (int)roi->h,
                                box_color, 0);  /* arm_len=0: 자동 */

    /* 3. 클래스 레이블 (ROI 아래) */
    char lbl[24];
    char pct[8];
    float_to_pct_str(result->confidence, pct, sizeof(pct));
    int li = 0;
    const char *p1 = "Cls:";
    for (int i=0; p1[i]; i++) lbl[li++]=p1[i];
    lbl[li++] = (result->class_id>=0 && result->class_id<=9)
                ? ('0'+result->class_id) : '?';
    lbl[li++]=' '; lbl[li++]='C'; lbl[li++]='o';
    lbl[li++]='n'; lbl[li++]='f'; lbl[li++]=':';
    for (int i=0; pct[i]; i++) lbl[li++]=pct[i];
    lbl[li]='\0';

    int tw = font_string_width(lbl, 1);
    overlay_fill_rect((int)roi->x, (int)(roi->y + roi->h + 2),
                      tw + 4, 10, 0x00202020UL);
    font_draw_string((int)roi->x + 2, (int)(roi->y + roi->h + 3),
                     lbl, box_color, 0, 1);

    /* 4. 신뢰도 막대 */
    int bar_x = (int)roi->x;
    int bar_y = (int)(roi->y + roi->h + 16);
    int filled = (int)(result->confidence * 80.0f + 0.5f);
    overlay_fill_rect(bar_x, bar_y, 80, 6, 0x00404040UL);
    if (filled > 0)
        overlay_fill_rect(bar_x, bar_y, filled, 6, box_color);
    overlay_draw_box(bar_x-1, bar_y-1, 82, 8, 0x00555555UL, 1);

    /* 5. Top-3 리스트 (우측) */
    overlay_draw_top3(result);

    /* 6. 처리 시간 패널 */
    if (timing)
        overlay_draw_processing_time(timing);

    /* 7. 하단 상태 표시줄 */
    int sb_y = FB_HEIGHT - 24;
    overlay_fill_rect(0, sb_y, FB_WIDTH, 24, 0x00101820UL);
    overlay_draw_fps(fps);

    /* 지연 시간 */
    char lat[8];
    uint32_t lat_ms = timing ? timing->total_us / 1000 : 0;
    int_to_str((int)lat_ms, lat, sizeof(lat));
    font_draw_string(90, sb_y + 4, "Lat:", COLOR_CYAN, 0, 1);
    font_draw_string(126, sb_y + 4, lat,   COLOR_WHITE, 0, 1);
    font_draw_string(150, sb_y + 4, "ms",  COLOR_WHITE, 0, 1);

    /* 중앙 버전 정보 */
    int vw = font_string_width("MNIST Demo", 1);
    font_draw_string((FB_WIDTH - vw)/2, sb_y + 4,
                     "MNIST Demo", 0x00888888UL, 0, 1);

    /* 상태 표시 */
    sys_status_t sys = (result->confidence >= 0.70f) ? SYS_OK : SYS_LOW_CONF;
    overlay_update_status(sys, NULL);

    /* 8. Cache Flush */
    overlay_flush();
}
