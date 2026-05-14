/**
 * @file    cnn_input_buf.h
 * @brief   CNN Input Buffer 관리 — 더블 버퍼, DDR 기반
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch15. CNN Input Buffer 설계
 *
 * 사용법:
 *   1. cnn_input_buf_init() 호출
 *   2. cnn_input_buf_selftest() 로 하드웨어 검증
 *   3. cnn_input_buf_write(qdata, frame_id) 로 데이터 기록
 *   4. cnn_input_buf_get_read_addr() 로 DMA 소스 주소 획득
 *   5. DMA 완료 후 cnn_input_buf_swap() 호출
 */

#ifndef CNN_INPUT_BUF_H
#define CNN_INPUT_BUF_H

#include <stdint.h>
#include <string.h>
#include "xil_cache.h"
#include "xil_printf.h"

/* ============================================================
 *  CNN 입력 크기 상수
 * ============================================================ */
#define CNN_INPUT_H          28U          /**< 입력 높이 (pixels) */
#define CNN_INPUT_W          28U          /**< 입력 너비 (pixels) */
#define CNN_INPUT_BYTES      (CNN_INPUT_H * CNN_INPUT_W)  /**< 784 B */
#define CNN_INPUT_ALIGN      64U          /**< AXI DMA 정렬 단위 */
#define CNN_INPUT_ALIGNED    832U         /**< 정렬 후 크기 (ceil(784/64)*64) */
#define CNN_INPUT_PADDING    (CNN_INPUT_ALIGNED - CNN_INPUT_BYTES)  /**< 48 B */

/* ============================================================
 *  DDR Buffer 주소 (memory_map.h 기준)
 * ============================================================ */
#ifndef DDR_CNN_INPUT_BASE
#define DDR_CNN_INPUT_BASE   0x20000000U
#endif
#define CNN_INPUT_BUF_A      (DDR_CNN_INPUT_BASE + 0x0000U)  /**< 0x2000_0000 */
#define CNN_INPUT_BUF_B      (DDR_CNN_INPUT_BASE + 0x0400U)  /**< 0x2000_0400 */

/* ============================================================
 *  Buffer 상태 정의
 * ============================================================ */
typedef enum {
    BUF_IDLE   = 0,  /**< PS가 쓸 수 있는 상태 */
    BUF_READY  = 1,  /**< DMA 전송 대기 중 */
    BUF_IN_USE = 2   /**< CNN Accelerator 처리 중 */
} buf_state_t;

typedef struct {
    uint32_t    base_addr;  /**< DDR 기저 주소 */
    uint32_t    size;       /**< 유효 데이터 크기 (바이트) */
    buf_state_t state;      /**< 현재 상태 */
    uint32_t    frame_id;   /**< 이 버퍼에 담긴 프레임 ID */
} cnn_input_buf_t;

/* ============================================================
 *  공개 API
 * ============================================================ */

/**
 * @brief 더블 버퍼 초기화 — 시스템 시작 시 한 번 호출
 */
void cnn_input_buf_init(void);

/**
 * @brief Buffer 셀프 테스트 — 패턴 Write/Read 확인
 * @return  0 = 성공, -1 = 실패
 */
int cnn_input_buf_selftest(void);

/**
 * @brief INT8 784바이트를 CNN Input Buffer에 기록
 * @param  qdata    Ch14에서 생성한 INT8 배열 (784 B)
 * @param  frame_id 현재 프레임 번호
 * @return  0 = 성공, -1 = 버퍼 사용 중
 */
int cnn_input_buf_write(const int8_t *qdata, uint32_t frame_id);

/**
 * @brief 더블 버퍼 Swap — CNN 처리 완료 후 호출
 */
void cnn_input_buf_swap(void);

/**
 * @brief 현재 PS 쓰기 버퍼의 기저 주소 반환
 */
uint32_t cnn_input_buf_get_write_addr(void);

/**
 * @brief 현재 CNN 읽기 버퍼의 기저 주소 반환 (DMA 소스 주소)
 */
uint32_t cnn_input_buf_get_read_addr(void);

/**
 * @brief 주어진 주소가 CNN Input Buffer 범위 내인지 확인
 * @return  1 = 유효, 0 = 범위 초과
 */
int cnn_input_addr_valid(uint32_t addr);

/**
 * @brief Buffer 체크섬 계산 (디버깅용)
 * @param  buf_addr 버퍼 기저 주소
 */
int32_t cnn_input_buf_checksum(uint32_t buf_addr);

/**
 * @brief Buffer 내용을 UART로 28×28 격자 출력 (디버깅용)
 * @param  buf_addr 버퍼 기저 주소
 */
void cnn_input_buf_dump_uart(uint32_t buf_addr);

#endif /* CNN_INPUT_BUF_H */
