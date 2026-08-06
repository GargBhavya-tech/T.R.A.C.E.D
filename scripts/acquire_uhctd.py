import argparse
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import cv2

DEVKIT_URL = "https://github.com/QuantitativeImagingLaboratory/ctd-devkit.git"

def clone_devkit(dest: Path):
    if dest.exists():
        print(f"devkit already present at {dest}, skipping clone")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"cloning {DEVKIT_URL} -> {dest}")
    subprocess.run(["git", "clone", "--depth", "1", DEVKIT_URL, str(dest)], check=True)

def extract_archive(archive_path: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    if archive_path.suffix in (".zip",):
        with zipfile.ZipFile(archive_path) as zf:
            zf.extractall(dest)
    elif archive_path.suffixes[-2:] in ([".tar", ".gz"],) or archive_path.suffix == ".tgz":
        with tarfile.open(archive_path) as tf:
            tf.extractall(dest)
    else:
        raise ValueError(f"Unrecognized archive format: {archive_path}")

def verify_dataset(root: Path, sample_n: int = 3):
    video_files = list(root.rglob("*.mp4")) + list(root.rglob("*.avi")) + list(root.rglob("*.mov"))
    if not video_files:
        raise RuntimeError(
            f"No video files found under {root}. Confirm the archive extracted "
            "correctly and check UHCTD's actual folder layout — adjust the glob "
            "patterns above if their extensions differ."
        )

    print(f"Found {len(video_files)} video files under {root}")
    print("Top-level structure:")
    for p in sorted(root.iterdir())[:20]:
        print(f"  {p.name}{'/' if p.is_dir() else ''}")

    print(f"\nDecoding {min(sample_n, len(video_files))} sample clips to confirm they load:")
    ok_count = 0
    for vf in video_files[:sample_n]:
        cap = cv2.VideoCapture(str(vf))
        ok, frame = cap.read()
        status = "OK" if ok and frame is not None else "FAILED TO DECODE"
        if ok and frame is not None:
            ok_count += 1
        print(f"  {vf.name}: {status}")
        cap.release()

    if ok_count == 0:
        raise RuntimeError("None of the sampled clips decoded — dataset may be corrupt or in an unsupported codec.")

    print(f"\n{ok_count}/{min(sample_n, len(video_files))} sample clips decoded successfully.")

def main():
    parser = argparse.ArgumentParser(description="Ticket #3: UHCTD acquisition + verification")
    parser.add_argument("--archive", help="path to a downloaded UHCTD archive (.zip/.tar.gz) to extract+verify")
    parser.add_argument("--dest", default="data/raw/uhctd", help="extraction/verification target directory")
    parser.add_argument("--skip-download", action="store_true", help="skip extraction, just verify an already-extracted dest")
    parser.add_argument("--sample-n", type=int, default=3)
    parser.add_argument("--clone-devkit", action="store_true",
                         help="clone the ctd-devkit companion repo (GitHub — reachable from this sandbox) "
                              "for the dataset loader code and real folder-layout reference")
    parser.add_argument("--devkit-dest", default="data/raw/ctd-devkit")
    args = parser.parse_args()

    if args.clone_devkit:
        clone_devkit(Path(args.devkit_dest))

    dest = Path(args.dest)

    if not args.skip_download:
        if not args.archive:
            if not args.clone_devkit:
                print(__doc__)
                print(
                    "\nNo --archive given and --skip-download not set. Nothing to do. "
                    "See the instructions above for how to obtain UHCTD manually "
                    "(or pass --clone-devkit to at least grab the reference code now)."
                )
            return
        archive_path = Path(args.archive)
        if not archive_path.exists():
            raise SystemExit(f"Archive not found: {archive_path}")
        print(f"Extracting {archive_path} -> {dest}")
        extract_archive(archive_path, dest)

    if not dest.exists():
        raise SystemExit(
            f"{dest} does not exist. Extract/place UHCTD there first, or pass --archive."
        )

    verify_dataset(dest, sample_n=args.sample_n)

if __name__ == "__main__":
    main()
