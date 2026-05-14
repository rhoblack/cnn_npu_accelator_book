# Ch17. MAC Array 설계 — 코드 예제

## 파일 목록

| 디렉토리 | 파일 | 설명 |
|---------|------|------|
| `rtl/` | `mac_array_3x3.sv` | 3×3 MAC Array (9 병렬 MAC + Adder Tree, 3단계 파이프라인) |
| `tb/` | `tb_mac_array.sv` | Self-Checking Testbench |

## 실행 방법

1. Vivado 프로젝트에 `rtl/mac_array_3x3.sv`, `tb/tb_mac_array.sv` 추가
2. `mac_array_3x3.sv`는 Ch16의 `mac_unit.sv`를 사용하지 않음 (독립 구현)
3. Run Simulation → Behavioral Simulation
4. 기대 출력: `ALL 5 TESTS PASSED`

## 핵심 파라미터

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| `DATA_W` | 8 | 입력 데이터 비트폭 |
| `ACC_W` | 32 | 출력 누산 비트폭 |
| Pipeline Latency | 3클럭 | Stage1(곱셈)+Stage2(L1~L2 Adder)+Stage3(L3~L4 Adder) |
| DSP48E1 | 9개 | 병렬 곱셈기 |
