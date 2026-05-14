"""
train_mnist_cnn.py
==================
2권 Chapter 1 - MNIST CNN 학습 스크립트

용도:
  - PyTorch로 MNIST 손글씨 숫자 분류 CNN을 학습한다.
  - 학습된 모델(.pth)을 저장하여 이후 Weight 추출에 사용한다.

모델 구조:
  Input  [1, 1, 28, 28]
    -> Conv2d(1, 8, 3x3, stride=1, padding=0) -> [1, 8, 26, 26]
    -> ReLU
    -> MaxPool2d(2, 2)                          -> [1, 8, 13, 13]
    -> Flatten                                  -> [1, 1352]
    -> Linear(1352, 10)                         -> [1, 10]
    -> Softmax (추론 시) / CrossEntropy (학습 시)

실행 방법:
  python train_mnist_cnn.py

출력:
  mnist_cnn.pth  (학습된 모델 파일)
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torchvision import datasets, transforms
from torch.utils.data import DataLoader


# ──────────────────────────────────────────────
# 모델 정의
# ──────────────────────────────────────────────

class MnistCNN(nn.Module):
    """
    교재 기준 CNN 모델.

    구조:
      Conv(3x3, 8 filters) → ReLU → MaxPool(2x2) → FC(10)

    입력: [B, 1, 28, 28] INT8 범위의 float32 텐서
    출력: [B, 10] 클래스 로짓(logit)
    """

    def __init__(self):
        super().__init__()
        # Conv Layer: in=1ch, out=8ch, kernel=3x3, stride=1, padding=0
        self.conv = nn.Conv2d(
            in_channels=1,
            out_channels=8,
            kernel_size=3,
            stride=1,
            padding=0,
            bias=True
        )
        # ReLU 활성화
        self.relu = nn.ReLU()
        # MaxPooling: 2x2, stride=2
        self.pool = nn.MaxPool2d(kernel_size=2, stride=2)
        # FC Layer: 8*13*13=1352 → 10
        self.fc = nn.Linear(8 * 13 * 13, 10)

    def forward(self, x):
        # [B, 1, 28, 28] → [B, 8, 26, 26]
        x = self.conv(x)
        x = self.relu(x)
        # [B, 8, 26, 26] → [B, 8, 13, 13]
        x = self.pool(x)
        # [B, 8, 13, 13] → [B, 1352]
        x = x.flatten(start_dim=1)
        # [B, 1352] → [B, 10]
        x = self.fc(x)
        return x


def print_model_summary(model):
    """모델 구조와 파라미터 수를 출력한다."""
    print("=" * 60)
    print("MNIST CNN 모델 구조 요약")
    print("=" * 60)
    print(f"  Conv2d  : Weight {list(model.conv.weight.shape)}, "
          f"Bias {list(model.conv.bias.shape)}")
    print(f"            Weight 수: {model.conv.weight.numel()}")
    print(f"  Linear  : Weight {list(model.fc.weight.shape)}, "
          f"Bias {list(model.fc.bias.shape)}")
    print(f"            Weight 수: {model.fc.weight.numel()}")
    total = sum(p.numel() for p in model.parameters())
    print(f"  총 파라미터: {total:,}개")
    print("=" * 60)

    # 각 레이어의 출력 크기 계산
    print("\n레이어별 출력 크기 (Batch=1 기준):")
    print("  Input          : [1, 1, 28, 28]")
    print("  Conv(3x3, 8f) : [1, 8, 26, 26]  (28-3+1=26)")
    print("  ReLU           : [1, 8, 26, 26]")
    print("  MaxPool(2x2)   : [1, 8, 13, 13]  (26/2=13)")
    print("  Flatten        : [1, 1352]        (8*13*13=1352)")
    print("  FC(1352->10)   : [1, 10]")
    print()


# ──────────────────────────────────────────────
# 학습 함수
# ──────────────────────────────────────────────

def train_one_epoch(model, loader, optimizer, criterion, device):
    """한 Epoch 학습을 수행하고 평균 Loss를 반환한다."""
    model.train()
    total_loss = 0.0
    for images, labels in loader:
        images, labels = images.to(device), labels.to(device)
        optimizer.zero_grad()
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * images.size(0)
    return total_loss / len(loader.dataset)


def evaluate(model, loader, device):
    """검증/테스트 데이터셋에서 정확도를 계산하여 반환한다."""
    model.eval()
    correct = 0
    with torch.no_grad():
        for images, labels in loader:
            images, labels = images.to(device), labels.to(device)
            logits = model(images)
            preds = logits.argmax(dim=1)
            correct += (preds == labels).sum().item()
    return correct / len(loader.dataset) * 100.0


# ──────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────

def main():
    # 하이퍼파라미터
    BATCH_SIZE = 64
    EPOCHS = 10
    LR = 0.001
    SAVE_PATH = "mnist_cnn.pth"

    # 디바이스 설정
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"사용 디바이스: {device}")

    # 데이터셋 전처리
    # 픽셀값 [0, 255] → [0.0, 1.0] 정규화
    transform = transforms.Compose([
        transforms.ToTensor(),
    ])

    # MNIST 데이터셋 다운로드 및 로드
    train_dataset = datasets.MNIST(
        root="./data", train=True, download=True, transform=transform
    )
    test_dataset = datasets.MNIST(
        root="./data", train=False, download=True, transform=transform
    )

    train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True)
    test_loader = DataLoader(test_dataset, batch_size=256, shuffle=False)

    # 모델, 옵티마이저, 손실 함수 초기화
    model = MnistCNN().to(device)
    optimizer = optim.Adam(model.parameters(), lr=LR)
    criterion = nn.CrossEntropyLoss()

    # 모델 구조 출력
    print_model_summary(model)

    # 학습 루프
    print("학습 시작...")
    print(f"{'Epoch':>5} | {'Train Loss':>12} | {'Test Acc':>10}")
    print("-" * 35)

    best_acc = 0.0
    for epoch in range(1, EPOCHS + 1):
        train_loss = train_one_epoch(model, train_loader, optimizer, criterion, device)
        test_acc = evaluate(model, test_loader, device)

        print(f"{epoch:>5} | {train_loss:>12.4f} | {test_acc:>9.2f}%")

        # 최고 정확도 모델 저장
        if test_acc > best_acc:
            best_acc = test_acc
            torch.save(model.state_dict(), SAVE_PATH)

    print("-" * 35)
    print(f"학습 완료. 최고 Test 정확도: {best_acc:.2f}%")
    print(f"모델 저장됨: {SAVE_PATH}")
    print()
    print("다음 단계: quantize_weights.py 를 실행하여 INT8 Weight 변환")


if __name__ == "__main__":
    main()
