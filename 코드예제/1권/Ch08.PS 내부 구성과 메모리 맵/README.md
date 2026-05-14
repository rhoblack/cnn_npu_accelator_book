# Ch08. PS 내부 구성과 메모리 맵 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/mem_mapped_io_demo.c` | UART1 SR 직접 읽기 + MIO GPIO LED 직접 제어 (bare-metal C) |
| `python/zynq_memmap.py` | Zynq-7000 메모리 맵 조회 및 레지스터 절대 주소 계산기 |

## 빌드 방법

### sw/mem_mapped_io_demo.c (Vitis Bare-metal)

1. Vitis -> New Application Project (Standalone BSP)
2. `mem_mapped_io_demo.c`를 프로젝트 소스로 추가
3. BSP 라이브러리: `xil_printf`, `sleep` (Standalone BSP 기본 포함)
4. Build -> Run (Zybo Z7-20 연결 필요)

### python/zynq_memmap.py

```powershell
cd python
python zynq_memmap.py
```

## 예상 UART 출력 (mem_mapped_io_demo.c)

```
=== Memory-Mapped I/O Demo ===

[1] UART1 Status Register 직접 읽기
[UART1 SR=0x0000000E]  TX_FULL=0  TX_EMPTY=1  RX_FULL=0  RX_EMPTY=1

[2] MIO GPIO LED 점멸 시작
[GPIO] MIO7/8 출력 설정 완료
  LED 패턴: 00
  LED 패턴: 01
  LED 패턴: 10
  LED 패턴: 11
  LED 패턴: 00
  LED 패턴: 01

=== Demo Done ===
```

## 예상 Python 출력 (zynq_memmap.py, 일부)

```
[레지스터 절대 주소 계산]
  UART1.SR               base=0xE0001000  off=0x002C  -> 0xE000102C
    #define UART1_SR_ADDR  0xE000102CUL
  UART1.FIFO             base=0xE0001000  off=0x0030  -> 0xE0001030
  GPIO.DIRM_0            base=0xE000A000  off=0x0204  -> 0xE000A204
  GPIO.OEN_0             base=0xE000A000  off=0x0208  -> 0xE000A208
```

## 핵심 개념

| 개념 | 설명 |
|------|------|
| `reg32(base, off)` | `*(volatile uint32_t *)(base + off)` — 직접 레지스터 접근 매크로 |
| `volatile` 키워드 | 컴파일러 최적화 차단, 레지스터 접근마다 실제 메모리 읽기/쓰기 수행 |
| UART1 베이스 | `0xE0001000` — SR 오프셋 `0x2C` -> 절대 주소 `0xE000102C` |
| GPIO 베이스 | `0xE000A000` — DIRM_0: `0x204`, OEN_0: `0x208`, DATA_0: `0x040` |
| 읽기-수정-쓰기 | `\|=` / `&= ~` 패턴으로 다른 비트를 건드리지 않고 특정 비트만 변경 |

## 관련 챕터

- Chapter 8: PS 내부 구성과 메모리 맵
- Chapter 7: Zynq Processing System 이해 (AXI4-Lite 상위 수준 접근)
- Chapter 11: Memory-mapped I/O 심화 (volatile 완전 정복)
