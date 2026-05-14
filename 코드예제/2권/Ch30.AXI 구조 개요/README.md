# Ch30. AXI 구조 개요 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/axi_timing_sim.py` | AXI4-Stream 핸드셰이크 Python 시뮬레이터 및 타이밍 다이어그램 생성 |
| `rtl/axi_stream_monitor.sv` | Testbench용 AXI4-Stream 패시브 모니터 (통계 집계, TKEEP 경고) |

## 실행 방법

### Python 시뮬레이터
```bash
cd python
pip install matplotlib
python axi_timing_sim.py
# axis_timing.png 파일에 타이밍 다이어그램 저장
```

### RTL 모니터 사용법
Testbench에 아래와 같이 인스턴스 추가:
```systemverilog
axi_stream_monitor #(
    .DATA_W(32),
    .MONITOR_NAME("MM2S_MON")
) u_mon (
    .aclk    (aclk),
    .aresetn (aresetn),
    .tdata   (mm2s_tdata),
    .tvalid  (mm2s_tvalid),
    .tready  (mm2s_tready),
    .tlast   (mm2s_tlast),
    .tkeep   (mm2s_tkeep)
);
```

## 의존성
- Python: matplotlib >= 3.5
- RTL: SystemVerilog-2012 호환 시뮬레이터 (Vivado xsim, ModelSim)
