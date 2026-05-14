# Ch02. Zybo Z7-20 리소스 개요 — 코드 예제

## 파일 목록

### rtl/

| 파일 | 용도 |
|------|------|
| `bram_sdp_8bit.sv` | BRAM36 Simple Dual-Port 8비트 기본 구조 |
| `dsp48e1_mac_int8.sv` | DSP48E1 INT8 MAC 자동 추론(inference) 최소 예시 |

### python/

| 파일 | 용도 |
|------|------|
| `parse_vivado_utilization.py` | Vivado 합성 보고서 파서, 리소스 사용률 출력 |

### tb/

Ch02는 별도 Testbench 없음. bram_sdp_8bit.sv의 Testbench는 Ch18에서 제공됩니다.

---

## RTL 합성 확인 방법

### BRAM36 추론 확인

1. Vivado에서 `bram_sdp_8bit.sv`를 포함한 프로젝트 생성
2. Synthesis 실행
3. `Open Synthesized Design → Report Utilization`
4. Section 3 - Memory → `RAMB36 = 1` 확인

### DSP48E1 추론 확인

1. `dsp48e1_mac_int8.sv` 합성
2. `Report Utilization → Section 4 - DSP48E1 = 1` 확인
3. `Synthesis Messages`에서 DSP 관련 경고 없는지 확인

---

## Python 보고서 파서 실행

```bash
# 데모 모드 (보고서 파일 없이 샘플 출력)
python parse_vivado_utilization.py

# 실제 보고서 파싱
python parse_vivado_utilization.py /path/to/utilization_synth.rpt
```

보고서 파일 위치 (Vivado 프로젝트):
```
<project_name>.runs/synth_1/utilization_synth.rpt
```

---

## Z7-20 리소스 총량 참고

| 자원 | 총량 | CNN 가속기 예상 사용 |
|------|------|------------------|
| LUT | 53,200 | ~15,000 (28%) |
| FF | 106,400 | ~20,000 (19%) |
| BRAM36 | 140 | 6~8 (6%) |
| DSP48E1 | 220 | 9~72 (4~33%) |
