"""
integration_scope_check.py
--------------------------
3권 Chapter 2 — 통합 범위 파일 존재 여부 자동 확인 스크립트

사용법:
    python integration_scope_check.py [프로젝트_루트]

    프로젝트 루트를 지정하지 않으면 현재 디렉토리를 사용합니다.

출력:
    1권/2권 산출물 존재 여부, 누락 파일 목록, 체크리스트 요약
"""

import os
import sys
import json
from pathlib import Path


# ============================================================
# 1. 확인 대상 파일 목록 정의
# ============================================================

# 1권 산출물 (영상처리 시스템)
VOL1_REQUIRED = [
    # Vivado 프로젝트
    {"rel": "1권_project", "pattern": "*.xpr",  "desc": "1권 Vivado 프로젝트 파일"},
    {"rel": "1권_project", "pattern": "*.bit",  "desc": "1권 Bitstream"},
    {"rel": "1권_project", "pattern": "*.xsa",  "desc": "1권 Hardware Description"},
    # 소프트웨어 소스
    {"rel": "1권_sw",      "pattern": "vdma_ctrl.c",  "desc": "VDMA 제어 코드"},
    {"rel": "1권_sw",      "pattern": "vdma_ctrl.h",  "desc": "VDMA 헤더"},
    {"rel": "1권_sw",      "pattern": "pcam_hdmi_main.c", "desc": "Pcam→HDMI 메인"},
    # RTL 소스
    {"rel": "1권_rtl",     "pattern": "video_filter_top.sv", "desc": "Video Filter RTL"},
]

# 2권 산출물 (CNN Accelerator)
VOL2_REQUIRED = [
    # RTL 소스
    {"rel": "2권_rtl", "pattern": "cnn_accelerator_top.sv", "desc": "CNN Accel 최상위"},
    {"rel": "2권_rtl", "pattern": "conv_core.sv",           "desc": "Conv Core RTL"},
    {"rel": "2권_rtl", "pattern": "mac_unit.sv",            "desc": "MAC Unit RTL"},
    {"rel": "2권_rtl", "pattern": "weight_rom.sv",          "desc": "Weight ROM RTL"},
    # Python
    {"rel": "2권_python", "pattern": "conv_golden.py",      "desc": "Python Golden Model"},
    {"rel": "2권_python", "pattern": "*.npy",               "desc": "INT8 가중치 파일"},
    # 문서
    {"rel": "2권_docs",   "pattern": "*.md",                "desc": "레지스터 맵 문서"},
]

# 3권 통합에 새로 작성할 파일 (아직 없어야 정상)
VOL3_NEW_FILES = [
    "sw/main.c",
    "sw/cnn_preproc.c",
    "sw/cnn_preproc.h",
    "sw/cnn_ctrl.c",
    "sw/cnn_ctrl.h",
    "sw/dma_ctrl.c",
    "sw/dma_ctrl.h",
    "sw/overlay.c",
    "sw/overlay.h",
    "sw/memory_map.h",
    "sw/reg_map.h",
    "sw/utils.c",
    "sw/utils.h",
]


# ============================================================
# 2. 파일 탐색 함수
# ============================================================

def find_files_by_pattern(base_dir: Path, pattern: str) -> list:
    """glob 패턴으로 파일 탐색 (재귀)"""
    return list(base_dir.rglob(pattern))


def check_required_files(base_dir: Path, required_list: list) -> dict:
    """
    required_list의 각 항목에 대해 파일 존재 여부 확인
    반환: {desc: {"found": bool, "path": str or None}}
    """
    results = {}
    for item in required_list:
        sub_dir = base_dir / item["rel"]
        found = find_files_by_pattern(base_dir, item["pattern"])
        results[item["desc"]] = {
            "found": len(found) > 0,
            "path": str(found[0]) if found else None,
            "pattern": item["pattern"],
        }
    return results


# ============================================================
# 3. 보고서 출력
# ============================================================

def print_check_results(title: str, results: dict):
    """체크 결과 출력"""
    print(f"\n{'='*55}")
    print(f"  {title}")
    print(f"{'='*55}")

    found_count = sum(1 for v in results.values() if v["found"])
    total_count = len(results)

    for desc, info in results.items():
        status = "[O]" if info["found"] else "[X]"
        path_info = f"  → {info['path']}" if info["path"] else ""
        print(f"  {status} {desc}{path_info}")

    print(f"\n  결과: {found_count}/{total_count} 항목 확인됨")
    if found_count < total_count:
        print(f"  주의: {total_count - found_count}개 항목 누락 — 해당 권 작업 폴더 확인 필요")


def print_vol3_template(project_dir: Path):
    """3권 프로젝트 구조 템플릿 출력"""
    print(f"\n{'='*55}")
    print(f"  3권 통합 프로젝트 권장 폴더 구조")
    print(f"{'='*55}")

    tree = [
        "integration_project/",
        "├── rtl/                ← 2권 CNN Accelerator .sv 소스",
        "│   ├── cnn_accelerator_top.sv",
        "│   ├── conv_core.sv",
        "│   └── ...",
        "├── bd/                 ← Vivado Block Design 백업 (.tcl)",
        "├── sw/                 ← 1권+2권 재사용 + 3권 신규",
        "│   ├── main.c          [신규]",
        "│   ├── cnn_preproc.c   [신규]",
        "│   ├── cnn_ctrl.c      [신규]",
        "│   ├── dma_ctrl.c      [신규]",
        "│   ├── overlay.c       [신규]",
        "│   ├── memory_map.h    [신규]",
        "│   ├── vdma_ctrl.c     [1권 재사용]",
        "│   └── pcam_drv.c      [1권 재사용]",
        "├── sim/                ← Testbench",
        "│   └── tb_integration.sv",
        "├── python/             ← Golden Model",
        "│   ├── conv_golden.py  [2권 재사용]",
        "│   └── verify_quant.py [신규]",
        "├── docs/               ← 설계 문서",
        "│   ├── interface_spec.md",
        "│   ├── register_map.md",
        "│   └── memory_map.md",
        "└── constraints/        ← XDC 제약 파일",
        "    └── zybo_z7.xdc",
    ]

    for line in tree:
        print(f"  {line}")


def generate_checklist_json(vol1_results: dict, vol2_results: dict,
                             output_path: str = "integration_checklist.json"):
    """체크리스트를 JSON으로 저장 (CI 자동화 연동 목적)"""
    checklist = {
        "vol1": {k: v["found"] for k, v in vol1_results.items()},
        "vol2": {k: v["found"] for k, v in vol2_results.items()},
        "vol1_ready": all(v["found"] for v in vol1_results.values()),
        "vol2_ready": all(v["found"] for v in vol2_results.values()),
    }
    checklist["integration_ready"] = checklist["vol1_ready"] and checklist["vol2_ready"]

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(checklist, f, ensure_ascii=False, indent=2)

    print(f"\n[INFO] 체크리스트 저장: {output_path}")
    return checklist


# ============================================================
# 4. 메인
# ============================================================

def main():
    if len(sys.argv) > 1:
        project_root = Path(sys.argv[1])
    else:
        project_root = Path.cwd()

    print(f"[INFO] 프로젝트 루트: {project_root}")

    # 1권/2권 산출물 확인
    vol1_results = check_required_files(project_root, VOL1_REQUIRED)
    vol2_results = check_required_files(project_root, VOL2_REQUIRED)

    print_check_results("1권 영상처리 시스템 산출물 확인", vol1_results)
    print_check_results("2권 CNN Accelerator 산출물 확인", vol2_results)

    # 3권 프로젝트 구조 템플릿
    print_vol3_template(project_root)

    # JSON 체크리스트 저장
    checklist = generate_checklist_json(vol1_results, vol2_results)

    # 최종 판단
    print(f"\n{'='*55}")
    print(f"  통합 준비 상태")
    print(f"{'='*55}")
    if checklist["integration_ready"]:
        print("  [READY] 1권/2권 산출물 모두 확인 — 3권 통합 작업 시작 가능")
    else:
        if not checklist["vol1_ready"]:
            print("  [WARN]  1권 산출물 일부 누락 — 1권 복습 및 파일 정리 필요")
        if not checklist["vol2_ready"]:
            print("  [WARN]  2권 산출물 일부 누락 — 2권 복습 및 파일 정리 필요")
        print("  [NOTE]  누락 항목을 먼저 해결한 후 3권을 진행하세요.")


if __name__ == "__main__":
    main()
