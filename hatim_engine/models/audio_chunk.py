import numpy as np
from dataclasses import dataclass
from typing import Tuple

@dataclass
class AudioChunk:
    """Represents a discrete time slice of multichannel audio data."""
    samples: np.ndarray  # shape: (n_samples, n_channels), float32
    sample_rate: int
    time_start: float    # seconds
    time_end: float      # seconds
    
    @property
    def n_samples(self) -> int:
        return len(self.samples)
    
    @property
    def n_channels(self) -> int:
        return self.samples.shape[1] if self.samples.ndim > 1 else 1
    
    @property
    def duration(self) -> float:
        return self.n_samples / self.sample_rate

    def get_channel(self, ch: int) -> np.ndarray:
        if self.samples.ndim == 1:
            return self.samples
        return self.samples[:, ch]

    def rms_levels_db(self) -> Tuple[float, ...]:
        levels = []
        for ch in range(self.n_channels):
            data = self.get_channel(ch)
            rms = np.sqrt(np.mean(data**2))
            levels.append(float(20.0 * np.log10(rms + 1e-9)))
        return tuple(levels)

    def peak_levels_db(self) -> Tuple[float, ...]:
        peaks = []
        for ch in range(self.n_channels):
            data = self.get_channel(ch)
            pk = np.max(np.abs(data))
            peaks.append(float(20.0 * np.log10(pk + 1e-9)))
        return tuple(peaks)
