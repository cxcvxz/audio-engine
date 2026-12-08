import numpy as np
import scipy.signal as signal
from typing import Tuple

class StreamingFilter:
    """Stateful IIR Second-Order Sections (SOS) filter for chunked audio streams."""
    def __init__(self, sos: np.ndarray):
        self.sos = sos
        self.zi = signal.sosfilt_zi(sos)

    def process(self, x: np.ndarray) -> np.ndarray:
        y, self.zi = signal.sosfilt(self.sos, x, zi=self.zi)
        return y.astype(np.float32)

    def reset(self):
        self.zi = signal.sosfilt_zi(self.sos)

def create_hpf_70(sr: int = 44100) -> StreamingFilter:
    """High-pass filter at 70 Hz (2nd order Butterworth) for dialogue cleaning."""
    sos = signal.butter(2, 70, btype='highpass', fs=sr, output='sos')
    return StreamingFilter(sos)

def create_crossover_140(sr: int = 44100) -> Tuple[StreamingFilter, StreamingFilter]:
    """Crossover pair at 140 Hz (Linkwitz-Riley 4th order / Butterworth 2nd) for bass/high splitting."""
    sos_lp = signal.butter(2, 140, btype='lowpass', fs=sr, output='sos')
    sos_hp = signal.butter(2, 140, btype='highpass', fs=sr, output='sos')
    return StreamingFilter(sos_lp), StreamingFilter(sos_hp)
