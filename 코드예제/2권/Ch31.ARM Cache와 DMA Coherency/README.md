# Ch31. ARM Cache와 DMA Coherency — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/cnn_cache_dma.c` | Cache Flush/Invalidate + DMA 전송 래퍼 함수 (Vitis/SDK) |
| `python/cache_coherency_checker.py` | Cache Coherency 문제 Python 시뮬레이터 |

## 실행 방법

### Python 시뮬레이터
```bash
cd python
python cache_coherency_checker.py
```
출력 예:
```
시나리오 1: Cache 관리 누락 (버그 재현)
  → DMA가 읽은 값이 CPU가 쓴 값과 불일치 발생
시나리오 2: 올바른 Cache 관리
  → Flush 후 DMA 전송, Invalidate 후 결과 읽기 → 일치
```

### C 코드 통합
Vitis 프로젝트에서 `cnn_cache_dma.c`를 소스로 추가:
1. `xil_cache.h`, `xaxidma.h` 의존성 BSP에서 자동 포함됨
2. `cnn_run_inference(dma_inst, input, input_sz, result, output_sz)` 호출

## 의존성
- Python: Python 3.7 이상 (표준 라이브러리만 사용)
- C: Xilinx Vitis / SDK, Zynq-7020 BSP
  - `xil_cache.h` (캐시 API)
  - `xaxidma.h` (DMA API)
