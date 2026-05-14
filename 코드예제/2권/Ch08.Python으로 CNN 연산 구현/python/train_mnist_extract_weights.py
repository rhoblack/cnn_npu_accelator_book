"""
train_mnist_extract_weights.py
CNN NPU 가속기 교재 — 2권 Ch08. Python으로 CNN 연산 구현

MNIST 학습 및 Weight 추출 스크립트 (PyTorch 필요)
- MNIST CNN 학습 (3 epochs)
- Float32 Weight 추출
- INT8 양자화 후 .mem 파일 저장

실행: python train_mnist_extract_weights.py
"""

import numpy as np
import os, sys

sys.path.insert(0, os.path.dirname(__file__))
from cnn_numpy_impl import (quantize_weight_int8, quantize_bias_int32,
                              int8_array_to_mem, int32_array_to_mem)


def train_and_save(epochs: int = 3,
                   output_dir: str = 'trained_weights') -> dict:
    """MNIST 학습 후 INT8 Weight .mem 파일 저장"""
    try:
        import torch, torch.nn as nn, torch.optim as optim
        import torchvision, torchvision.transforms as transforms
    except ImportError:
        print("[오류] PyTorch가 설치되지 않았습니다.")
        print("      pip install torch==2.1.2 torchvision==0.16.2")
        return None

    os.makedirs(output_dir, exist_ok=True)

    # ── 모델 정의 ──────────────────────────────────────────────────────────────
    class MnistCNN(nn.Module):
        def __init__(self):
            super().__init__()
            self.conv = nn.Conv2d(1, 8, 3, 1, 0, bias=True)
            self.pool = nn.MaxPool2d(2, 2)
            self.fc   = nn.Linear(8*13*13, 10)

        def forward(self, x):
            x = self.pool(torch.relu(self.conv(x)))
            return self.fc(x.view(x.size(0), -1))

    # ── 데이터 로드 ────────────────────────────────────────────────────────────
    tf = transforms.Compose([transforms.ToTensor()])
    train_ds = torchvision.datasets.MNIST('./data', train=True,
                                           download=True, transform=tf)
    test_ds  = torchvision.datasets.MNIST('./data', train=False,
                                           download=True, transform=tf)
    train_ld = torch.utils.data.DataLoader(train_ds, 64, shuffle=True)
    test_ld  = torch.utils.data.DataLoader(test_ds,  256)

    # ── 학습 ──────────────────────────────────────────────────────────────────
    model = MnistCNN()
    opt   = optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.CrossEntropyLoss()

    print(f"[학습 시작: {epochs} epochs]")
    for epoch in range(1, epochs+1):
        model.train()
        total = 0.0
        for imgs, labels in train_ld:
            opt.zero_grad()
            loss = loss_fn(model(imgs), labels)
            loss.backward()
            opt.step()
            total += loss.item()
        avg = total / len(train_ld)

        # 검증
        model.eval()
        correct = 0
        with torch.no_grad():
            for imgs, labels in test_ld:
                preds = model(imgs).argmax(1)
                correct += (preds == labels).sum().item()
        acc = correct / len(test_ds) * 100
        print(f"  Epoch {epoch}/{epochs}  loss={avg:.4f}  val_acc={acc:.2f}%")

    # ── Weight 추출 ────────────────────────────────────────────────────────────
    model.eval()
    conv_w_f32 = model.conv.weight.detach().numpy()  # (8,1,3,3) float32
    conv_b_f32 = model.conv.bias.detach().numpy()    # (8,)
    fc_w_f32   = model.fc.weight.detach().numpy()    # (10,1352)
    fc_b_f32   = model.fc.bias.detach().numpy()      # (10,)

    print(f"\n[Weight 추출 완료]")
    print(f"  conv weight: {conv_w_f32.shape}  min={conv_w_f32.min():.4f}  max={conv_w_f32.max():.4f}")
    print(f"  fc   weight: {fc_w_f32.shape}")

    # ── INT8 양자화 ────────────────────────────────────────────────────────────
    INPUT_SCALE  = 127.0   # 입력 스케일 (0~1 float → 0~127 INT8)
    conv_w_int8, w_scale = quantize_weight_int8(conv_w_f32)
    conv_b_int32 = quantize_bias_int32(conv_b_f32, INPUT_SCALE, w_scale)

    print(f"\n[INT8 양자화]")
    print(f"  weight scale : {w_scale:.4f}")
    print(f"  conv_w INT8  : min={conv_w_int8.min()}  max={conv_w_int8.max()}")

    # ── .mem 파일 저장 ─────────────────────────────────────────────────────────
    int8_array_to_mem(conv_w_int8,  os.path.join(output_dir, 'conv_weight.mem'))
    int32_array_to_mem(conv_b_int32, os.path.join(output_dir, 'conv_bias.mem'))

    # FC weight는 float로 별도 저장 (PS Bare-metal에서 float 사용 가능)
    np.save(os.path.join(output_dir, 'fc_weight.npy'), fc_w_f32)
    np.save(os.path.join(output_dir, 'fc_bias.npy'),   fc_b_f32)

    # 스케일 정보 저장
    scale_info = f"input_scale={INPUT_SCALE}\nweight_scale={w_scale:.8f}\n"
    with open(os.path.join(output_dir, 'scale_info.txt'), 'w') as f:
        f.write(scale_info)

    print(f"\n[파일 저장 완료: {os.path.abspath(output_dir)}]")
    print(f"  conv_weight.mem  ({conv_w_int8.size} bytes)")
    print(f"  conv_bias.mem    ({conv_b_int32.size * 4} bytes)")
    print(f"  fc_weight.npy    (float32)")
    print(f"  scale_info.txt")

    torch.save(model.state_dict(), os.path.join(output_dir, 'mnist_cnn.pth'))

    return {
        'conv_weight_f32': conv_w_f32,
        'conv_bias_f32':   conv_b_f32,
        'conv_weight_int8': conv_w_int8,
        'conv_bias_int32':  conv_b_int32,
        'fc_weight_f32':    fc_w_f32,
        'fc_bias_f32':      fc_b_f32,
        'weight_scale':     w_scale,
        'input_scale':      INPUT_SCALE,
    }


if __name__ == "__main__":
    result = train_and_save(epochs=3)
    if result:
        print("\n[학습 완료]")
        print("  다음 단계: 생성된 .mem 파일을 RTL Testbench에서 $readmemh로 로드")
