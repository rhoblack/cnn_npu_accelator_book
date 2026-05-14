"""
generate_spec_doc.py
---------------------
3권 Chapter 3 — 통합 설계 사양서 Markdown 파일 자동 생성

사용법:
    python generate_spec_doc.py [출력_폴더]

    출력 폴더를 지정하지 않으면 현재 디렉토리의 docs/ 폴더에 생성합니다.

출력 파일:
    docs/interface_spec.md     — Interface Specification
    docs/register_map.md       — Register Map
    docs/memory_map.md         — Memory Map
    docs/verification_plan.md  — Verification Plan
"""

import os
import sys
from datetime import datetime


# ============================================================
# 1. 공통 정보
# ============================================================

PROJECT_NAME = "Zybo Z7-20 CNN NPU 통합 시스템"
VERSION      = "1.0"
DATE         = datetime.now().strftime("%Y-%m-%d")
AUTHOR       = "3권 실습 팀"


# ============================================================
# 2. Interface Specification 생성
# ============================================================

def gen_interface_spec() -> str:
    lines = [
        f"# Interface Specification",
        f"",
        f"프로젝트: {PROJECT_NAME}  ",
        f"버전: {VERSION}  날짜: {DATE}  ",
        f"작성자: {AUTHOR}",
        f"",
        f"---",
        f"",
        f"## 인터페이스 목록",
        f"",
        f"| ID | 출발 | 목적 | 프로토콜 | 클럭 | 비트폭 |",
        f"|----|------|------|---------|------|--------|",
        f"| IF-01 | Pcam 5C | MIPI CSI-2 RX IP | MIPI D-PHY 2-Lane | 픽셀 클럭 | 2×1 Lane |",
        f"| IF-02 | MIPI CSI-2 RX | Video Filter | AXI4-Stream Video | 74.25 MHz | 24 bits |",
        f"| IF-03 | Video Filter | AXI VDMA S2MM | AXI4-Stream Video | 74.25 MHz | 24 bits |",
        f"| IF-04 | AXI VDMA | DDR HP0 | AXI4 Full | 100 MHz | 64 bits |",
        f"| IF-05 | AXI DMA | DDR HP2 | AXI4 Full | 100 MHz | 64 bits |",
        f"| IF-06 | AXI DMA | CNN Accelerator | AXI4-Stream | 100 MHz | 32 bits |",
        f"| IF-07 | ARM A9 PS | CNN Accelerator | AXI4-Lite | 100 MHz | 32 bits |",
        f"| IF-08 | ARM A9 PS | AXI DMA / VDMA | AXI4-Lite | 100 MHz | 32 bits |",
        f"",
        f"---",
        f"",
        f"## AXI4-Stream Video 신호 정의 (IF-02, IF-03 공통)",
        f"",
        f"| 신호 | 방향 | 비트 | 설명 |",
        f"|------|------|------|------|",
        f"| tdata | 입력/출력 | [23:0] | RGB888 픽셀 ([23:16]=R, [15:8]=G, [7:0]=B) |",
        f"| tvalid | 입력/출력 | 1 | 유효 픽셀 |",
        f"| tready | 출력/입력 | 1 | 수용 준비 |",
        f"| tlast | 입력/출력 | 1 | 라인 마지막 픽셀 |",
        f"| tuser | 입력/출력 | 1 | 프레임 첫 번째 픽셀 |",
        f"",
        f"## AXI4-Stream CNN 신호 정의 (IF-06 공통)",
        f"",
        f"| 신호 | 방향 | 비트 | 설명 |",
        f"|------|------|------|------|",
        f"| tdata | 입력/출력 | [31:0] | 4×INT8 픽셀 패킹 |",
        f"| tvalid | 입력/출력 | 1 | 유효 데이터 |",
        f"| tready | 출력/입력 | 1 | 수용 준비 |",
        f"| tlast | 입력/출력 | 1 | 버스트 마지막 |",
        f"",
    ]
    return "\n".join(lines)


# ============================================================
# 3. Register Map 생성
# ============================================================

def gen_register_map() -> str:
    lines = [
        f"# Register Map",
        f"",
        f"프로젝트: {PROJECT_NAME}  ",
        f"버전: {VERSION}  날짜: {DATE}",
        f"",
        f"---",
        f"",
        f"## CNN Accelerator (베이스: 0x43C0_0000)",
        f"",
        f"| 오프셋 | 이름 | R/W | 초기값 | 설명 |",
        f"|--------|------|-----|--------|------|",
        f"| 0x00 | CTRL | R/W | 0x0 | [0]=START, [1]=DONE(R), [2]=BUSY(R) |",
        f"| 0x04 | INPUT_ADDR | W | 0x0 | CNN 입력 버퍼 DDR 주소 (64바이트 정렬) |",
        f"| 0x08 | WEIGHT_ADDR | W | 0x0 | 가중치 버퍼 DDR 주소 |",
        f"| 0x0C | OUTPUT_ADDR | W | 0x0 | CNN 출력 버퍼 DDR 주소 (64바이트 정렬) |",
        f"| 0x10 | IMG_WIDTH | W | 28 | 입력 이미지 너비 (유효 범위: 1~64) |",
        f"| 0x14 | IMG_HEIGHT | W | 28 | 입력 이미지 높이 (유효 범위: 1~64) |",
        f"| 0x18 | CONFIG | W | - | [7:0]=입력채널, [15:8]=출력채널, [23:16]=커널크기 |",
        f"| 0x1C | STATUS | R | 0x0 | [3:0]=오류코드, [7:4]=내부상태 |",
        f"",
        f"### CTRL 레지스터 비트 상세",
        f"",
        f"```",
        f"비트 0: START",
        f"    쓰기 1 → CNN 추론 시작",
        f"    Done 확인 후 0으로 클리어 필요",
        f"비트 1: DONE (읽기 전용)",
        f"    추론 완료 시 하드웨어가 1로 설정",
        f"    START=0 쓰기 시 클리어됨",
        f"비트 2: BUSY (읽기 전용)",
        f"    추론 진행 중 1, Done 시 0",
        f"```",
        f"",
        f"---",
        f"",
        f"## AXI DMA (베이스: 0x4040_0000)",
        f"",
        f"| 오프셋 | 이름 | 설명 |",
        f"|--------|------|------|",
        f"| 0x00 | MM2S_DMACR | MM2S 제어 [0]=Run/Stop, [2]=Reset |",
        f"| 0x04 | MM2S_DMASR | MM2S 상태 [1]=Idle, [12]=IOC_Irq |",
        f"| 0x18 | MM2S_SA | 소스 주소 (DDR) |",
        f"| 0x28 | MM2S_LENGTH | 전송 길이 (bytes) |",
        f"| 0x30 | S2MM_DMACR | S2MM 제어 |",
        f"| 0x34 | S2MM_DMASR | S2MM 상태 |",
        f"| 0x48 | S2MM_DA | 목적지 주소 (DDR) |",
        f"| 0x58 | S2MM_LENGTH | 전송 길이 (bytes) |",
        f"",
        f"---",
        f"",
        f"## AXI VDMA (베이스: 0x4300_0000)",
        f"",
        f"| 오프셋 | 이름 | 설명 |",
        f"|--------|------|------|",
        f"| 0x00 | MM2S_VDMACR | MM2S 제어 [0]=Run/Stop, [2]=Reset |",
        f"| 0x04 | MM2S_VDMASR | MM2S 상태 |",
        f"| 0x50 | MM2S_VSIZE | 수직 크기 (라인 수) |",
        f"| 0x54 | MM2S_HSIZE | 수평 크기 (bytes per line) |",
        f"| 0x58 | MM2S_FRMDLY_STRIDE | Frame 지연 및 Stride |",
        f"| 0x5C | MM2S_START_ADDR1 | Frame Buffer 0 주소 |",
        f"| 0x60 | MM2S_START_ADDR2 | Frame Buffer 1 주소 |",
        f"| 0x64 | MM2S_START_ADDR3 | Frame Buffer 2 주소 |",
        f"| 0x30 | S2MM_VDMACR | S2MM 제어 |",
        f"| 0x34 | S2MM_VDMASR | S2MM 상태 |",
        f"| 0xA0 | S2MM_VSIZE | 수직 크기 |",
        f"| 0xA4 | S2MM_HSIZE | 수평 크기 |",
        f"| 0xA8 | S2MM_FRMDLY_STRIDE | Stride |",
        f"| 0xAC | S2MM_START_ADDR1 | Frame Buffer 0 주소 |",
        f"| 0xB0 | S2MM_START_ADDR2 | Frame Buffer 1 주소 |",
        f"| 0xB4 | S2MM_START_ADDR3 | Frame Buffer 2 주소 |",
        f"",
    ]
    return "\n".join(lines)


# ============================================================
# 4. Memory Map 생성
# ============================================================

def gen_memory_map() -> str:
    lines = [
        f"# Memory Map",
        f"",
        f"프로젝트: {PROJECT_NAME}  ",
        f"버전: {VERSION}  날짜: {DATE}",
        f"",
        f"---",
        f"",
        f"## DDR 1GB 주소 공간 (0x0000_0000 ~ 0x3FFF_FFFF)",
        f"",
        f"| 주소 범위 | 이름 | 크기 | 용도 |",
        f"|----------|------|------|------|",
        f"| 0x0000_0000 ~ 0x0FFF_FFFF | PS Reserved | 256 MB | PS 코드, 스택, 힙 |",
        f"| 0x1000_0000 ~ 0x103F_FFFF | Frame Buffer 0 | 4 MB | VDMA S2MM (쓰기) |",
        f"| 0x1040_0000 ~ 0x107F_FFFF | Frame Buffer 1 | 4 MB | VDMA S2MM (쓰기) |",
        f"| 0x1080_0000 ~ 0x10BF_FFFF | Frame Buffer 2 | 4 MB | VDMA MM2S (읽기) |",
        f"| 0x10C0_0000 ~ 0x1FFF_FFFF | 미사용 | ~243 MB | 향후 확장용 |",
        f"| 0x2000_0000 ~ 0x200F_FFFF | CNN Input Buffer | 1 MB | PS 쓰기, DMA 읽기 |",
        f"| 0x2100_0000 ~ 0x210F_FFFF | CNN Weight Buffer | 1 MB | DMA 읽기 (선택적) |",
        f"| 0x2200_0000 ~ 0x220F_FFFF | CNN Output Buffer | 1 MB | DMA 쓰기, PS 읽기 |",
        f"| 0x2300_0000 ~ 0x3FFF_FFFF | 미사용 | ~461 MB | 향후 확장용 |",
        f"",
        f"---",
        f"",
        f"## 버퍼 상세",
        f"",
        f"| 버퍼 | 주소 | 실제 크기 | 정렬 조건 | Cache 처리 |",
        f"|------|------|----------|---------|-----------|",
        f"| Frame Buffer 0 | 0x1000_0000 | 1280×720×4 = 3.7 MB | 4KB | PS 읽기 전 Invalidate |",
        f"| Frame Buffer 1 | 0x1040_0000 | 3.7 MB | 4KB | PS 읽기 전 Invalidate |",
        f"| Frame Buffer 2 | 0x1080_0000 | 3.7 MB | 4KB | Overlay 쓰기 후 Flush |",
        f"| CNN Input | 0x2000_0000 | 784 bytes | 64B | DMA 전송 전 Flush |",
        f"| CNN Weight | 0x2100_0000 | ~1 KB | 64B | 초기화 후 Flush |",
        f"| CNN Output | 0x2200_0000 | 5408 bytes | 64B | PS 읽기 전 Invalidate |",
        f"",
        f"---",
        f"",
        f"## C 매크로 정의 (memory_map.h)",
        f"",
        f"```c",
        f"#ifndef MEMORY_MAP_H",
        f"#define MEMORY_MAP_H",
        f"",
        f"/* Frame Buffer */",
        f"#define FRAME_BUF_0_ADDR    0x10000000UL",
        f"#define FRAME_BUF_1_ADDR    0x10400000UL",
        f"#define FRAME_BUF_2_ADDR    0x10800000UL",
        f"#define FRAME_BUF_SIZE      (1280 * 720 * 4)",
        f"",
        f"/* CNN Buffers */",
        f"#define CNN_INPUT_ADDR      0x20000000UL",
        f"#define CNN_WEIGHT_ADDR     0x21000000UL",
        f"#define CNN_OUTPUT_ADDR     0x22000000UL",
        f"",
        f"/* 버퍼 크기 */",
        f"#define CNN_INPUT_SIZE      (28 * 28)",
        f"#define CNN_OUTPUT_SIZE     (26 * 26 * 8)",
        f"",
        f"#endif /* MEMORY_MAP_H */",
        f"```",
        f"",
    ]
    return "\n".join(lines)


# ============================================================
# 5. Verification Plan 생성
# ============================================================

def gen_verification_plan() -> str:
    lines = [
        f"# Verification Plan",
        f"",
        f"프로젝트: {PROJECT_NAME}  ",
        f"버전: {VERSION}  날짜: {DATE}",
        f"",
        f"---",
        f"",
        f"## 검증 단계 개요",
        f"",
        f"| 단계 | 이름 | 설명 | 합격 기준 |",
        f"|------|------|------|---------|",
        f"| V0 | 기반 환경 | Vivado 합성, UART 출력 | 오류 없음 |",
        f"| V1 | 1권 재검증 | Pcam → HDMI | 5분 안정 동작 |",
        f"| V2 | CNN 단독 | AXI DMA + CNN 추론 | Python 일치율 ≥ 95% |",
        f"| V3 | 전처리 | ROI + Resize + Quant | Python 오차 ≤ 1 LSB |",
        f"| V4 | 통합 루프 | 전체 파이프라인 | 5 FPS 이상 |",
        f"| V5 | 최종 | Overlay + 성능 측정 | 10 FPS, 10분 안정 |",
        f"",
        f"---",
        f"",
        f"## V2: CNN 단독 검증 상세",
        f"",
        f"검증 방법:",
        f"1. DDR에 Python으로 생성한 MNIST 테스트 이미지 10장 적재",
        f"2. 각 이미지에 대해 CNN 추론 실행",
        f"3. UART로 분류 결과 출력",
        f"4. Python Golden Model 결과와 비교",
        f"",
        f"Python 검증 스크립트:",
        f"```python",
        f"# verify_cnn.py",
        f"import serial, numpy as np",
        f"",
        f"ser = serial.Serial('COM3', 115200)",
        f"results = []",
        f"for line in ser.readlines(10):",
        f"    class_id = int(line.decode().strip())",
        f"    results.append(class_id)",
        f"",
        f"golden = [7, 2, 1, 0, 4, 1, 4, 9, 5, 9]  # MNIST 첫 10장",
        f"acc = sum(r == g for r, g in zip(results, golden)) / len(golden)",
        f"print(f'Top-1 정확도: {{acc*100:.1f}}%')",
        f"```",
        f"",
        f"---",
        f"",
        f"## V3: 전처리 검증 상세",
        f"",
        f"UART를 통해 Resize 결과를 PC로 전송하고 Python으로 렌더링:",
        f"",
        f"```python",
        f"# render_roi.py",
        f"import serial, numpy as np",
        f"from PIL import Image",
        f"",
        f"ser = serial.Serial('COM3', 115200, timeout=5)",
        f"raw = ser.read(28 * 28)",
        f"img = np.frombuffer(raw, dtype=np.int8).reshape(28, 28)",
        f"img_uint8 = ((img.astype(np.float32) + 128)).astype(np.uint8)",
        f"Image.fromarray(img_uint8, 'L').save('resize_result.png')",
        f"print('저장 완료: resize_result.png')",
        f"```",
        f"",
    ]
    return "\n".join(lines)


# ============================================================
# 6. 파일 저장
# ============================================================

def save_docs(output_dir: str):
    os.makedirs(output_dir, exist_ok=True)

    files = {
        "interface_spec.md":    gen_interface_spec(),
        "register_map.md":      gen_register_map(),
        "memory_map.md":        gen_memory_map(),
        "verification_plan.md": gen_verification_plan(),
    }

    for filename, content in files.items():
        path = os.path.join(output_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[생성] {path}")

    print(f"\n[완료] {len(files)}개 문서가 {output_dir}/에 생성되었습니다.")


# ============================================================
# 7. 메인
# ============================================================

if __name__ == "__main__":
    output_dir = sys.argv[1] if len(sys.argv) > 1 else "docs"
    save_docs(output_dir)
