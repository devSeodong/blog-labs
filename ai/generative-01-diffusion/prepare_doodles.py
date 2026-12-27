"""구글 Quick, Draw! 낙서(CC BY 4.0)를 내려받습니다. 고양이는 전체(약 97MB), 나머지는 채점용으로 앞의 1만 장씩만 받습니다."""
import urllib.request
import numpy as np

URL = "https://storage.googleapis.com/quickdraw_dataset/full/numpy_bitmap/{}.npy"
OTHERS = ["dog", "house", "car", "apple", "fish", "flower", "clock", "tree", "umbrella"]


def main():
    urllib.request.urlretrieve(URL.format("cat"), "cat.npy")
    pick = {}
    for name in OTHERS:
        req = urllib.request.Request(URL.format(name), headers={"Range": f"bytes=0-{80 + 784 * 10000 - 1}"})
        raw = urllib.request.urlopen(req).read()
        head = 10 + int.from_bytes(raw[8:10], "little")        # npy 머리말 길이
        a = np.frombuffer(raw[head:], np.uint8)
        pick[name] = a[: len(a) // 784 * 784].reshape(-1, 784)
        print(name, pick[name].shape)
    np.savez_compressed("others.npz", **pick)


if __name__ == "__main__":
    main()
