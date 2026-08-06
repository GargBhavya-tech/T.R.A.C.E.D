from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

def main():
    parser = argparse.ArgumentParser(description="Compile XGBoost model to native C via TL2cgen")
    parser.add_argument("--model", default=str(_REPO / "models" / "tamperguard_classifier.ubj"))
    parser.add_argument("--out", default=None)
    parser.add_argument("--parallel-comp", type=int, default=4)
    args = parser.parse_args()

    model_path = Path(args.model)
    if not model_path.exists():
        print(f"ERROR: {model_path} not found. Run scripts/train_xgboost.py first.")
        sys.exit(1)

    is_windows = platform.system() == "Windows"
    lib_ext = ".dll" if is_windows else ".so"
    out_path = Path(args.out) if args.out else model_path.with_suffix(lib_ext)

    try:
        import tl2cgen

        print(f"Loading model: {model_path}")
        tl2_model = tl2cgen.Model.from_xgboost_model(str(model_path))

        c_src_path = model_path.with_suffix(".c")
        tl2cgen.generate_c_code(tl2_model, dirpath=str(c_src_path.parent), params={})
        print(f"  C source generated: {c_src_path.parent}/")

        toolchain = "msvc" if is_windows else "gcc"
        try:
            tl2cgen.export_lib(
                model=tl2_model,
                toolchain=toolchain,
                libpath=str(out_path),
                params={"parallel_comp": args.parallel_comp},
                verbose=True,
            )
            print(f"\n✓ Compiled binary: {out_path}")
            print("  XGBoostPredictor will now use TL2cgen (nanosecond latency).")

        except Exception as compile_err:
            print(f"\nCompilation failed: {compile_err}")
            if is_windows:
                print(
                    "\nWindows toolchain note: TL2cgen on Windows requires either:\n"
                    "  - MinGW-w64: https://www.mingw-w64.org/downloads/\n"
                    "  - MSVC Build Tools: https://visualstudio.microsoft.com/downloads/\n"
                    "The C source has been generated — you can compile manually:\n"
                    f"  gcc -O3 -shared -fPIC -o {out_path} {c_src_path.parent}/*.c\n"
                    "\nFor now, XGBoostPredictor will use the Python fallback (still fast)."
                )
            else:
                print("Ensure gcc is installed: sudo apt install gcc")

    except ImportError:
        print("tl2cgen not installed. Run: pip install tl2cgen")
        sys.exit(1)

if __name__ == "__main__":
    main()
