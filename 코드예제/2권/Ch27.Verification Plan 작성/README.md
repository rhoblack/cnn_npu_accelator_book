# Ch27. Verification Plan 작성 - 코드 예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/verification_report.py` | CNN NPU 검증 보고서 자동 생성 스크립트 |

## 실행 방법

```bash
cd python
python verification_report.py
```

실행 결과로 다음 두 개의 보고서 파일이 생성된다.
- `report_MAC_Unit_YYYY-MM-DD.txt`
- `report_Requantization_YYYY-MM-DD.txt`

## 의존성

- Python 3.8 이상
- numpy >= 1.21

```bash
pip install numpy
```

## 주요 함수

- `generate_report(module_name, tc_results, tolerance, output_dir)` — 보고서 생성
- `load_rtl_output(filepath)` — RTL 시뮬레이터 결과 파일 로드 (16진수)
- `load_golden_output(filepath)` — Python Golden Model 기대값 파일 로드
- `compare_outputs(rtl_values, golden_values, module_name, tolerance)` — 파일 기반 자동 비교

## 사용 예시

```python
from verification_report import generate_report

tc_results = [
    {'id': 'TC-001', 'desc': 'a=127,b=127', 'rtl_val': 16129, 'golden_val': 16129},
    {'id': 'TC-002', 'desc': 'a=-128,b=-128', 'rtl_val': 16384, 'golden_val': 16384},
]
result, fails = generate_report("MAC Unit", tc_results, tolerance=0)
```
