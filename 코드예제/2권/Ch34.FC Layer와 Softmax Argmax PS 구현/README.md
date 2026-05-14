# Ch34. FC Layer와 Softmax/Argmax PS 구현 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/fc_softmax_argmax.c` | FC Layer + Softmax + Argmax 완전 C 구현 |
| `python/fc_golden_model.py` | Python Golden Model 및 C 결과 비교 도구 |

## 실행 방법

### Python Golden Model
```bash
cd python
pip install numpy
python fc_golden_model.py
# W_fc_test.npy, b_fc_test.npy, pool_out_test.npy 저장
```

### C 코드 통합 (Vitis)
1. `fc_softmax_argmax.c`를 프로젝트에 추가
2. main.c에서 `mnist_classify()` 호출
3. `test_fc_pipeline()`으로 단독 검증 가능

## 의존성
- Python: numpy
- C: math.h (expf), Xilinx BSP (xil_printf)
