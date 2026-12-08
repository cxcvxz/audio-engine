#!/usr/bin/env python3
"""
export_stems.py
Exports the two restored individual stems as high-fidelity lossless FLAC files:
  1. /home/ubuntu/hatim/Hatim_EP01_Stem_Dialogue.flac (Mono, 44.1 kHz)
  2. /home/ubuntu/hatim/Hatim_EP01_Stem_BGM_Effects.flac (Stereo, 44.1 kHz)
"""

import os
import sys
import time
import subprocess
import numpy as np
import scipy.signal as signal

SRC_AAC = "/home/ubuntu/hatim/Hatim EP 01.aac"
OUT_DIA_FLAC = "/home/ubuntu/hatim/Hatim_EP01_Stem_Dialogue.flac"
OUT_BGM_FLAC = "/home/ubuntu/hatim/Hatim_EP01_Stem_BGM_Effects.flac"
SR = 44100

def main():
    t0 = time.time()
    print("=" * 65)
    print("STARTING HATIM EP 01 STEM EXPORT PIPELINE")
    print("=" * 65)
    print(f"Source file    : {SRC_AAC}")
    print(f"Target Dialogue: {OUT_DIA_FLAC}")
    print(f"Target BGM/M&E : {OUT_BGM_FLAC}")

    # Design filters
    sos_hp70 = signal.butter(2, 70, btype='highpass', fs=SR, output='sos')
    sos_lp140 = signal.butter(2, 140, btype='lowpass', fs=SR, output='sos')
    sos_hp140 = signal.butter(2, 140, btype='highpass', fs=SR, output='sos')

    zi_hp70 = signal.sosfilt_zi(sos_hp70)
    zi_lp140 = signal.sosfilt_zi(sos_lp140)
    zi_hp140 = signal.sosfilt_zi(sos_hp140)

    # Delay buffer for stereo decorrelation (up to 20ms = 882 samples)
    max_delay = int(0.02 * SR)
    del_L_samples = int(0.008 * SR) # 8ms
    del_R_samples = int(0.013 * SR) # 13ms
    bgm_delay_buf = np.zeros(max_delay, dtype=np.float32)

    # Expander envelope state
    alpha_att = float(np.exp(-1.0 / (0.015 * SR)))
    alpha_rel = float(np.exp(-1.0 / (0.120 * SR)))
    env_val = 0.0
    thresh_exp = 10.0 ** (-42.0 / 20.0)

    # Start ffmpeg decoder pipe
    cmd_in = [
        "ffmpeg", "-hide_banner", "-i", SRC_AAC,
        "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"
    ]
    proc_in = subprocess.Popen(cmd_in, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    # Start ffmpeg encoder pipe for Dialogue (Mono FLAC)
    cmd_dia = [
        "ffmpeg", "-y", "-hide_banner",
        "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
        "-c:a", "flac", "-compression_level", "8",
        "-metadata", "title=Hatim EP 01 - Stem 01: Dialogue",
        "-metadata", "artist=Sagar Arts / Star Plus",
        "-metadata", "comment=Restored isolated dialogue stem with 21:10-24:31 dropout patch",
        OUT_DIA_FLAC
    ]
    proc_dia = subprocess.Popen(cmd_dia, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    # Start ffmpeg encoder pipe for BGM / M&E (Stereo FLAC)
    cmd_bgm = [
        "ffmpeg", "-y", "-hide_banner",
        "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
        "-c:a", "flac", "-compression_level", "8",
        "-metadata", "title=Hatim EP 01 - Stem 02: Music & Effects (M&E)",
        "-metadata", "artist=Sagar Arts / Star Plus",
        "-metadata", "comment=Restored spatialized stereo music and foley bed",
        OUT_BGM_FLAC
    ]
    proc_bgm = subprocess.Popen(cmd_bgm, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    chunk_size = SR
    bytes_per_chunk = chunk_size * 2 * 4

    sec_idx = 0
    total_samples = 0

    print("Streaming and separating stems...")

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
        # 1. Dialogue Channel (Mono)
        # -------------------------------------------------------------
        if t_start < 5.0:
            # During intro logo (0-5s), title theme is musical logo, dialogue is 0
            dia_src = np.zeros(n, dtype=np.float32)
        elif t_start >= 1269.0 and t_end <= 1472.0:
            if t_start < 1271.0:
                w_R = np.linspace(0.0, 1.0, n, dtype=np.float32)
                dia_src = (1.0 - w_R) * L + w_R * R
            elif t_start > 1469.0:
                w_L = np.linspace(0.0, 1.0, n, dtype=np.float32)
                dia_src = w_L * L + (1.0 - w_L) * R
            else:
                dia_src = R
        else:
            dia_src = L

        # HPF 70Hz
        dia_hp, zi_hp70 = signal.sosfilt(sos_hp70, dia_src, zi=zi_hp70)

        # Downward expander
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
                gains[i] = ratio ** 1.8

        dia_clean = dia_hp * gains

        # -------------------------------------------------------------
        # 2. BGM / M&E Channel (Stereo)
        # -------------------------------------------------------------
        if t_end <= 5.0:
            # Intro logo (0-5s): exact dual mono intro audio
            bgm_out_L = L
            bgm_out_R = R
        else:
            bgm_src = R
            bgm_lo, zi_lp140 = signal.sosfilt(sos_lp140, bgm_src, zi=zi_lp140)
            bgm_hi, zi_hp140 = signal.sosfilt(sos_hp140, bgm_src, zi=zi_hp140)

            buf_len = len(bgm_delay_buf)
            bgm_hi_ext = np.concatenate([bgm_delay_buf, bgm_hi])
            bgm_delay_buf = bgm_hi_ext[-buf_len:].copy()

            idx_now = buf_len
            bgm_hi_L_delayed = bgm_hi_ext[idx_now - del_L_samples : idx_now - del_L_samples + n]
            bgm_hi_R_delayed = bgm_hi_ext[idx_now - del_R_samples : idx_now - del_R_samples + n]

            bgm_hi_L = bgm_hi + 0.30 * bgm_hi_L_delayed
            bgm_hi_R = bgm_hi - 0.30 * bgm_hi_R_delayed

            bgm_out_L = bgm_lo + bgm_hi_L
            bgm_out_R = bgm_lo + bgm_hi_R

        # Write Dialogue (Mono)
        proc_dia.stdin.write(dia_clean.astype(np.float32).tobytes())

        # Write BGM (Stereo interleaved)
        bgm_interleaved = np.empty((n, 2), dtype=np.float32)
        bgm_interleaved[:, 0] = bgm_out_L
        bgm_interleaved[:, 1] = bgm_out_R
        proc_bgm.stdin.write(bgm_interleaved.tobytes())

        if sec_idx % 300 == 0:
            elapsed = time.time() - t0
            print(f"  Processed {sec_idx}s / 2596s ({sec_idx/2596*100:.1f}%) in {elapsed:.1f}s", flush=True)

    proc_in.stdout.close()
    proc_in.wait()

    proc_dia.stdin.close()
    proc_dia.wait()

    proc_bgm.stdin.close()
    proc_bgm.wait()

    duration_sec = total_samples / SR
    dt = time.time() - t0

    print("\n" + "=" * 65)
    print("STEM EXPORT COMPLETED SUCCESSFULLY")
    print("=" * 65)
    print(f"Total Duration    : {duration_sec:.2f} seconds ({duration_sec/60:.2f} mins)")
    print(f"Processing Time   : {dt:.1f} seconds")
    print(f"Dialogue Stem     : {OUT_DIA_FLAC} ({os.path.getsize(OUT_DIA_FLAC) / (1024*1024):.2f} MB)")
    print(f"BGM / M&E Stem    : {OUT_BGM_FLAC} ({os.path.getsize(OUT_BGM_FLAC) / (1024*1024):.2f} MB)")

if __name__ == "__main__":
    main()
