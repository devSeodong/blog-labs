"""그림에서 색 비율을 재는 함수입니다. HSV 색상각으로 파랑·빨강·초록·노랑 픽셀이 전체의 몇 %인지 셉니다."""
import numpy as np
HUE = {"blue": (185, 260), "red": (340, 15), "green": (80, 170), "yellow": (40, 70)}


def share(img, name, sat=0.3, val=0.15):
    a = np.asarray(img.convert("HSV")).astype(float); h, s, v = a[..., 0] / 255 * 360, a[..., 1] / 255, a[..., 2] / 255
    lo, hi = HUE[name]; m = (h >= lo) & (h <= hi) if lo < hi else (h >= lo) | (h <= hi)
    return round(float((m & (s > sat) & (v > val)).mean() * 100), 1)
