# Ch04. 교육용 CNN 규모 산정과 예제 모델 설계 — 코드 예제

## 파일 목록

### python/

| 파일 | 용도 |
|------|------|
| `cnn_design_spec.py` | CNN 연산량 자동 계산 + 리소스 추정 + 설계 사양서 출력 |

### rtl/

Ch04는 별도 RTL 없음.

---

## 실행 방법

```bash
cd python/
python cnn_design_spec.py
```

출력 예시:

```
==============================
MNIST CNN 연산량 분석
==============================
  Conv 출력 크기: 26×26
  Pool 출력 크기: 13×13
  FC 입력 크기:   1352

  Conv MACC:    48,672
  Bias Add:      5,408
  ReLU:          5,408
  MaxPool:       1,352
  FC MACC:      13,520
  총 MACC:      62,192
  Conv 비중: 78.3%

==============================
리소스 추정 (Z7-20 기준)
==============================
  LUT      :   5,920 /  53,200 (11.1%) [PASS]
  FF       :   7,696 / 106,400 ( 7.2%) [PASS]
  BRAM36   :       6 /     140 ( 4.3%) [PASS]
  DSP48E1  :       9 /     220 ( 4.1%) [PASS]

  Z7-20 적합성 판단: [PASS — Z7-20에 구현 가능]
```

---

## 파라미터 수정 실험

`MODEL_PARAMS` 딕셔너리를 수정하여 다양한 CNN 규모의 리소스를 추정할 수 있습니다.

예: 필터 수를 16개로 늘리면?

```python
MODEL_PARAMS["num_filters"] = 16
```

예: 입력 크기를 64×64로 늘리면?

```python
MODEL_PARAMS["input_h"] = 64
MODEL_PARAMS["input_w"] = 64
```

---

## 설계 체크리스트 활용

`cnn_design_spec.py` 실행 결과의 체크리스트를 각 Part 완료 시마다 확인하세요.

```
[ ] Part 2: Python Float32 모델 MNIST 99% 이상
[ ] Part 2: Python INT8 모델 MNIST 98% 이상
...
```
