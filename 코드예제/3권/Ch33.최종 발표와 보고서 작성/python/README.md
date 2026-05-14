# Ch33. 최종 발표와 보고서 작성 — 코드 예제

## 파일 목록

| 경로 | 파일 | 설명 |
|------|------|------|
| python/ | `generate_performance_report.py` | Level 4 성능 그래프 자동 생성 |
| docs/ | `final_report_template.md` | 최종 보고서 Markdown 템플릿 |

## 성능 그래프 생성

```bash
pip install matplotlib numpy
python generate_performance_report.py uart_log.txt
```

생성 파일:
- `latency_breakdown.png` — Latency 분해 파이 차트
- `fps_timeline.png` — FPS 시계열 그래프
- `confusion_matrix.png` — 혼동 행렬
- `performance_summary.txt` — 텍스트 요약

## 보고서 작성

1. `docs/final_report_template.md` 복사 후 내용 채우기
2. 생성된 그래프(PNG)를 보고서에 삽입
3. PDF로 변환 후 제출

## 의존성

- Python 3.8+
- numpy
- matplotlib (그래프 생성)
- (선택) pandoc: Markdown → PDF 변환
