# Ch05. Python 개발 환경 설정 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `python/check_env.py` | 필수 패키지 버전 및 동작 확인 스크립트 |
| `python/requirements.txt` | 고정 버전 패키지 목록 |
| `python/fixed_point_utils.py` | Fixed-point 반올림·포화·비교 유틸리티 (Ch06 이후 전체 재사용) |

## 실행 방법

### 1. 환경 준비

```bash
conda create -n cnn_npu python=3.10 -y
conda activate cnn_npu
pip install -r python/requirements.txt
```

### 2. 환경 확인

```bash
python python/check_env.py
```

정상 출력 예시:
```
==============================================================
  CNN NPU 가속기 교재 — Python 환경 확인
  2권 Ch05. Python 개발 환경 설정
==============================================================

[Python 버전]
  Python        : 3.10.x       [OK]  (권장: 3.10.x)

[필수 패키지 버전]
  numpy          : 1.26.4       [OK]  (권장: 1.26.4)
  torch          : 2.1.2        [OK]  (권장: 2.1.2)
  ...

전체 환경 확인 통과 — 교재 실습을 시작할 수 있습니다.
==============================================================
```

### 3. Fixed-point 유틸리티 확인

```bash
python python/fixed_point_utils.py
```

## 의존성

- Python 3.10
- numpy == 1.26.4
- torch == 2.1.2
- torchvision == 0.16.2
- matplotlib == 3.8.4
- scipy == 1.13.0

## 참고

- `fixed_point_utils.py`는 Ch06~Ch10 전체에서 import하여 사용합니다.
- `requirements.txt`는 교재 전체 Python 환경의 기준 파일입니다.
