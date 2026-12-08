#!/usr/bin/env python3
"""
analyze_stereo_nature.py
Rigorous forensic audio analysis using NumPy & SciPy to determine if
'Hatim EP 01.aac' (2002/2003 broadcast) is:
- Dual Mono (identical Left & Right)
- Dual Mono with level imbalance
- Pseudo-Stereo (Haas delay, comb filter, or phase shift)
- Independent Mono L + Mono R (two distinct signals)
- True Stereo (decorrelated acoustic soundstage)
"""

import subprocess
import numpy as np
from scipy import signal
import json
import sys

AUDIO_FILE = "/home/ubuntu/hatim/Hatim EP 01.aac"
SR = 44100
FRAME_SEC = 2.0  # 2-second analysis window
FRAME_SAMPLES = int(FRAME_SEC * SR)

def analyze():
    print(f"=== Audio Forensics: Analyzing Channel Relationship ===", flush=True)
    print(f"File: {AUDIO_FILE}", flush=True)
    
    cmd = [
        "ffmpeg", "-hide_banner", "-i", AUDIO_FILE,
        "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    
    bytes_per_sample = 4 * 2 # 2 channels float32
    frame_bytes = FRAME_SAMPLES * bytes_per_sample
    
    frame_idx = 0
    total_active_frames = 0
    
    correlations = []
    level_diffs_db = []
    side_to_mid_ratios_db = []
    max_cross_corr_lags = []
    spectral_coherences = []
    
    active_correlations = []
    active_delays_samples = []
    
    timestamps_active = []
    
    while True:
        raw = proc.stdout.read(frame_bytes)
        if not raw:
            break
        
        chunk = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        if len(chunk) < SR: # skip trailing tiny fragment
            break
        
        t_start = frame_idx * FRAME_SEC
        frame_idx += 1
        
        L = chunk[:, 0]
        R = chunk[:, 1]
        
        rms_L = np.sqrt(np.mean(L**2))
        rms_R = np.sqrt(np.mean(R**2))
        
        # Check if frame is active audio (above background noise/silence threshold)
        # Background hum in this file sits around -45 to -40 dBFS
        max_rms = max(rms_L, rms_R)
        is_active = (max_rms > 0.01) # -40 dBFS threshold
        
        # Mean subtraction
        L_c = L - np.mean(L)
        R_c = R - np.mean(R)
        std_L = np.std(L)
        std_R = np.std(R)
        
        if std_L > 1e-6 and std_R > 1e-6:
            corr = float(np.mean(L_c * R_c) / (std_L * std_R))
        else:
            corr = 1.0 if abs(std_L - std_R) < 1e-6 else 0.0
            
        mid = (L + R) / 2.0
        side = (L - R) / 2.0
        rms_mid = np.sqrt(np.mean(mid**2))
        rms_side = np.sqrt(np.mean(side**2))
        
        sm_db = 20.0 * np.log10((rms_side + 1e-9) / (rms_mid + 1e-9))
        diff_db = 20.0 * np.log10((rms_L + 1e-9) / (rms_R + 1e-9))
        
        correlations.append(corr)
        level_diffs_db.append(diff_db)
        side_to_mid_ratios_db.append(sm_db)
        
        if is_active:
            total_active_frames += 1
            active_correlations.append(corr)
            timestamps_active.append(t_start)
            
            # Cross-correlation to test for constant delay (Haas / comb trick)
            # test lags up to +/- 50 ms (2205 samples at 44.1k)
            max_lag = int(0.05 * SR)
            xcorr = signal.correlate(L_c, R_c, mode='full')
            lags = signal.correlation_lags(len(L_c), len(R_c), mode='full')
            
            valid_mask = np.abs(lags) <= max_lag
            sub_xcorr = xcorr[valid_mask]
            sub_lags = lags[valid_mask]
            best_lag = sub_lags[np.argmax(sub_xcorr)]
            active_delays_samples.append(int(best_lag))

    proc.stdout.close()
    proc.wait()
    
    total_frames = len(correlations)
    total_duration_sec = total_frames * FRAME_SEC
    active_duration_sec = total_active_frames * FRAME_SEC
    
    print(f"\n--- Global Metrics over {total_duration_sec/60:.2f} Minutes ---")
    print(f"Total 2-second frames: {total_frames}")
    print(f"Active audio frames:   {total_active_frames} ({active_duration_sec/60:.2f} mins, {total_active_frames/total_frames*100:.1f}%)")
    print(f"Silence / noise frames: {total_frames - total_active_frames} ({(total_frames - total_active_frames)*FRAME_SEC/60:.2f} mins, {(total_frames - total_active_frames)/total_frames*100:.1f}%)")

    # Metrics on active frames
    act_corr = np.array(active_correlations)
    act_delays = np.array(active_delays_samples)
    act_delays_ms = act_delays / SR * 1000.0
    
    mean_corr = np.mean(act_corr)
    median_corr = np.median(act_corr)
    std_corr = np.std(act_corr)
    
    # Categorization of active frames
    dual_mono_exact = np.sum(act_corr >= 0.999)
    very_high_corr = np.sum((act_corr >= 0.95) & (act_corr < 0.999))
    stereo_range = np.sum((act_corr >= 0.20) & (act_corr < 0.95))
    uncorrelated = np.sum((act_corr >= -0.20) & (act_corr < 0.20))
    inverted_phase = np.sum(act_corr < -0.20)
    
    print("\n--- Correlation Distribution Across Active Audio ---")
    print(f"  Exact Dual Mono (corr >= 0.999):          {dual_mono_exact:4d} frames ({dual_mono_exact/len(act_corr)*100:5.1f}%)")
    print(f"  Near-Mono / Centered (0.95 <= corr < 0.999): {very_high_corr:4d} frames ({very_high_corr/len(act_corr)*100:5.1f}%)")
    print(f"  Stereo Soundstage (0.20 <= corr < 0.95):   {stereo_range:4d} frames ({stereo_range/len(act_corr)*100:5.1f}%)")
    print(f"  Uncorrelated / Wide (-0.20 <= corr < 0.20): {uncorrelated:4d} frames ({uncorrelated/len(act_corr)*100:5.1f}%)")
    print(f"  Phase-Inverted / Out-of-Phase (corr < -0.2): {inverted_phase:4d} frames ({inverted_phase/len(act_corr)*100:5.1f}%)")
    
    print(f"\nMean Correlation across active frames:   {mean_corr:.4f}")
    print(f"Median Correlation across active frames: {median_corr:.4f}")
    
    print("\n--- Inter-Channel Time Delay (ITD) Analysis ---")
    zero_delay = np.sum(act_delays == 0)
    print(f"  Frames with exactly 0 delay (0.00 ms): {zero_delay} ({zero_delay/len(act_delays)*100:.1f}%)")
    print(f"  Mean Lag:   {np.mean(act_delays_ms):.3f} ms")
    print(f"  Median Lag: {np.median(act_delays_ms):.3f} ms")
    
    # Detailed sample check on 3 distinct loud scenes
    # Find timestamps with highest RMS
    print("\n--- Forensic Inspection of Key Active Scenes ---")
    sorted_active_indices = np.argsort(act_corr)
    # 1. lowest correlation active frame
    idx_min = sorted_active_indices[0]
    t_min = timestamps_active[idx_min]
    # 2. median correlation active frame
    idx_med = sorted_active_indices[len(sorted_active_indices)//2]
    t_med = timestamps_active[idx_med]
    # 3. highest correlation active frame
    idx_max = sorted_active_indices[-1]
    t_max = timestamps_active[idx_max]

    for label, t_sec in [("Scene A (Minimum Correlation)", t_min),
                         ("Scene B (Median Correlation)", t_med),
                         ("Scene C (Maximum Correlation)", t_max)]:
        inspect_scene(t_sec, label)

def inspect_scene(t_start, label):
    cmd = [
        "ffmpeg", "-ss", str(t_start), "-t", "4", "-i", AUDIO_FILE,
        "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    raw = proc.stdout.read()
    data = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
    L = data[:, 0]
    R = data[:, 1]
    
    corr = np.corrcoef(L, R)[0, 1]
    rms_L = np.sqrt(np.mean(L**2))
    rms_R = np.sqrt(np.mean(R**2))
    mid = (L + R) / 2
    side = (L - R) / 2
    sm_db = 20 * np.log10(np.sqrt(np.mean(side**2)) / (np.sqrt(np.mean(mid**2)) + 1e-12))
    diff_db = 20 * np.log10((rms_L + 1e-9) / (rms_R + 1e-9))
    
    # Sub-band correlations
    sos_low = signal.butter(4, 300, btype='lowpass', fs=SR, output='sos')
    sos_mid = signal.butter(4, [300, 3000], btype='bandpass', fs=SR, output='sos')
    sos_high = signal.butter(4, 3000, btype='highpass', fs=SR, output='sos')
    
    L_low, R_low = signal.sosfilt(sos_low, L), signal.sosfilt(sos_low, R)
    L_mid, R_mid = signal.sosfilt(sos_mid, L), signal.sosfilt(sos_mid, R)
    L_high, R_high = signal.sosfilt(sos_high, L), signal.sosfilt(sos_high, R)
    
    corr_low = np.corrcoef(L_low, R_low)[0, 1]
    corr_mid = np.corrcoef(L_mid, R_mid)[0, 1]
    corr_high = np.corrcoef(L_high, R_high)[0, 1]
    
    print(f"\n[{label} at {int(t_start//60)}m{int(t_start%60):02d}s]:")
    print(f"  Level L: {20*np.log10(rms_L):.2f} dBFS | Level R: {20*np.log10(rms_R):.2f} dBFS (Delta: {diff_db:+.2f} dB)")
    print(f"  Broadband Correlation: {corr:.4f}")
    print(f"  Side/Mid Energy Ratio: {sm_db:.2f} dB")
    print(f"  Sub-band Correlation: Low (<300Hz): {corr_low:.4f} | Mid (300-3k): {corr_mid:.4f} | High (>3k): {corr_high:.4f}")

if __name__ == "__main__":
    analyze()
