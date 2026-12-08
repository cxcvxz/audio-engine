import os
import hashlib
import subprocess
import numpy as np
import scipy.signal as signal
from typing import List, Dict, Any, Tuple
from ..models import FrameRecord, TimelineState, ForensicMetrics, WholeProgramReport

class AnalyzerService:
    """Performs full-length continuous forensic acoustic scanning of vintage audio streams."""
    def __init__(self, sample_rate: int = 44100):
        self.sr = sample_rate

    @staticmethod
    def calculate_sha256(filepath: str) -> str:
        h = hashlib.sha256()
        with open(filepath, 'rb') as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()

    def analyze_stream(self, audio_path: str, progress_callback=None) -> Tuple[WholeProgramReport, List[FrameRecord]]:
        sha = self.calculate_sha256(audio_path)
        cmd = [
            "ffmpeg", "-hide_banner", "-i", audio_path,
            "-f", "f32le", "-ac", "2", "-ar", str(self.sr), "-"
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        chunk_samples = self.sr # 1-second frames
        bytes_per_chunk = chunk_samples * 2 * 4

        records: List[FrameRecord] = []
        state_counts: Dict[str, int] = {}
        total_samples = 0
        sec_idx = 0

        corrs: List[float] = []
        speech_cohs: List[float] = []
        side_mids: List[float] = []

        while True:
            raw = proc.stdout.read(bytes_per_chunk)
            if not raw:
                break
            data = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
            n = len(data)
            if n < self.sr // 2:
                break

            total_samples += n
            t_sec = sec_idx * 1.0
            sec_idx += 1

            L = data[:, 0]
            R = data[:, 1]

            mean_L, mean_R = float(np.mean(L)), float(np.mean(R))
            std_L, std_R = float(np.std(L)), float(np.std(R))
            rms_L = float(np.sqrt(np.mean(L**2)))
            rms_R = float(np.sqrt(np.mean(R**2)))
            peak_L = float(np.max(np.abs(L)))
            peak_R = float(np.max(np.abs(R)))

            db_L = 20.0 * np.log10(rms_L + 1e-9)
            db_R = 20.0 * np.log10(rms_R + 1e-9)
            delta_db = db_L - db_R

            if std_L > 1e-5 and std_R > 1e-5:
                corr_0 = float(np.mean((L - mean_L) * (R - mean_R)) / (std_L * std_R))
            else:
                corr_0 = 1.0 if abs(rms_L - rms_R) < 1e-5 else 0.0

            # Mid / Side energy ratio
            mid = (L + R) / 2.0
            side = (L - R) / 2.0
            rms_mid = float(np.sqrt(np.mean(mid**2)))
            rms_side = float(np.sqrt(np.mean(side**2)))
            side_mid_db = 20.0 * np.log10((rms_side + 1e-9) / (rms_mid + 1e-9))

            # Cross-correlation lag peak in [-50ms, +50ms]
            max_lag_samples = int(0.05 * self.sr)
            xcorr = signal.correlate(L - mean_L, R - mean_R, mode='full')
            lags = signal.correlation_lags(n, n, mode='full')
            valid = np.abs(lags) <= max_lag_samples
            v_xcorr = xcorr[valid]
            v_lags = lags[valid]
            norm = (std_L * std_R * n) + 1e-12
            best_idx = np.argmax(np.abs(v_xcorr))
            max_corr = float(v_xcorr[best_idx] / norm)
            best_lag_ms = float(v_lags[best_idx] / self.sr * 1000.0)

            # Frequency-dependent coherence
            if std_L > 1e-4 and std_R > 1e-4:
                f, Cxy = signal.coherence(L, R, fs=self.sr, nperseg=1024)
                coh_speech = float(np.mean(Cxy[(f >= 300) & (f < 3400)]))
                coh_mean = float(np.mean(Cxy))
            else:
                coh_speech, coh_mean = 0.0, 0.0

            # State classification
            if db_L < -50.0 and db_R < -50.0:
                st = TimelineState.MUTED_SILENCE
            elif corr_0 >= 0.99 and abs(delta_db) < 0.5:
                st = TimelineState.IDENTICAL_DUAL_MONO
            elif db_L < -50.0 and db_R >= -40.0:
                st = TimelineState.RIGHT_ACTIVE_LEFT_DEAD
            elif db_R < -50.0 and db_L >= -40.0:
                st = TimelineState.LEFT_ACTIVE_RIGHT_DEAD
            elif delta_db >= 12.0:
                st = TimelineState.LEFT_DOMINANT_SPEECH
            elif delta_db <= -12.0:
                st = TimelineState.RIGHT_DOMINANT
            else:
                st = TimelineState.BOTH_ACTIVE_UNCORRELATED

            rec = FrameRecord(
                time_sec=t_sec, rms_L_db=db_L, rms_R_db=db_R, delta_db=delta_db,
                peak_L_db=20*np.log10(peak_L+1e-9), peak_R_db=20*np.log10(peak_R+1e-9),
                correlation_0=corr_0, max_correlation=max_corr, best_lag_ms=best_lag_ms,
                side_to_mid_db=side_mid_db, coh_speech=coh_speech, coh_mean=coh_mean,
                state=st
            )
            records.append(rec)
            st_key = st.value
            state_counts[st_key] = state_counts.get(st_key, 0) + 1

            if st != TimelineState.MUTED_SILENCE:
                corrs.append(corr_0)
                side_mids.append(side_mid_db)
            if coh_speech > 0:
                speech_cohs.append(coh_speech)

            if progress_callback and sec_idx % 100 == 0:
                progress_callback(sec_idx)

        proc.stdout.close()
        proc.wait()

        tot_dur = total_samples / self.sr
        tot_frames = len(records)

        metrics = ForensicMetrics(
            total_duration_sec=tot_dur,
            total_samples=total_samples,
            sample_rate=self.sr,
            mean_correlation=float(np.mean(corrs)) if corrs else 0.0,
            median_correlation=float(np.median(corrs)) if corrs else 0.0,
            speech_coherence=float(np.mean(speech_cohs)) if speech_cohs else 0.0,
            side_to_mid_ratio_db=float(np.median(side_mids)) if side_mids else 0.0,
            state_breakdown_seconds=state_counts,
            state_breakdown_percent={k: round(v/tot_frames*100, 2) for k, v in state_counts.items()}
        )

        report = WholeProgramReport(
            audio_file=audio_path,
            sha256=sha,
            metrics=metrics,
            channel_active_seconds_L=sum(1 for r in records if r.rms_L_db > -45.0),
            channel_active_seconds_R=sum(1 for r in records if r.rms_R_db > -45.0),
            channel_dead_seconds_L=sum(1 for r in records if r.rms_L_db <= -50.0),
            channel_dead_seconds_R=sum(1 for r in records if r.rms_R_db <= -50.0),
        )

        return report, records
