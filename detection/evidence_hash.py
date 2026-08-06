from __future__ import annotations

import hashlib

def hash_frame_file(frame_path: str) -> str:

    with open(frame_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def hash_frame_bytes(frame_bytes: bytes) -> str:
    return hashlib.sha256(frame_bytes).hexdigest()
