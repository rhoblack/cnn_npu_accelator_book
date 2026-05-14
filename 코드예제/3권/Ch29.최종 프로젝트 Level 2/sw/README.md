# Ch29. 최종 프로젝트 Level 2 — 코드 예제

## 파일 목록

| 경로 | 파일 | 설명 |
|------|------|------|
| sw/ | `level2_main.c` | Level 2 전체 main — DMA, CNN 제어, Argmax, UART 출력 |
| python/ | `gen_test_vectors.py` | MNIST INT8 변환, C 헤더 생성 |
| python/ | `compare_results.py` | UART 로그 vs Golden 비교 |

## 사전 작업

1. `python/gen_test_vectors.py` 실행:
   ```
   pip install tensorflow numpy
   python gen_test_vectors.py
   ```
2. 생성된 `c_array.h`를 Vitis 프로젝트 `src/` 폴더에 복사
3. `level2_main.c`에서 `#include "c_array.h"` 추가

## 빌드 및 실행

1. Vitis Bare-metal 프로젝트에 `level2_main.c`, `c_array.h` 추가
2. Build → Program FPGA → Run
3. UART 터미널에서 결과 확인 (115200 bps)
4. 결과를 `uart_log.txt`로 저장 후:
   ```
   python compare_results.py uart_log.txt golden_preds.txt test_labels.txt
   ```

## 합격 기준

- FPGA vs Golden 일치율 90% 이상
- CNN 추론 Latency 5 ms 이하
- DMA 오류 없음 (10회 연속)
