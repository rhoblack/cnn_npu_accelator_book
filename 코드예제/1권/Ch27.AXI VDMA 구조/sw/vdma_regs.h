/*
 * vdma_regs.h
 * AXI VDMA 레지스터 오프셋 및 비트 마스크 정의
 * 1권 Chapter 27 -- AXI VDMA 구조
 *
 * 참고 문서: PG020 AXI VDMA Product Guide (Xilinx/AMD)
 *
 * 사용 방법:
 *   #include "vdma_regs.h"
 *   VDMA_REG_WRITE(VDMA_BASE_ADDR, MM2S_VDMACR, VDMACR_RS);
 *   uint32_t sr = VDMA_REG_READ(VDMA_BASE_ADDR, S2MM_VDMASR);
 *
 * VDMA_BASE_ADDR:
 *   Vivado Address Editor에서 AXI VDMA IP에 할당된 주소 확인
 *   BSP xparameters.h: XPAR_AXI_VDMA_0_BASEADDR
 */

#ifndef VDMA_REGS_H
#define VDMA_REGS_H

#include <stdint.h>

/* ---------------------------------------------------------------
 * VDMA 기본 주소 (Vivado Address Editor에서 확인 후 수정)
 * BSP 자동 생성 값: XPAR_AXI_VDMA_0_BASEADDR (xparameters.h)
 * --------------------------------------------------------------- */
#ifndef VDMA_BASE_ADDR
#  ifdef XPAR_AXI_VDMA_0_BASEADDR
#    define VDMA_BASE_ADDR   XPAR_AXI_VDMA_0_BASEADDR
#  else
#    define VDMA_BASE_ADDR   0x43000000UL   /* 기본값 — 실제값으로 교체 */
#  endif
#endif

/* ---------------------------------------------------------------
 * MM2S 채널 레지스터 오프셋 (DDR Read → AXI4-Stream Video 출력)
 * --------------------------------------------------------------- */
#define MM2S_VDMACR           0x00u  /* Control Register */
#define MM2S_VDMASR           0x04u  /* Status Register */
#define MM2S_REG_INDEX        0x14u  /* Frame Store Index (Park Mode) */
#define MM2S_VSIZE            0x50u  /* Vertical Size    ★ 쓰면 전송 시작 */
#define MM2S_HSIZE            0x54u  /* Horizontal Size (bytes/line) */
#define MM2S_FRMDLY_STRIDE    0x58u  /* Frame Delay[28:24] + Stride[15:0] */
#define MM2S_START_ADDR_BASE  0x5Cu  /* Frame 0 주소. Frame n = 0x5C + 4n */

/* ---------------------------------------------------------------
 * S2MM 채널 레지스터 오프셋 (AXI4-Stream Video 입력 → DDR Write)
 * --------------------------------------------------------------- */
#define S2MM_VDMACR           0x30u  /* Control Register */
#define S2MM_VDMASR           0x34u  /* Status Register */
#define S2MM_REG_INDEX        0x44u  /* Frame Store Index (Park Mode) */
#define S2MM_VSIZE            0xA0u  /* Vertical Size    ★ 쓰면 전송 시작 */
#define S2MM_HSIZE            0xA4u  /* Horizontal Size (bytes/line) */
#define S2MM_FRMDLY_STRIDE    0xA8u  /* Frame Delay[28:24] + Stride[15:0] */
#define S2MM_START_ADDR_BASE  0xACu  /* Frame 0 주소. Frame n = 0xAC + 4n */

/* ---------------------------------------------------------------
 * Control Register (VDMACR) 비트 마스크
 * --------------------------------------------------------------- */
#define VDMACR_RS             (1u << 0)   /* Run/Stop: 1=Run, 0=Stop */
#define VDMACR_Circular_Park  (1u << 1)   /* 1=Circular Mode, 0=Park Mode */
#define VDMACR_Reset          (1u << 2)   /* SW Reset (자동 클리어) */
#define VDMACR_SkipEn         (1u << 3)   /* Frame Skip Enable */
#define VDMACR_FrmCnt_IrqEn   (1u << 12)  /* FrameCount 인터럽트 활성화 */
#define VDMACR_DlyIrqEn       (1u << 13)  /* Delay 인터럽트 활성화 */
#define VDMACR_ERR_IrqEn      (1u << 14)  /* Error 인터럽트 활성화 */

/* 프레임 카운트 필드 [23:16] — 몇 프레임마다 인터럽트 발생할지 설정 */
#define VDMACR_FRMCNT_SHIFT   16u
#define VDMACR_FRMCNT_MASK    (0xFFu << VDMACR_FRMCNT_SHIFT)
#define VDMACR_FRMCNT(n)      (((uint32_t)(n) & 0xFFu) << VDMACR_FRMCNT_SHIFT)

/* ---------------------------------------------------------------
 * Status Register (VDMASR) 비트 마스크
 * --------------------------------------------------------------- */
#define VDMASR_Halted         (1u << 0)   /* 1=채널 정지 (초기 또는 에러) */
#define VDMASR_Idle           (1u << 1)   /* 1=Idle (프레임 완료, 대기 중) */
#define VDMASR_SGIncld        (1u << 3)   /* 1=Scatter-Gather 포함 */
#define VDMASR_VDMAIntErr     (1u << 4)   /* 1=내부 오류 (Stride 등) */
#define VDMASR_VDMASlvErr     (1u << 5)   /* 1=AXI4 Slave Error */
#define VDMASR_VDMADecErr     (1u << 6)   /* 1=AXI4 Decode Error (주소 범위) */
#define VDMASR_SOFEarlyErr    (1u << 7)   /* 1=SOF 조기 도착 오류 */
#define VDMASR_EOLEarlyErr    (1u << 8)   /* 1=EOL 조기 도착 오류 */
#define VDMASR_SOFLateErr     (1u << 11)  /* 1=SOF 지연 도착 오류 */
#define VDMASR_EOLLateErr     (1u << 12)  /* 1=EOL 지연 도착 오류 */
#define VDMASR_FrameCntIntr   (1u << 12)  /* 1=FrameCount 인터럽트 발생 */
#define VDMASR_DlyIntr        (1u << 13)  /* 1=Delay 인터럽트 발생 */
#define VDMASR_ErrIntr        (1u << 14)  /* 1=오류 인터럽트 발생 */

/* 오류 비트 묶음 (이 중 하나라도 set이면 오류) */
#define VDMASR_ERR_MASK       (VDMASR_VDMAIntErr | VDMASR_VDMASlvErr | \
                               VDMASR_VDMADecErr | VDMASR_SOFEarlyErr | \
                               VDMASR_EOLEarlyErr)

/* ---------------------------------------------------------------
 * FRMDLY_STRIDE 레지스터 필드
 * [15:0]  Stride: 라인 간 주소 증분 (bytes)
 * [28:24] Frame Delay: 프레임 전송 지연 클럭 수
 * --------------------------------------------------------------- */
#define STRIDE_MASK           0x0000FFFFu
#define FRMDLY_SHIFT          24u
#define FRMDLY_MASK           (0x1Fu << FRMDLY_SHIFT)
#define MAKE_FRMDLY_STRIDE(delay, stride) \
    (((uint32_t)((delay) & 0x1Fu) << FRMDLY_SHIFT) | \
     ((uint32_t)((stride) & 0xFFFFu)))

/* ---------------------------------------------------------------
 * 레지스터 접근 매크로
 * --------------------------------------------------------------- */
/* 레지스터 읽기 */
#define VDMA_REG_READ(base, offset) \
    (*((volatile uint32_t *)((uintptr_t)(base) + (uint32_t)(offset))))

/* 레지스터 쓰기 */
#define VDMA_REG_WRITE(base, offset, value) \
    (*((volatile uint32_t *)((uintptr_t)(base) + (uint32_t)(offset))) = \
     (uint32_t)(value))

/* Frame n의 시작 주소 레지스터 오프셋 */
#define MM2S_START_ADDR(n)    (MM2S_START_ADDR_BASE + 4u * (uint32_t)(n))
#define S2MM_START_ADDR(n)    (S2MM_START_ADDR_BASE + 4u * (uint32_t)(n))

#endif /* VDMA_REGS_H */
