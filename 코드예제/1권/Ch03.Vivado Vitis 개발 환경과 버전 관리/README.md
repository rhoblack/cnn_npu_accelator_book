# Ch03. Vivado / Vitis 개발 환경과 버전 관리 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/helloworld.c` | 첫 번째 Bare-metal Hello World C 프로그램 |
| `rtl/build.tcl` | Vivado PS-only 프로젝트 자동 빌드 Tcl 스크립트 |
| `rtl/.gitignore` | Vivado 프로젝트용 Git 무시 파일 목록 |

## 의존성

- Vivado 2022.2
- Vitis 2022.2
- Zybo Z7-20 보드 (helloworld.c 실행 시)
- Digilent Board File (zybo-z7-20) 설치 필요

## 빌드 방법

### Tcl 스크립트로 자동 빌드 (build.tcl)

```powershell
# Vivado가 PATH에 등록된 상태에서
vivado -mode tcl -source rtl/build.tcl -nojournal -nolog
```

빌드 완료 후 `project/ch03_hello_ps.xsa` 파일이 생성됩니다.

### Vitis에서 Hello World 실행 (helloworld.c)

1. Vitis 실행 → New Application Project
2. Platform: `project/ch03_hello_ps.xsa` 선택
3. Application Name: `ch03_hello`
4. Template: Hello World 선택
5. `sw/helloworld.c`로 자동 생성 파일 교체
6. Build → Run (Tera Term 115200 bps로 UART 출력 확인)

## 예상 UART 출력

```
===================================
  Hello, Zybo Z7-20!
  Chapter 3 환경 검증 프로그램
===================================
Build: May 13 2026 09:30:15
CPU Clock: 666666666 Hz
카운터 루프 시작 (Ctrl+C 로 강제 종료):
count = 0
count = 1
count = 2
...
```

## Git 관련

`.gitignore` 파일을 Vivado 프로젝트 루트에 복사하여 중간 산출물이 커밋되지 않도록 합니다.

```powershell
copy rtl\.gitignore <프로젝트_루트>\.gitignore
git init
git add .
git commit -m "Initial commit: ch03_hello_ps"
```

## 관련 챕터

- Chapter 3: Vivado / Vitis 개발 환경과 버전 관리
- 실습 3-A: Hello World PS 프로그램 빌드 및 실행
- 실습 3-B: .gitignore 규칙 적용 실습
- 실습 3-C: Vivado Tcl 빌드 스크립트 실행
