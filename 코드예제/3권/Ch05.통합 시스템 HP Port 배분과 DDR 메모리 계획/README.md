# Ch05. 통합 시스템 HP Port 배분과 DDR 메모리 계획 — 코드예제

## 파일 목록

| 폴더 | 파일 | 설명 |
|------|------|------|
| sw/ | memory_map.h | DDR 메모리 맵 전체 주소 상수, 정렬 검사 매크로 |
| sw/ | hp_port_verify.c | HP Port 배분 및 DDR 버퍼 R/W 검증 Bare-metal 코드 |
| python/ | memory_map_calc.py | 메모리 맵 계산, 대역폭 예산, 겹침 검사, 헤더 생성 |

## 빌드 / 실행 방법

### Bare-metal (sw/)

```
1. Xilinx Vitis 2022.1 실행
2. 새 프로젝트 생성 → Zybo-Z7-20 선택
3. hw_port_verify.c, memory_map.h를 src/ 폴더에 복사
4. BSP 라이브러리: xil_cache, xil_io, xil_printf 포함 확인
5. Build → Program FPGA → Run
6. UART 115200 baud로 결과 확인
```

### Python

```bash
cd python
python memory_map_calc.py
```

Python 3.8 이상, 추가 패키지 없음.

## 의존성

| 항목 | 버전 |
|------|------|
| Xilinx Vivado | 2022.1 |
| Xilinx Vitis | 2022.1 |
| BSP | standalone_v7 이상 |
| Python | 3.8+ |

## 주요 주소 상수

| 버퍼 | 시작 주소 | 크기 | HP Port |
|-----|---------|------|--------|
| VDMA Frame Buffer | 0x10000000 | 8MB | HP0 |
| CNN Input Buffer | 0x20000000 | 4KB | HP2 |
| CNN Weight Buffer | 0x21000000 | 1MB | HP2 |
| CNN Output Buffer | 0x22000000 | 64KB | HP2 |
| HDMI Overlay Buffer | 0x23000000 | 4MB | HP0 |
