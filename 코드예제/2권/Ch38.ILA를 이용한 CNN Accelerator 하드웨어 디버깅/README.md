# Ch38. ILA를 이용한 CNN Accelerator 하드웨어 디버깅 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/ila_csv_parser.py` | Vivado ILA CSV 파싱 및 Python 기대값 자동 비교 |

## 실행 방법

### 데모 모드 (ILA 파일 없이)
```bash
cd python
python ila_csv_parser.py --demo
```

### 실제 ILA CSV 분석
1. Vivado Hardware Manager → ILA Dashboard → Export to CSV (`ila_capture.csv`)
2. Python Golden Model에서 `expected_output.npy` 생성
3. 분석 실행:
   ```bash
   python ila_csv_parser.py --csv ila_capture.csv --expected expected_output.npy --tol 1
   ```

## Vivado ILA 설정 (Tcl)
```tcl
# Block Design에서 ILA 추가
create_debug_core u_ila_axis ila
set_property C_DATA_DEPTH 1024 [get_debug_cores u_ila_axis]
connect_debug_port u_ila_axis/probe0 [get_nets {s_axis_tdata[*]}]
connect_debug_port u_ila_axis/probe1 [get_nets s_axis_tvalid]
connect_debug_port u_ila_axis/probe2 [get_nets s_axis_tready]
connect_debug_port u_ila_axis/probe3 [get_nets s_axis_tlast]
```

## 의존성
- Python: pandas (선택), numpy
- Vivado Hardware Manager: ILA CSV 내보내기 기능
