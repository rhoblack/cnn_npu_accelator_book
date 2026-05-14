#!/usr/bin/env python3
"""
vitis_project_helper.py
Vitis 프로젝트 관련 자동화 도우미
1권 Chapter 10 — Vitis Bare-metal 프로젝트 작성

기능:
  1) XSCT 스크립트 생성: Platform/Application 프로젝트 자동 생성 Tcl 출력
  2) ELF 파일 크기 분석: arm-none-eabi-size로 섹션별 크기 확인
  3) 트러블슈팅 체크리스트 출력

실행: python vitis_project_helper.py
의존성: Python 3.8+, Vitis 2022.x (ELF 분석 기능 사용 시)
"""

import subprocess
from pathlib import Path


def generate_xsct_script(
    workspace: str,
    xsa_path: str,
    platform_name: str = "zybo_platform",
    app_name: str = "bare_metal_app",
) -> str:
    """
    XSCT(Xilinx Software Command-Line Tool) Tcl 스크립트를 생성한다.
    생성된 스크립트를 xsct.bat로 실행하면 GUI 없이 프로젝트를 생성할 수 있다.

    Parameters
    ----------
    workspace : str
        Vitis 워크스페이스 디렉토리 경로
    xsa_path : str
        Vivado에서 Export한 .xsa 파일 경로
    platform_name : str
        생성할 Platform Project 이름
    app_name : str
        생성할 Application Project 이름

    Returns
    -------
    str : XSCT Tcl 스크립트 내용
    """
    script = f"""\
# Vitis 프로젝트 자동 생성 스크립트 (XSCT)
# 사용법: xsct {app_name}_create.tcl

# 1) Workspace 설정
setws {workspace}

# 2) Platform Project 생성
platform create -name {platform_name} \\
    -hw {{{xsa_path}}} \\
    -os standalone \\
    -proc ps7_cortexa9_0 \\
    -arch 32

# 3) Platform 빌드
platform generate

# 4) Application Project 생성 (Empty C Template)
app create -name {app_name} \\
    -platform {platform_name} \\
    -domain standalone_ps7_cortexa9_0 \\
    -template {{Empty Application(C)}}

# 5) 소스 파일 import (./src 폴더의 모든 .c 파일)
importsources -name {app_name} -path {{./src}}

# 6) Application 빌드
app build -name {app_name}

puts "=== 빌드 완료: {app_name}.elf ==="
"""
    return script


def analyze_elf_size(elf_path: str, vitis_version: str = "2022.2") -> dict:
    """
    ELF 파일의 섹션별 크기를 arm-none-eabi-size 명령으로 분석한다.

    Parameters
    ----------
    elf_path : str
        분석할 .elf 파일 경로
    vitis_version : str
        Vitis 설치 버전 (기본 "2022.2")

    Returns
    -------
    dict with keys: text_bytes, data_bytes, bss_bytes, total_bytes
    """
    # Vitis 기본 설치 경로 (Windows)
    size_tool = (
        f"C:\\Xilinx\\Vitis\\{vitis_version}\\gnu\\aarch32\\nt\\"
        f"gcc-arm-none-eabi\\bin\\arm-none-eabi-size.exe"
    )
    if not Path(size_tool).exists():
        return {"error": f"size 도구를 찾을 수 없음: {size_tool}\n"
                         f"Vitis {vitis_version}이 설치되어 있는지 확인하세요."}
    if not Path(elf_path).exists():
        return {"error": f"ELF 파일 없음: {elf_path}"}

    try:
        result = subprocess.run(
            [size_tool, elf_path],
            capture_output=True, text=True, timeout=10
        )
        lines = result.stdout.strip().split("\n")
        if len(lines) < 2:
            return {"error": "size 출력 파싱 실패"}
        # 출력 형식: text   data   bss   dec   hex   filename
        parts = lines[1].split()
        return {
            "text_bytes"  : int(parts[0]),
            "data_bytes"  : int(parts[1]),
            "bss_bytes"   : int(parts[2]),
            "total_bytes" : int(parts[3]),
            "elf_path"    : elf_path,
        }
    except Exception as e:
        return {"error": str(e)}


def print_troubleshooting_checklist() -> None:
    """자주 발생하는 오류와 점검 항목을 출력한다."""
    checklist = [
        ("printf 출력 없음",
         ["BSP stdout -> ps7_uart_1 설정 확인",
          "시리얼 터미널 포트/속도 (115200 baud, 8N1) 확인",
          "코드에서 \\r\\n 사용 여부 확인 (\\n 단독 사용 시 줄바꿈 미동작)"]),
        ("xparameters.h 없음 (빌드 오류)",
         ["Platform Project 빌드 완료 여부 확인",
          "Application이 올바른 Platform을 참조하는지 확인",
          "XSA 경로가 올바른지 확인"]),
        ("JTAG 연결 실패",
         ["PROG/UART USB 포트 사용 확인 (UART 포트가 아닌 PROG 포트)",
          "Digilent Adept Runtime 설치 확인",
          "Vivado Hardware Manager 연결 해제 후 Vitis에서 재시도"]),
        ("레지스터 읽백 불일치 (ERR_FILTER_INIT)",
         ["XSA 재Export 후 Platform Update 수행",
          "Vivado Address Editor에서 IP 베이스 주소 재확인",
          "Bitstream(.bit)과 ELF의 설계 버전 일치 여부 확인",
          "PL에 Bitstream이 정상 다운로드됐는지 DONE LED 점등 확인"]),
        ("DONE LED 미점등 (Bitstream 다운로드 실패)",
         ["Timing Report에서 WNS >= 0 확인 (타이밍 위반 없어야 함)",
          "5V 외부 전원 공급 여부 확인",
          "올바른 .bit 파일 선택 여부 확인",
          "JP5 점퍼가 JTAG 위치인지 확인"]),
        ("frame_active timeout (ERR_TIMEOUT)",
         ["Pcam 5C 카메라 연결 확인",
          "I2C 초기화 코드 실행 여부 확인",
          "VDMA 시작 전에 frame_active를 기다리지 않는지 확인"]),
    ]
    print("\n" + "=" * 60)
    print("  Vitis 트러블슈팅 체크리스트")
    print("=" * 60)
    for symptom, checks in checklist:
        print(f"\n[증상] {symptom}")
        for i, check in enumerate(checks, 1):
            print(f"  {i}. {check}")
    print()


# -- 실행 -----------------------------------------------------------------------
if __name__ == "__main__":
    # 1) XSCT 스크립트 생성 예시
    script = generate_xsct_script(
        workspace     = r"D:\workspace\zybo_video",
        xsa_path      = r"D:\workspace\zybo_video\zybo_hw\system.xsa",
        platform_name = "zybo_z7_20_platform",
        app_name      = "video_filter_app",
    )
    print("[XSCT 자동 생성 스크립트]")
    print(script)

    # 스크립트를 파일로 저장 (실제 사용 시 주석 해제)
    # with open("video_filter_app_create.tcl", "w") as f:
    #     f.write(script)
    # print("-> video_filter_app_create.tcl 저장 완료")
    # print("-> 실행: xsct video_filter_app_create.tcl")

    # 2) ELF 파일 크기 분석 (실제 빌드 결과 경로로 변경)
    elf = (r"D:\workspace\zybo_video\video_filter_app"
           r"\Debug\video_filter_app.elf")
    print("[ELF 파일 크기 분석]")
    r = analyze_elf_size(elf)
    if "error" in r:
        print(f"  (ELF가 없거나 Vitis 미설치: {r['error']})")
        print("  -> 빌드 완료 후 실제 ELF 경로를 입력해 실행하세요.")
    else:
        total_kb = r["total_bytes"] / 1024
        print(f"  .text : {r['text_bytes']:>8,} bytes")
        print(f"  .data : {r['data_bytes']:>8,} bytes")
        print(f"  .bss  : {r['bss_bytes']:>8,} bytes")
        print(f"  합계  : {r['total_bytes']:>8,} bytes  ({total_kb:.1f} KB)")

    # 3) 트러블슈팅 체크리스트
    print_troubleshooting_checklist()
