
from __future__ import annotations

import csv
import glob
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.methods import SEED, DctQim, n_blocks
from stegvid.metrics import ber
from stegvid.video_io import h264_channel, read_video
    print("\n".join(L))
    print(f"({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
