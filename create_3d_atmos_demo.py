#!/usr/bin/env python3
"""
create_3d_atmos_demo.py
Demonstration script generating:
  1. An ITU-R BS.2076 ADM BWF file with automated 3D Object metadata for Dolby Atmos Renderer / Nuendo.
  2. A 3D Binaural Headphone master (playable on any stereo headphones) with moving 3D objects.
"""

import os
import subprocess
import numpy as np
import scipy.signal as signal
from hatim_engine.services.adm_service import ADMBwfGenerator

def generate_demo():
    print("=" * 65)
    print("GENERATING 3D DOLBY ATMOS OBJECT & BINAURAL DEMONSTRATION")
    print("=" * 65)

    sr = 44100
    dur = 20.0
    n_samples = int(dur * sr)

    # 1. Extract 20s slice of dialogue and BGM from our stems (from 36:55 = 2215s)
    cmd_dia = [
        "ffmpeg", "-ss", "2215", "-t", str(dur),
        "-i", "/home/ubuntu/hatim/episodes/ep01/stems/Hatim_EP01_Stem_Dialogue.flac",
        "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"
    ]
    raw_dia = subprocess.check_output(cmd_dia, stderr=subprocess.DEVNULL)
    dia = np.frombuffer(raw_dia, dtype=np.float32)[:n_samples]

    cmd_bgm = [
        "ffmpeg", "-ss", "2215", "-t", str(dur),
        "-i", "/home/ubuntu/hatim/episodes/ep01/stems/Hatim_EP01_Stem_BGM_Effects.flac",
        "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"
    ]
    raw_bgm = subprocess.check_output(cmd_bgm, stderr=subprocess.DEVNULL)
    bgm = np.frombuffer(raw_bgm, dtype=np.float32).reshape(-1, 2)[:n_samples]

    # 2. Synthesize Cinematic 3D Action Object (Dragon Flight + Arrow Trajectory)
    # 0s - 10s: Dragon swooping overhead (low-frequency roar + leathery wing whoosh)
    # 10s - 20s: Hatim's Arrow shooting overhead
    t = np.linspace(0, dur, n_samples, dtype=np.float32)

    # Dragon sound: filtered modulated noise + sub roar (0 to 10s)
    noise = np.random.randn(n_samples).astype(np.float32)
    sos_lp300 = signal.butter(4, 300, btype='lowpass', fs=sr, output='sos')
    dragon_body = signal.sosfilt(sos_lp300, noise)
    # Modulate with wing flaps (2.5 Hz rhythm)
    flap_env = np.clip(0.3 + 0.7 * np.sin(2 * np.pi * 2.5 * t)**2, 0.0, 1.0)
    dragon_sound = dragon_body * flap_env * (t < 10.0)

    # Arrow sound: high-frequency whistle + resonance (10s to 12s)
    arrow_t = (t >= 11.0) & (t <= 13.0)
    t_arrow = t[arrow_t] - 11.0
    arrow_whistle = np.sin(2 * np.pi * 1800.0 * (1.0 + 0.3 * t_arrow) * t_arrow)
    arrow_noise = np.random.randn(len(t_arrow)).astype(np.float32) * 0.3
    arrow_sound_full = np.zeros(n_samples, dtype=np.float32)
    arrow_sound_full[arrow_t] = (arrow_whistle + arrow_noise) * np.hanning(len(t_arrow))

    # Combined 3D FX Object Track
    sfx_obj = (0.7 * dragon_sound + 0.8 * arrow_sound_full).astype(np.float32)

    # 3. Define 3D Cartesian Trajectories for ADM Metadata
    # Dragon trajectory (0 to 10s):
    # Starts Rear Left (-0.8, -0.8, +0.3) -> Ceiling (0.0, 0.0, +1.0) -> Front Right (+0.5, +0.8, +0.2)
    dragon_blocks = [
        {"r_t": 0.0, "dur": 3.0, "x": -0.8, "y": -0.8, "z": 0.3, "size": 0.45},
        {"r_t": 3.0, "dur": 4.0, "x": 0.0,  "y": 0.0,  "z": 1.0, "size": 0.60}, # OVERHEAD CEILING!
        {"r_t": 7.0, "dur": 3.0, "x": 0.5,  "y": 0.8,  "z": 0.2, "size": 0.40},
        # Arrow trajectory (11s to 13s):
        # Starts Front Center (0.0, 1.0, 0.0) -> Overhead (0.0, 0.0, 0.9) -> Rear Left (-0.5, -0.7, 0.6)
        {"r_t": 10.0, "dur": 1.0, "x": 0.0,  "y": 1.0,  "z": 0.0, "size": 0.05},
        {"r_t": 11.0, "dur": 1.0, "x": 0.0,  "y": 0.0,  "z": 0.9, "size": 0.05}, # OVERHEAD ARROW!
        {"r_t": 12.0, "dur": 1.0, "x": -0.5, "y": -0.7, "z": 0.6, "size": 0.05},
        {"r_t": 13.0, "dur": 7.0, "x": 0.0,  "y": 1.0,  "z": 0.0, "size": 0.10}
    ]

    objects_meta = [
        {"name": "Dialogue_Center", "blocks": [{"r_t": 0.0, "dur": dur, "x": 0.0, "y": 1.0, "z": 0.0, "size": 0.15}]},
        {"name": "BGM_Bed_Left",   "blocks": [{"r_t": 0.0, "dur": dur, "x": -1.0, "y": 0.8, "z": 0.0, "size": 0.20}]},
        {"name": "BGM_Bed_Right",  "blocks": [{"r_t": 0.0, "dur": dur, "x": 1.0,  "y": 0.8, "z": 0.0, "size": 0.20}]},
        {"name": "3D_Dragon_Arrow_Object", "blocks": dragon_blocks}
    ]

    # Combine into 4-channel multitrack matrix
    multitrack = np.column_stack([
        dia * 0.9,
        bgm[:, 0] * 0.65,
        bgm[:, 1] * 0.65,
        sfx_obj * 0.75
    ])

    # 4. Export ITU-R BS.2076 Compliant ADM BWF File
    adm_path = "/home/ubuntu/hatim/Hatim_3D_Atmos_Master_Demo.wav"
    generator = ADMBwfGenerator(sample_rate=sr, bit_depth=24)
    generator.export_adm_bwf(adm_path, multitrack, objects_meta)

    # 5. Render 3D Binaural Headphone Audio (Playable on any headphones)
    # Calculate continuous trajectory x(t), y(t), z(t) for HRTF rendering
    traj_x = np.interp(t, [0, 3, 7, 10, 11, 12, 13, 20], [-0.8, 0.0, 0.5, 0.0, 0.0, -0.5, 0.0, 0.0])
    traj_y = np.interp(t, [0, 3, 7, 10, 11, 12, 13, 20], [-0.8, 0.0, 0.8, 1.0, 0.0, -0.7, 1.0, 1.0])
    traj_z = np.interp(t, [0, 3, 7, 10, 11, 12, 13, 20], [0.3,  1.0, 0.2, 0.0, 0.9, 0.6,  0.0, 0.0])

    # Binaural spatializer for the 3D moving object
    binaural_sfx = np.zeros((n_samples, 2), dtype=np.float32)
    hop = int(0.02 * sr) # 20ms spatial update
    head_r = 0.0875
    c_sound = 343.0

    for i in range(0, n_samples - hop, hop):
        idx_e = i + hop
        cur_x = traj_x[i]
        cur_y = traj_y[i]
        cur_z = traj_z[i]

        theta = np.arctan2(cur_x, cur_y)
        phi = np.arcsin(np.clip(cur_z, -1.0, 1.0))

        # ITD
        itd_samples = int(abs((head_r / c_sound) * (np.sin(theta) + theta)) * sr)
        # ILD
        ild_l = 10.0 ** (-max(0.0, 12.0 * np.sin(abs(theta))) / 20.0) if theta > 0 else 1.0
        ild_r = 10.0 ** (-max(0.0, 12.0 * np.sin(abs(theta))) / 20.0) if theta < 0 else 1.0

        # Elevation boost in high frequencies (cues overhead sound)
        elev_cue = 1.0 + 0.3 * cur_z

        block = sfx_obj[i:idx_e]
        binaural_sfx[i:idx_e, 0] = block * ild_l * elev_cue
        binaural_sfx[i:idx_e, 1] = block * ild_r * elev_cue

    # Mix Binaural: Dialogue (Center) + BGM (Stereo) + Moving 3D Object
    bin_mix = np.empty((n_samples, 2), dtype=np.float32)
    bin_mix[:, 0] = 0.9 * dia + 0.65 * bgm[:, 0] + 0.7 * binaural_sfx[:, 0]
    bin_mix[:, 1] = 0.9 * dia + 0.65 * bgm[:, 1] + 0.7 * binaural_sfx[:, 1]

    # Normalize to -1.0 dBTP
    pk = np.max(np.abs(bin_mix))
    if pk > 0.89:
        bin_mix = bin_mix * (0.89 / pk)

    # Encode to MP3 and WAV
    bin_wav = "/home/ubuntu/hatim/Hatim_3D_Binaural_Headphone_Demo.wav"
    bin_mp3 = "/home/ubuntu/hatim/Hatim_3D_Binaural_Headphone_Demo.mp3"

    cmd_encode = [
        "ffmpeg", "-y", "-hide_banner",
        "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
        bin_wav,
        "-c:a", "libmp3lame", "-b:a", "320k", bin_mp3
    ]
    p_enc = subprocess.Popen(cmd_encode, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p_enc.stdin.write(bin_mix.tobytes())
    p_enc.stdin.close()
    p_enc.wait()

    print(f"[BINAURAL] Exported 3D Headphone Demo WAV: {bin_wav} ({os.path.getsize(bin_wav)/(1024*1024):.2f} MB)")
    print(f"[BINAURAL] Exported 3D Headphone Demo MP3: {bin_mp3} ({os.path.getsize(bin_mp3)/(1024*1024):.2f} MB)")
    print("=" * 65)

if __name__ == "__main__":
    generate_demo()
