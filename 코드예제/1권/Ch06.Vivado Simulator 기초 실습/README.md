# Ch06. Vivado Simulator 기초 실습 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/and_gate.sv` | 2입력 AND 게이트 RTL (실습 6-A) |
| `rtl/counter4.sv` | 4비트 업 카운터 RTL (실습 6-B) |
| `rtl/adder8.sv` | 8비트 덧셈기 RTL (실습 6-C) |
| `tb/tb_and_gate.sv` | AND 게이트 Testbench (실습 6-A) |
| `tb/tb_counter4.sv` | 카운터 Self-Checking Testbench (실습 6-B) |
| `tb/tb_adder8.sv` | 덧셈기 Self-Checking Testbench (실습 6-C) |

## Vivado 시뮬레이션 방법

### 실습 6-A: AND 게이트

1. Vivado → Create Project → `lab06_and_sim`
2. Add Sources → Design Sources → `rtl/and_gate.sv`
3. Add Sources → Simulation Sources → `tb/tb_and_gate.sv`
4. Sources 패널에서 `tb_and_gate` 우클릭 → Set as Top
5. Flow Navigator → SIMULATION → Run Behavioral Simulation → Run All

### 실습 6-B: 4비트 카운터

1. Design Sources에 `rtl/counter4.sv` 추가
2. Simulation Sources에 `tb/tb_counter4.sv` 추가
3. `tb_counter4` → Set as Top
4. Run Behavioral Simulation → Run All

### 실습 6-C: 8비트 덧셈기

1. Design Sources에 `rtl/adder8.sv` 추가
2. Simulation Sources에 `tb/tb_adder8.sv` 추가
3. `tb_adder8` → Set as Top
4. Run Behavioral Simulation → Run All

## 예상 콘솔 출력

### tb_and_gate
```
=== AND Gate Simulation Start ===
t=10  a=0 b=0 y=0
t=20  a=0 b=1 y=0
t=30  a=1 b=0 y=0
t=40  a=1 b=1 y=1
=== Simulation done ===
```

### tb_counter4
```
--- 리셋 해제 ---
--- 테스트 1: 정방향 카운트 ---
t=71  cnt=6  OK
--- 테스트 2: 카운터 정지 ---
t=101  cnt=6  OK
--- 테스트 3: 카운트 재개 ---
t=191  cnt=15  OK
--- 테스트 4: 오버플로 ---
t=201  cnt=0  OK
--- 테스트 5: 비동기 리셋 ---
t=263  비동기 리셋 동작 확인 OK  cnt=0
=== 모든 테스트 완료 ===
```

### tb_adder8
```
PASS: 모든 테스트 성공 (6/6)
```

## 관련 챕터

- Chapter 6: Vivado Simulator 기초 실습
- 실습 6-A: AND 게이트 시뮬레이션 완주
- 실습 6-B: 4비트 카운터 시뮬레이션
- 실습 6-C: Self-Checking Testbench 작성
- Chapter 20 (Part5): AXI4-Stream Testbench (이 챕터 패턴 확장)
