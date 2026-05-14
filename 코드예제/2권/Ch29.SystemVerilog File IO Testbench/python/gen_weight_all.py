# gen_weight_all.py — 통합 Weight 파일 생성 스크립트
# Chapter 29 - SystemVerilog File I/O Testbench
# 2권 SystemVerilog CNN NPU 가속기 설계
#
# tb_cnn_npu_file_io.sv에서 사용하는 weight_all.mem 파일을 생성한다.
# (gen_test_vectors.py가 생성한 weight_chN.mem을 하나의 파일로 합산)

import numpy as np
import os


def merge_weight_files(tc_dir, n_filters=8, k_h=3, k_w=3):
    """
    tc_dir 내의 weight_ch0.mem ~ weight_chN.mem을 읽어
    weight_all.mem (하나의 파일)으로 저장한다.

    저장 순서: ch0 kernel (9개) → ch1 kernel (9개) → ... → chN kernel (9개)
    """
    all_weights = []
    for co in range(n_filters):
        fname = os.path.join(tc_dir, f"weight_ch{co}.mem")
        if not os.path.exists(fname):
            print(f"[ERROR] 파일 없음: {fname}")
            return False
        with open(fname, 'r') as f:
            lines = [l.strip() for l in f if l.strip() and not l.startswith('//')]
        for line in lines:
            all_weights.append(line.upper())

    # weight_all.mem 저장
    out_path = os.path.join(tc_dir, "weight_all.mem")
    with open(out_path, 'w') as f:
        for val in all_weights:
            f.write(f"{val}\n")

    print(f"weight_all.mem 생성: {out_path} ({len(all_weights)} 값)")
    return True


def add_weight_all_to_all_tc(test_vectors_dir, n_tc=5, n_filters=8):
    """
    test_vectors_dir 내의 모든 테스트 케이스에 weight_all.mem을 추가한다.
    """
    for i in range(n_tc):
        tc_dir = os.path.join(test_vectors_dir, f"tc_{i:04d}")
        if os.path.isdir(tc_dir):
            ok = merge_weight_files(tc_dir, n_filters=n_filters)
            if not ok:
                print(f"TC {i:04d}: weight_all.mem 생성 실패")
        else:
            print(f"[WARN] 디렉토리 없음: {tc_dir}")


if __name__ == "__main__":
    test_vectors_dir = "./test_vectors"
    if not os.path.isdir(test_vectors_dir):
        print(f"test_vectors 디렉토리가 없습니다. 먼저 gen_test_vectors.py를 실행하세요.")
    else:
        add_weight_all_to_all_tc(test_vectors_dir, n_tc=5)
        print("모든 테스트 케이스에 weight_all.mem 추가 완료.")
