# Ch07. Zynq Processing System 이해 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/ps_pl_axi_access.c` | PS에서 PL AXI4-Lite 레지스터 읽기/쓰기 예제 |
| `python/zynq_budget_calc.py` | Zynq 시스템 자원 예산 계산기 (대역폭, 사이클 수) |

## 빌드 방법

### sw/ps_pl_axi_access.c (Vitis Bare-metal)

1. Vitis → New Application Project (Standalone BSP)
2. `ps_pl_axi_access.c`를 프로젝트에 추가
3. `FILTER_BASEADDR`를 Vivado Address Editor의 실제 주소로 수정
4. Build → Run (Zybo Z7-20 연결 필요)

### python/zynq_budget_calc.py

```powershell
cd python
python zynq_budget_calc.py
```

## 예상 UART 출력 (ps_pl_axi_access.c)

```
=== PS-PL AXI4-Lite Register Access Demo ===
[filter] mode=0, thresh=0, ctrl_reg=0x00000004
[filter] STATUS=0x00000001  frame_active=1  sobel_ovf=0
[filter] mode=1, thresh=0, ctrl_reg=0x00000005
...
=== Demo Done ===
```

## 관련 챕터

- Chapter 7: Zynq Processing System 이해
- Chapter 4: 레지스터 맵 설계 (filter_ctrl.h)
- Chapter 12: PS에서 PL 제어하기 (axi_lite_regs.sv)
