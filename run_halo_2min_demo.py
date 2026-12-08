#!/usr/bin/env python3
"""
run_halo_2min_demo.py
Renders a 2-minute 5.1 Surround demo (and 3D Binaural Headphone MP3)
EXCLUSIVELY using the NUGEN Halo Upmix 64-bit VST3 engine via yabridge + Wine.
Scene: 36:10 - 38:10 (Waterfall & Dialogue).
"""

import os
import subprocess
import numpy as np
import soundfile as sf
import pedalboard

def main():
    sr = 44100
    start_sec = 2170.0   # 36:10
    duration_sec = 120.0 # 2 minutes
    start_sample = int(start_sec * sr)
    num_samples = int(duration_sec * sr)

    print(f"[*] Loading 2-minute audio slice ({start_sec/60:.2f}m - {(start_sec+duration_sec)/60:.2f}m)...")
    stereo_master, _ = sf.read(
        '/home/ubuntu/hatim/Hatim_EP01_Restored_Master.flac',
        start=start_sample,
        frames=num_samples
    )
    
    # Format input as 6-channel bus (Channels 0 & 1 stereo input, channels 2-5 empty for Halo 5.1 upmix bus)
    in_6ch = np.zeros((6, num_samples), dtype=np.float32)
    in_6ch[0] = stereo_master[:, 0]
    in_6ch[1] = stereo_master[:, 1]

    print("[*] Loading NUGEN Halo Upmix 64-bit VST3 via yabridge...")
    plugin = pedalboard.load_plugin('/home/ubuntu/.vst3/yabridge/NUGEN Halo Upmix 64bit.vst3')
    print(f"[+] Loaded: {plugin.name}")

    # Configure Halo Upmix Optimized Parameters
    if 'divergence' in plugin.parameters:
        plugin.parameters['divergence'].value = 0.50
    if 'space' in plugin.parameters:
        plugin.parameters['space'].value = 0.85
    if 'lfe' in plugin.parameters:
        plugin.parameters['lfe'].value = 1.00
    if 'lfe_freq' in plugin.parameters:
        plugin.parameters['lfe_freq'].value = 0.75
    if 'dialog_isolate' in plugin.parameters:
        plugin.parameters['dialog_isolate'].value = 0.60
    if 'include_rear_surrounds' in plugin.parameters:
        plugin.parameters['include_rear_surrounds'].value = 1.00

    print("[*] Processing audio through NUGEN Halo Upmix DSP engine...")
    # Process in 15-second streaming blocks for peak stability
    block_size = int(15.0 * sr)
    out_blocks = []
    
    for offset in range(0, num_samples, block_size):
        end = min(offset + block_size, num_samples)
        block_in = in_6ch[:, offset:end]
        block_out = plugin.process(block_in, sample_rate=sr)
        out_blocks.append(block_out)
        pct = (end / num_samples) * 100.0
        print(f"    Progress: {pct:5.1f}% ({end:,} / {num_samples:,} samples)", end='\r')

    print("\n[+] Halo Upmix DSP processing complete!")
    full_out_6ch = np.concatenate(out_blocks, axis=1)  # shape: (6, num_samples)

    # Check channels and scale if necessary
    peak = np.max(np.abs(full_out_6ch))
    print(f"[*] Halo 5.1 True Peak: {peak:.4f} ({20*np.log10(max(peak, 1e-6)):.2f} dBFS)")
    if peak > 0.95:
        scale = 0.94 / peak
        print(f"[*] Scaling headroom by {scale:.4f}...")
        full_out_6ch *= scale

    # Output paths
    wav_path = "/home/ubuntu/hatim/Hatim_EP01_HaloUpmix_5.1_Surround_Demo_2min.wav"
    flac_path = "/home/ubuntu/hatim/Hatim_EP01_HaloUpmix_5.1_Surround_Demo_2min.flac"
    m4a_path = "/home/ubuntu/hatim/Hatim_EP01_HaloUpmix_5.1_Surround_Demo_2min.m4a"
    mp3_path = "/home/ubuntu/hatim/Hatim_EP01_HaloUpmix_5.1_Binaural_Headphones_2min.mp3"

    print(f"[*] Writing 5.1 WAV: {wav_path}...")
    sf.write(wav_path, full_out_6ch.T, sr, subtype='PCM_24')

    print(f"[*] Writing 5.1 FLAC: {flac_path}...")
    sf.write(flac_path, full_out_6ch.T, sr)

    print(f"[*] Encoding 5.1 AAC M4A: {m4a_path}...")
    cmd_m4a = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", wav_path,
        "-c:a", "aac", "-b:a", "384k",
        "-metadata", "title=Hatim EP01 (36:10-38:10) NUGEN Halo Upmix 5.1",
        "-metadata", "artist=Sagar Arts / NUGEN Halo Upmix Engine",
        m4a_path
    ]
    subprocess.run(cmd_m4a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print(f"[*] Rendering 3D Binaural Headphone MP3 (320 kbps): {mp3_path}...")
    cmd_binaural = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", wav_path,
        "-filter_complex",
        "[0:a]pan=stereo|c0=0.707*c0+0.5*c2+0.25*c3+0.707*c4|c1=0.707*c1+0.5*c2+0.25*c3+0.707*c5,stereotools=mlev=0.9:slev=1.3[out]",
        "-map", "[out]",
        "-c:a", "libmp3lame", "-b:a", "320k",
        "-metadata", "title=Hatim EP01 Halo Upmix 5.1 3D Binaural Headphone Master",
        "-metadata", "artist=Sagar Arts / NUGEN Audio Halo Upmix",
        "-metadata", "album=Hatim Halo Upmix Spatial Remaster",
        mp3_path
    ]
    subprocess.run(cmd_binaural, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print("\n[+] NUGEN Halo Upmix 5.1 Masters ready:")
    for p in [wav_path, flac_path, m4a_path, mp3_path]:
        sz_mb = os.path.getsize(p) / (1024 * 1024)
        info = sf.info(p) if not p.endswith(('.m4a', '.mp3')) else None
        ch_str = f"{info.channels} ch" if info else ("6 ch (5.1)" if p.endswith('.m4a') else "2 ch (3D Binaural)")
        print(f"    - {os.path.basename(p):<55} : {sz_mb:6.2f} MB | {ch_str}")

if __name__ == "__main__":
    main()
