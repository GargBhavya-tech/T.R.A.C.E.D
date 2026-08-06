from __future__ import annotations

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision.models import mobilenet_v3_small, MobileNet_V3_Small_Weights

from detection.cnn_data_prep import LABEL_TO_IDX

def build_model(num_classes: int = len(LABEL_TO_IDX), pretrained: bool = True) -> nn.Module:
    weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
    model = mobilenet_v3_small(weights=weights)
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, num_classes)
    return model

def gradcam_target_layer(model: nn.Module) -> nn.Module:

    return model.features[-1]

def save_checkpoint(model: nn.Module, path: str) -> None:

    torch.save({
        "state_dict": model.state_dict(),
        "label_to_idx": LABEL_TO_IDX,
        "architecture": "mobilenet_v3_small",
    }, path)

def load_checkpoint(path: str, device: str = "cpu") -> tuple[nn.Module, dict]:

    checkpoint = torch.load(path, map_location=device, weights_only=False)
    saved_label_to_idx = checkpoint["label_to_idx"]
    if saved_label_to_idx != LABEL_TO_IDX:
        raise ValueError(
            f"checkpoint at {path!r} was trained with label_to_idx="
            f"{saved_label_to_idx}, but this codebase's current "
            f"LABEL_TO_IDX={LABEL_TO_IDX} — retrain or fix the mismatch "
            f"before wiring this checkpoint into live inference."
        )
    model = build_model(num_classes=len(saved_label_to_idx), pretrained=False)
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device)
    model.eval()
    return model, saved_label_to_idx

def train_one_epoch(model, loader: DataLoader, optimizer, criterion, device="cpu"):
    model.train()
    total_loss = 0.0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad()
        logits = model(x)
        loss = criterion(logits, y)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * x.size(0)
    return total_loss / len(loader.dataset)

@torch.no_grad()
def evaluate(model, loader: DataLoader, device="cpu") -> dict:
    model.eval()
    correct, total = 0, 0
    all_preds, all_labels = [], []
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        logits = model(x)
        preds = logits.argmax(dim=1)
        correct += (preds == y).sum().item()
        total += y.size(0)
        all_preds.extend(preds.tolist())
        all_labels.extend(y.tolist())
    accuracy = correct / total if total else 0.0
    return {"accuracy": accuracy, "preds": all_preds, "labels": all_labels, "n": total}

def fine_tune(
    manifest_csv: str,
    epochs: int = 3,
    lr: float = 1e-4,
    pretrained: bool = True,
    device: str = "cpu",
    checkpoint_path: str | None = None,
):
    from detection.cnn_data_prep import build_dataloaders

    train_loader, val_loader = build_dataloaders(manifest_csv, batch_size=4)
    model = build_model(pretrained=pretrained).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.CrossEntropyLoss()

    for epoch in range(epochs):
        loss = train_one_epoch(model, train_loader, optimizer, criterion, device)
        metrics = evaluate(model, val_loader, device)
        print(f"epoch {epoch+1}/{epochs}  train_loss={loss:.4f}  val_acc={metrics['accuracy']:.3f}")

    final_metrics = evaluate(model, val_loader, device)

    if checkpoint_path:
        save_checkpoint(model, checkpoint_path)
        print(f"saved checkpoint -> {checkpoint_path}")

    return model, final_metrics

if __name__ == "__main__":
    fine_tune("data/cnn_manifest.csv", epochs=3, checkpoint_path="models/cnn_checkpoint.pt")
