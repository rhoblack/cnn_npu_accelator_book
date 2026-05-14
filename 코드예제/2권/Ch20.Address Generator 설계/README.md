# Ch20. Address Generator 설계 — 코드 예제

## 파일 목록

| 디렉토리 | 파일 | 설명 |
|---------|------|------|
| `rtl/` | `addr_gen_1d.sv` | 1D 카운터 기반 Address Generator |
| `rtl/` | `addr_gen_cnn.sv` | CNN Address Generator — 4중 루프, Stride/Padding |
| `rtl/` | `addr_gen_fsm.sv` | FSM 기반 Address Generator — IDLE/ROW/COL/CH + pause 지원 |
| `python/` | `gen_addr_expected.py` | 기대 주소 시퀀스 생성 (Vivado fscanf 연동) |
| `python/` | `chw_hwc_layout.py` | CHW/HWC 레이아웃 비교, Burst 연속성 분석 |
| `tb/` | `tb_addr_gen.sv` | 자동 Pass/Fail Testbench (addr_gen_cnn용) |
| `tb/` | `tb_addr_gen_fsm.sv` | FSM + pause/resume 검증 Testbench |

## 실행 방법

### 1. Python 기대값 생성

```bash
python python/gen_addr_expected.py
```

생성 파일: `addr_fmap.txt`, `addr_weight.txt`, `addr_output.txt`, `addr_is_pad.txt`

### 2. CHW/HWC 레이아웃 분석

```bash
python python/chw_hwc_layout.py
```

출력: 주소 계산 비교표, Weight BRAM 패턴, Burst 연속성 최대 길이

### 3. Vivado 시뮬레이션 — 기본 검증 (tb_addr_gen)

1. `rtl/addr_gen_cnn.sv`, `tb/tb_addr_gen.sv` 추가
2. `.txt` 파일을 시뮬레이션 작업 디렉토리에 복사
3. Run Simulation → `ALL 512 ADDRESS CHECKS PASSED` 확인

### 4. Vivado 시뮬레이션 — FSM + pause 검증 (tb_addr_gen_fsm)

1. `rtl/addr_gen_fsm.sv`, `tb/tb_addr_gen_fsm.sv` 추가
2. Run Simulation → pause/resume 전후 주소 연속성 확인

## 총 사이클 수

| 파라미터 | 값 |
|---------|-----|
| N_FILTERS | 8 |
| OUT_H × OUT_W | 26 × 26 = 676 |
| K × K | 3 × 3 = 9 |
| **총 사이클 (Stride=1)** | **48,672** |
| **총 사이클 (Stride=2, OUT=13×13)** | **12,168** |

## 섹션별 코드 연결

| 교재 섹션 | 파일 |
|-----------|------|
| 20.1 1D Address Generator | `rtl/addr_gen_1d.sv` |
| 20.2 CHW vs HWC 레이아웃 | `python/chw_hwc_layout.py` |
| 20.6 Weight BRAM 주소 패턴 | `python/chw_hwc_layout.py` (2절) |
| 20.10 FSM 설계 | `rtl/addr_gen_fsm.sv` |
| 20.11 Burst 연속성 | `python/chw_hwc_layout.py` (3절) |
| 20.13 Filter Loop | `rtl/addr_gen_cnn.sv` |
| 20.14 Python 기대값 | `python/gen_addr_expected.py` |
| 20.15 자동 비교 TB | `tb/tb_addr_gen.sv`, `tb/tb_addr_gen_fsm.sv` |
