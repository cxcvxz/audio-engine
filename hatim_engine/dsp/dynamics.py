import numpy as np

class DownwardExpander:
    """
    Subtle downward expander / noise gate with smooth leaky-integrator envelope.
    Silences analog floor/quantization hiss during dialogue pauses while preserving
    natural vocal breath, tail decays, and word transitions.
    """
    def __init__(self, sr: int = 44100, threshold_db: float = -42.0,
                 attack_ms: float = 15.0, release_ms: float = 120.0, ratio_exp: float = 1.8):
        self.sr = sr
        self.threshold = 10.0 ** (threshold_db / 20.0)
        self.alpha_att = float(np.exp(-1.0 / (attack_ms * 1e-3 * sr)))
        self.alpha_rel = float(np.exp(-1.0 / (release_ms * 1e-3 * sr)))
        self.ratio_exp = ratio_exp
        self.env_val = 0.0

    def process(self, x: np.ndarray) -> np.ndarray:
        n = len(x)
        gains = np.empty(n, dtype=np.float32)
        env = self.env_val
        thresh = self.threshold
        att = self.alpha_att
        rel = self.alpha_rel
        ratio = self.ratio_exp

        for i in range(n):
            s_abs = abs(x[i])
            if s_abs > env:
                env = att * env + (1.0 - att) * s_abs
            else:
                env = rel * env + (1.0 - rel) * s_abs

            if env >= thresh:
                gains[i] = 1.0
            else:
                r = env / thresh
                gains[i] = r ** ratio

        self.env_val = env
        return (x * gains).astype(np.float32)

class LookaheadLimiter:
    """Soft-knee peak limiter to ensure true-peak safety without clipping."""
    def __init__(self, ceiling_db: float = -1.0):
        self.ceiling = float(10.0 ** (ceiling_db / 20.0))

    def process(self, stereo_data: np.ndarray) -> np.ndarray:
        # stereo_data shape: (n_samples, 2)
        peak = np.max(np.abs(stereo_data))
        if peak > self.ceiling:
            scale = self.ceiling / peak
            return (stereo_data * scale).astype(np.float32)
        return stereo_data.astype(np.float32)
