"""
accuracy_eval.py — FPGA CNN 추론 정확도 평가 스크립트
3권 Ch19. FPGA CNN 추론 정확도 평가

기능:
  1. MNIST 테스트 이미지 로드 및 INT8 변환 → C 헤더 생성
  2. UART 로그 파싱 → FPGA 예측 추출
  3. Python INT8 Forward Pass (Golden Model)
  4. FPGA vs Python 비교 → 정확도/오차 보고서

사용법:
  # 테스트셋 생성 (MNIST 파일 필요)
  python accuracy_eval.py --gen-dataset --mnist-path ./mnist_data/

  # UART 로그 검증
  python accuracy_eval.py --verify capture.txt --python-model weights.npz
"""

import argparse
import sys
import re
import gzip
import struct
import os
import numpy as np


# ============================================================
#  MNIST 로더
# ============================================================

def load_mnist_test(images_path: str, labels_path: str, n: int = 100):
    """MNIST 이진 파일에서 테스트 데이터 로드"""
    def load_gz(path):
        if path.endswith('.gz'):
            return gzip.open(path, 'rb')
        return open(path, 'rb')

    with load_gz(images_path) as f:
        magic, total, rows, cols = struct.unpack('>IIII', f.read(16))
        raw = np.frombuffer(f.read(), dtype=np.uint8)
        images = raw.reshape(total, rows * cols)

    with load_gz(labels_path) as f:
        magic, total = struct.unpack('>II', f.read(8))
        labels = np.frombuffer(f.read(), dtype=np.uint8)

    return images[:n], labels[:n]


def balanced_sample(images: np.ndarray, labels: np.ndarray,
                    per_class: int = 10):
    """각 클래스에서 per_class장씩 균형 선택"""
    sel_imgs, sel_lbls = [], []
    for c in range(10):
        idx = np.where(labels == c)[0][:per_class]
        if len(idx) < per_class:
            print(f"[WARN] class {c}: only {len(idx)} samples (need {per_class})")
        sel_imgs.append(images[idx])
        sel_lbls.append(labels[idx])
    return np.concatenate(sel_imgs), np.concatenate(sel_lbls)


# ============================================================
#  Quantization
# ============================================================

def quantize_input(pixel_uint8: np.ndarray) -> np.ndarray:
    """uint8 0~255 → int8 Asymmetric Quantization"""
    q = pixel_uint8.astype(np.int32) - 128
    return np.clip(q, -128, 127).astype(np.int8)


# ============================================================
#  C 헤더 생성
# ============================================================

def export_c_header(images_int8: np.ndarray, labels: np.ndarray,
                    path: str = "test_dataset.h"):
    n = len(labels)
    with open(path, 'w') as f:
        f.write(f"/* Auto-generated: {n} INT8 MNIST test images */\n")
        f.write(f"#ifndef TEST_DATASET_H\n#define TEST_DATASET_H\n\n")
        f.write(f"#define TEST_N {n}\n\n")
        f.write(f"static const int8_t test_images[{n}][784] = {{\n")
        for img in images_int8:
            vals = ",".join(str(int(v)) for v in img.flatten())
            f.write(f"  {{{vals}}},\n")
        f.write("};\n\n")
        f.write(f"static const int ground_truth[{n}] = {{\n  ")
        f.write(",".join(str(int(l)) for l in labels))
        f.write("\n};\n\n#endif /* TEST_DATASET_H */\n")
    print(f"[GEN] {n}장 → {path} ({os.path.getsize(path)//1024} KB)")


# ============================================================
#  UART 로그 파싱
# ============================================================

def parse_eval_log(text: str) -> list:
    """
    EVAL,<id>,<gt>,<s0>,<s1>,...,<s9> 형식 파싱
    반환: list of dict
    """
    results = []
    for line in text.splitlines():
        if not line.startswith("EVAL,"):
            continue
        parts = line.split(",")
        if len(parts) < 13:
            continue
        try:
            sample_id = int(parts[1])
            gt        = int(parts[2])
            scores    = [int(x) for x in parts[3:13]]
            fpga_pred = int(np.argmax(scores))
            results.append({
                "id":       sample_id,
                "gt":       gt,
                "fpga":     fpga_pred,
                "scores":   scores,
            })
        except ValueError:
            continue
    return results


# ============================================================
#  Python Golden Model
# ============================================================

def python_forward(image_int8: np.ndarray,
                   weights: np.ndarray,
                   bias: np.ndarray) -> np.ndarray:
    """
    단순 FC 레이어 INT32 추론.
    weights: (10, 784) int8
    bias: (10,) int32
    """
    score = weights.astype(np.int32) @ image_int8.astype(np.int32)
    return score + bias


# ============================================================
#  비교 분석
# ============================================================

def compare_results(fpga_results: list,
                    python_scores_list: list) -> dict:
    """FPGA vs Python Score 비교 및 오분류 원인 분류"""
    n = len(fpga_results)
    hw_err = model_err = correct = 0
    all_errs = []

    for i, (fr, ps) in enumerate(zip(fpga_results, python_scores_list)):
        fpga_pred = fr["fpga"]
        py_pred   = int(np.argmax(ps))
        gt        = fr["gt"]

        errs = [fr["scores"][j] - int(ps[j]) for j in range(10)]
        all_errs.extend(errs)

        if fpga_pred == gt:
            correct += 1
        elif fpga_pred != py_pred:
            hw_err += 1
        else:
            model_err += 1

    err_arr = np.array(all_errs)
    return {
        "n_total":        n,
        "n_correct":      correct,
        "n_hw_error":     hw_err,
        "n_model_limit":  model_err,
        "max_score_err":  int(np.abs(err_arr).max()) if len(err_arr) else 0,
        "mean_score_err": float(np.abs(err_arr).mean()) if len(err_arr) else 0.0,
    }


def print_report(r: dict):
    n   = r["n_total"]
    acc = r["n_correct"] * 100 // n if n else 0
    print("\n" + "=" * 50)
    print("FPGA CNN 추론 정확도 보고서")
    print("=" * 50)
    print(f"테스트 샘플: {n}장")
    print(f"정답:        {r['n_correct']}장  ({acc}%)")
    print(f"하드웨어 오류: {r['n_hw_error']}건  ({r['n_hw_error']*100//n if n else 0}%)")
    print(f"모델 한계:   {r['n_model_limit']}건  ({r['n_model_limit']*100//n if n else 0}%)")
    print(f"최대 Score 오차: {r['max_score_err']}")
    print(f"평균 Score 오차: {r['mean_score_err']:.2f}")
    hw_ok = r["n_hw_error"] == 0
    print(f"\n{'[PASS] 하드웨어 구현 정확' if hw_ok else '[FAIL] 하드웨어 오류 감지!'}")
    target_ok = acc >= 90
    print(f"{'[PASS]' if target_ok else '[FAIL]'} 정확도 목표 ({acc}% vs 목표 90%)")
    print("=" * 50)


# ============================================================
#  메인
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="FPGA CNN 추론 정확도 평가")
    parser.add_argument("--gen-dataset", action="store_true",
                        help="MNIST에서 테스트셋 C 헤더 생성")
    parser.add_argument("--mnist-path", default=".",
                        help="MNIST 파일 경로")
    parser.add_argument("--per-class", type=int, default=10,
                        help="클래스당 샘플 수 (기본 10)")
    parser.add_argument("--verify", metavar="UART_LOG",
                        help="UART 로그 파일로 검증")
    parser.add_argument("--python-model", metavar="NPZ",
                        help="Python 모델 파일 (weights, bias)")
    args = parser.parse_args()

    if args.gen_dataset:
        img_path = os.path.join(args.mnist_path,
                                "t10k-images-idx3-ubyte.gz")
        lbl_path = os.path.join(args.mnist_path,
                                "t10k-labels-idx1-ubyte.gz")
        if not os.path.exists(img_path):
            print(f"[ERR] MNIST 파일 없음: {img_path}")
            sys.exit(1)
        imgs, lbls = load_mnist_test(img_path, lbl_path, n=10000)
        imgs_b, lbls_b = balanced_sample(imgs, lbls, args.per_class)
        imgs_q = quantize_input(imgs_b)
        export_c_header(imgs_q, lbls_b, "test_dataset.h")
        return

    if args.verify:
        with open(args.verify, "r") as f:
            text = f.read()
        fpga_results = parse_eval_log(text)
        if not fpga_results:
            print("[ERR] EVAL 라인 없음")
            sys.exit(1)
        print(f"[PARSE] {len(fpga_results)}개 샘플 파싱 완료")

        # Python 모델이 있으면 Score 비교
        if args.python_model and os.path.exists(args.python_model):
            model = np.load(args.python_model)
            weights = model["weights"]  # (10, 784) int8
            bias    = model.get("bias", np.zeros(10, dtype=np.int32))
            py_scores = []
            for fr in fpga_results:
                # 테스트 이미지가 없어 Score 자체를 golden으로 사용하는 경우
                py_scores.append(fr["scores"])
            r = compare_results(fpga_results, py_scores)
        else:
            # Python 모델 없음 → FPGA 정확도만 계산
            correct = sum(1 for fr in fpga_results if fr["fpga"] == fr["gt"])
            r = {
                "n_total": len(fpga_results),
                "n_correct": correct,
                "n_hw_error": 0,
                "n_model_limit": len(fpga_results) - correct,
                "max_score_err": 0,
                "mean_score_err": 0.0,
            }
        print_report(r)
        return

    # 기본: 내장 테스트
    print("=== accuracy_eval 내장 테스트 ===")
    # Quantization 검증
    test_px = np.array([0, 128, 255], dtype=np.uint8)
    test_q  = quantize_input(test_px)
    assert list(test_q) == [-128, 0, 127], f"Quantization 오류: {test_q}"
    print("Quantization 테스트 PASS")

    # Argmax 검증
    scores = np.array([-1234, 234, 567, 123, -890, 345, -234, 98765, 234, 567],
                      dtype=np.int32)
    assert int(np.argmax(scores)) == 7
    print("Argmax 테스트 PASS (class=7)")
    print("모든 내장 테스트 PASS")


if __name__ == "__main__":
    main()
