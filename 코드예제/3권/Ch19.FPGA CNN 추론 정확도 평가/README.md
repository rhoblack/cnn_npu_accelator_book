# Ch19. FPGA CNN 추론 정확도 평가 — 코드 예제

## 파일 목록

### sw/ — Bare-metal C
| 파일 | 설명 |
|------|------|
| `eval_main.c` | 100장 배치 추론 + CSV 출력 (Python 분석 연동) |

### python/ — 분석 스크립트
| 파일 | 설명 |
|------|------|
| `accuracy_eval.py` | 테스트셋 생성, UART 로그 파싱, 정확도 보고서 생성 |

## 실행 순서

### Step 1. 테스트셋 C 헤더 생성 (PC에서)

```bash
# MNIST 파일 다운로드 필요
python accuracy_eval.py --gen-dataset --mnist-path ./mnist/ --per-class 10
# → test_dataset.h 생성 (100장)
```

### Step 2. FPGA 빌드 및 실행

Vitis 프로젝트에 `eval_main.c` + Part4 드라이버 + `test_dataset.h` 포함 후 빌드.

UART 터미널에서 출력 캡처 → `capture.txt` 저장.

### Step 3. 정확도 분석 (PC에서)

```bash
python accuracy_eval.py --verify capture.txt
```

## 의존성

- Ch15 cnn_input_buf.h
- Ch16 axi_dma.h
- Ch17 cnn_ctrl.h
- Ch18 cnn_result.h
- test_dataset.h (Step 1에서 생성)

## Python 의존성

```
numpy, gzip, struct (모두 표준 라이브러리 + numpy)
```
