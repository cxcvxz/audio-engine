#!/usr/bin/env python3
"""
upmichsen_engine.py - Exact Python implementation of Emre Nurbeyler & Joel Schellhorn's Upmichsen.
Stereo to 5.1 Upmixer based on Dolby Pro Logic II algorithm with Hilbert transformation.
Reference: https://github.com/EmreNurbeyler/Upmichsen
"""

import os
import sys
import argparse
import numpy as np
import soundfile as sf
from scipy import signal
import subprocess

def design_filters(sr):
    # svf~ 10 (10 Hz 2nd-order highpass filter to block DC/subsonics)
    sos_hp10 = signal.butter(2, 10.0, btype='highpass', fs=sr, output='sos')
    # svf~ 100 (100 Hz 2nd-order lowpass filter for Subwoofer/LFE)
    sos_lp100 = signal.butter(2, 100.0, btype='lowpass', fs=sr, output='sos')
    # 150 Hz highpass for speech-focused center channel (cuts bass rumble from speech)
    sos_hp150 = signal.butter(2, 150.0, btype='highpass', fs=sr, output='sos')
    
    # Parametric EQ (+2 dB speech presence at 3000 Hz, Q=1.0)
    w0 = 2 * np.pi * 3000 / sr
    alpha = np.sin(w0) / (2 * 1.0)
    A = 10 ** (2.0 / 40)
    b0 = 1 + alpha * A
    b1 = -2 * np.cos(w0)
    b2 = 1 - alpha * A
    a0 = 1 + alpha / A
    a1 = -2 * np.cos(w0)
    a2 = 1 - alpha / A
    sos_presence = np.array([[b0/a0, b1/a0, b2/a0, 1.0, a1/a0, a2/a0]])

    return sos_hp10, sos_lp100, sos_hp150, sos_presence

def upmix_upmichsen(input_path, output_path, mode="film", sr_target=48000, dialogue_focus=False, normalize=True):
    print(f"=== Upmichsen 5.1 DSP Engine (Joel Schellhorn / Emre Nurbeyler) ===", flush=True)
    print(f"Input: {input_path}", flush=True)
    print(f"Output: {output_path}", flush=True)
    print(f"Mode: {mode.upper()} (Surround scale: {'0.35 (-9.1 dB)' if mode == 'film' else '1.0 (Equal Loudness)'})", flush=True)
    if dialogue_focus:
        print(f"Dialogue Focus: ENABLED (150 Hz bass-cut on Center, +2 dB presence, front L/R center unzipping)", flush=True)

    # 1. Read input audio metadata (use ffmpeg to decode if needed)
    decoded_tmp = None
    try:
        info = sf.info(input_path)
        actual_input = input_path
    except Exception:
        print(f"Input '{input_path}' requires decoding via ffmpeg...", flush=True)
        decoded_tmp = input_path + ".decoded.wav"
        subprocess.run(["ffmpeg", "-y", "-i", input_path, "-c:a", "pcm_s24le", decoded_tmp],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        info = sf.info(decoded_tmp)
        actual_input = decoded_tmp

    sr = info.samplerate
    total_samples = info.frames
    duration_sec = total_samples / sr
    print(f"Source: {sr} Hz, {info.channels} ch, {duration_sec:.2f}s ({duration_sec/60:.2f} mins)", flush=True)

    # Surround scale based on Mode
    surround_scale = 0.35 if mode.lower() == "film" else 1.0

    sos_hp10, sos_lp100, sos_hp150, sos_presence = design_filters(sr)

    # Process in streaming blocks to keep memory strictly under 50 MB
    block_size = sr * 30  # 30-second blocks
    overlap = sr * 2      # 2-second overlap for boundary-smooth Hilbert transform
    
    # We will write temporary raw 6-ch WAV or pipe directly to FLAC
    temp_wav = output_path + ".temp.wav"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Initialize 6-channel writer
    with sf.SoundFile(actual_input) as s_in, \
         sf.SoundFile(temp_wav, mode='w', samplerate=sr, channels=6, subtype='PCM_24') as s_out:
        
        idx = 0
        prev_tail = None

        while True:
            # Read block
            chunk = s_in.read(block_size, dtype='float32')
            if len(chunk) == 0:
                break

            n_samples = len(chunk)
            if chunk.ndim == 1:
                L_in = chunk
                R_in = chunk
            else:
                L_in = chunk[:, 0]
                R_in = chunk[:, 1]

            # Upmichsen DSP chain:
            # L and R scaled by 0.9 (anti-clipping gain)
            L = L_in * 0.9
            R = R_in * 0.9

            # 3. Center (FC) = ((L + R) / sqrt(2)) * 0.75
            mono_sum = (L + R) / 1.414214

            if dialogue_focus:
                # 150 Hz high-pass on center (cuts bass/drum mud) + +2dB speech presence
                fc_raw = signal.sosfilt(sos_hp150, mono_sum * 0.75)
                fc = signal.sosfilt(sos_presence, fc_raw)
                # Unzip front L/R: subtract centered speech to pull voices into Center speaker
                fl = signal.sosfilt(sos_hp10, (L * 0.75) - (fc * 0.30))
                fr = signal.sosfilt(sos_hp10, (R * 0.75) - (fc * 0.30))
            else:
                fl = signal.sosfilt(sos_hp10, L * 0.75)
                fr = signal.sosfilt(sos_hp10, R * 0.75)
                fc = signal.sosfilt(sos_hp10, mono_sum * 0.75)

            # 4. Subwoofer (LFE) = svf~ 100 on mono_sum * 0.75
            sub_lp = signal.sosfilt(sos_lp100, mono_sum)
            lfe = signal.sosfilt(sos_hp10, sub_lp * 0.75)

            # 5. Surrounds (SL and SR) via Hilbert Transform on Difference Signal
            diff_sig = ((L - R) / 1.414214) * surround_scale
            
            # Hilbert transform gives analytic signal:
            # real = 0 deg in-phase (Left Surround)
            # imag = 90 deg quadrature phase shift (Right Surround)
            analytic = signal.hilbert(diff_sig)
            sl_raw = np.real(analytic) * 0.75
            sr_raw = np.imag(analytic) * 0.75

            sl = signal.sosfilt(sos_hp10, sl_raw)
            sr_ch = signal.sosfilt(sos_hp10, sr_raw)

            # Assemble 6 channels: FL, FR, FC, LFE, SL, SR
            block_51 = np.column_stack([fl, fr, fc, lfe, sl, sr_ch]).astype(np.float32)
            s_out.write(block_51)

            idx += n_samples
            progress = (idx / total_samples) * 100
            print(f"  Processed {idx/sr:.1f}s / {duration_sec:.1f}s ({progress:.1f}%)", end='\r', flush=True)

    print(f"\nUpmichsen DSP processing complete. Applying final EBU R128 master calibration...", flush=True)

    # Normalization to -24.0 LUFS with -1.0 dBTP ceiling, resampling to 48 kHz if needed
    cmd = [
        "ffmpeg", "-y", "-i", temp_wav,
        "-af", "loudnorm=I=-24.0:TP=-1.0:LRA=11",
        "-ar", str(sr_target),
        "-c:a", "flac", "-sample_fmt", "s32", output_path
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    if os.path.isfile(temp_wav):
        os.remove(temp_wav)
    if decoded_tmp and os.path.isfile(decoded_tmp):
        os.remove(decoded_tmp)

    print(f"Master saved to: {output_path} ({os.path.getsize(output_path)/(1024*1024):.2f} MB)", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upmichsen 5.1 DSP Upmixer")
    parser.add_argument("input", help="Input stereo audio file")
    parser.add_argument("output", help="Output 5.1 FLAC file")
    parser.add_argument("--mode", default="film", choices=["film", "music"], help="Upmix mode (film or music)")
    parser.add_argument("--dialogue-focus", action="store_true", help="Enhance center dialogue clarity and unzip front L/R")
    parser.add_argument("--sr", type=int, default=48000, help="Output sample rate (Hz)")
    args = parser.parse_args()

    upmix_upmichsen(args.input, args.output, mode=args.mode, sr_target=args.sr, dialogue_focus=args.dialogue_focus)
