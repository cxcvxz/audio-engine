import soundfile as sf
import numpy as np
import json
import csv
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def build_timeline():
    flac_path = "/home/ubuntu/hatim/Hatim_EP_01.flac"
    output_dir = "/home/ubuntu/hatim/output"
    os.makedirs(output_dir, exist_ok=True)
    
    info = sf.info(flac_path)
    sr = info.samplerate
    total_frames = info.frames
    duration_s = info.duration
    
    # Timeline parameters
    win_sec = 0.100  # 100 ms
    hop_sec = 0.050  # 50 ms
    win_frames = int(win_sec * sr) # 4410 frames
    hop_frames = int(hop_sec * sr) # 2205 frames
    
    silence_threshold_db = -50.0
    hysteresis_db = 3.0 # upper threshold -47.0 dBFS
    min_dropout_duration_sec = 0.200 # 200 ms
    
    print(f"Analyzing {duration_s:.2f}s audio with 100ms window, 50ms hop...")
    
    # Streaming read in chunks to avoid blowing memory
    # A block of 100 seconds
    block_sec = 100.0
    block_frames = int(block_sec * sr)
    
    timeline_records = []
    
    cur_frame = 0
    with sf.SoundFile(flac_path) as f:
        # Read with overlap buffer
        overlap_frames = win_frames - hop_frames
        prev_buffer = np.zeros((0, 2), dtype='float32')
        
        while cur_frame < total_frames:
            read_len = min(block_frames, total_frames - cur_frame)
            chunk = f.read(read_len, dtype='float32')
            if len(chunk) == 0:
                break
                
            combined = np.vstack([prev_buffer, chunk]) if len(prev_buffer) > 0 else chunk
            combined_len = len(combined)
            
            # Process hops in this combined buffer
            # We can process up to combined_len - win_frames
            pos = 0
            while pos + win_frames <= combined_len:
                w = combined[pos : pos + win_frames]
                t_mid = (cur_frame - len(prev_buffer) + pos + win_frames / 2.0) / sr
                
                L = w[:, 0]
                R = w[:, 1]
                
                rms_L = np.sqrt(np.mean(L**2))
                rms_R = np.sqrt(np.mean(R**2))
                peak_L = np.max(np.abs(L))
                peak_R = np.max(np.abs(R))
                
                rms_L_db = float(20.0 * np.log10(rms_L + 1e-9))
                rms_R_db = float(20.0 * np.log10(rms_R + 1e-9))
                peak_L_db = float(20.0 * np.log10(peak_L + 1e-9))
                peak_R_db = float(20.0 * np.log10(peak_R + 1e-9))
                
                # Active classification with hysteresis
                # If was active, threshold is silence_threshold_db (-50)
                # If was inactive, threshold is silence_threshold_db + hysteresis_db (-47)
                # For baseline frame-level classification, let's use -50 dBFS
                act_L = rms_L_db > silence_threshold_db
                act_R = rms_R_db > silence_threshold_db
                
                if act_L and act_R:
                    cls = "both_active"
                elif act_L and not act_R:
                    cls = "left_only"
                elif act_R and not act_L:
                    cls = "right_only"
                else:
                    cls = "both_inactive"
                    
                # Store every 2nd hop in detailed records or aggregate to keep json size reasonable
                timeline_records.append({
                    "t": round(t_mid, 3),
                    "rms_L": round(rms_L_db, 2),
                    "rms_R": round(rms_R_db, 2),
                    "peak_L": round(peak_L_db, 2),
                    "peak_R": round(peak_R_db, 2),
                    "cls": cls
                })
                
                pos += hop_frames
                
            cur_frame += read_len
            prev_buffer = combined[pos:]

    print(f"Total window frames processed: {len(timeline_records)}")
    
    # Interval condensation: merge contiguous segments
    intervals = []
    current_int = None
    
    for rec in timeline_records:
        c = rec["cls"]
        t = rec["t"]
        if current_int is None:
            current_int = {
                "class": c,
                "start": t,
                "end": t,
                "duration": round(hop_sec, 3),
                "rms_L_mean": [rec["rms_L"]],
                "rms_R_mean": [rec["rms_R"]]
            }
        elif current_int["class"] == c:
            current_int["end"] = t
            current_int["duration"] = round(t - current_int["start"] + hop_sec, 3)
            current_int["rms_L_mean"].append(rec["rms_L"])
            current_int["rms_R_mean"].append(rec["rms_R"])
        else:
            # finalize current_int
            current_int["rms_L_mean"] = round(float(np.mean(current_int["rms_L_mean"])), 2)
            current_int["rms_R_mean"] = round(float(np.mean(current_int["rms_R_mean"])), 2)
            current_int["confidence"] = 0.95 if current_int["duration"] >= min_dropout_duration_sec else 0.70
            intervals.append(current_int)
            current_int = {
                "class": c,
                "start": t,
                "end": t,
                "duration": round(hop_sec, 3),
                "rms_L_mean": [rec["rms_L"]],
                "rms_R_mean": [rec["rms_R"]]
            }
            
    if current_int is not None:
        current_int["rms_L_mean"] = round(float(np.mean(current_int["rms_L_mean"])), 2)
        current_int["rms_R_mean"] = round(float(np.mean(current_int["rms_R_mean"])), 2)
        current_int["confidence"] = 0.95 if current_int["duration"] >= min_dropout_duration_sec else 0.70
        intervals.append(current_int)
        
    # Write CSV
    csv_path = os.path.join(output_dir, "channel_activity_intervals.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["interval_index", "class", "start_sec", "end_sec", "duration_sec", "rms_L_mean_dBFS", "rms_R_mean_dBFS", "confidence"])
        for idx, it in enumerate(intervals):
            writer.writerow([idx + 1, it["class"], it["start"], it["end"], it["duration"], it["rms_L_mean"], it["rms_R_mean"], it["confidence"]])
    print(f"Intervals CSV written to {csv_path} with {len(intervals)} intervals.")

    # Write summary timeline json
    # Aggregate durations
    total_dur_by_class = {"both_active": 0.0, "left_only": 0.0, "right_only": 0.0, "both_inactive": 0.0}
    for it in intervals:
        total_dur_by_class[it["class"]] += it["duration"]
        
    total_time = sum(total_dur_by_class.values())
    summary = {
        "analysis_window_ms": 100,
        "hop_duration_ms": 50,
        "silence_threshold_dBFS": silence_threshold_db,
        "min_dropout_duration_ms": 200,
        "total_duration_seconds": round(duration_s, 2),
        "total_intervals": len(intervals),
        "class_durations_seconds": {k: round(v, 2) for k, v in total_dur_by_class.items()},
        "class_percentages": {k: round(100.0 * v / total_time, 2) for k, v in total_dur_by_class.items()},
        "intervals_summary": intervals[:50] # sample first 50 in json
    }
    with open(os.path.join(output_dir, "channel_activity_timeline.json"), "w") as f:
        json.dump(summary, f, indent=2)

    # Plot timeline
    times = [rec["t"] / 60.0 for rec in timeline_records[::10]]
    rms_L = [rec["rms_L"] for rec in timeline_records[::10]]
    rms_R = [rec["rms_R"] for rec in timeline_records[::10]]
    
    plt.figure(figsize=(15, 6))
    plt.plot(times, rms_L, color='royalblue', lw=0.7, alpha=0.8, label='Left Channel RMS (dBFS)')
    plt.plot(times, rms_R, color='darkorange', lw=0.7, alpha=0.8, label='Right Channel RMS (dBFS)')
    plt.axhline(-50, color='red', linestyle='--', lw=1.0, label='Silence / Dropout Threshold (-50 dBFS)')
    plt.title('High-Resolution Channel Activity Timeline (100ms window / 50ms hop)')
    plt.xlabel('Time (minutes)')
    plt.ylabel('Level (dBFS)')
    plt.ylim(-75, -5)
    plt.xlim(0, duration_s / 60.0)
    plt.legend(loc='lower right')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "channel_activity_plot.png"), dpi=150)
    plt.close()
    print("channel_activity_plot.png written.")

if __name__ == '__main__':
    build_timeline()
