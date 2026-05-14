# Ch16. AXI DMA로 CNN 입력 전송 — 코드 예제

## 파일 목록

### sw/ — Bare-metal C 드라이버
| 파일 | 설명 |
|------|------|
| `axi_dma.h` | AXI DMA API 헤더 — 레지스터 맵, 비트 정의, 함수 선언 |
| `axi_dma.c` | MM2S/S2MM 초기화, 전송, Polling, Cache 관리 구현 |

### python/ — 분석 스크립트
| 파일 | 설명 |
|------|------|
| `dma_timing_model.py` | DMA 전송 시간 이론값 계산 |

## 빌드 방법

Vitis 프로젝트에 `axi_dma.c`와 `axi_dma.h`를 추가한다.

```
의존성:
  - xil_cache.h  (Xil_DCacheFlushRange, Xil_DCacheInvalidateRange)
  - xil_printf.h
  - stdint.h
```

`AXI_DMA_BASE` 주소는 Vivado Address Editor에서 확인 후 `axi_dma.h`에 정의한다.

## 사용 예시

```c
// 초기화
dma_init();

// CNN 전송
uint32_t src = cnn_input_buf_get_read_addr();
uint32_t dst = DDR_CNN_OUTPUT_BASE;
int ret = dma_cnn_transfer(src, dst);
if (ret == 0) {
    // Output Buffer에서 결과 읽기 (Ch18)
}

// 디버깅
dma_dump_registers();
```

## Python 실행

```bash
python dma_timing_model.py
```

## 의존성

- 3권 Ch15 cnn_input_buf.h (CNN_INPUT_BYTES, CNN_INPUT_ALIGNED)
- memory_map.h (DDR_CNN_OUTPUT_BASE)
