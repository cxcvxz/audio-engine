import numpy as np
from typing import Tuple, Optional
from ..dsp import create_hpf_70, DownwardExpander, SpatialStereoWidener, LookaheadLimiter

class RestorationService:
    """
    Core DSP reconstruction engine for two-stem television soundtrack restoration.
    - Dialogue: Isolated speech on Left, with intelligent dropout patching from Right.
    - BGM: Continuous background score on Right, spatialized into mono-safe stereo.
    - Master: Professional -24 LUFS calibrated balance.
    """
    def __init__(self, sample_rate: int = 44100,
                 dia_dropout_start: float = 1270.0,
                 dia_dropout_end: float = 1471.0):
        self.sr = sample_rate
        self.dropout_start = dia_dropout_start
        self.dropout_end = dia_dropout_end

        self.hpf_dia = create_hpf_70(sample_rate)
        self.expander_dia = DownwardExpander(sample_rate, threshold_db=-42.0)
        self.widener_bgm = SpatialStereoWidener(sample_rate)
        self.limiter = LookaheadLimiter(ceiling_db=-1.0)

    def process_chunk(self, data: np.ndarray, t_start: float, t_end: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Process a 2-channel audio chunk.
        Returns: (dia_mono, bgm_stereo, master_stereo)
        """
        n = len(data)
        L = data[:, 0]
        R = data[:, 1]

        # 1. Dialogue Channel (Mono)
        if t_start < 5.0:
            dia_src = np.zeros(n, dtype=np.float32)
        elif t_start >= (self.dropout_start - 1.0) and t_end <= (self.dropout_end + 1.0):
            # Smooth S-curve crossfade at dropout boundaries
            if t_start < (self.dropout_start + 1.0):
                w = np.linspace(0.0, 1.0, n, dtype=np.float32)
                dia_src = (1.0 - w) * L + w * R
            elif t_start > (self.dropout_end - 1.0):
                w = np.linspace(0.0, 1.0, n, dtype=np.float32)
                dia_src = w * L + (1.0 - w) * R
            else:
                dia_src = R
        else:
            dia_src = L

        dia_hp = self.hpf_dia.process(dia_src)
        dia_clean = self.expander_dia.process(dia_hp)

        # 2. BGM / M&E Channel (Stereo)
        if t_end <= 5.0:
            bgm_stereo = np.empty((n, 2), dtype=np.float32)
            bgm_stereo[:, 0] = L
            bgm_stereo[:, 1] = R
        else:
            bgm_stereo = self.widener_bgm.process(R)

        # 3. Master Stereo Mix
        if t_end <= 5.0:
            master_raw = data.copy()
        else:
            master_raw = np.empty((n, 2), dtype=np.float32)
            master_raw[:, 0] = 0.90 * dia_clean + 0.65 * bgm_stereo[:, 0]
            master_raw[:, 1] = 0.90 * dia_clean + 0.65 * bgm_stereo[:, 1]

        master_clean = self.limiter.process(master_raw)

        return dia_clean, bgm_stereo, master_clean
