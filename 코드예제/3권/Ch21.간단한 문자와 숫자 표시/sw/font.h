/**
 * font.h
 * 8×8 Bitmap Font 헤더
 * Zybo Z7-20 Bare-metal 환경 (Vitis / Xilinx SDK)
 *
 * 지원 문자: ASCII 0x20(공백) ~ 0x7E(~)
 * 폰트 크기: 8×8 픽셀 (1문자 = 8바이트)
 * 포맷: 각 바이트가 한 행, MSB가 왼쪽 픽셀
 */

#ifndef FONT_H
#define FONT_H

#include <stdint.h>

/* ── 폰트 상수 ───────────────────────────────────────────── */
#define FONT_W          8   /* 문자 너비  (픽셀) */
#define FONT_H          8   /* 문자 높이  (픽셀) */
#define FONT_CHAR_GAP   1   /* 문자 사이 간격 (픽셀) */
#define FONT_LINE_GAP   2   /* 줄 사이 간격  (픽셀) */
#define FONT_FIRST_CHAR 0x20  /* 테이블 첫 번째 문자 (공백) */
#define FONT_LAST_CHAR  0x7E  /* 테이블 마지막 문자 (~) */
#define FONT_NUM_CHARS  (FONT_LAST_CHAR - FONT_FIRST_CHAR + 1)

/* ── 폰트 테이블 선언 (font.c에 정의) ───────────────────── */
extern const uint8_t font8x8[FONT_NUM_CHARS][FONT_H];

/* ── 공개 함수 선언 ──────────────────────────────────────── */

/**
 * font_draw_char() — 단일 문자 렌더링
 * @param x, y  : 문자 좌상단 좌표
 * @param ch    : ASCII 문자 (0x20~0x7E)
 * @param fg    : 전경색 (XRGB8888)
 * @param bg    : 배경색 (0=투명, 비0=배경 블록 채우기)
 * @param scale : 확대 배율 (1~4, 1=원본 8×8, 2=16×16 등)
 */
void font_draw_char(int x, int y, char ch,
                    uint32_t fg, uint32_t bg, int scale);

/**
 * font_draw_string() — 문자열 렌더링
 * @param x, y  : 문자열 시작 좌표 (첫 문자 좌상단)
 * @param str   : 널 종료 ASCII 문자열
 * @param fg    : 전경색
 * @param bg    : 배경색 (0=투명)
 * @param scale : 확대 배율
 */
void font_draw_string(int x, int y, const char *str,
                      uint32_t fg, uint32_t bg, int scale);

/**
 * font_string_width() — 문자열 너비 계산 (픽셀)
 * 텍스트 배치 중앙 정렬에 사용
 */
int font_string_width(const char *str, int scale);

/**
 * font_char_height() — 문자 높이 계산 (픽셀)
 */
int font_char_height(int scale);

/**
 * int_to_str() — 정수를 10진수 문자열로 변환
 * stdlib sprintf 없이 사용 가능 (경량 구현)
 * @param val     : 변환할 정수 (0 이상)
 * @param buf     : 출력 버퍼
 * @param buf_size: 버퍼 크기
 */
void int_to_str(int val, char *buf, int buf_size);

/**
 * float_to_pct_str() — 부동소수점을 "NN%" 또는 "N.N%" 문자열로 변환
 * @param val     : 0.0~1.0 범위 값
 * @param buf     : 출력 버퍼 (최소 8바이트)
 * @param buf_size: 버퍼 크기
 */
void float_to_pct_str(float val, char *buf, int buf_size);

#endif /* FONT_H */
