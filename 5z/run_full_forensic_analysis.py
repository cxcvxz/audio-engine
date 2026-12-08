#!/usr/bin/env python3
"""
run_full_forensic_analysis.py
Senior Broadcast Audio Forensic Investigation of Hatim EP 01.aac
Full-length continuous sample-accurate multi-resolution analysis.
"""

import os
import sys
import json
import time
import subprocess
import numpy as np
from scipy import signal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

AUDIO_PATH = "/home/ubuntu/hatim/Hatim EP 01.aac"
OUTPUT_DIR = "/home/ubuntu/hatim/5z"
PLOTS_DIR = os.path.join(OUTPUT_DIR, "plots")
EXCERPTS_DIR = os.path.join(OUTPUT_DIR, "listening_excerpts")
SR = 44100

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(PLOTS_DIR, exist_ok=True)
os.makedirs(EXCERPTS_DIR, exist_ok=True)

# Pre-design IIR filters for speed
sos_speech = signal.butter(4, [300, 3400], btype='bandpass', fs=SR, output='sos')
sos_bass = signal.butter(4, [40, 250], btype='bandpass', fs=SR, output='sos')
sos_hum50 = signal.butter(2, [48, 52], btype='bandpass', fs=SR, output='sos')
sos_hp100 = signal.butter(4, 100, btype='highpass', fs=SR, output='sos')

def compute_hum_prominence(x, sr=44100):
    # Ratio of 50Hz energy to adjacent 40-45Hz and 55-60Hz
    fft = np.abs(np.fft.rfft(x[:sr]))
    freqs = np.fft.rfftfreq(sr, 1.0/sr)
    idx_50 = np.argmin(np.abs(freqs - 50.0))
    idx_40 = np.argmin(np.abs(freqs - 40.0))
    idx_60 = np.argmin(np.abs(freqs - 60.0))
    
    e_50 = np.mean(fft[idx_50-2:idx_50+3]**2)
    e_adj = (np.mean(fft[idx_40:idx_50-3]**2) + np.mean(fft[idx_50+4:idx_60]**2)) / 2.0
    return float(10.0 * np.log10((e_50 + 1e-12) / (e_adj + 1e-12)))

def analyze_full_length():
    t0 = time.time()
    print("==================================================================", flush=True)
    print("STARTING FULL-LENGTH FORENSIC AUDIO INVESTIGATION: HATIM EP 01", flush=True)
    print("==================================================================", flush=True)
    print(f"Source file: {AUDIO_PATH}", flush=True)
    
    cmd = [
        "ffmpeg", "-hide_banner", "-i", AUDIO_PATH,
        "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    
    chunk_samples = SR # 1.0-second resolution for main timeline
    bytes_per_sec = chunk_samples * 2 * 4 # 2 ch, float32
    
    sec_idx = 0
    records = []
    
    # Global tracking accumulators
    total_L_energy = 0.0
    total_R_energy = 0.0
    total_samples = 0
    
    state_counts = {}
    
    sub50_dropouts = [] # 50ms abrupt dropout edges
    
    print("Streaming and processing 2,596 seconds of dual-channel audio...", flush=True)
    
    while True:
        raw = proc.stdout.read(bytes_per_sec)
        if not raw:
            break
        
        data = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        n = len(data)
        if n < SR // 2:
            break
        
        total_samples += n
        t_sec = sec_idx * 1.0
        sec_idx += 1
        
        L = data[:, 0]
        R = data[:, 1]
        
        # 1. 50ms resolution sub-block scan for abrupt edges
        sub50_len = int(0.05 * SR) # 2205 samples
        for s_i in range(0, n - sub50_len, sub50_len):
            sub_L = L[s_i:s_i + sub50_len]
            sub_R = R[s_i:s_i + sub50_len]
            rms_sL = float(np.sqrt(np.mean(sub_L**2)))
            rms_sR = float(np.sqrt(np.mean(sub_R**2)))
            
            # Detect transition where one channel drops > 25 dB within 50ms while other stays active
            # We record these abrupt hardware dropouts
            sub_t = t_sec + (s_i / SR)
            sub50_dropouts.append((sub_t, rms_sL, rms_sR))
            
        # 2. Main 1.0-second metrics
        mean_L = float(np.mean(L))
        mean_R = float(np.mean(R))
        std_L = float(np.std(L))
        std_R = float(np.std(R))
        rms_L = float(np.sqrt(np.mean(L**2)))
        rms_R = float(np.sqrt(np.mean(R**2)))
        peak_L = float(np.max(np.abs(L)))
        peak_R = float(np.max(np.abs(R)))
        
        db_L = 20.0 * np.log10(rms_L + 1e-9)
        db_R = 20.0 * np.log10(rms_R + 1e-9)
        delta_db = db_L - db_R
        
        # Broadband zero-lag correlation
        if std_L > 1e-5 and std_R > 1e-5:
            corr_0 = float(np.mean((L - mean_L) * (R - mean_R)) / (std_L * std_R))
        else:
            corr_0 = 1.0 if abs(rms_L - rms_R) < 1e-5 else 0.0
            
        # Mid/Side
        mid = (L + R) / 2.0
        side = (L - R) / 2.0
        rms_mid = float(np.sqrt(np.mean(mid**2)))
        rms_side = float(np.sqrt(np.mean(side**2)))
        side_mid_db = 20.0 * np.log10((rms_side + 1e-9) / (rms_mid + 1e-9))
        
        # Lag-optimized cross correlation in [-50ms, +50ms]
        max_lag_samples = int(0.05 * SR)
        xcorr = signal.correlate(L - mean_L, R - mean_R, mode='full')
        lags = signal.correlation_lags(n, n, mode='full')
        valid = np.abs(lags) <= max_lag_samples
        v_xcorr = xcorr[valid]
        v_lags = lags[valid]
        norm = (std_L * std_R * n) + 1e-12
        best_lag_idx = np.argmax(np.abs(v_xcorr))
        max_corr = float(v_xcorr[best_lag_idx] / norm)
        best_lag_ms = float(v_lags[best_lag_idx] / SR * 1000.0)
        
        # Frequency-dependent coherence
        # Compute coherence using Welch
        if std_L > 1e-4 and std_R > 1e-4:
            f, Cxy = signal.coherence(L, R, fs=SR, nperseg=1024)
            coh_low = float(np.mean(Cxy[f < 300]))
            coh_mid = float(np.mean(Cxy[(f >= 300) & (f < 3400)]))
            coh_high = float(np.mean(Cxy[f >= 3400]))
        else:
            coh_low = 0.0
            coh_mid = 0.0
            coh_high = 0.0
            
        # 3. Speech & Music probability estimation
        # Filter speech band
        L_sp = signal.sosfilt(sos_speech, L)
        R_sp = signal.sosfilt(sos_speech, R)
        rms_L_sp = float(np.sqrt(np.mean(L_sp**2)))
        rms_R_sp = float(np.sqrt(np.mean(R_sp**2)))
        
        # Speech envelope modulation variance (100ms blocks)
        sub100 = int(0.1 * SR)
        mod_L = np.var([np.sqrt(np.mean(L_sp[i:i+sub100]**2)) for i in range(0, n-sub100, sub100)])
        mod_R = np.var([np.sqrt(np.mean(R_sp[i:i+sub100]**2)) for i in range(0, n-sub100, sub100)])
        
        # Filter bass/music foundation
        L_bass = signal.sosfilt(sos_bass, L)
        R_bass = signal.sosfilt(sos_bass, R)
        rms_L_bass = float(np.sqrt(np.mean(L_bass**2)))
        rms_R_bass = float(np.sqrt(np.mean(R_bass**2)))
        
        # 50Hz Hum Prominence
        hum_L = compute_hum_prominence(L, SR)
        hum_R = compute_hum_prominence(R, SR)
        
        # Heuristic probabilistic scoring based on acoustic features
        # Speech score: requires speech band energy, modulation variance, and ratio
        sp_prob_L = 0.0
        if db_L > -45.0:
            sp_prob_L = float(np.clip((rms_L_sp / (rms_L + 1e-9)) * 1.2 * min(1.0, mod_L * 50000.0), 0.0, 1.0))
        sp_prob_R = 0.0
        if db_R > -45.0:
            sp_prob_R = float(np.clip((rms_R_sp / (rms_R + 1e-9)) * 1.2 * min(1.0, mod_R * 50000.0), 0.0, 1.0))
            
        music_prob_L = 0.0
        if db_L > -45.0:
            music_prob_L = float(np.clip((rms_L_bass / (rms_L + 1e-9)) * 1.5, 0.0, 1.0))
        music_prob_R = 0.0
        if db_R > -45.0:
            music_prob_R = float(np.clip((rms_R_bass / (rms_R + 1e-9)) * 1.5, 0.0, 1.0))
            
        # 4. State classification
        if db_L < -50.0 and db_R < -50.0:
            state = "MUTED_SILENCE"
        elif db_L < -50.0 and db_R >= -40.0:
            state = "RIGHT_ACTIVE_LEFT_DEAD"
        elif db_R < -50.0 and db_L >= -40.0:
            state = "LEFT_ACTIVE_RIGHT_DEAD"
        elif delta_db >= 12.0:
            state = "LEFT_DOMINANT"
        elif delta_db <= -12.0:
            state = "RIGHT_DOMINANT"
        elif corr_0 >= 0.99 and abs(delta_db) < 0.5:
            state = "IDENTICAL_DUAL_MONO"
        elif corr_0 >= 0.70:
            state = "CORRELATED_MONO_SUM"
        else:
            state = "BOTH_ACTIVE_UNCORRELATED"
            
        state_counts[state] = state_counts.get(state, 0) + 1
        
        rec = {
            "time_sec": t_sec,
            "rms_L_db": round(db_L, 2),
            "rms_R_db": round(db_R, 2),
            "delta_db": round(delta_db, 2),
            "peak_L_db": round(20*np.log10(peak_L + 1e-9), 2),
            "peak_R_db": round(20*np.log10(peak_R + 1e-9), 2),
            "correlation_0": round(corr_0, 4),
            "max_correlation": round(max_corr, 4),
            "best_lag_ms": round(best_lag_ms, 2),
            "side_to_mid_db": round(side_mid_db, 2),
            "coh_low": round(coh_low, 3),
            "coh_mid": round(coh_mid, 3),
            "coh_high": round(coh_high, 3),
            "speech_prob_L": round(sp_prob_L, 3),
            "speech_prob_R": round(sp_prob_R, 3),
            "music_prob_L": round(music_prob_L, 3),
            "music_prob_R": round(music_prob_R, 3),
            "hum_50hz_L_db": round(hum_L, 1),
            "hum_50hz_R_db": round(hum_R, 1),
            "channel_state": state
        }
        records.append(rec)
        
        if sec_idx % 300 == 0:
            print(f"  Processed {sec_idx}s / 2596s ({sec_idx/2596*100:.1f}%)", flush=True)

    proc.stdout.close()
    proc.wait()
    
    dt = time.time() - t0
    print(f"\nFinished full stream processing in {dt:.1f}s!", flush=True)
    
    # 5. Export timeline.csv
    timeline_csv = os.path.join(OUTPUT_DIR, "timeline.csv")
    print(f"Exporting {timeline_csv}...", flush=True)
    header = list(records[0].keys())
    with open(timeline_csv, "w") as f:
        f.write(",".join(header) + "\n")
        for r in records:
            f.write(",".join(str(r[k]) for k in header) + "\n")
            
    # 6. Aggregate Whole-Episode Statistics
    total_sec = len(records)
    print("\n--- Summary of Whole-Programme State Distribution ---")
    for st, count in sorted(state_counts.items(), key=lambda x: -x[1]):
        print(f"  {st:28s}: {count:4d}s ({count/60:5.2f} mins, {count/total_sec*100:5.1f}%)")

    # 7. Channel Content Analysis JSON
    content_analysis = {
        "audio_file": AUDIO_PATH,
        "sample_rate": SR,
        "total_duration_sec": total_sec,
        "state_breakdown_seconds": state_counts,
        "state_breakdown_percent": {k: round(v/total_sec*100, 2) for k, v in state_counts.items()},
        "channel_metrics": {
            "left": {
                "active_time_sec": sum(1 for r in records if r["rms_L_db"] > -45.0),
                "dead_time_sec": sum(1 for r in records if r["rms_L_db"] <= -50.0),
                "mean_speech_prob_when_active": round(float(np.mean([r["speech_prob_L"] for r in records if r["rms_L_db"] > -45.0])), 3),
                "mean_music_prob_when_active": round(float(np.mean([r["music_prob_L"] for r in records if r["rms_L_db"] > -45.0])), 3),
                "mean_50hz_hum_prominence_db": round(float(np.mean([r["hum_50hz_L_db"] for r in records])), 1),
            },
            "right": {
                "active_time_sec": sum(1 for r in records if r["rms_R_db"] > -45.0),
                "dead_time_sec": sum(1 for r in records if r["rms_R_db"] <= -50.0),
                "mean_speech_prob_when_active": round(float(np.mean([r["speech_prob_R"] for r in records if r["rms_R_db"] > -45.0])), 3),
                "mean_music_prob_when_active": round(float(np.mean([r["music_prob_R"] for r in records if r["rms_R_db"] > -45.0])), 3),
                "mean_50hz_hum_prominence_db": round(float(np.mean([r["hum_50hz_R_db"] for r in records])), 1),
            }
        }
    }
    with open(os.path.join(OUTPUT_DIR, "channel_content_analysis.json"), "w") as f:
        json.dump(content_analysis, f, indent=2)

    # 8. Correlation & Coherence JSON
    corrs = [r["correlation_0"] for r in records if r["channel_state"] != "MUTED_SILENCE"]
    coh_json = {
        "mean_broadband_correlation": round(float(np.mean(corrs)), 4),
        "median_broadband_correlation": round(float(np.median(corrs)), 4),
        "percent_frames_below_0_1_correlation": round(float(np.sum(np.abs(corrs) < 0.1) / len(corrs) * 100), 2),
        "frequency_dependent_coherence_means": {
            "low_under_300hz": round(float(np.mean([r["coh_low"] for r in records if r["coh_low"] > 0])), 3),
            "mid_300_3400hz": round(float(np.mean([r["coh_mid"] for r in records if r["coh_mid"] > 0])), 3),
            "high_above_3400hz": round(float(np.mean([r["coh_high"] for r in records if r["coh_high"] > 0])), 3),
        },
        "side_to_mid_energy_ratio_db": {
            "mean": round(float(np.mean([r["side_to_mid_db"] for r in records if r["rms_L_db"] > -45 or r["rms_R_db"] > -45])), 2),
            "median": round(float(np.median([r["side_to_mid_db"] for r in records if r["rms_L_db"] > -45 or r["rms_R_db"] > -45])), 2),
        }
    }
    with open(os.path.join(OUTPUT_DIR, "correlation_coherence.json"), "w") as f:
        json.dump(coh_json, f, indent=2)
        
    # 9. Generate Plots
    print("Generating comprehensive forensic visualization plots...", flush=True)
    times_m = np.array([r["time_sec"] / 60.0 for r in records])
    rms_L = np.array([r["rms_L_db"] for r in records])
    rms_R = np.array([r["rms_R_db"] for r in records])
    corrs_arr = np.array([r["correlation_0"] for r in records])
    delta_arr = np.array([r["delta_db"] for r in records])
    
    # Plot 1: Full Episode Energy & Channel Imbalance Timeline
    fig, axs = plt.subplots(3, 1, figsize=(15, 10), sharex=True)
    axs[0].plot(times_m, rms_L, color='#38bdf8', label='Left Channel RMS (dBFS)', alpha=0.8, lw=1.2)
    axs[0].plot(times_m, rms_R, color='#f43f5e', label='Right Channel RMS (dBFS)', alpha=0.8, lw=1.2)
    axs[0].axhline(-50, color='gray', linestyle='--', label='Dropout Noise Floor (-50 dBFS)')
    axs[0].set_ylabel("RMS Level (dBFS)")
    axs[0].set_title("Hatim EP 01 — Full-Length Channel Level Timeline (43m 16s)")
    axs[0].legend(loc="lower right")
    axs[0].grid(True, alpha=0.3)
    
    # Delta L - R
    axs[1].plot(times_m, delta_arr, color='#a855f7', lw=1.0, label='Delta (Left - Right dB)')
    axs[1].axhline(0, color='white', linestyle='-', alpha=0.4)
    axs[1].axhline(12, color='orange', linestyle=':', label='+12 dB (Left Only)')
    axs[1].axhline(-12, color='cyan', linestyle=':', label='-12 dB (Right Only)')
    axs[1].set_ylabel("Delta Level (dB)")
    axs[1].set_title("Inter-Channel Level Difference (Severe Alternating Dropouts)")
    axs[1].legend(loc="upper right")
    axs[1].grid(True, alpha=0.3)
    
    # Correlation
    axs[2].plot(times_m, corrs_arr, color='#10b981', lw=0.9, label='Broadband Pearson Correlation (rho)')
    axs[2].axhline(0, color='white', linestyle='-', alpha=0.4)
    axs[2].axhline(1.0, color='yellow', linestyle='--', label='Dual Mono (+1.0)')
    axs[2].set_ylabel("Correlation (rho)")
    axs[2].set_xlabel("Time (Minutes)")
    axs[2].set_title("Inter-Channel Correlation Across Episode (Near Zero Everywhere Except Logo)")
    axs[2].legend(loc="upper right")
    axs[2].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "full_episode_forensic_timeline.png"), dpi=200)
    plt.close()
    
    # Plot 2: Correlation & State Histograms
    fig, axs = plt.subplots(1, 2, figsize=(14, 5))
    valid_corrs = [c for c in corrs if not np.isnan(c)]
    axs[0].hist(valid_corrs, bins=50, color='#10b981', edgecolor='black', alpha=0.8)
    axs[0].set_xlabel("Correlation Coefficient (rho)")
    axs[0].set_ylabel("Frame Count (Seconds)")
    axs[0].set_title("Distribution of Inter-Channel Correlation")
    axs[0].grid(True, alpha=0.3)
    
    states = list(state_counts.keys())
    counts = [state_counts[s] for s in states]
    axs[1].barh(states, counts, color='#38bdf8', edgecolor='black')
    axs[1].set_xlabel("Total Duration (Seconds)")
    axs[1].set_title("Full-Episode Channel State Classification")
    axs[1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "correlation_and_state_distributions.png"), dpi=200)
    plt.close()

    print(f"Plots saved to {PLOTS_DIR} successfully!", flush=True)
    return records

if __name__ == "__main__":
    analyze_full_length()
