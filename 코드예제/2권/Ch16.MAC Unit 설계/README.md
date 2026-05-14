# Ch16. MAC Unit 설계 — 코드 예제

2권 Chapter 16 MAC Unit 설계의 RTL, Testbench, Python 코드 모음.

## 파일 목록

| 디렉토리 | 파일 | 설명 |
|---------|------|------|
| `rtl/` | `mac_unit.sv` | MAC Unit RTL (Signed INT8×INT8, INT32 Acc, 2단계 파이프라인) |
| `tb/` | `tb_mac_unit.sv` | Self-Checking Testbench (파일 기반 + 내장 테스트) |
| `python/` | `gen_mac_testvec.py` | 테스트 벡터 생성 스크립트 |

## 실행 방법

### 1. Python 테스트 벡터 생성

```bash
cd python
python gen_mac_testvec.py
```

생성 파일:
- `mac_input_a.txt` — A 피연산자 (INT8)
- `mac_input_b.txt` — B 피연산자 (INT8)
- `mac_expected.txt` — 기대 누산 결과 (INT32)
- `conv3x3_weights.txt`, `conv3x3_inputs.txt`, `conv3x3_expected.txt`

### 2. Vivado 시뮬레이션

1. Vivado 프로젝트에 `rtl/mac_unit.sv`, `tb/tb_mac_unit.sv` 추가
2. Simulation sources에서 `tb_mac_unit` 을 Top으로 설정
3. `python/` 에서 생성된 `.txt` 파일을 Vivado 시뮬레이션 작업 디렉토리에 복사
   - 기본 경로: `<project>.sim/sim_1/behav/xsim/`
4. Run Simulation → Behavioral Simulation 실행
5. TCL Console에서 `ALL N TESTS PASSED` 확인

### 3. DSP48E1 Inference 확인

합성 후 Vivado Utilization Report에서:
```
+-------------------------+------+-------+------------+-----------+-------+
|        Site Type        | Used | Fixed | Prohibited | Available | Util% |
+-------------------------+------+-------+------------+-----------+-------+
| DSPs                    |    1 |     0 |          0 |       220 |  0.45 |
|   DSP48E1 only          |    1 |     0 |          0 |       220 |  0.45 |
+-------------------------+------+-------+------------+-----------+-------+
```

## 핵심 파라미터

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| `DATA_W` | 8 | 입력 데이터 비트폭 (INT8) |
| `ACC_W` | 32 | Accumulator 비트폭 (INT32) |
| Pipeline Latency | 2클럭 | Stage1(MREG) + Stage2(PREG) |

## 포트 설명

| 포트 | 방향 | 폭 | 설명 |
|------|------|----|------|
| `clk` | in | 1 | 시스템 클럭 |
| `rst` | in | 1 | 비동기 리셋 (active-high) |
| `clear` | in | 1 | 누산기 초기화 (픽셀 계산 시작) |
| `en` | in | 1 | Enable (유효 데이터 입력 시 1) |
| `a` | in | 8 | 피연산자 A — Weight (signed) |
| `b` | in | 8 | 피연산자 B — Pixel (signed) |
| `acc_out` | out | 32 | 누산 결과 (signed INT32) |
| `sat_out` | out | 8 | Saturation 적용 출력 (signed INT8) |
| `valid_out` | out | 1 | 출력 유효 신호 (2클럭 지연) |
