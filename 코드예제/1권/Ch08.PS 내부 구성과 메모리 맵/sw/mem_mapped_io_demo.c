/*
 * mem_mapped_io_demo.c
 * Zynq Bare-metal: 베이스 주소 + 오프셋으로 주변장치 레지스터 직접 접근
 * 1권 Chapter 8 — PS 내부 구성과 메모리 맵
 *
 * 목적:
 *   1) UART1 상태 레지스터를 읽어 TX FIFO 상태 확인
 *   2) MIO GPIO를 통해 Zybo Z7-20 LED 직접 제어
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 주의: BSP의 xil_printf가 UART1을 사용 중이므로 UART FIFO 쓰기는
 *       xil_printf와 충돌할 수 있음. 여기서는 읽기(SR)만 시연.
 */

#include <stdint.h>
#include "xil_printf.h"
#include "sleep.h"

/* -- UART1 주소 정의 ---------------------------------------------------------*/
#define UART1_BASE      0xE0001000UL   /* UART1 베이스 주소 */
#define UART_CR_OFF     0x00UL         /* Control Register */
#define UART_MR_OFF     0x04UL         /* Mode Register */
#define UART_SR_OFF     0x2CUL         /* Status Register */
#define UART_FIFO_OFF   0x30UL         /* TX/RX FIFO */

/* SR 비트 필드 (Zynq-7000 TRM Table 19-6) */
#define UART_SR_TXFULL  (1u << 4)      /* TX FIFO Full */
#define UART_SR_TXEMPTY (1u << 3)      /* TX FIFO Empty */
#define UART_SR_RXFULL  (1u << 2)      /* RX FIFO Full */
#define UART_SR_RXEMPTY (1u << 1)      /* RX FIFO Empty */

/* -- GPIO 주소 정의 ----------------------------------------------------------*/
#define GPIO_BASE       0xE000A000UL   /* PS GPIO 베이스 주소 */
#define GPIO_DATA0_OFF  0x040UL        /* Bank0 데이터 쓰기 */
#define GPIO_RO0_OFF    0x060UL        /* Bank0 데이터 읽기 (입력) */
#define GPIO_DIRM0_OFF  0x204UL        /* Bank0 방향 (1=출력) */
#define GPIO_OEN0_OFF   0x208UL        /* Bank0 출력 활성화 */

/* -- 헬퍼 매크로 -------------------------------------------------------------*/
/* reg32(base, off): 베이스+오프셋 위치를 volatile u32 포인터로 해석 */
#define reg32(base, off)   (*((volatile uint32_t *)((base) + (off))))

/* -- UART1 상태 읽기 ----------------------------------------------------------*/
void uart1_print_status(void)
{
    uint32_t sr = reg32(UART1_BASE, UART_SR_OFF);
    xil_printf("[UART1 SR=0x%08X]  TX_FULL=%u  TX_EMPTY=%u  "
               "RX_FULL=%u  RX_EMPTY=%u\r\n",
               sr,
               (sr & UART_SR_TXFULL)  ? 1 : 0,
               (sr & UART_SR_TXEMPTY) ? 1 : 0,
               (sr & UART_SR_RXFULL)  ? 1 : 0,
               (sr & UART_SR_RXEMPTY) ? 1 : 0);
}

/* -- MIO GPIO LED 제어 -------------------------------------------------------*/
/*
 * Zybo Z7-20의 MIO 핀 배치 (Zybo Z7 Master XDC 기준):
 *   MIO7  -> LD0 (PS LED0)
 *   MIO8  -> LD1 (PS LED1)
 * Bank0는 MIO 0~31 담당 -> DIRM_0, OEN_0, DATA_0 레지스터 사용
 */
#define MIO7_MASK   (1u << 7)
#define MIO8_MASK   (1u << 8)

void mio_led_init(void)
{
    /* Bank0 MIO7, MIO8을 출력으로 설정 */
    reg32(GPIO_BASE, GPIO_DIRM0_OFF) |= (MIO7_MASK | MIO8_MASK);
    reg32(GPIO_BASE, GPIO_OEN0_OFF)  |= (MIO7_MASK | MIO8_MASK);
    xil_printf("[GPIO] MIO7/8 출력 설정 완료\r\n");
}

void mio_led_write(uint8_t val)
{
    /* val 비트0 -> MIO7(LD0), 비트1 -> MIO8(LD1) */
    uint32_t data = reg32(GPIO_BASE, GPIO_DATA0_OFF);
    data &= ~(MIO7_MASK | MIO8_MASK);       /* 해당 비트 클리어 */
    if (val & 0x1) data |= MIO7_MASK;
    if (val & 0x2) data |= MIO8_MASK;
    reg32(GPIO_BASE, GPIO_DATA0_OFF) = data;
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    xil_printf("=== Memory-Mapped I/O Demo ===\r\n");

    /* 1) 현재 UART1 상태 출력 */
    xil_printf("\n[1] UART1 Status Register 직접 읽기\r\n");
    uart1_print_status();

    /* 2) MIO GPIO로 LED 점멸 */
    xil_printf("\n[2] MIO GPIO LED 점멸 시작\r\n");
    mio_led_init();

    for (int i = 0; i < 6; i++) {
        mio_led_write(i & 0x3);      /* 00 -> 01 -> 10 -> 11 순환 */
        xil_printf("  LED 패턴: %u%u\r\n",
                   (i >> 1) & 1, i & 1);
        usleep(500000);              /* 500 ms */
    }
    mio_led_write(0);                /* 소등 */

    xil_printf("\n=== Demo Done ===\r\n");
    return 0;
}
