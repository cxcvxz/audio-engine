from enum import Enum
from dataclasses import dataclass
from typing import Optional

class TimelineState(str, Enum):
    """Categorical states for channel architecture across the episode."""
    IDENTICAL_DUAL_MONO = "IDENTICAL_DUAL_MONO"
    BOTH_ACTIVE_UNCORRELATED = "BOTH_ACTIVE_UNCORRELATED"
    LEFT_DOMINANT_SPEECH = "LEFT_DOMINANT_SPEECH"
    RIGHT_ACTIVE_LEFT_DEAD = "RIGHT_ACTIVE_LEFT_DEAD"
    LEFT_ACTIVE_RIGHT_DEAD = "LEFT_ACTIVE_RIGHT_DEAD"
    RIGHT_DOMINANT = "RIGHT_DOMINANT"
    MUTED_SILENCE = "MUTED_SILENCE"

@dataclass
class FrameRecord:
    """Detailed forensic measurement for a single sliding analysis window."""
    time_sec: float
    rms_L_db: float
    rms_R_db: float
    delta_db: float
    peak_L_db: float
    peak_R_db: float
    correlation_0: float
    max_correlation: float
    best_lag_ms: float
    side_to_mid_db: float
    coh_speech: float
    coh_mean: float
    state: TimelineState

    def to_dict(self) -> dict:
        return {
            "time_sec": round(self.time_sec, 2),
            "rms_L_db": round(self.rms_L_db, 2),
            "rms_R_db": round(self.rms_R_db, 2),
            "delta_db": round(self.delta_db, 2),
            "peak_L_db": round(self.peak_L_db, 2),
            "peak_R_db": round(self.peak_R_db, 2),
            "correlation_0": round(self.correlation_0, 4),
            "max_correlation": round(self.max_correlation, 4),
            "best_lag_ms": round(self.best_lag_ms, 2),
            "side_to_mid_db": round(self.side_to_mid_db, 2),
            "coh_speech": round(self.coh_speech, 4),
            "coh_mean": round(self.coh_mean, 4),
            "state": self.state.value if isinstance(self.state, TimelineState) else str(self.state)
        }
