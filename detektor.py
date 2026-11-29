
from __future__ import annotations

import csv
import hashlib
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.methods import SEED, DctPair, DctQim, _blocks_view, dct2, n_blocks
from stegvid.parametry import ALPHA, COEF, DELTA, PAIR_TOL
from stegvid.video_io import ensure_from_spec, h264_channel, read_video
SPLITS = ("calibration", "same_test", "shifted_test")
    plt.close(fig)


def main():
    t0 = time.time()
    print(f"Gotowe ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
