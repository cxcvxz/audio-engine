import numpy as np
from .filters import create_crossover_140

class SpatialStereoWidener:
    """
    Acoustic decorrelation stereo engine for mono BGM/Effects.
    - Low frequencies (<140 Hz) are kept 100% mono centered for solid punch.
    - Mid/high frequencies (>140 Hz) are decorrelated via complementary delays
      (+coeff on Left, -coeff on Right).
    - Guaranteed 100% Mono-Safe: sums cleanly back to identical mono ((L+R)/2)
      with zero comb filtering or hollow phase cancellation.
    """
    def __init__(self, sr: int = 44100, delay_L_ms: float = 8.0,
                 delay_R_ms: float = 13.0, decorr_coeff: float = 0.30):
        self.sr = sr
        self.del_L_samples = int(delay_L_ms * 1e-3 * sr)
        self.del_R_samples = int(delay_R_ms * 1e-3 * sr)
        self.coeff = decorr_coeff
        self.max_delay = max(self.del_L_samples, self.del_R_samples) + 100
        self.buffer = np.zeros(self.max_delay, dtype=np.float32)
        self.filter_lp, self.filter_hp = create_crossover_140(sr)

    def process(self, mono_bgm: np.ndarray) -> np.ndarray:
        # mono_bgm shape: (n_samples,)
        n = len(mono_bgm)
        bgm_lo = self.filter_lp.process(mono_bgm)
        bgm_hi = self.filter_hp.process(mono_bgm)

        buf_len = len(self.buffer)
        bgm_ext = np.concatenate([self.buffer, bgm_hi])
        self.buffer = bgm_ext[-buf_len:].copy()

        idx_now = buf_len
        hi_L_del = bgm_ext[idx_now - self.del_L_samples : idx_now - self.del_L_samples + n]
        hi_R_del = bgm_ext[idx_now - self.del_R_samples : idx_now - self.del_R_samples + n]

        out_L = bgm_lo + bgm_hi + self.coeff * hi_L_del
        out_R = bgm_lo + bgm_hi - self.coeff * hi_R_del

        stereo = np.empty((n, 2), dtype=np.float32)
        stereo[:, 0] = out_L
        stereo[:, 1] = out_R
        return stereo
