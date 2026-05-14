# Ch29. SystemVerilog File I/O Testbench

## 파일 목록

| 경로 | 설명 |
|------|------|
| `tb/tb_cnn_npu_file_io.sv` | CNN NPU 완전한 File I/O Testbench |
| `python/gen_weight_all.py` | 채널별 Weight 파일을 하나로 합산하는 유틸리티 |

## 사용 방법

### 1. 테스트 벡터 생성 (Ch28 스크립트 사용)

```bash
cd ../Ch28.Python Golden Model 작성/python
python gen_test_vectors.py   # test_vectors/ 디렉토리 생성
python gen_weight_all.py     # weight_all.mem 추가 생성
```

### 2. Vivado Simulation 프로젝트 설정

1. Vivado 프로젝트에 `tb_cnn_npu_file_io.sv`를 시뮬레이션 소스로 추가
2. DUT `conv_layer_top.sv`를 RTL 소스로 추가 (Ch.26 결과물)
3. Simulation Run Directory를 `test_vectors/tc_0000/` 상위로 설정

### 3. 시뮬레이션 실행

```
Vivado: Flow → Run Simulation → Run Behavioral Simulation
```

또는 TCL 콘솔에서:
```tcl
launch_simulation
run all
```

### 4. 다른 테스트 케이스 실행

`+tc_dir` plusarg를 사용하여 테스트 케이스 디렉토리를 변경할 수 있다.

```tcl
# TCL에서 plusarg 전달
set_property -name {xsim.simulate.xsim.more_options} \
             -value {-testplusarg tc_dir=../test_vectors/tc_0001} \
             -objects [get_filesets sim_1]
```

## 출력 파일

| 파일 | 설명 |
|------|------|
| `rtl_pool_out.log` | RTL Pool 출력과 기대값 비교 로그 |
| `verification_report.txt` | 최종 검증 보고서 (PASS/FAIL + 통계) |

## 의존성

- Vivado Simulator 2020.1 이상 (또는 호환 버전)
- Ch28의 Python 스크립트로 생성된 test_vectors/

## 주요 파라미터

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| TOLERANCE | 1 | 허용 오차 (±1 LSB) |
| IMG_H, IMG_W | 28, 28 | 입력 이미지 크기 |
| C_IN, C_OUT | 1, 8 | 입력/출력 채널 수 |
| SHIFT_BITS | 7 | Re-quantization 시프트 비트 수 |

## Pass/Fail 기준

- Pool 출력 전체 픽셀에 대해 `|RTL - Golden| <= TOLERANCE`이면 PASS
- FAIL 케이스가 하나라도 있으면 전체 FAIL
