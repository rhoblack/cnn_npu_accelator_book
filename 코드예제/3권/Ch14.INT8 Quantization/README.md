# Ch14. INT8 Quantization — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/cnn_input_gen.c` | Bare-metal C — 전체 파이프라인 통합 (Ch10~Ch14) |
| `python/quantization_e2e_verify.py` | Python End-to-End 검증 도구 |

## 빌드 / 실행

### Bare-metal
- `cnn_input_gen.c`와 Ch10~Ch13의 모든 .c 파일을 함께 빌드
- `memory_map.h`(Ch08) 포함 필요
- 핵심 API: `generate_cnn_input_buffer(FRAME_BUFFER_0)` → `store_cnn_input_to_ddr()`

### Python
```bash
pip install numpy Pillow
python quantization_e2e_verify.py --sim
python quantization_e2e_verify.py --frame_dump roi_224.png
python quantization_e2e_verify.py --frame_dump roi.png --c_result cnn_c.bin
```

## 전체 파이프라인 요약
```
Frame Buffer → ROI(224×224) → Gray INT8 → Resize(28×28) → Quantize → DDR CNN Input
Ch10           Ch11           Ch12          Ch13             Ch14
```

## 의존성
- Ch10: `frame_buffer_read.c`
- Ch11: `roi.c`
- Ch12: `grayscale.c`
- Ch13: `resize.c`
- Ch08: `memory_map.h`
