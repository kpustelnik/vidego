from __future__ import annotations

import argparse
import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.methods import SEED, DctPair, DctQim, Lsb, n_blocks
from stegvid.parametry import ALPHA, DELTA, DELTA_VIS
from stegvid.metrics import ber, blockiness, mse_psnr, ssim
from stegvid.video_io import CLIPS, ensure_clip, h264_channel, read_video
def main() -> None:

    t0 = time.time()
    rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
    print(f"Zapisano {len(rows)} wierszy do {a.out}  ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
