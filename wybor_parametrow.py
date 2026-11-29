
from __future__ import annotations

import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from detektor import auc, block_coefs
from stegvid.methods import SEED, DctPair, DctQim, n_blocks
from stegvid.metrics import ber, blockiness, mse_psnr, ssim
from stegvid import parametry
from stegvid.video_io import ensure_from_spec, h264_channel, read_video

FRAMES = 25
DATA = os.path.join("data", "dev")


def main():
    t0 = time.time()
    print("\n".join(lines))
    print(f"\nCzas: {time.time() - t0:.0f} s")
    if not same:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
