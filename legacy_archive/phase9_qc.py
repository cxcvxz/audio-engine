import subprocess
import json
import os
import soundfile as sf
import numpy as np

def run_qc():
    oaa_bin = "/home/ubuntu/hatim/tools/bin/oaa"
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
    
    qc_results = {}
    
    for name, path in mixes:
        print(f"Running Open Audio Analyzer on {name}...")
        cmd = [oaa_bin, "--format", "json", path]
        res = subprocess.check_output(cmd).decode('utf-8')
        data = json.loads(res)
        m = data["measurements"]
        
        # Calculate RMS channel balance delta_LR
        info = sf.info(path)
        sr = info.samplerate
        
        # Quick sample check of RMS
        with sf.SoundFile(path) as f:
            chunk = f.read(int(100 * sr), dtype='float32') # first 100s
            l_rms = 20 * np.log10(np.sqrt(np.mean(chunk[:,0]**2)) + 1e-9)
            r_rms = 20 * np.log10(np.sqrt(np.mean(chunk[:,1]**2)) + 1e-9)
            delta_sample = float(l_rms - r_rms)
            
        qc_results[name] = {
            "lufs_i": round(m["lufs_i"], 2),
            "lra": round(m["lra"], 2),
            "true_peak_max_dBTP": round(m["true_peak_max"], 2),
            "sample_peak_max_dBFS": round(m["sample_peak_max"], 2),
            "correlation_mean": round(m["correlation_mean"], 3),
            "correlation_range": [round(m["correlation_min"], 3), round(m["correlation_max"], 3)],
            "channel_peak_max": [round(m["channel_peak_max"][0], 2), round(m["channel_peak_max"][1], 2)],
            "first_100s_delta_LR_dB": round(delta_sample, 2),
            "clipping_detected": bool(m["true_peak_max"] > -0.1),
            "duration_seconds": round(data["source"]["duration_seconds"], 2)
        }
        
    with open(os.path.join(qc_dir, "qc_metrics.json"), "w") as f:
        json.dump(qc_results, f, indent=2)
    print("QC Metrics written to qc/qc_metrics.json")
    
    # Generate HTML Comparison Report
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Hatim Episode 01 — Restoration Quality Control & Listening Comparison</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 2rem; line-height: 1.6; }}
  h1, h2, h3 {{ color: #38bdf8; }}
  .card {{ background: #1e293b; border-radius: 8px; padding: 1.5rem; margin-bottom: 2rem; border: 1px solid #334155; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 1rem; }}
  th, td {{ padding: 0.75rem 1rem; text-align: left; border-bottom: 1px solid #334155; }}
  th {{ background: #0f172a; color: #94a3b8; font-weight: 600; }}
  tr:hover {{ background: #283548; }}
  .badge {{ display: inline-block; padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.8rem; font-weight: 600; }}
  .badge-pass {{ background: #065f46; color: #34d399; }}
  .badge-warn {{ background: #854d0e; color: #facc15; }}
  .player-row {{ margin: 1rem 0; padding: 1rem; background: #0f172a; border-radius: 6px; }}
  audio {{ width: 100%; margin-top: 0.5rem; }}
</style>
</head>
<body>

<h1>Hatim Episode 01 — Smart Multitrack Audio Restoration</h1>
<p><strong>QC & Listening Comparison Suite</strong> | Measured with Open Audio Analyzer v0.11.0</p>

<div class="card">
  <h2>1. Independent Quality Control Summary (OAA Measurements)</h2>
  <table>
    <thead>
      <tr>
        <th>Candidate Mix</th>
        <th>Integrated LUFS</th>
        <th>LRA (LU)</th>
        <th>True Peak Max</th>
        <th>Sample Peak Max</th>
        <th>Mean Correlation</th>
        <th>Clipping</th>
      </tr>
    </thead>
    <tbody>
"""
    for name, q in qc_results.items():
        clip_badge = '<span class="badge badge-pass">NO CLIPPING</span>' if not q["clipping_detected"] else '<span class="badge badge-warn">CLIPPED</span>'
        html_content += f"""      <tr>
        <td><strong>{name}</strong></td>
        <td>{q['lufs_i']} LUFS</td>
        <td>{q['lra']} LU</td>
        <td>{q['true_peak_max_dBTP']} dBTP</td>
        <td>{q['sample_peak_max_dBFS']} dBFS</td>
        <td>{q['correlation_mean']}</td>
        <td>{clip_badge}</td>
      </tr>\n"""

    html_content += """    </tbody>
  </table>
</div>

<div class="card">
  <h2>2. Synchronized Listening Comparisons</h2>
  <p>The previews below feature 20-second synchronized excerpts comparing the <strong>Original vs Restored Candidates</strong> (5s Original &rarr; 5s Mix 01 &rarr; 5s Mix 02 &rarr; 5s Mix 03):</p>
  
  <div class="player-row">
    <h3>Scene A: Dialogue Scene (t = 160s &ndash; 180s)</h3>
    <p><em>Demonstrates speech clarity, vocal presence restoration, and elimination of one-sided ear fatigue.</em></p>
    <audio controls src="../previews/dialogue_comparison.wav"></audio>
  </div>

  <div class="player-row">
    <h3>Scene B: Action & Effects (t = 360s &ndash; 380s)</h3>
    <p><em>Preserves dynamic swords, foley impacts, and wide action staging without transient crushing.</em></p>
    <audio controls src="../previews/action_comparison.wav"></audio>
  </div>

  <div class="player-row">
    <h3>Scene C: Orchestral Music Passage (t = 530s &ndash; 550s)</h3>
    <p><em>Restores rich low-end bass support while keeping decorrelated stereo synth/strings open.</em></p>
    <audio controls src="../previews/music_comparison.wav"></audio>
  </div>

  <div class="player-row">
    <h3>Scene D: Transition into Silence / Dropout Seam (t = 45s &ndash; 65s)</h3>
    <p><em>Verifies natural crossfading and absence of audible clicking or sudden ambient leaps during infill.</em></p>
    <audio controls src="../previews/transition_comparison.wav"></audio>
  </div>
</div>

<div class="card">
  <h2>3. Mix Approaches & Engineering Philosophy</h2>
  <ul>
    <li><strong>MIX 01 (Conservative):</strong> Subsonic cleanup below 35 Hz + smooth infill only during deep silent voids. Maximum archival preservation.</li>
    <li><strong>MIX 02 (Dialogue Focused):</strong> Upper-frequency consonant clarity from Left coupled with vocal fundamental body from Right into an anchored center vocal core.</li>
    <li><strong>MIX 03 (Intelligent Multitrack Remix):</strong> Full multitrack bus reconstruction: Center Dialogue, Panned Stereo Music, Crisp Effects, and Controlled Ambience.</li>
    <li><strong>MIX 04 (Adaptive Fusion):</strong> Continuous dynamic SNR-weighted time-frequency blend.</li>
    <li><strong>MIX 05 (Mono Broadcast Edition):</strong> Summed coherent presentation optimized for single-speaker TV and mobile streaming with zero comb filtering.</li>
  </ul>
</div>

</body>
</html>
"""
    with open(os.path.join(qc_dir, "restoration_comparison.html"), "w") as f:
        f.write(html_content)
    print("restoration_comparison.html successfully generated.")

if __name__ == '__main__':
    run_qc()
