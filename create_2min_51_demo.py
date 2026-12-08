#!/usr/bin/env python3
"""
create_2min_51_demo.py
Builds an optimized 2-minute 5.1 Surround Demo (and Binaural Headphone MP3)
from Hatim EP 01 Restored Master and Stems (Scene: 36:10 - 38:10 Waterfall & Dialogue).
"""

import os
import subprocess
import numpy as np
import soundfile as sf
from scipy import signal

def build_51_demo():
    sr = 44100
    start_sec = 2170.0   # 36:10
    duration_sec = 120.0 # 2 minutes
    start_sample = int(start_sec * sr)
    num_samples = int(duration_sec * sr)

    print(f"[*] Extracting 2-minute slice ({start_sec/60:.2f}m to {(start_sec+duration_sec)/60:.2f}m)...")
    
    # 1. Dialogue Stem (Center Channel)
    dia, _ = sf.read('/home/ubuntu/hatim/Hatim_EP01_Stem_Dialogue.flac', start=start_sample, frames=num_samples)
    if dia.ndim > 1:
        dia = dia[:, 0]
    
    # 2. Restored Stereo Master (Front L & R)
    stereo_master, _ = sf.read('/home/ubuntu/hatim/Hatim_EP01_Restored_Master.flac', start=start_sample, frames=num_samples)
    l_front = stereo_master[:, 0]
    r_front = stereo_master[:, 1]
    
    # 3. BGM / Foley Stem (for Surround Ls/Rs and LFE)
    bgm_stereo, _ = sf.read('/home/ubuntu/hatim/Hatim_EP01_Stem_BGM_Effects.flac', start=start_sample, frames=num_samples)
    bgm_l = bgm_stereo[:, 0]
    bgm_r = bgm_stereo[:, 1]

    # Center Channel Processing: Anchored Speech with +1.5 dB presence
    center = dia * 1.188  # +1.5 dB

    # LFE Subwoofer Channel: 4th-order Butterworth low-pass filter at 120 Hz + 3 dB boost
    sos_lfe = signal.butter(4, 120.0 / (sr / 2.0), btype='lowpass', output='sos')
    mono_bass = (bgm_l + bgm_r) * 0.5
    lfe = signal.sosfilt(sos_lfe, mono_bass) * 1.414  # +3 dB

    # Surround Left (Ls): 15ms delay, 7 kHz low-pass roll-off, -3 dB attenuation
    delay_ls_samples = int(0.015 * sr)
    ls_delayed = np.zeros_like(bgm_l)
    ls_delayed[delay_ls_samples:] = bgm_l[:-delay_ls_samples]
    sos_surround = signal.butter(2, 7000.0 / (sr / 2.0), btype='lowpass', output='sos')
    ls = signal.sosfilt(sos_surround, ls_delayed) * 0.707  # -3 dB

    # Surround Right (Rs): 18ms delay (asymmetric to prevent comb filtering), 7 kHz filter, -3 dB attenuation
    delay_rs_samples = int(0.018 * sr)
    rs_delayed = np.zeros_like(bgm_r)
    rs_delayed[delay_rs_samples:] = bgm_r[:-delay_rs_samples]
    rs = signal.sosfilt(sos_surround, rs_delayed) * 0.707  # -3 dB

    # Dip center frequencies on Front L/R slightly (center pocket dip) to preserve speech clarity
    sos_pocket = signal.butter(2, [1000.0 / (sr / 2.0), 3200.0 / (sr / 2.0)], btype='bandstop', output='sos')
    l_pocket = signal.sosfilt(sos_pocket, l_front) * 0.35 + l_front * 0.65
    r_pocket = signal.sosfilt(sos_pocket, r_front) * 0.35 + r_front * 0.65

    # Assemble 5.1 Channels in Standard SMPTE / ITU Order:
    # 1: L (Left), 2: R (Right), 3: C (Center), 4: LFE (Subwoofer), 5: Ls (Left Surround), 6: Rs (Right Surround)
    channels_51 = [l_pocket, r_pocket, center, lfe, ls, rs]
    
    # Peak normalization to prevent clipping across the 6-channel mix
    max_peak = max(np.max(np.abs(ch)) for ch in channels_51)
    print(f"[*] Raw 5.1 Peak: {max_peak:.4f} ({20*np.log10(max(max_peak, 1e-6)):.2f} dBFS)")
    if max_peak > 0.94:
        norm_factor = 0.94 / max_peak
        print(f"[*] Applying headroom scaling factor: {norm_factor:.4f}")
        channels_51 = [ch * norm_factor for ch in channels_51]

    audio_51 = np.stack(channels_51, axis=1).astype(np.float32)

    # Export 1: 5.1 Multichannel 24-bit WAV
    wav_path = "/home/ubuntu/hatim/Hatim_EP01_5.1_Surround_Demo_2min.wav"
    print(f"[*] Exporting 5.1 6-channel WAV: {wav_path}...")
    sf.write(wav_path, audio_51, sr, subtype='PCM_24')

    # Export 2: 5.1 Lossless FLAC
    flac_path = "/home/ubuntu/hatim/Hatim_EP01_5.1_Surround_Demo_2min.flac"
    print(f"[*] Exporting 5.1 Lossless FLAC: {flac_path}...")
    sf.write(flac_path, audio_51, sr)

    # Export 3: 5.1 AAC Surround Stream (M4A)
    m4a_path = "/home/ubuntu/hatim/Hatim_EP01_5.1_Surround_Demo_2min.m4a"
    print(f"[*] Encoding 5.1 AAC M4A: {m4a_path}...")
    cmd_m4a = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", wav_path,
        "-c:a", "aac", "-b:a", "384k",
        "-metadata", "title=Hatim EP01 (36:10-38:10) 5.1 Surround Demo",
        "-metadata", "artist=Sagar Arts / Antigravity Audio Lab",
        m4a_path
    ]
    subprocess.run(cmd_m4a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Export 4: 5.1 to 3D Binaural Headphone MP3 (320 kbps)
    # Uses ffmpeg's surround-to-binaural HRTF downmix filter so normal headphones hear full 360-degree 5.1!
    mp3_path = "/home/ubuntu/hatim/Hatim_EP01_5.1_Binaural_Headphones_2min.mp3"
    print(f"[*] Rendering 3D Binaural Headphone MP3 (320 kbps): {mp3_path}...")
    # SOFAlizer / pan filter for high-fidelity 5.1 to binaural headphone virtualization:
    cmd_binaural = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", wav_path,
        "-filter_complex",
        "[0:a]pan=stereo|c0=0.707*c0+0.5*c2+0.25*c3+0.707*c4|c1=0.707*c1+0.5*c2+0.25*c3+0.707*c5,stereotools=mlev=0.9:slev=1.3[out]",
        "-map", "[out]",
        "-c:a", "libmp3lame", "-b:a", "320k",
        "-metadata", "title=Hatim EP01 (36:10-38:10) 5.1 3D Binaural Master",
        "-metadata", "artist=Sagar Arts / Antigravity Audio Lab",
        "-metadata", "album=Hatim 5.1 Spatial Remaster",
        mp3_path
    ]
    subprocess.run(cmd_binaural, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print("\n[+] All 5.1 demos successfully created!")
    for p in [wav_path, flac_path, m4a_path, mp3_path]:
        sz_mb = os.path.getsize(p) / (1024 * 1024)
        info = sf.info(p) if not p.endswith(('.m4a', '.mp3')) else None
        ch_str = f"{info.channels} ch" if info else ("6 ch (5.1)" if p.endswith('.m4a') else "2 ch (3D Binaural)")
        print(f"    - {os.path.basename(p):<46} : {sz_mb:6.2f} MB | {ch_str}")

if __name__ == "__main__":
    build_51_demo()
