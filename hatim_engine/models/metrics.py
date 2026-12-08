from dataclasses import dataclass, field
from typing import Dict, List, Any

@dataclass
class ForensicMetrics:
    total_duration_sec: float
    total_samples: int
    sample_rate: int
    mean_correlation: float
    median_correlation: float
    speech_coherence: float
    side_to_mid_ratio_db: float
    state_breakdown_seconds: Dict[str, int] = field(default_factory=dict)
    state_breakdown_percent: Dict[str, float] = field(default_factory=dict)

@dataclass
class WholeProgramReport:
    audio_file: str
    sha256: str
    metrics: ForensicMetrics
    channel_active_seconds_L: float
    channel_active_seconds_R: float
    channel_dead_seconds_L: float
    channel_dead_seconds_R: float
    detected_dropouts: List[Dict[str, Any]] = field(default_factory=list)
