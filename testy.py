
from __future__ import annotations

import numpy as np

import detektor
from stegvid.methods import (DEMO_KEY, DctPair, DctQim, Lsb, bits_to_bytes, bytes_to_bits, dct2, idct2,
                             majority_decode, n_blocks, pack_frame, repeat_encode, unpack_frame)
from stegvid.video_io import Video, h264_channel
rng = np.random.default_rng(0)
import struct

from stegvid.__main__ import HEADER_R, make_method
from stegvid.methods import HEADER_SIZE, MAGIC