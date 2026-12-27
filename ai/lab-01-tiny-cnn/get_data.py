"""구글 Quick, Draw! 낙서(CC BY 4.0)에서 종류마다 앞의 5,000장만 내려받아 data.npz로 저장합니다."""
import ast
import urllib.request

import numpy as np

CLASSES = ["cat", "fish", "house", "tree", "flower", "car", "umbrella", "eyeglasses", "clock", "apple"]
URL = "https://storage.googleapis.com/quickdraw_dataset/full/numpy_bitmap/%s.npy"
N = 5000


def head(name, n):
    """.npy 파일은 앞에 설명(헤더)이 있고 그 뒤로 숫자가 이어지므로, 필요한 만큼만 받아도 읽을 수 있습니다."""
    req = urllib.request.Request(URL % name, headers={"Range": f"bytes=0-{256 + n * 784}"})
    raw = urllib.request.urlopen(req).read()
    size = int.from_bytes(raw[8:10], "little")
    info = ast.literal_eval(raw[10:10 + size].decode())
    assert info["descr"] == "|u1" and info["shape"][1] == 784 and not info["fortran_order"]
    start = 10 + size
    return np.frombuffer(raw[start:start + n * 784], np.uint8).reshape(n, 28, 28)


if __name__ == "__main__":
    x = np.stack([head(c, N) for c in CLASSES])
    np.savez_compressed("data.npz", x=x)
    print(x.shape, "저장했습니다")
