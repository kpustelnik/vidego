from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import gaussian_filter


def mse_psnr(first: np.ndarray, second: np.ndarray) -> tuple[float, float]:
    """
    MSE = mean((C - S)^2)
    PSNR = 10 * log10(255^2 / MSE)
    """
    a, b = np.asarray(first), np.asarray(second)
    if a.shape != b.shape or a.size == 0:
        raise ValueError("Obrazy muszą być niepuste i mieć ten sam rozmiar.")
    
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    if mse == 0:
        return mse, math.inf
    
    return mse, 10 * math.log10(255.0**2 / mse)


def psnr(first: np.ndarray, second: np.ndarray) -> float:
    return mse_psnr(first, second)[1]


def ber(reference, recovered) -> float:
    """BER = liczba błędnych bitów / liczba porównanych bitów."""
    expected, actual = np.asarray(reference), np.asarray(recovered)
    if expected.shape != actual.shape or expected.size == 0:
        raise ValueError("BER wymaga niepustych ciągów bitów o równej długości.")
    
    return float(np.mean(expected != actual))


def blockiness(y: np.ndarray) -> float:
    """Blokowość: o ile średni skok jasności na granicach bloków 8x8 jest większy niż wewnątrz bloków.

    Liczona dla tablicy klatek (T, H, W) lub jednej klatki. Dla obrazu bez widocznych kafelków wynosi ok. 0.
    Widoczna siatka bloków daje wartość dodatnią (w poziomach jasności 0-255).
    Jako miarę widoczności osadzania podajemy przyrost: blockiness(stego) - blockiness(nośnik)."""
    y = np.asarray(y, dtype=np.float64)
    dh = np.abs(np.diff(y, axis=-1))
    dv = np.abs(np.diff(y, axis=-2))
    edge = (dh[..., 7::8].mean() + dv[..., 7::8, :].mean()) / 2
    inner = (np.delete(dh, np.s_[7::8], axis=-1).mean() + np.delete(dv, np.s_[7::8], axis=-2).mean()) / 2
    return float(edge - inner)


def _ssim_frame(a: np.ndarray, b: np.ndarray) -> float:
    # okno gaussowskie sigma=1.5, K1=0.01, K2=0.03
    a = a.astype(np.float64)
    b = b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    g = lambda x: gaussian_filter(x, 1.5, truncate=3.5)
    mu_a, mu_b = g(a), g(b)
    saa = g(a * a) - mu_a**2
    sbb = g(b * b) - mu_b**2
    sab = g(a * b) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a**2 + mu_b**2 + c1) * (saa + sbb + c2))
    return float(m[5:-5, 5:-5].mean())


def ssim(ref: np.ndarray, test: np.ndarray) -> float:
    """Średni SSIM po klatkach (T, H, W)."""
    return float(np.mean([_ssim_frame(r, t) for r, t in zip(ref, test)]))
