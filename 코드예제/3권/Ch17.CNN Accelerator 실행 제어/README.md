# Ch17. CNN Accelerator 실행 제어 — 코드 예제

## 파일 목록

### sw/ — Bare-metal C 드라이버
| 파일 | 설명 |
|------|------|
| `cnn_ctrl.h` | CNN Accelerator 제어 API 헤더 |
| `cnn_ctrl.c` | 레지스터 설정, Start, Polling, Reset, 추론 시퀀스 구현 |

### python/ — 검증 스크립트
| 파일 | 설명 |
|------|------|
| `reg_map_verify.py` | UART 레지스터 덤프 파싱 및 예상값 비교 |

## 빌드 방법

```
의존성:
  - cnn_ctrl.h/c → axi_dma.h (dma_cnn_transfer)
  - xil_cache.h, xil_printf.h
  - memory_map.h (DDR_CNN_WEIGHT_BASE, DDR_CNN_OUTPUT_BASE)
```

## 사용 예시

```c
// 초기화 (한 번만)
cnn_load_weights(trained_weights, WEIGHT_SIZE);

// 프레임마다
int ret = cnn_run_inference(CNN_INPUT_BUF_A, DDR_CNN_OUTPUT_BASE);
if (ret == 0) {
    // Ch18에서 결과 해석
}
```

## Python 실행

```bash
python reg_map_verify.py             # 내장 테스트
python reg_map_verify.py capture.txt # UART 덤프 검증
```

## 의존성

- Ch15 cnn_input_buf.h
- Ch16 axi_dma.h
- memory_map.h
