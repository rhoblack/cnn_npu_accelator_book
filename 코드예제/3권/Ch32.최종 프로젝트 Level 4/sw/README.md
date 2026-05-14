# Ch32. 최종 프로젝트 Level 4 — 코드 예제

## 파일 목록

| 경로 | 파일 | 설명 |
|------|------|------|
| sw/ | `level4_main.c` | Level 4 전체 구현 — Pcam+CNN+Overlay |
| python/ | `resource_report_parser.py` | Vivado 리소스 리포트 파싱 |

## 주요 기능

- `draw_roi_box()`: 3픽셀 두께 ROI 박스 (신뢰도에 따라 초록/빨강)
- `draw_char()/draw_string()`: 2배 크기 bitmap font 렌더링
- `update_overlay()`: CNN 결과 + FPS + Latency 화면 표시
- `calc_confidence_pct()`: INT32 스코어 → 신뢰도 % 근사 계산
- `preprocess_combined()`: ROI+Resize+Gray 통합 1루프 (LUT 방식)

## 빌드 및 실행

1. Vitis 프로젝트에 `level4_main.c` 추가
2. Build → Program FPGA → Run
3. UART(115200): "[L4] FPS=30 Class=7 Conf=95% ..." 확인
4. HDMI 모니터에 ROI 박스 + 텍스트 표시 확인

## Resource 리포트 파싱

```
# Vivado Tcl Console에서:
report_utilization -file level4_utilization.rpt

# PC에서:
python resource_report_parser.py level4_utilization.rpt
```

## 합격 기준

- FPS ≥ 25
- Overlay 정상 표시 (ROI 박스, 텍스트)
- 10분 연속 안정 동작
- Resource 리포트 완성
