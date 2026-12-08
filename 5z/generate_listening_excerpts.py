#!/usr/bin/env python3
"""
Generate curated diagnostic listening excerpts for forensic audio investigation.
Extracts 6 diagnostically critical sections and renders:
  1. Original stereo (_orig_stereo.wav)
  2. Left centered (_left_centered.wav)
  3. Right centered (_right_centered.wav)
  4. Mono sum L+R normalized (_mono_sum.wav)
  5. Difference L-R / side (_diff_side.wav)
"""

import os
import subprocess
import soundfile as sf
import numpy as np

SRC_AAC = "/home/ubuntu/hatim/Hatim EP 01.aac"
OUT_DIR = "/home/ubuntu/hatim/5z/listening_excerpts"

EXCERPTS = [
    {
        "id": "01_intro_dual_mono",
        "start": "00:00:02",
        "duration": "15",
        "desc": "Title logo / theme intro - True dual mono baseline (rho approx 1.0)"
    },
    {
        "id": "02_left_active_right_quiet",
        "start": "00:01:25",
        "duration": "18",
        "desc": "Prologue dialogue - Left channel active (-28 dBFS), Right severely attenuated/inactive (-46 dBFS)"
    },
    {
        "id": "03_transition_dropout_onset",
        "start": "00:06:50",
        "duration": "20",
        "desc": "Scene change & Left channel progressive collapse into noise/dropout floor"
    },
    {
        "id": "04_balanced_both_active",
        "start": "00:11:45",
        "duration": "20",
        "desc": "Action / dialogue sequence where both channels are active with low inter-channel correlation"
    },
    {
        "id": "05_left_dead_speech_on_right",
        "start": "00:22:50",
        "duration": "20",
        "desc": "Dramatic dialogue sequence - Left channel completely DEAD (< -85 dBFS), dialogue crisp on Right"
    },
    {
        "id": "06_climax_right_dominant",
        "start": "00:36:20",
        "duration": "20",
        "desc": "Climax battle / soundtrack - Left channel dead, Right carrying full dialogue + orchestral score"
    }
]

def render_excerpts():
    os.makedirs(OUT_DIR, exist_ok=True)
    for exc in EXCERPTS:
        prefix = f"{OUT_DIR}/{exc['id']}"
        raw_stereo = f"{prefix}_orig_stereo.wav"
        
        # 1. Extract raw stereo WAV (lossless PCM 16-bit 44.1k)
        cmd_extract = [
            "ffmpeg", "-y", "-ss", exc["start"], "-t", exc["duration"],
            "-i", SRC_AAC, "-c:a", "pcm_s16le", raw_stereo
        ]
        subprocess.run(cmd_extract, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        
        # Load audio data
        data, sr = sf.read(raw_stereo) # shape (N, 2)
        L = data[:, 0]
        R = data[:, 1]
        
        # 2. Left centered (dual mono: L on both channels)
        L_dual = np.column_stack([L, L])
        sf.write(f"{prefix}_left_centered.wav", L_dual, sr, subtype="PCM_16")
        
        # 3. Right centered (dual mono: R on both channels)
        R_dual = np.column_stack([R, R])
        sf.write(f"{prefix}_right_centered.wav", R_dual, sr, subtype="PCM_16")
        
        # 4. Mono sum (L + R) * 0.5
        sum_mono = (L + R) * 0.5
        sum_dual = np.column_stack([sum_mono, sum_mono])
        sf.write(f"{prefix}_mono_sum.wav", sum_dual, sr, subtype="PCM_16")
        
        # 5. Difference Side (L - R) * 0.5
        diff_side = (L - R) * 0.5
        diff_dual = np.column_stack([diff_side, diff_side])
        sf.write(f"{prefix}_diff_side.wav", diff_dual, sr, subtype="PCM_16")
        
        print(f"Rendered package for: {exc['id']}")

if __name__ == "__main__":
    render_excerpts()
    print("All listening excerpts successfully created.")
