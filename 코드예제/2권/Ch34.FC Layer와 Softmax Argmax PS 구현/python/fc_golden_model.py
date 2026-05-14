"""
fc_golden_model.py
Chapter 34 — FC Layer + Softmax + Argmax Python Golden Model

C 구현 검증을 위한 Python 기준 구현.
동일한 Weight/Input으로 C와 Python 결과를 비교한다.

실행: python fc_golden_model.py
의존성: numpy (pip install numpy)
"""

import numpy as np


def fc_forward_int8(W: np.ndarray, x: np.ndarray, b: np.ndarray) -> np.ndarray:
    """
    INT8 FC Layer 순전파 (Python/NumPy 기준 구현).
    C와 동일한 정수 연산으로 bit-exact 검증 가능.

    Parameters
    ----------
    W : INT8 가중치 행렬, shape [out_features, in_features]
    x : INT8 입력 벡터, shape [in_features]
    b : INT32 편향, shape [out_features]

    Returns
    -------
    logits : INT32 누산 결과, shape [out_features]
    """
    # astype int32로 변환하여 INT8 × INT8 오버플로 방지
    return (W.astype(np.int32) @ x.astype(np.int32) + b.astype(np.int32))


def softmax_stable(logits: np.ndarray) -> np.ndarray:
    """
    수치 안정 Softmax (max subtraction trick).

    Parameters
    ----------
    logits : INT32 또는 float 입력, shape [num_classes]

    Returns
    -------
    probs : float 확률, shape [num_classes]
    """
    logits_f = logits.astype(np.float64)
    # max subtraction으로 오버플로 방지
    logits_f -= logits_f.max()
    exp_vals = np.exp(logits_f)
    return exp_vals / exp_vals.sum()


def argmax(probs: np.ndarray) -> int:
    """최대 확률 클래스 인덱스 반환."""
    return int(np.argmax(probs))


def mnist_classify_golden(pool_out: np.ndarray,
                           W_fc: np.ndarray,
                           b_fc: np.ndarray):
    """
    Python Golden Model: MaxPool 출력 → MNIST 분류.

    Parameters
    ----------
    pool_out : INT8 벡터, shape [IN_FEATURES]
    W_fc     : INT8 가중치, shape [NUM_CLASSES, IN_FEATURES]
    b_fc     : INT32 편향, shape [NUM_CLASSES]

    Returns
    -------
    pred    : 예측 클래스 (0~9)
    probs   : Softmax 확률
    logits  : INT32 누산 logit
    """
    logits = fc_forward_int8(W_fc, pool_out, b_fc)
    probs  = softmax_stable(logits)
    pred   = argmax(probs)
    return pred, probs, logits


def compare_with_c(c_logits, c_probs, c_pred,
                   py_logits, py_probs, py_pred,
                   tol_prob=1e-3):
    """
    C 구현과 Python Golden Model 결과 비교.

    반환: 모두 통과하면 True
    """
    print("=" * 55)
    print("C vs Python Golden Model 비교")
    print("=" * 55)
    # Argmax 비교 (bit-exact)
    pred_match = (c_pred == py_pred)
    print(f"Argmax: C={c_pred}, Python={py_pred} → {'PASS' if pred_match else 'FAIL'}")
    # Logit 비교 (INT32 bit-exact)
    logit_arr_c  = np.array(c_logits,  dtype=np.int32)
    logit_arr_py = np.array(py_logits, dtype=np.int32)
    logit_match  = np.all(logit_arr_c == logit_arr_py)
    print(f"Logits bit-exact: {'PASS' if logit_match else 'FAIL'}")
    if not logit_match:
        diff = np.abs(logit_arr_c.astype(np.int64) - logit_arr_py.astype(np.int64))
        print(f"  Max diff: {diff.max()}")
    # Softmax 확률 비교 (허용 오차 tol_prob)
    prob_arr_c  = np.array(c_probs,  dtype=np.float64)
    prob_arr_py = np.array(py_probs, dtype=np.float64)
    max_prob_diff = np.abs(prob_arr_c - prob_arr_py).max()
    prob_match = (max_prob_diff < tol_prob)
    print(f"Softmax prob diff (max): {max_prob_diff:.6f} ≤ {tol_prob} → {'PASS' if prob_match else 'FAIL'}")
    all_pass = pred_match and logit_match and prob_match
    print(f"최종 결과: {'ALL PASS' if all_pass else 'SOME FAILURES'}")
    return all_pass


def generate_test_weights(in_feat=1352, num_classes=10, seed=42):
    """
    테스트용 INT8 가중치 생성 (실제 학습된 가중치 대체용).
    """
    rng = np.random.default_rng(seed)
    W = rng.integers(-64, 64, size=(num_classes, in_feat), dtype=np.int8)
    b = rng.integers(-1000, 1000, size=(num_classes,), dtype=np.int32)
    return W, b


if __name__ == "__main__":
    IN_FEATURES = 1352
    NUM_CLASSES = 10
    np.random.seed(123)

    # 테스트 입력 생성 (INT8 범위)
    pool_out = np.random.randint(-64, 64, size=IN_FEATURES, dtype=np.int8)

    # 테스트 가중치 생성
    W_fc, b_fc = generate_test_weights(IN_FEATURES, NUM_CLASSES)

    # Python Golden Model 실행
    pred_py, probs_py, logits_py = mnist_classify_golden(pool_out, W_fc, b_fc)

    print(f"[Python] Logits : {logits_py}")
    print(f"[Python] Probs  : {np.round(probs_py, 4)}")
    print(f"[Python] Pred   : {pred_py} (confidence: {probs_py[pred_py]*100:.2f}%)")

    # C 구현 검증 시나리오 (C 결과를 직접 입력하거나 UART로 수집)
    # 여기서는 Python 결과를 C 기준으로 가정 (자기 검증)
    print("\n[자기 검증] Python 결과를 C 기준으로 비교:")
    compare_with_c(logits_py.tolist(), probs_py.tolist(), pred_py,
                   logits_py.tolist(), probs_py.tolist(), pred_py)

    # 가중치/입력을 .npy 또는 .h 파일로 저장 (C 코드 통합 목적)
    np.save("W_fc_test.npy", W_fc)
    np.save("b_fc_test.npy", b_fc)
    np.save("pool_out_test.npy", pool_out)
    print("\n[저장] W_fc_test.npy, b_fc_test.npy, pool_out_test.npy")
    print("  → C 코드에서 #include 방식으로 포함 가능 (별도 변환 스크립트 필요)")
