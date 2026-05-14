#!/usr/bin/env python3
"""
frame_dump_receiver.py
3권 Ch10 — UART Frame Dump 수신기

Bare-metal의 frame_dump_uart() 함수가 전송한 Raw Binary를
수신해 PNG 이미지로 저장한다.

의존성: pyserial, numpy, Pillow
  pip install pyserial numpy Pillow

사용법:
  python frame_dump_receiver.py --port COM3 --baud 115200 --out dump.png
  python frame_dump_receiver.py --port COM3 --bgr   # BGR 채널 보정
"""
import argparse
import struct
import serial
import numpy as np
from PIL import Image

MAGIC  = b'FDUMP'
FOOTER = bytes([0xDE, 0xAD, 0xBE, 0xEF])

def receive_frame_dump(port: str, baud: int,
                       timeout: float = 10.0) -> np.ndarray:
    """UART에서 Frame Dump 수신 → numpy 배열 (H, W, 3) uint8"""
    ser = serial.Serial(port, baud, timeout=timeout)
    print(f"[INFO] Waiting for FDUMP header on {port} @ {baud} bps ...")
    buf = b''
    while True:
        byte = ser.read(1)
        if not byte:
            raise TimeoutError("UART 수신 타임아웃 — Bare-metal 측 Dump 실행 확인")
        buf += byte
        if buf.endswith(MAGIC):
            break
    hdr = ser.read(4)
    w = struct.unpack_from('<H', hdr, 0)[0]
    h = struct.unpack_from('<H', hdr, 2)[0]
    total = w * h * 3
    print(f"[INFO] 수신 크기: {w}x{h} = {total} bytes")
    data = b''
    while len(data) < total:
        chunk = ser.read(min(4096, total - len(data)))
        if not chunk:
            raise TimeoutError("픽셀 데이터 수신 타임아웃")
        data += chunk
        print(f"\r  진행: {len(data):,}/{total:,} bytes", end='', flush=True)
    print()
    footer = ser.read(4)
    if footer != FOOTER:
        print(f"[WARN] 푸터 불일치: {footer.hex()} (예상: deadbeef)")
    else:
        print("[INFO] 푸터 확인 OK")
    ser.close()
    return np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)

def simulate_dump(w: int = 64, h: int = 64) -> np.ndarray:
    """
    실제 UART 없이 테스트: 그라데이션 패턴 생성
    """
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            arr[y, x, 0] = int(x / w * 255)   # R: 좌→우 그라데이션
            arr[y, x, 1] = int(y / h * 255)   # G: 상→하 그라데이션
            arr[y, x, 2] = 128                 # B: 고정
    return arr

def main():
    parser = argparse.ArgumentParser(description='UART Frame Dump 수신기')
    parser.add_argument('--port', default='COM3')
    parser.add_argument('--baud', type=int, default=115200)
    parser.add_argument('--out',  default='frame_dump.png')
    parser.add_argument('--bgr',  action='store_true',
                        help='BGR→RGB 채널 순서 보정')
    parser.add_argument('--sim',  action='store_true',
                        help='시뮬레이션 모드 (UART 없이 테스트)')
    args = parser.parse_args()

    if args.sim:
        print("[SIM] 시뮬레이션 모드: 그라데이션 패턴 생성")
        img_arr = simulate_dump()
    else:
        img_arr = receive_frame_dump(args.port, args.baud)

    if args.bgr:
        img_arr = img_arr[:, :, ::-1].copy()
        print("[INFO] BGR → RGB 변환 적용")

    img = Image.fromarray(img_arr, 'RGB')
    img.save(args.out)
    print(f"[OK] 저장: {args.out}  ({img.width}x{img.height})")
    print(f"[STAT] R mean={img_arr[:,:,0].mean():.1f}  "
          f"G mean={img_arr[:,:,1].mean():.1f}  "
          f"B mean={img_arr[:,:,2].mean():.1f}")

if __name__ == '__main__':
    main()
