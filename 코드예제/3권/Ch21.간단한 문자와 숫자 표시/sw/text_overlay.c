/**
 * text_overlay.c
 * CNN 결과 텍스트 Overlay 고수준 함수
 * Zybo Z7-20 Bare-metal 환경
 *
 * font.h/c와 overlay.h/c에 의존
 */

#include "font.h"
#include "overlay.h"
#include <string.h>

/* ── 내부 상수 ───────────────────────────────────────────── */
#define STATUS_BAR_Y    (FB_HEIGHT - 24)   /* 하단 상태 표시줄 Y */
#define STATUS_BAR_H    24                 /* 상태 표시줄 높이   */
#define TEXT_SCALE      2                  /* 기본 텍스트 확대 배율 */
#define LABEL_SCALE     1                  /* 클래스 레이블 배율  */
#define CONF_BAR_W      80                 /* 신뢰도 막대 최대 너비 */

/* ── 클래스 이름 테이블 (MNIST 10클래스) ─────────────────── */
static const char *g_class_names[10] = {
    "ZERO", "ONE", "TWO", "THREE", "FOUR",
    "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"
};

/* ── 신뢰도 색상 결정 ────────────────────────────────────── */
static uint32_t confidence_color(float conf)
{
    if      (conf >= 0.90f) return COLOR_GREEN;
    else if (conf >= 0.70f) return COLOR_YELLOW;
    else                    return COLOR_RED;
}

/* ── 공개 함수 구현 ──────────────────────────────────────── */

/**
 * overlay_draw_class_label() — ROI 아래 분류 결과 표시
 * @param x, y      : 텍스트 시작 좌표
 * @param class_id  : 분류 클래스 인덱스 (0~9)
 * @param confidence: 신뢰도 (0.0~1.0)
 */
void overlay_draw_class_label(int x, int y,
                              int class_id, float confidence)
{
    char buf[32];
    char pct[8];

    /* 신뢰도를 퍼센트 문자열로 변환 */
    float_to_pct_str(confidence, pct, sizeof(pct));

    /* "Cls:7 Conf:98%" 형태 문자열 생성 */
    /* (snprintf 없이 직접 조합) */
    const char *cls_prefix = "Cls:";
    const char *conf_prefix = " Conf:";
    int idx = 0;

    /* "Cls:" 복사 */
    for (int i = 0; cls_prefix[i] && idx < 28; i++)
        buf[idx++] = cls_prefix[i];

    /* 클래스 번호 (0~9 한 자리) */
    if (class_id >= 0 && class_id <= 9)
        buf[idx++] = '0' + class_id;
    else
        buf[idx++] = '?';

    /* " Conf:" 복사 */
    for (int i = 0; conf_prefix[i] && idx < 28; i++)
        buf[idx++] = conf_prefix[i];

    /* 퍼센트 복사 */
    for (int i = 0; pct[i] && idx < 31; i++)
        buf[idx++] = pct[i];
    buf[idx] = '\0';

    /* 텍스트 너비 계산 후 배경 박스 그리기 */
    int tw = font_string_width(buf, LABEL_SCALE);
    int th = font_char_height(LABEL_SCALE);
    overlay_fill_rect(x, y, tw + 4, th + 2, 0x00202020);  /* 어두운 배경 */

    /* 텍스트 렌더링 */
    uint32_t color = confidence_color(confidence);
    font_draw_string(x + 2, y + 1, buf, color, 0, LABEL_SCALE);
}

/**
 * overlay_draw_confidence_bar() — 신뢰도 막대 그래프 표시
 * @param x, y       : 막대 좌상단 좌표
 * @param confidence : 0.0~1.0
 * @param bar_width  : 막대 최대 너비 (픽셀)
 */
void overlay_draw_confidence_bar(int x, int y,
                                 float confidence, int bar_width)
{
    int filled = (int)(confidence * bar_width + 0.5f);
    if (filled > bar_width) filled = bar_width;
    if (filled < 0)         filled = 0;

    /* 배경(빈 막대) */
    overlay_fill_rect(x, y, bar_width, 8, 0x00404040);
    /* 채워진 막대 */
    if (filled > 0) {
        uint32_t color = confidence_color(confidence);
        overlay_fill_rect(x, y, filled, 8, color);
    }
    /* 테두리 */
    overlay_draw_box(x - 1, y - 1, bar_width + 2, 10, 0x00888888, 1);
}

/**
 * overlay_draw_fps_display() — 하단 FPS/Latency 표시
 * @param fps        : 초당 프레임 수
 * @param latency_ms : 처리 지연 시간 (ms)
 */
void overlay_draw_fps_display(float fps, float latency_ms)
{
    char buf[48];
    char fps_str[8];
    char lat_str[8];

    /* fps 정수부만 사용 */
    int fps_int = (int)(fps + 0.5f);
    int lat_int = (int)(latency_ms + 0.5f);

    int_to_str(fps_int, fps_str, sizeof(fps_str));
    int_to_str(lat_int, lat_str, sizeof(lat_str));

    /* "FPS:25  Lat:40ms" 문자열 조합 */
    int idx = 0;
    const char *parts[] = { "FPS:", fps_str, "  Lat:", lat_str, "ms", NULL };
    for (int p = 0; parts[p]; p++)
        for (int i = 0; parts[p][i] && idx < 46; i++)
            buf[idx++] = parts[p][i];
    buf[idx] = '\0';

    /* 하단 상태 표시줄 배경 */
    overlay_fill_rect(0, STATUS_BAR_Y, FB_WIDTH, STATUS_BAR_H, 0x00101820);

    /* FPS 텍스트 */
    font_draw_string(10, STATUS_BAR_Y + 4, buf, COLOR_CYAN, 0, LABEL_SCALE);
}

/**
 * overlay_draw_status_bar() — 하단 시스템 상태 표시
 * @param status_ok : 1=정상, 0=오류
 */
void overlay_draw_status_bar(int status_ok)
{
    const char *msg = status_ok ? "STATUS: OK" : "STATUS: ERROR";
    uint32_t color  = status_ok ? COLOR_GREEN   : COLOR_RED;

    /* 오른쪽 정렬로 배치 */
    int tw = font_string_width(msg, LABEL_SCALE);
    int rx = FB_WIDTH - tw - 10;
    font_draw_string(rx, STATUS_BAR_Y + 4, msg, color, 0, LABEL_SCALE);
}

/**
 * overlay_update_cnn_result() — CNN 결과 전체 Overlay 갱신
 * 매 프레임 CNN 추론 완료 후 호출
 *
 * @param roi_x, roi_y : ROI 좌상단 좌표
 * @param roi_w, roi_h : ROI 너비, 높이
 * @param class_id     : 분류 결과 (0~9)
 * @param confidence   : 신뢰도 (0.0~1.0)
 * @param fps          : 현재 FPS
 * @param latency_ms   : 현재 처리 지연 (ms)
 */
void overlay_update_cnn_result(int roi_x, int roi_y,
                               int roi_w, int roi_h,
                               int class_id, float confidence,
                               float fps, float latency_ms)
{
    /* 1. 이전 ROI 레이블 영역 지우기 (ROI 아래쪽 20픽셀) */
    overlay_clear_region(roi_x, roi_y + roi_h,
                         roi_w + 20, 20);

    /* 2. ROI 박스: 신뢰도에 따른 색상 */
    uint32_t box_color = confidence_color(confidence);
    overlay_draw_box(roi_x, roi_y, roi_w, roi_h, box_color, 3);

    /* 3. 클래스 레이블 (ROI 아래) */
    overlay_draw_class_label(roi_x, roi_y + roi_h + 2,
                             class_id, confidence);

    /* 4. 신뢰도 막대 (레이블 아래) */
    overlay_draw_confidence_bar(roi_x, roi_y + roi_h + 16,
                                confidence, CONF_BAR_W);

    /* 5. 하단 상태 표시줄 */
    overlay_draw_fps_display(fps, latency_ms);
    overlay_draw_status_bar(1);  /* 정상 상태 */

    /* 6. Cache Flush */
    overlay_flush();
}
