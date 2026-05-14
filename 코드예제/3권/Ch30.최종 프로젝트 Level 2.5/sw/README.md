# Ch30. 최종 프로젝트 Level 2.5 — 코드 예제

## 파일 목록

| 경로 | 파일 | 설명 |
|------|------|------|
| sw/ | `level25_main.c` | Level 2.5 전체 구현 |
| python/ | `recv_and_compare.py` | UART 이미지 수신 + Golden 비교 |

## 빌드 및 실행

1. Vitis Bare-metal 프로젝트 생성
2. `level25_main.c` 를 `src/` 에 복사
3. Build → Program FPGA → Run
4. UART 터미널(115200bps)에서:
   - `C`: 카메라 캡처 + CNN 추론 실행
   - `S`: 처리된 이미지(784 bytes INT8) UART 전송
   - `Q`: 종료

## Python 검증

```bash
pip install pyserial numpy
python recv_and_compare.py --port COM3 --n 5
```

## 의존성

- VDMA, AXI DMA Xilinx IP
- CNN Accelerator IP (AXI4-Lite + AXI4-Stream)
- DDR: 10 MB 이상 (Frame Buffer + CNN 버퍼)
- Python: pyserial, numpy
