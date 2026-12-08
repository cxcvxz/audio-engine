import soundfile as sf
import numpy as np
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def timeline_scan():
    sr = 44100
    win_sec = 2.0
    win_frames = int(win_sec * sr)
    step_sec = 1.0
    step_frames = int(step_sec * sr)
    
    times = []
    rms_L_list = []
    rms_R_list = []
    delta_list = []
    corr_list = []

    print("Scanning entire episode in 2-second windows...")
    with sf.SoundFile('/home/ubuntu/hatim/Hatim_EP_01.flac') as f:
        total_frames = f.frames
        cur = 0
        while cur + win_frames <= total_frames:
            f.seek(cur)
            chunk = f.read(win_frames, dtype='float32')
            L = chunk[:, 0]
            R = chunk[:, 1]
            t = cur / sr
            
            l2 = np.mean(L**2)
            r2 = np.mean(R**2)
            rms_l = np.sqrt(l2)
            rms_r = np.sqrt(r2)
            
            rms_L_db = 20 * np.log10(rms_l + 1e-9)
            rms_R_db = 20 * np.log10(rms_r + 1e-9)
            
            denom = np.sqrt(np.sum(L**2) * np.sum(R**2))
            c = np.sum(L * R) / denom if denom > 1e-9 else 0.0
            
            times.append(t)
            rms_L_list.append(rms_L_db)
            rms_R_list.append(rms_R_db)
            delta_list.append(rms_L_db - rms_R_db)
            corr_list.append(c)
            
            cur += step_frames

    times = np.array(times)
    rms_L_list = np.array(rms_L_list)
    rms_R_list = np.array(rms_R_list)
    delta_list = np.array(delta_list)
    corr_list = np.array(corr_list)

    # Classify segments
    # Active sound threshold: > -50 dBFS
    active_L = rms_L_list > -50
    active_R = rms_R_list > -50
    
    only_L = active_L & (~active_R)
    only_R = active_R & (~active_L)
    both_active = active_L & active_R
    silent = (~active_L) & (~active_R)
    
    print(f"Total duration scanned: {times[-1]:.1f} s")
    print(f"Only Left active: {np.sum(only_L) * step_sec:.1f} s ({100*np.mean(only_L):.1f}%)")
    print(f"Only Right active: {np.sum(only_R) * step_sec:.1f} s ({100*np.mean(only_R):.1f}%)")
    print(f"Both active: {np.sum(both_active) * step_sec:.1f} s ({100*np.mean(both_active):.1f}%)")
    print(f"Both silent: {np.sum(silent) * step_sec:.1f} s ({100*np.mean(silent):.1f}%)")
    
    if np.any(both_active):
        mean_corr_both = np.mean(corr_list[both_active])
        mean_delta_both = np.mean(delta_list[both_active])
        print(f"When both active: Mean Corr = {mean_corr_both:.4f}, Mean Delta LR = {mean_delta_both:.2f} dB")
    
    # Plot detailed timeline analysis
    plt.figure(figsize=(14, 8))
    
    plt.subplot(3, 1, 1)
    plt.plot(times / 60.0, rms_L_list, label='Left RMS (dBFS)', color='blue', alpha=0.7, lw=0.8)
    plt.plot(times / 60.0, rms_R_list, label='Right RMS (dBFS)', color='orange', alpha=0.7, lw=0.8)
    plt.axhline(-50, color='gray', linestyle=':', label='Activity Threshold (-50 dBFS)')
    plt.ylabel('Level (dBFS)')
    plt.title('Hatim EP 01 - Channel Activity & RMS Profiles')
    plt.legend(loc='lower right')
    plt.grid(True, alpha=0.3)
    
    plt.subplot(3, 1, 2)
    plt.plot(times / 60.0, delta_list, label=r'$\Delta_{LR} = RMS_L - RMS_R$ (dB)', color='purple', lw=0.8)
    plt.ylim(-40, 40)
    plt.ylabel('Level Difference (dB)')
    plt.axhline(0, color='gray', linestyle='--')
    plt.title('Inter-Channel Level Imbalance')
    plt.legend(loc='lower right')
    plt.grid(True, alpha=0.3)

    plt.subplot(3, 1, 3)
    plt.plot(times / 60.0, corr_list, label='Short-time Stereo Correlation', color='green', lw=0.8)
    plt.ylim(-1.05, 1.05)
    plt.ylabel('Correlation')
    plt.xlabel('Time (minutes)')
    plt.axhline(0, color='gray', linestyle='--')
    plt.title('Inter-Channel Correlation Timeline')
    plt.legend(loc='lower right')
    plt.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig('/home/ubuntu/hatim/output/timeline_forensics.png', dpi=150)
    plt.close()

    summary_stats = {
        "duration_seconds": float(times[-1]),
        "percent_left_only": float(100.0 * np.mean(only_L)),
        "percent_right_only": float(100.0 * np.mean(only_R)),
        "percent_both_active": float(100.0 * np.mean(both_active)),
        "percent_both_silent": float(100.0 * np.mean(silent)),
        "when_both_active": {
            "mean_correlation": float(np.mean(corr_list[both_active])) if np.any(both_active) else None,
            "std_correlation": float(np.std(corr_list[both_active])) if np.any(both_active) else None,
            "mean_delta_lr_dB": float(np.mean(delta_list[both_active])) if np.any(both_active) else None
        }
    }
    with open('/home/ubuntu/hatim/output/channel_activity_stats.json', 'w') as f:
        json.dump(summary_stats, f, indent=2)

if __name__ == '__main__':
    timeline_scan()
