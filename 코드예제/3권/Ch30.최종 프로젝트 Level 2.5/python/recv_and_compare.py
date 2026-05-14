"""
recv_and_compare.py — Level 2.5 UART 이미지 수신 + Python Golden 비교
Ch30

사용법:
    python recv_and_compare.py --port COM3 --n 5
    (COM3은 실제 UART 포트로 교체)
"""

import argparse
import numpy as np
import sys

def recv_cnn_input_from_uart(ser):
    """UART에서 BEGIN_IMAGE ~ END_IMAGE 구간 파싱"""
    lines = []
    reading = False
    while True:
        try:
            line = ser.readline().decode(errors='ignore').strip()
        except Exception as e:
            print(f"Read error: {e}")
            break
        if line == 'BEGIN_IMAGE':
            reading = True
            lines = []
        elif line == 'END_IMAGE' and reading:
            break
        elif reading and line:
            lines.append(line)

    values = []
    for l in lines:
        for v in l.split(','):
            v = v.strip()
            if v:
                values.append(int(v))
    if len(values) != 784:
        print(f"WARNING: Expected 784 bytes, got {len(values)}")
    return np.array(values, dtype=np.int8).reshape(28, 28)

def dummy_golden_predict(img_int8):
    """
    간단한 Golden Model (더미 구현)
    실제 사용 시 2권 int8_cnn_model.py의 CNN_INT8 클래스를 import해 사용
    """
    # 이미지 중앙 8×8 블록의 평균이 가장 밝은 사분면 → 클래스 결정 (더미)
    img = img_int8.astype(np.float32) + 128.0  # INT8 → [0,255]
    quadrant_means = [
        img[0:14,  0:14 ].mean(),   # top-left
        img[0:14,  14:28].mean(),   # top-right
        img[14:28, 0:14 ].mean(),   # bottom-left
        img[14:28, 14:28].mean(),   # bottom-right
    ]
    return int(np.argmax(quadrant_means))  # 0~3 (실제 모델로 교체 필요)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',    default='COM3')
    parser.add_argument('--baud',    type=int, default=115200)
    parser.add_argument('--n',       type=int, default=5, help='Test count')
    parser.add_argument('--offline', action='store_true',
                        help='Offline mode: use saved image file')
    parser.add_argument('--image',   default='captured_image.npy')
    args = parser.parse_args()

    results = []

    if args.offline:
        # 저장된 이미지로 테스트
        img = np.load(args.image)
        pred = dummy_golden_predict(img)
        print(f"Offline Golden prediction: {pred}")
        return

    import serial
    ser = serial.Serial(args.port, args.baud, timeout=10)
    print(f"Connected to {args.port} @ {args.baud}")
    print(f"Running {args.n} capture-and-infer cycles...")
    print("(Send 'C' then 'S' from UART terminal)")

    for trial in range(args.n):
        print(f"\n--- Trial {trial+1}/{args.n} ---")
        print("Waiting for image (send 'C' then 'S' on board)...")
        img = recv_cnn_input_from_uart(ser)
        golden_pred = dummy_golden_predict(img)
        print(f"Golden prediction: {golden_pred}")
        np.save(f'image_trial_{trial}.npy', img)
        results.append(golden_pred)

    ser.close()
    print(f"\nAll Golden predictions: {results}")

if __name__ == '__main__':
    main()
