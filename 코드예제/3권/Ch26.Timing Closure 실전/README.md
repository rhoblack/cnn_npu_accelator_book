# Ch26. Timing Closure 실전 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `xdc/constraints_timing.xdc` | 3권 통합 시스템 Timing Constraint XDC 파일 |
| `tcl/check_timing.tcl` | 구현 후 Timing 자동 검증 Tcl 스크립트 |

## 사용 방법

### XDC 파일 적용

1. Vivado 프로젝트 → Sources 탭 → Add Sources → Add Constraints
2. `constraints_timing.xdc` 추가 후 `constraints_pin.xdc`와 함께 관리
3. Implementation 실행
4. 완료 후 `check_timing.tcl` 실행으로 검증

### check_timing.tcl 실행

Vivado Tcl 콘솔에서 (구현 완료 후):
```tcl
source {D:/dev/AI/AI CNN 가속기 교재 만들기/코드예제/3권/Ch26.Timing Closure 실전/tcl/check_timing.tcl}
```

생성 파일:
- `timing_reports/timing_summary.rpt`
- `timing_reports/critical_paths.rpt`
- `timing_reports/cdc_report.rpt`

## XDC 수정 가이드

`constraints_timing.xdc`의 다음 항목을 실제 설계에 맞게 수정:

1. `clk_wiz_0` → 실제 Clock Wizard IP 인스턴스 이름
2. `pixel_clk_148p5` → 실제 Pixel Clock 이름 (clk_wiz_0 IP 설정 확인)
3. `*overlay_sync_ff_reg*` → 실제 동기화 FF 이름 (report_cdc로 확인)

## 의존성

- Vivado 2020.2+
- Zynq XC7Z020-1CLG400C (Zybo Z7-20)
