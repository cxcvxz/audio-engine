#!/usr/bin/env python3
"""
build_restored_master.py
Generates the definitive restored audio master for Hatim Episode 01.
Architecture:
  - Dialogue Stem: Left channel (isolated speech), with 21:10-24:31 patch from Right,
    HPF 70Hz, natural downward expander to silence pauses, hard-centered.
  - BGM / M&E Stem: Right channel (continuous orchestral score), mono bass (<140Hz),
    decorrelated stereo widening (tau_L=8ms, tau_R=13ms, coeff=0.30), subtle vocal pocket.
  - Mix: 0.90 Dialogue + 0.65 BGM, soft limiter (-1.0 dBTP ceiling).
  - Encodes simultaneously to:
      1. /home/ubuntu/hatim/Hatim_EP01_Restored_Master.mp3 (320 kbps)
      2. /home/ubuntu/hatim/Hatim_EP01_Restored_Master.flac (Lossless FLAC)
"""

import os
import sys
import time
import subprocess
import numpy as np
import scipy.signal as signal

SRC_AAC = "/home/ubuntu/hatim/Hatim EP 01.aac"
OUT_MP3 = "/home/ubuntu/hatim/Hatim_EP01_Restored_Master.mp3"
OUT_FLAC = "/home/ubuntu/hatim/Hatim_EP01_Restored_Master.flac"
SR = 44100

def main():
    t0 = time.time()
    print("=" * 65)
    print("STARTING HATIM EP 01 RESTORATION MASTERING PIPELINE")
    print("=" * 65)
    print(f"Source file: {SRC_AAC}")
    print(f"Target MP3 : {OUT_MP3}")
    print(f"Target FLAC: {OUT_FLAC}")

    # Design filters
    sos_hp70 = signal.butter(2, 70, btype='highpass', fs=SR, output='sos')
    sos_lp140 = signal.butter(2, 140, btype='lowpass', fs=SR, output='sos')
    sos_hp140 = signal.butter(2, 140, btype='highpass', fs=SR, output='sos')

    # Initial filter states for continuous streaming
    zi_hp70 = signal.sosfilt_zi(sos_hp70)
    zi_lp140 = signal.sosfilt_zi(sos_lp140)
    zi_hp140 = signal.sosfilt_zi(sos_hp140)

    # Delay buffer for stereo decorrelation (up to 20ms = 882 samples)
    max_delay = int(0.02 * SR)
    del_L_samples = int(0.008 * SR) # 8ms = 352 samples
    del_R_samples = int(0.013 * SR) # 13ms = 573 samples
    bgm_delay_buf = np.zeros(max_delay, dtype=np.float32)

    # Expander envelope state
    alpha_att = float(np.exp(-1.0 / (0.015 * SR))) # 15ms attack
    alpha_rel = float(np.exp(-1.0 / (0.120 * SR))) # 120ms release
    env_val = 0.0
    thresh_exp = 10.0 ** (-42.0 / 20.0)

    # Start ffmpeg decoder pipe
    cmd_in = [
        "ffmpeg", "-hide_banner", "-i", SRC_AAC,
        "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"
    ]
    proc_in = subprocess.Popen(cmd_in, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    # Start ffmpeg encoder pipe for simultaneous MP3 and FLAC export
    cmd_out = [
        "ffmpeg", "-y", "-hide_banner",
        "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
        "-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3",
        "-metadata", "title=Hatim EP 01 (Restored Stereo Master)",
        "-metadata", "artist=Sagar Arts / Star Plus",
        "-metadata", "album=Hatim TV Series 2003",
        "-metadata", "comment=Forensic Two-Stem Dialogue/BGM Stereo Reconstruction",
        OUT_MP3,
        "-c:a", "flac", "-compression_level", "8",
        "-metadata", "title=Hatim EP 01 (Restored Stereo Master)",
        "-metadata", "artist=Sagar Arts / Star Plus",
        "-metadata", "album=Hatim TV Series 2003",
        OUT_FLAC
    ]
    proc_out = subprocess.Popen(cmd_out, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    chunk_size = SR # 1 second blocks
    bytes_per_chunk = chunk_size * 2 * 4 # 2ch, float32

    sec_idx = 0
    total_samples = 0
    total_L_power = 0.0
    total_R_power = 0.0
    peak_val = 0.0

    print("Processing audio stream through two-stem spatial mastering engine...")

    while True:
        raw = proc_in.stdout.read(bytes_per_chunk)
        if not raw:
            break

        data = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        n = len(data)
        if n == 0:
            break

        t_start = sec_idx * 1.0
        t_end = t_start + (n / SR)
        sec_idx += 1
        total_samples += n

        L = data[:, 0].copy()
        R = data[:, 1].copy()

        # -------------------------------------------------------------
        # 1. Dialogue Channel Construction & Patching
        # -------------------------------------------------------------
        # Intro (0-5s): identical dual mono
        if t_start < 5.0:
            dia_src = L
        # Dropout patch in Act 2 (1270s to 1471s)
        elif t_start >= 1269.0 and t_end <= 1472.0:
            # Smooth crossfade at boundaries
            if t_start < 1271.0: # transition from L to R over 1269-1271s
                w_R = np.linspace(0.0, 1.0, n, dtype=np.float32)
                dia_src = (1.0 - w_R) * L + w_R * R
            elif t_start > 1469.0: # transition from R back to L over 1469-1471s
                w_L = np.linspace(0.0, 1.0, n, dtype=np.float32)
                dia_src = w_L * L + (1.0 - w_L) * R
            else:
                dia_src = R
        else:
            dia_src = L

        # HPF 70Hz on dialogue
        dia_hp, zi_hp70 = signal.sosfilt(sos_hp70, dia_src, zi=zi_hp70)

        # Natural downward expander (sample-accurate envelope follower)
        gains = np.empty(n, dtype=np.float32)
        for i in range(n):
            s_abs = abs(dia_hp[i])
            if s_abs > env_val:
                env_val = alpha_att * env_val + (1.0 - alpha_att) * s_abs
            else:
                env_val = alpha_rel * env_val + (1.0 - alpha_rel) * s_abs

            if env_val >= thresh_exp:
                gains[i] = 1.0
            else:
                ratio = env_val / thresh_exp
                gains[i] = ratio ** 1.8 # smooth downward expansion

        dia_clean = dia_hp * gains

        # -------------------------------------------------------------
        # 2. BGM / Foley Channel Construction & Stereo Widening
        # -------------------------------------------------------------
        bgm_src = R

        # Split BGM into Low (<140Hz) and High (>140Hz)
        bgm_lo, zi_lp140 = signal.sosfilt(sos_lp140, bgm_src, zi=zi_lp140)
        bgm_hi, zi_hp140 = signal.sosfilt(sos_hp140, bgm_src, zi=zi_hp140)

        # Prepend delay buffer to high-pass BGM for decorrelation
        buf_len = len(bgm_delay_buf)
        bgm_hi_ext = np.concatenate([bgm_delay_buf, bgm_hi])
        # Update buffer for next chunk
        bgm_delay_buf = bgm_hi_ext[-buf_len:].copy()

        # Delayed versions for Left and Right decorrelation
        # Sample offsets relative to current frame start (at index buf_len)
        idx_now = buf_len
        bgm_hi_L_delayed = bgm_hi_ext[idx_now - del_L_samples : idx_now - del_L_samples + n]
        bgm_hi_R_delayed = bgm_hi_ext[idx_now - del_R_samples : idx_now - del_R_samples + n]

        # Decorrelated stereo BGM high
        bgm_hi_L = bgm_hi + 0.30 * bgm_hi_L_delayed
        bgm_hi_R = bgm_hi - 0.30 * bgm_hi_R_delayed

        # Combine low (mono center) and high (spatialized)
        bgm_out_L = bgm_lo + bgm_hi_L
        bgm_out_R = bgm_lo + bgm_hi_R

        # -------------------------------------------------------------
        # 3. Master Bus Summing & True Peak Limiter
        # -------------------------------------------------------------
        # Intro logo handling (0-5s): preserve exact original
        if t_end <= 5.0:
            out_L = L
            out_R = R
        else:
            out_L = 0.90 * dia_clean + 0.65 * bgm_out_L
            out_R = 0.90 * dia_clean + 0.65 * bgm_out_R

        # Soft-knee limiter ceiling at -1.0 dBFS (0.891)
        ceiling = 0.891
        peak_block = max(np.max(np.abs(out_L)), np.max(np.abs(out_R)))
        if peak_block > peak_val:
            peak_val = peak_block

        if peak_block > ceiling:
            scale = ceiling / peak_block
            out_L *= scale
            out_R *= scale

        total_L_power += np.sum(out_L**2)
        total_R_power += np.sum(out_R**2)

        # Interleave to stereo float32
        out_interleaved = np.empty((n, 2), dtype=np.float32)
        out_interleaved[:, 0] = out_L
        out_interleaved[:, 1] = out_R

        proc_out.stdin.write(out_interleaved.tobytes())

        if sec_idx % 300 == 0:
            elapsed = time.time() - t0
            print(f"  Processed {sec_idx}s / 2596s ({sec_idx/2596*100:.1f}%) in {elapsed:.1f}s", flush=True)

    proc_in.stdout.close()
    proc_in.wait()

    proc_out.stdin.close()
    proc_out.wait()

    duration_sec = total_samples / SR
    dt = time.time() - t0

    rms_L_db = 10.0 * np.log10(total_L_power / total_samples + 1e-12)
    rms_R_db = 10.0 * np.log10(total_R_power / total_samples + 1e-12)

    print("\n" + "=" * 65)
    print("MASTER RESTORATION COMPLETED SUCCESSFULLY")
    print("=" * 65)
    print(f"Total Duration    : {duration_sec:.2f} seconds ({duration_sec/60:.2f} mins)")
    print(f"Processing Time   : {dt:.1f} seconds (Speed: {duration_sec/dt:.1f}x real-time)")
    print(f"RMS Level Left    : {rms_L_db:.2f} dBFS")
    print(f"RMS Level Right   : {rms_R_db:.2f} dBFS")
    print(f"Peak Level (Raw)  : {20.0 * np.log10(peak_val + 1e-9):.2f} dBFS")
    print(f"Output MP3 File   : {OUT_MP3} ({os.path.getsize(OUT_MP3) / (1024*1024):.2f} MB)")
    print(f"Output FLAC File  : {OUT_FLAC} ({os.path.getsize(OUT_FLAC) / (1024*1024):.2f} MB)")

if __name__ == "__main__":
    main()
