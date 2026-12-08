import numpy as np
import scipy.signal as signal
import soundfile as sf
import json
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def analyze_audio(file_path, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    print(f"Reading {file_path} for advanced stereo analysis...")
    info = sf.info(file_path)
    sr = info.samplerate
    channels = info.channels
    frames = info.frames
    duration_s = info.duration

    print(f"Sample Rate: {sr} Hz, Channels: {channels}, Duration: {duration_s:.2f} s, Frames: {frames}")
    
    # We will read in blocks to calculate full RMS without running out of RAM,
    # or read full audio if memory allows. Let's inspect memory: 44.1k * 2 channels * 4 bytes * 2600s ~ 917MB.
    # To be very safe with 1.9GB total RAM, we can stream in 30-second blocks for overall stats,
    # and retain selected windows for detailed PSD, coherence, and cross-correlation!

    block_sec = 30
    block_frames = int(block_sec * sr)
    
    sum_L2 = 0.0
    sum_R2 = 0.0
    sum_M2 = 0.0
    sum_S2 = 0.0
    sum_LR = 0.0
    max_abs_L = 0.0
    max_abs_R = 0.0
    total_samples = 0

    # For time-varying alignment: we can sample 10 windows across the file (e.g. at 10%, 20%, ..., 90% duration)
    window_sec = 10.0
    window_frames = int(window_sec * sr)
    sample_points = np.linspace(sr * 60, frames - sr * 60, 10, dtype=int)
    
    window_correlations = []
    max_lag_ms = 20.0
    max_lag_samples = int((max_lag_ms / 1000.0) * sr) # ~882 samples
    
    # Also collect PSD averages using Welch across multiple segments
    psd_accum_LL = None
    psd_accum_RR = None
    csd_accum_LR = None
    freqs = None
    psd_count = 0

    with sf.SoundFile(file_path) as f:
        while True:
            chunk = f.read(block_frames, dtype='float32')
            if len(chunk) == 0:
                break
            L = chunk[:, 0]
            R = chunk[:, 1]
            n = len(L)
            total_samples += n
            
            sum_L2 += np.sum(L**2)
            sum_R2 += np.sum(R**2)
            M = 0.5 * (L + R)
            S = 0.5 * (L - R)
            sum_M2 += np.sum(M**2)
            sum_S2 += np.sum(S**2)
            sum_LR += np.sum(L * R)
            max_abs_L = max(max_abs_L, float(np.max(np.abs(L))))
            max_abs_R = max(max_abs_R, float(np.abs(R).max()))

    # Full file calculations
    rms_L = np.sqrt(sum_L2 / total_samples)
    rms_R = np.sqrt(sum_R2 / total_samples)
    rms_M = np.sqrt(sum_M2 / total_samples)
    rms_S = np.sqrt(sum_S2 / total_samples)
    
    delta_lr = 20.0 * np.log10(rms_L / rms_R) if (rms_L > 0 and rms_R > 0) else None
    r_sm = 20.0 * np.log10(rms_S / rms_M) if (rms_S > 0 and rms_M > 0) else None
    
    # Global Pearson stereo correlation
    global_corr = sum_LR / np.sqrt(sum_L2 * sum_R2) if (sum_L2 > 0 and sum_R2 > 0) else None
    
    # Mono fold-down ratio C_mono
    c_mono = 10.0 * np.log10((rms_M**2) / ((rms_L**2 + rms_R**2) / 2.0))

    print(f"Full file RMS: L={20*np.log10(rms_L):.2f} dBFS, R={20*np.log10(rms_R):.2f} dBFS")
    print(f"Delta_LR = {delta_lr:.4f} dB, R_SM = {r_sm:.4f} dB, Global Corr = {global_corr:.4f}, C_mono = {c_mono:.4f} dB")

    # Time-varying alignment and cross-correlation across windows
    lags = np.arange(-max_lag_samples, max_lag_samples + 1)
    lag_times_ms = (lags / sr) * 1000.0

    alignment_records = []
    
    with sf.SoundFile(file_path) as f:
        for idx, pt in enumerate(sample_points):
            f.seek(pt)
            chunk = f.read(window_frames, dtype='float32')
            if len(chunk) < window_frames:
                continue
            L_w = chunk[:, 0]
            R_w = chunk[:, 1]
            
            # compute normalized cross-correlation: r_LR[k] = sum L[n] R[n+k] / denom
            denom_w = np.sqrt(np.sum(L_w**2) * np.sum(R_w**2))
            if denom_w == 0:
                continue
                
            # FFT-based cross correlation with zero padding
            n_fft = 2 ** int(np.ceil(np.log2(2 * window_frames - 1)))
            fft_L = np.fft.rfft(L_w, n=n_fft)
            fft_R = np.fft.rfft(R_w, n=n_fft)
            # xcorr(L, R)[k] = IFFT(L * conj(R))
            # If R lags behind L by d > 0, then R[n] = L[n - d].
            # Then IFFT(L * conj(R)) has peak at k = +d.
            cc_full = np.fft.irfft(fft_L * np.conj(fft_R), n=n_fft)
            # irfft result ordering: [0, 1, ..., N/2, -N/2+1, ..., -1]
            cc_full = np.fft.fftshift(cc_full)
            zero_idx = n_fft // 2
            
            # slice lag window
            sliced_cc = cc_full[zero_idx - max_lag_samples : zero_idx + max_lag_samples + 1] / denom_w
            best_idx = np.argmax(sliced_cc)
            peak_lag_samples = int(lags[best_idx])
            peak_corr = float(sliced_cc[best_idx])
            
            timestamp_sec = float(pt / sr)
            alignment_records.append({
                "window_index": idx + 1,
                "timestamp_seconds": timestamp_sec,
                "peak_lag_samples": peak_lag_samples,
                "peak_lag_ms": float(peak_lag_samples / sr * 1000.0),
                "peak_correlation": peak_corr,
                "lag_0_correlation": float(sliced_cc[max_lag_samples])
            })
            
            # Welch PSD & CSD accumulation
            nperseg = 4096
            f_axis, p_LL = signal.welch(L_w, fs=sr, nperseg=nperseg)
            _, p_RR = signal.welch(R_w, fs=sr, nperseg=nperseg)
            _, p_LR = signal.csd(L_w, R_w, fs=sr, nperseg=nperseg)
            
            if psd_accum_LL is None:
                psd_accum_LL = p_LL
                psd_accum_RR = p_RR
                csd_accum_LR = p_LR
                freqs = f_axis
            else:
                psd_accum_LL += p_LL
                psd_accum_RR += p_RR
                csd_accum_LR += p_LR
            psd_count += 1

    psd_LL = psd_accum_LL / psd_count
    psd_RR = psd_accum_RR / psd_count
    csd_LR = csd_accum_LR / psd_count
    
    # Magnitude-squared coherence
    coherence = (np.abs(csd_LR)**2) / (psd_LL * psd_RR + 1e-18)
    coherence = np.clip(coherence, 0.0, 1.0)
    
    # Spectral channel imbalance D(f) = 10 * log10(P_LL / P_RR)
    spectral_imbalance_db = 10.0 * np.log10((psd_LL + 1e-18) / (psd_RR + 1e-18))
    
    # Integrated frequency band power (Sub-bass, Bass, Low-Mid, Mid, High-Mid, High)
    bands = {
        "sub_bass_20_60Hz": (20, 60),
        "bass_60_250Hz": (60, 250),
        "low_mid_250_1000Hz": (250, 1000),
        "mid_1000_4000Hz": (4000, 4000), # 1k to 4k
        "mid_1000_4000Hz": (1000, 4000),
        "high_mid_4000_10000Hz": (4000, 10000),
        "high_10000_20000Hz": (10000, 20000)
    }
    band_imbalance = {}
    for b_name, (flow, fhigh) in bands.items():
        mask = (freqs >= flow) & (freqs < fhigh)
        pow_L = np.trapz(psd_LL[mask], freqs[mask])
        pow_R = np.trapz(psd_RR[mask], freqs[mask])
        b_imb = 10.0 * np.log10(pow_L / pow_R) if (pow_L > 0 and pow_R > 0) else 0.0
        band_imbalance[b_name] = {
            "band_hz": [flow, fhigh],
            "power_L_dB": float(10.0 * np.log10(pow_L + 1e-18)),
            "power_R_dB": float(10.0 * np.log10(pow_R + 1e-18)),
            "imbalance_dB": float(b_imb)
        }

    # Linear drift regression: k(t) = k0 + alpha * t
    t_vals = np.array([r["timestamp_seconds"] for r in alignment_records])
    k_vals = np.array([r["peak_lag_samples"] for r in alignment_records])
    corr_vals = np.array([r["peak_correlation"] for r in alignment_records])
    
    if len(t_vals) > 1:
        slope, intercept = np.polyfit(t_vals, k_vals, 1)
        res = k_vals - (intercept + slope * t_vals)
        drift_std = float(np.std(res))
    else:
        slope, intercept, drift_std = 0.0, 0.0, 0.0

    mean_lag = float(np.mean(k_vals))
    std_lag = float(np.std(k_vals))

    # Compile results
    metrics = {
        "file": file_path,
        "sample_rate": sr,
        "duration_seconds": duration_s,
        "channel_rms": {
            "rms_L_linear": float(rms_L),
            "rms_L_dBFS": float(20.0 * np.log10(rms_L)),
            "rms_R_linear": float(rms_R),
            "rms_R_dBFS": float(20.0 * np.log10(rms_R)),
            "sample_peak_L_dBFS": float(20.0 * np.log10(max_abs_L)),
            "sample_peak_R_dBFS": float(20.0 * np.log10(max_abs_R)),
            "delta_LR_dB": float(delta_lr)
        },
        "mid_side": {
            "rms_Mid_dBFS": float(20.0 * np.log10(rms_M)),
            "rms_Side_dBFS": float(20.0 * np.log10(rms_S)),
            "ratio_Side_Mid_dB": float(r_sm),
            "side_to_mid_ratio_linear": float(rms_S / rms_M) if rms_M > 0 else 0.0
        },
        "stereo_correlation": {
            "global_correlation": float(global_corr),
            "fold_down_ratio_C_mono_dB": float(c_mono)
        },
        "time_alignment_and_drift": {
            "lag_sign_convention": "positive lag k means Right channel is delayed relative to Left (R[n] = L[n - k])",
            "mean_peak_lag_samples": mean_lag,
            "mean_peak_lag_ms": float(mean_lag / sr * 1000.0),
            "std_peak_lag_samples": std_lag,
            "linear_drift_alpha_samples_per_sec": float(slope),
            "drift_ppm": float(slope / sr * 1e6),
            "window_observations": alignment_records
        },
        "frequency_band_imbalance": band_imbalance,
        "coherence_summary": {
            "mean_coherence_overall": float(np.mean(coherence)),
            "mean_coherence_sub_bass": float(np.mean(coherence[(freqs >= 20) & (freqs < 100)])),
            "mean_coherence_speech_band": float(np.mean(coherence[(freqs >= 300) & (freqs < 3000)])),
            "mean_coherence_highs": float(np.mean(coherence[(freqs >= 5000) & (freqs < 15000)]))
        }
    }

    with open(os.path.join(output_dir, "stereo_metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    print("stereo_metrics.json written.")

    # Generate diagnostic plots
    fig, axs = plt.subplots(3, 1, figsize=(10, 12))
    
    # 1. Coherence vs Frequency
    axs[0].plot(freqs, coherence, color='dodgerblue', lw=1.2)
    axs[0].set_xscale('log')
    axs[0].set_xlim(20, 20000)
    axs[0].set_ylim(-0.05, 1.05)
    axs[0].set_title('Magnitude-Squared Coherence $C_{LR}(f)$')
    axs[0].set_xlabel('Frequency (Hz)')
    axs[0].set_ylabel('Coherence')
    axs[0].grid(True, which='both', alpha=0.3)
    
    # 2. Spectral Imbalance D(f)
    axs[1].plot(freqs, spectral_imbalance_db, color='darkorange', lw=1.2)
    axs[1].axhline(0, color='gray', linestyle='--', alpha=0.7)
    axs[1].axhline(delta_lr, color='crimson', linestyle=':', label=f'Broadband $\\Delta_{{LR}}$ ({delta_lr:.2f} dB)')
    axs[1].set_xscale('log')
    axs[1].set_xlim(20, 20000)
    axs[1].set_ylim(-10, 10)
    axs[1].set_title('Spectral Channel Imbalance $D(f) = 10\\log_{10}(P_{LL}(f)/P_{RR}(f))$')
    axs[1].set_xlabel('Frequency (Hz)')
    axs[1].set_ylabel('Imbalance (dB)')
    axs[1].legend()
    axs[1].grid(True, which='both', alpha=0.3)
    
    # 3. Inter-channel Delay Across Windows
    axs[2].plot(t_vals / 60.0, k_vals, 'o-', color='forestgreen', label='Measured peak lag')
    axs[2].plot(t_vals / 60.0, intercept + slope * t_vals, '--', color='purple', label=f'Drift fit ({slope*1000:.3f} ms/ks)')
    axs[2].set_title('Inter-Channel Alignment & Drift Across Episode')
    axs[2].set_xlabel('Timeline (minutes)')
    axs[2].set_ylabel('Lag $k$ (samples)')
    axs[2].legend()
    axs[2].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plot_path = os.path.join(output_dir, "stereo_forensics_plot.png")
    plt.savefig(plot_path, dpi=150)
    plt.close()
    print(f"Diagnostic plot saved to {plot_path}")

if __name__ == '__main__':
    analyze_audio("/home/ubuntu/hatim/Hatim_EP_01.flac", "/home/ubuntu/hatim/output")
