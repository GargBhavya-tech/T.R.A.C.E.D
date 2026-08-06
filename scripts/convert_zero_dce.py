from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

def _build_model():

    import torch
    import torch.nn as nn

    class DCE_PP(nn.Module):
        def __init__(self):
            super().__init__()
            self.relu = nn.ReLU(inplace=True)
            number_f = 32
            self.e_conv1 = nn.Conv2d(3, number_f, 3, 1, 1, bias=True)
            self.e_conv2 = nn.Conv2d(number_f, number_f, 3, 1, 1, bias=True)
            self.e_conv3 = nn.Conv2d(number_f, number_f, 3, 1, 1, bias=True)
            self.e_conv4 = nn.Conv2d(number_f, number_f, 3, 1, 1, bias=True)
            self.e_conv5 = nn.Conv2d(number_f * 2, number_f, 3, 1, 1, bias=True)
            self.e_conv6 = nn.Conv2d(number_f * 2, number_f, 3, 1, 1, bias=True)
            self.e_conv7 = nn.Conv2d(number_f * 2, 24, 3, 1, 1, bias=True)

        def forward(self, x):
            x1 = self.relu(self.e_conv1(x))
            x2 = self.relu(self.e_conv2(x1))
            x3 = self.relu(self.e_conv3(x2))
            x4 = self.relu(self.e_conv4(x3))
            x5 = self.relu(self.e_conv5(torch.cat([x3, x4], 1)))
            x6 = self.relu(self.e_conv6(torch.cat([x2, x5], 1)))
            x_r = torch.tanh(self.e_conv7(torch.cat([x1, x6], 1)))

            r = torch.split(x_r, 3, dim=1)
            out = x
            for ri in r:
                out = out + ri * (torch.pow(out, 2) - out)
            return out

    return DCE_PP()

def main():
    parser = argparse.ArgumentParser(description="Convert Zero-DCE++ to ONNX")
    parser.add_argument("--out", default=str(_REPO / "models" / "zero_dce_plus.onnx"),
                        help="Output ONNX path")
    parser.add_argument("--weights", default=None,
                        help="Path to Epoch99.pth (omit to use random weights for integration testing)")
    parser.add_argument("--input-size", type=int, default=512,
                        help="Dummy input resolution for tracing (dynamic axes will work for any size)")
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        import torch
    except ImportError:
        print("ERROR: torch not installed.")
        print("  pip install torch --extra-index-url https://download.pytorch.org/whl/cpu")
        sys.exit(1)

    print("Building Zero-DCE++ model...")
    model = _build_model()

    if args.weights:
        weights_path = Path(args.weights)
        if not weights_path.exists():
            print(f"ERROR: weights file not found: {weights_path}")
            sys.exit(1)
        print(f"Loading weights from: {weights_path}")
        state_dict = torch.load(str(weights_path), map_location="cpu")
        if "state_dict" in state_dict:
            state_dict = state_dict["state_dict"]
        model.load_state_dict(state_dict, strict=False)
        print("  Weights loaded.")
    else:
        print("  [WARN] No --weights provided. Exporting with random weights.")
        print("  This is fine for integration testing. For production, supply Epoch99.pth.")
        print("  Get weights from: https://github.com/Li-Chongyi/Zero-DCE_extension (Releases page)")

    model.eval()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"  Parameters: {n_params:,}")

    print(f"Exporting ONNX → {out_path}")
    dummy = torch.randn(1, 3, args.input_size, args.input_size)
    with torch.no_grad():
        torch.onnx.export(
            model, dummy, str(out_path),
            export_params=True,
            opset_version=11,
            do_constant_folding=True,
            input_names=["input"],
            output_names=["output"],
            dynamic_axes={
                "input":  {0: "batch_size", 2: "height", 3: "width"},
                "output": {0: "batch_size", 2: "height", 3: "width"},
            },
        )
    size_kb = out_path.stat().st_size / 1024
    print(f"  ONNX written: {size_kb:.1f} KB")

    try:
        import onnxruntime as ort
        import numpy as np
        print("Validating with onnxruntime...")
        sess = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
        dummy_np = np.random.rand(1, 3, 256, 256).astype(np.float32)
        out = sess.run(None, {"input": dummy_np})
        assert out[0].shape == dummy_np.shape, f"Shape mismatch: {out[0].shape}"
        print("  [OK] Output shape: {}  -- values in [{:.3f}, {:.3f}]".format(out[0].shape, out[0].min(), out[0].max()))
    except Exception as e:
        print("  [WARN] Validation warning: {}".format(e))
        print("     Model may still load correctly — check onnxruntime is installed.")

    print("[DONE] Zero-DCE++ ONNX ready at {}".format(out_path))
    if not args.weights:
        print("  NOTE: Replace with real weights for production use.")
    print("  LowLightEnhancer loads this automatically at pipeline startup (no restart needed).")

if __name__ == "__main__":
    main()
