"""
buf_verify.py — CNN Input Buffer 검증 Python 스크립트
3권 Ch15. CNN Input Buffer 설계

사용법:
  1. Vitis에서 cnn_input_buf_dump_uart() 출력을 시리얼 터미널에서 캡처
  2. capture.txt로 저장
  3. python buf_verify.py capture.txt

또는 독립 실행:
  python buf_verify.py  (내장 테스트 패턴 사용)
"""

import sys
import re
import numpy as np


# ============================================================
#  체크섬 계산 (C 코드와 동일 로직)
# ============================================================
def compute_checksum(data: np.ndarray) -> int:
    """INT8 배열의 합산 체크섬 (C cnn_input_buf_checksum 대응)"""
    return int(data.astype(np.int32).sum())


# ============================================================
#  UART 덤프 파싱
# ============================================================
def parse_uart_dump(text: str) -> np.ndarray | None:
    """
    cnn_input_buf_dump_uart() 출력 텍스트를 28×28 int8 배열로 파싱.
    형식 예:
      R00:  10  20 -30 ...
      R01:  ...
    """
    rows = []
    for line in text.splitlines():
        m = re.match(r'\s*R\d+:([\s\-\d]+)', line)
        if m:
            vals = list(map(int, m.group(1).split()))
            if len(vals) == 28:
                rows.append(vals)

    if len(rows) != 28:
        print(f"[WARN] 파싱된 행 수: {len(rows)} (기대: 28)")
        return None

    arr = np.array(rows, dtype=np.int8)
    return arr


# ============================================================
#  체크섬 줄 파싱
# ============================================================
def parse_checksum(text: str) -> int | None:
    m = re.search(r'\[CHECKSUM\]\s*(-?\d+)', text)
    if m:
        return int(m.group(1))
    return None


# ============================================================
#  독립 테스트: 내장 패턴 생성 및 검증
# ============================================================
def run_selftest():
    print("=== CNN Input Buffer 내장 셀프 테스트 ===")

    # C 코드와 동일: i % 127, 0~783 인덱스
    flat = np.array([(i % 127) for i in range(784)], dtype=np.int8)
    data = flat.reshape(28, 28)

    chk = compute_checksum(flat)
    print(f"패턴 체크섬: {chk}")

    # 검증용 재계산
    expected = sum(i % 127 for i in range(784))
    # INT32 합산이므로 overflow 없음
    assert chk == expected, f"체크섬 불일치: {chk} != {expected}"
    print("체크섬 검증 PASS")

    # 정렬 크기 확인
    aligned = ((784 + 63) // 64) * 64
    print(f"정렬 크기: {aligned} B (패딩: {aligned - 784} B)")
    assert aligned == 832

    # 더블 버퍼 주소
    buf_a = 0x20000000
    buf_b = buf_a + 0x0400
    print(f"Buffer A: 0x{buf_a:08X}")
    print(f"Buffer B: 0x{buf_b:08X}")

    print("모든 테스트 PASS")


# ============================================================
#  UART 캡처 파일 검증
# ============================================================
def verify_from_file(filename: str):
    print(f"=== UART 덤프 검증: {filename} ===")
    with open(filename, 'r') as f:
        text = f.read()

    arr = parse_uart_dump(text)
    if arr is None:
        print("[FAIL] 덤프 파싱 실패")
        return

    hw_chk = parse_checksum(text)
    sw_chk = compute_checksum(arr.flatten())

    print(f"FPGA 체크섬: {hw_chk}")
    print(f"Python 체크섬: {sw_chk}")

    if hw_chk == sw_chk:
        print("[PASS] 체크섬 일치 — Buffer 데이터 정상")
    else:
        print(f"[FAIL] 체크섬 불일치! 차이: {abs(hw_chk - sw_chk)}")

    # 픽셀 통계
    flat = arr.flatten().astype(np.int32)
    print(f"\n픽셀 통계:")
    print(f"  min={flat.min()}, max={flat.max()}, mean={flat.mean():.2f}")
    print(f"  0인 픽셀 수: {(flat == 0).sum()}")

    # ASCII 시각화 (간략)
    print("\n=== ASCII 시각화 (>0: '#', ==0: '.') ===")
    for row in range(28):
        line = ''
        for col in range(28):
            line += '#' if arr[row, col] > 0 else '.'
        print(f"  {line}")


# ============================================================
#  메인
# ============================================================
if __name__ == '__main__':
    if len(sys.argv) > 1:
        verify_from_file(sys.argv[1])
    else:
        run_selftest()
