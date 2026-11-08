import hashlib
import os
import sys
import urllib.request

FILES = [
    {
        "url": "https://dl-cdn.alpinelinux.org/alpine/v3.24/releases/x86_64/alpine-standard-3.24.3-x86_64.iso",
        "name": "alpine-standard-3.24.3-x86_64.iso",
        "sha256": "1629ffe7308d4f3d3eeeed3a97d09ad62293f6d37ef3e483a7306077fdac12be",
    },
]

dest_dir = r"E:\Download_installers"
os.makedirs(dest_dir, exist_ok=True)

def reporthook(count, block_size, total_size):
    if total_size > 0:
        percent = int(count * block_size * 100 / total_size)
        mb = (count * block_size) / (1024 * 1024)
        total_mb = total_size / (1024 * 1024)
        sys.stdout.write(f"\rDownloading: {percent}% ({mb:.1f} / {total_mb:.1f} MB)")
        sys.stdout.flush()

for f in FILES:
    target_path = os.path.join(dest_dir, f["name"])
    print(f"\nProcessing {f['name']}...")
    if os.path.exists(target_path):
        with open(target_path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        if digest.lower() == f["sha256"].lower():
            print(f"Already downloaded and verified: {f['name']}")
            continue
        else:
            print("Hash mismatch on existing file, re-downloading...")

    print(f"Fetching from {f['url']}...")
    urllib.request.urlretrieve(f["url"], target_path, reporthook)
    print("\nVerifying SHA-256...")
    with open(target_path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    if digest.lower() == f["sha256"].lower():
        print(f"Verified OK: {digest}")
    else:
        print(f"ERROR: SHA-256 mismatch! Expected {f['sha256']}, got {digest}")
        sys.exit(1)

print("\nAll downloads completed and verified successfully.")
