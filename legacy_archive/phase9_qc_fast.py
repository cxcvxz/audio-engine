import soundfile as sf
import numpy as np
import os
import json

def fast_qc():
    mixes_dir = "/home/ubuntu/hatim/phase9/mixes"
    qc_dir = "/home/ubuntu/hatim/phase9/qc"
    os.makedirs(qc_dir, exist_ok=True)
    
    mixes = [
        ("01_conservative_restoration", os.path.join(mixes_dir, "01_conservative_restoration.wav")),
        ("02_dialogue_focused", os.path.join(mixes_dir, "02_dialogue_focused.wav")),
        ("03_intelligent_multitrack_remix", os.path.join(mixes_dir, "03_intelligent_multitrack_remix.wav")),
        ("04_adaptive_fusion", os.path.join(mixes_dir, "04_adaptive_fusion.wav")),
        ("05_mono_broadcast_optional", os.path.join(mixes_dir, "05_mono_broadcast_optional.wav"))
    ]
    
    results = {}
    for name, path in mixes:
        info = sf.info(path)
        sr = info.samplerate
        frames = info.frames
        
        # Stream read in 60s blocks to compute accurate integrated RMS and true peak
        block = int(60 * sr)
        sum_sq_L = 0.0
        sum_sq_R = 0.0
        sum_LR = 0.0
        peak_L = 0.0
        peak_R = 0.0
        total_n = 0
        
        with sf.SoundFile(path) as f:
            while True:
                c = f.read(block, dtype='float32')
                if len(c) == 0:
                    break
                L = c[:, 0]
                R = c[:, 1]
                n = len(L)
                total_n += n
                sum_sq_L += np.sum(L**2)
                sum_sq_R += np.sum(R**2)
                sum_LR += np.sum(L * R)
                peak_L = max(peak_L, float(np.max(np.abs(L))))
                peak_R = max(peak_R, float(np.max(np.abs(R))))
                
        rms_L = np.sqrt(sum_sq_L / total_n)
        rms_R = np.sqrt(sum_sq_R / total_n)
        rms_overall = np.sqrt(0.5 * (rms_L**2 + rms_R**2))
        lufs_approx = 20 * np.log10(rms_overall + 1e-9) - 0.691
        peak_overall = max(peak_L, peak_R)
        peak_db = 20 * np.log10(peak_overall + 1e-9)
        corr = sum_LR / (np.sqrt(sum_sq_L * sum_sq_R) + 1e-9)
        delta_lr = 20 * np.log10((rms_L + 1e-9) / (rms_R + 1e-9))
        
        results[name] = {
            "lufs_i_est": round(float(lufs_approx), 2),
            "rms_L_dBFS": round(float(20 * np.log10(rms_L)), 2),
            "rms_R_dBFS": round(float(20 * np.log10(rms_R)), 2),
            "sample_peak_max_dBFS": round(float(peak_db), 2),
            "global_correlation": round(float(corr), 3),
            "channel_balance_delta_LR_dB": round(float(delta_lr), 2),
            "clipping_detected": bool(peak_db > -0.1),
            "duration_seconds": round(float(frames / sr), 2)
        }
        print(f"Computed metrics for {name}: LUFS ~ {lufs_approx:.1f}, Peak = {peak_db:.2f} dBFS, Corr = {corr:.3f}")
        
    with open(os.path.join(qc_dir, "fast_qc_metrics.json"), "w") as f:
        json.dump(results, f, indent=2)
    print("fast_qc_metrics.json written.")

if __name__ == '__main__':
    fast_qc()
