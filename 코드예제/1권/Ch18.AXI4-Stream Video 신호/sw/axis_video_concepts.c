/*
 * axis_video_concepts.c
 * AXI4-Stream Video 신호를 C 코드로 표현한 개념 모델
 * 1권 Chapter 18 -- AXI4-Stream Video 신호
 *
 * 주의: 이 파일은 실제 FPGA 하드웨어 동작이 아니라
 *       개념 이해를 위한 소프트웨어 모델이다.
 *       PC에서 직접 컴파일하여 실행 가능하다.
 *
 * 빌드: gcc -o axis_video_concepts axis_video_concepts.c
 * 실행: ./axis_video_concepts
 */

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define H_ACTIVE   8    /* 예시용 소규모 (실제: 1280) */
#define V_ACTIVE   4    /* 예시용 소규모 (실제: 720)  */
#define FRAME_PIXELS (H_ACTIVE * V_ACTIVE)

typedef struct {
    uint32_t tdata;   /* 24비트 RGB888 픽셀 값 */
    int      tvalid;  /* 유효한 픽셀 여부 */
    int      tready;  /* 수신 준비 여부 */
    int      tlast;   /* 라인의 마지막 픽셀 여부 */
    int      tuser;   /* 프레임의 첫 번째 픽셀 여부 */
} axis_video_beat_t;

/*
 * 영상 프레임을 AXI4-Stream Beat 스트림으로 변환한다.
 * (VDMA MM2S가 Frame Buffer -> AXI4-Stream 변환 시 이렇게 동작)
 */
void frame_to_axis_stream(
    const uint8_t frame[V_ACTIVE][H_ACTIVE][3],
    axis_video_beat_t *stream,
    int *count
) {
    *count = 0;

    for (int row = 0; row < V_ACTIVE; row++) {
        for (int col = 0; col < H_ACTIVE; col++) {
            axis_video_beat_t beat;

            /* TDATA: R[23:16] G[15:8] B[7:0] 패킹 */
            beat.tdata  = ((uint32_t)frame[row][col][0] << 16) |  /* R */
                          ((uint32_t)frame[row][col][1] << 8)  |  /* G */
                          ((uint32_t)frame[row][col][2]);          /* B */

            beat.tvalid = 1;  /* Active Video 구간 = 항상 valid */
            beat.tready = 1;  /* 여기서는 Backpressure 없다고 가정 */

            /* TLAST: 라인의 마지막 픽셀 */
            beat.tlast = (col == H_ACTIVE - 1) ? 1 : 0;

            /* TUSER: 프레임의 첫 번째 픽셀 */
            beat.tuser = (row == 0 && col == 0) ? 1 : 0;

            stream[(*count)++] = beat;
        }
        /* Horizontal Blank 구간: AXI4-Stream은 유효 데이터만 전송하므로
         * 스트림에 Blank Beat를 삽입하지 않는다. */
    }
}

/* 스트림 내용 출력 (최대 N개 Beat) */
void print_stream_head(const axis_video_beat_t *s, int n, int max_print)
{
    if (max_print > n) max_print = n;
    printf("Beat | TDATA(RGB) | TVALID | TREADY | TLAST | TUSER\n");
    printf("-----|-----------|--------|--------|-------|------\n");
    for (int i = 0; i < max_print; i++) {
        printf(" %3d | %06X    |   %d    |   %d    |   %d   |  %d\n",
               i,
               s[i].tdata & 0xFFFFFF,
               s[i].tvalid,
               s[i].tready,
               s[i].tlast,
               s[i].tuser);
    }
    if (n > max_print) {
        printf("  ... (%d more beats not shown)\n", n - max_print);
    }
}

/* Handshake 규칙 검증 (간단한 소프트웨어 모델) */
void verify_stream(const axis_video_beat_t *s, int n)
{
    int errors = 0;
    int frame_count = 0, line_count = 0;

    for (int i = 0; i < n; i++) {
        /* 규칙: TLAST=1이면 반드시 TVALID=1이어야 함 */
        if (s[i].tlast && !s[i].tvalid) {
            printf("[ERROR] Beat %d: TLAST=1이지만 TVALID=0\n", i);
            errors++;
        }
        /* 규칙: TUSER=1이면 반드시 TVALID=1이어야 함 */
        if (s[i].tuser && !s[i].tvalid) {
            printf("[ERROR] Beat %d: TUSER=1이지만 TVALID=0\n", i);
            errors++;
        }
        /* 카운팅 */
        if (s[i].tvalid && s[i].tready) {
            if (s[i].tuser) {
                frame_count++;
                line_count = 0;
            }
            if (s[i].tlast) {
                line_count++;
            }
        }
    }

    printf("[검증] 전체 Beat: %d, 프레임 수: %d, 라인 수: %d, 오류: %d\n",
           n, frame_count, line_count, errors);
    if (errors == 0)
        printf("[검증] PASS: AXI4-Stream 프로토콜 규칙 위반 없음\n");
}

int main(void)
{
    printf("=== AXI4-Stream Video 개념 모델 ===\n");
    printf("해상도: %d x %d (예시용 소규모)\n\n", H_ACTIVE, V_ACTIVE);

    /* 테스트 프레임 생성: 각 픽셀 = (row*16+col, col, 128) */
    uint8_t frame[V_ACTIVE][H_ACTIVE][3];
    for (int r = 0; r < V_ACTIVE; r++)
        for (int c = 0; c < H_ACTIVE; c++) {
            frame[r][c][0] = (uint8_t)(r * 16 + c);  /* R */
            frame[r][c][1] = (uint8_t)(c * 8);        /* G */
            frame[r][c][2] = 128;                      /* B (고정) */
        }

    /* Frame -> AXI4-Stream 변환 */
    axis_video_beat_t stream[FRAME_PIXELS];
    int count = 0;
    frame_to_axis_stream(frame, stream, &count);

    printf("생성된 AXI4-Stream Beat 수: %d (= %d x %d)\n\n",
           count, H_ACTIVE, V_ACTIVE);

    /* 첫 N개 Beat 출력 */
    print_stream_head(stream, count, H_ACTIVE + 2);

    printf("\n");
    /* 프로토콜 검증 */
    verify_stream(stream, count);

    return 0;
}
