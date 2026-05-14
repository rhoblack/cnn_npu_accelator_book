# Ch24. FPGA Resource 분석 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `tcl/extract_resources.tcl` | Vivado 리소스/전력 리포트 자동 생성 Tcl 스크립트 |
| `python/resource_analyzer.py` | CSV 리포트 파싱 및 시각화 Python 스크립트 |

## 사용 방법

### Tcl 스크립트 (Vivado)

Vivado에서 구현(Implementation) 완료 후:

```tcl
source {D:/dev/AI/AI CNN 가속기 교재 만들기/코드예제/3권/Ch24.FPGA Resource 분석/tcl/extract_resources.tcl}
```

생성 파일:
- `reports/utilization_hierarchical.rpt`
- `reports/utilization_summary.rpt`
- `reports/power_report.rpt`
- `reports/utilization_summary.csv`

### Python 분석

```bash
# 샘플 데이터로 동작 확인
python resource_analyzer.py sample

# Vivado 생성 CSV 분석
python resource_analyzer.py reports/utilization_summary.csv
```

## 의존성

- Python 3.7+
- matplotlib (선택: `pip install matplotlib`) — 없어도 텍스트 출력 가능
- Vivado 2020.2+ (Tcl 스크립트용)
