/*
 * video_debug.c
 * Zybo Z7-20 영상 시스템 디버깅 유틸리티
 * 1권 Chapter 19 -- Video Stream 관찰과 ILA 디버깅
 *
 * 기능:
 *   - VDMA 상태 레지스터 읽기 및 오류 해석
 *   - SOF Early/Late, EOL Early/Late 오류 감지
 *   - 오류 발생 시 ILA 진단 힌트 출력
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: xil_printf.h, xil_io.h, xaxivdma.h
 * 사용법: vdma_debug_full_report(XPAR_AXI_VDMA_0_BASEADDR) 호출
 */

#include "xil_printf.h"
#include "xil_io.h"
#include "xaxivdma.h"

/* VDMA 상태 레지스터 오프셋 (PG020 기준) */
#define VDMA_MM2S_STATUS_OFFSET  0x04u
#define VDMA_S2MM_STATUS_OFFSET  0x34u

/* VDMA 상태 레지스터 비트 마스크 */
#define VDMA_STS_HALTED     0x00000001u  /* DMA 정지 */
#define VDMA_STS_IDLE       0x00000002u  /* DMA 대기 중 */
#define VDMA_STS_ERR_IRQ    0x00001000u  /* 오류 인터럽트 */
#define VDMA_STS_SOF_EARLY  0x00002000u  /* Frame Start 조기 도착 */
#define VDMA_STS_EOL_EARLY  0x00004000u  /* Line End 조기 도착 */
#define VDMA_STS_SOF_LATE   0x00008000u  /* Frame Start 지연 도착 */
#define VDMA_STS_EOL_LATE   0x00010000u  /* Line End 지연 도착 */

/*
 * print_vdma_channel_status()
 * 단일 채널의 상태 레지스터를 읽어 진단 메시지를 출력한다.
 */
static void print_vdma_channel_status(const char *ch_name,
                                       u32 base_addr,
                                       u32 offset)
{
    u32 status = Xil_In32(base_addr + offset);
    int has_error = 0;

    xil_printf("[%s] Status: 0x%08X\r\n", ch_name, (unsigned)status);

    if (status & VDMA_STS_HALTED) {
        xil_printf("  [!] HALTED -- DMA가 정지됨. 초기화 재시도 필요.\r\n");
        has_error = 1;
    }
    if (status & VDMA_STS_IDLE) {
        xil_printf("  [ ] Idle -- 정상 대기 상태.\r\n");
    }
    if (status & VDMA_STS_ERR_IRQ) {
        xil_printf("  [!] Error IRQ -- AXI 버스 오류 발생.\r\n");
        has_error = 1;
    }
    if (status & VDMA_STS_SOF_EARLY) {
        xil_printf("  [!] SOF Early -- Frame Start(TUSER)가 예상보다 이름.\r\n");
        xil_printf("      -> ILA에서 TUSER 타이밍 vs 예상 프레임 주기 비교.\r\n");
        has_error = 1;
    }
    if (status & VDMA_STS_EOL_EARLY) {
        xil_printf("  [!] EOL Early -- Line End(TLAST)가 예상보다 이름.\r\n");
        xil_printf("      -> H_ACTIVE 파라미터와 실제 라인 픽셀 수 확인.\r\n");
        has_error = 1;
    }
    if (status & VDMA_STS_SOF_LATE) {
        xil_printf("  [!] SOF Late -- Frame Start(TUSER)가 예상보다 늦음.\r\n");
        xil_printf("      -> 필터 모듈에서 TUSER 파이프라인 지연 수정 필요.\r\n");
        xil_printf("      -> ILA Trigger: TUSER==1 조건으로 파형 캡처.\r\n");
        has_error = 1;
    }
    if (status & VDMA_STS_EOL_LATE) {
        xil_printf("  [!] EOL Late -- Line End(TLAST)가 예상보다 늦음.\r\n");
        xil_printf("      -> 필터 모듈에서 TLAST 파이프라인 지연 수정 필요.\r\n");
        xil_printf("      -> 픽셀 카운터로 실제 H_ACTIVE 픽셀 수 검증.\r\n");
        has_error = 1;
    }

    if (!has_error) {
        xil_printf("  [OK] 오류 없음 -- 정상 동작 중.\r\n");
    }
}

/*
 * print_vdma_status()
 * VDMA 전체(MM2S + S2MM) 상태를 출력한다.
 *
 * 매개변수:
 *   vdma_base_addr: VDMA IP 베이스 주소 (XPAR_AXI_VDMA_0_BASEADDR)
 */
void print_vdma_status(u32 vdma_base_addr)
{
    xil_printf("\r\n=== VDMA 상태 진단 ===\r\n");
    print_vdma_channel_status("MM2S (DDR->HDMI)",
                               vdma_base_addr,
                               VDMA_MM2S_STATUS_OFFSET);
    print_vdma_channel_status("S2MM (CAM->DDR)",
                               vdma_base_addr,
                               VDMA_S2MM_STATUS_OFFSET);
    xil_printf("======================\r\n");
}

/*
 * vdma_debug_full_report()
 * VDMA 전체 상태 보고 + ILA 진단 가이드 출력
 *
 * 매개변수:
 *   vdma_base_addr: VDMA IP 베이스 주소
 */
void vdma_debug_full_report(u32 vdma_base_addr)
{
    print_vdma_status(vdma_base_addr);

    xil_printf("\r\n=== ILA 진단 가이드 ===\r\n");
    xil_printf("ILA Trigger 설정 시나리오:\r\n");
    xil_printf("  1. Frame Start 캡처: TUSER == 1\r\n");
    xil_printf("  2. Backpressure 감지: TVALID==1 AND TREADY==0\r\n");
    xil_printf("  3. Line End 주기 측정: TLAST == 1\r\n");
    xil_printf("\r\n");
    xil_printf("ILA Waveform 분석 체크리스트:\r\n");
    xil_printf("  [ ] TUSER=1 후 첫 TLAST=1까지 클럭 수 == H_ACTIVE(1280)?\r\n");
    xil_printf("  [ ] TUSER 펄스 간격 == 1,237,500 클럭 (74.25MHz/60fps)?\r\n");
    xil_printf("  [ ] TREADY=0 지속 시간 < 74,250 클럭 (1ms)?\r\n");
    xil_printf("  [ ] TVALID이 TREADY=0 구간에서 1로 유지되는가?\r\n");
}
