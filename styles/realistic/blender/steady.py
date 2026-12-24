"""Takes the flicker out of finished frames: single frames in which a patch of skin or hair has another colour than before and after."""

import cv2
import numpy as np


def steady(read, n, reach=2, sigma=1.5, limit=22.0):
    """read(i): picture i of n in a row, (H, W, 3) uint8. Yields them again. Coarse colour (sigma pixels) becomes the median of the same
    point in up to 2 * reach + 1 pictures, followed by optical flow; for brightness only the direct neighbours count. A median keeps
    movement and removes what lasts for one picture. Fine detail and grain stay as they are."""
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    at, known = None, {}

    def get(i):
        if i not in known:
            f = read(i)
            full = cv2.cvtColor(f.astype(np.float32) / 255, cv2.COLOR_RGB2YCrCb)
            known[i] = cv2.GaussianBlur(full, (0, 0), sigma) * 255, cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), full
        return known[i]

    for i in range(n):
        c, grey, full = get(i)
        if at is None:
            y, x = at = np.mgrid[0 : c.shape[0], 0 : c.shape[1]].astype(np.float32)
        near = {0: c}
        for k in range(-reach, reach + 1):
            if k and 0 <= i + k < n:
                b, g, _ = get(i + k)
                d = flow.calc(grey, g, None)
                w = cv2.remap(b, x + d[..., 0], y + d[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                near[k] = np.where((np.abs(w - c).max(-1) < limit)[..., None], w, c)  # hidden or lost: no vote against
        hue = np.median([near.get(k, c)[..., 1:] for k in range(-reach, reach + 1)], 0)
        light = np.median([near.get(k, c)[..., 0] for k in (-1, 0, 1)], 0)
        out = full + (np.dstack([light, hue]).astype(np.float32) - c) / 255
        known.pop(i - reach, None)
        yield np.clip(cv2.cvtColor(out, cv2.COLOR_YCrCb2RGB) * 255 + 0.5, 0, 255).astype(np.uint8)
