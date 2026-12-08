#!/usr/bin/env python3
"""
surround_upmix_v3_linux.py - Native Linux implementation of VideoHelp SurroundUpmix v3.1.
Automates Demucs stem phase analysis (CenterCutCL), frequency crossovers, decorrelation delays,
LFE synthesis, and 5.1/7.1 multichannel assembly.
"""

import os
import sys
import time
import argparse
import subprocess
import shutil

PRESETS = {
    "Movie": {
        "crossover": 2500,
        "delay_l": 10,
        "delay_r": 12,
        "center_boost": 1.0,
        "description": "2500 Hz crossover, 10/12 ms decorrelation, +1 dB center for dialogue clarity."
    },
    "Anime": {
        "crossover": 3000,
        "delay_l": 12,
        "delay_r": 14,
        "center_boost": 2.0,
        "description": "3000 Hz crossover, 12/14 ms decorrelation, +2 dB center for forward speech."
    },
    "Music": {
        "crossover": 4000,
        "delay_l": 15,
        "delay_r": 17,
        "center_boost": 0.0,
        "description": "4000 Hz crossover, 15/17 ms decorrelation, wide acoustic soundstage."
    },
    "PLIIx": {
        "crossover": 3500,
        "delay_l": 20,
        "delay_r": 23,
        "center_boost": 0.0,
        "description": "3500 Hz crossover, 20/23 ms decorrelation, diffuse Pro Logic IIx envelopment."
    }
}

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def run_cmd(cmd, desc=None):
    if desc:
        log(f"-> {desc}")
    t0 = time.time()
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    dt = time.time() - t0
    if res.returncode != 0:
        log(f"ERROR executing: {' '.join(cmd)}")
        log(f"STDERR: {res.stderr}")
        raise RuntimeError(f"Command failed with code {res.returncode}: {res.stderr[:200]}")
    if desc:
        log(f"   Done in {dt:.1f}s")
    return res

def check_dependencies(centercut_bin):
    for prog in ["ffmpeg", "ffprobe", "sox", "mono"]:
        if not shutil.which(prog):
            raise FileNotFoundError(f"Required binary '{prog}' not found in PATH.")
    if not os.path.isfile(centercut_bin):
        raise FileNotFoundError(f"CenterCutCL binary not found at '{centercut_bin}'.")
    log("All dependencies verified (ffmpeg, ffprobe, sox, mono, CenterCutCL).")

def upmix(stems_dir, output_path, preset_name="Movie", sample_rate=48000, work_dir=None, clean_temp=True):
    start_total = time.time()
    preset = PRESETS.get(preset_name, PRESETS["Movie"])
    log(f"=== VideoHelp SurroundUpmix v3.1 (Linux Engine) ===")
    log(f"Preset: {preset_name} ({preset['description']})")
    log(f"Target Output: {output_path} ({sample_rate} Hz, 24-bit 5.1 FLAC)")
    
    centercut_bin = "/home/ubuntu/hatim/tools/centercut/AnyCPU/CenterCutCL.exe"
    check_dependencies(centercut_bin)
    
    if work_dir is None:
        work_dir = os.path.join(os.path.dirname(output_path), "temp_upmix_work")
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # Locate stems
    stem_files = {}
    mappings = {
        "dialogue": ["dialogue_fused.wav", "vocals.wav", "vocals.flac", "dialogue.wav", "dialogue_16k.wav"],
        "music": ["music_reconstructed.wav", "other.wav", "music.wav", "other.flac", "music_16k.wav"],
        "effects": ["effects_reconstructed.wav", "drums.wav", "effects.wav", "drums.flac", "effects_16k.wav"],
        "ambience": ["ambience_reconstructed.wav", "ambience.wav", "bass.wav", "bass.flac", "ambience_16k.wav"]
    }
    
    for stem_key, candidates in mappings.items():
        found = None
        for c in candidates:
            p = os.path.join(stems_dir, c)
            if os.path.isfile(p):
                found = p
                break
        if not found:
            raise FileNotFoundError(f"Could not locate stem for '{stem_key}' in '{stems_dir}'")
        stem_files[stem_key] = found
        log(f"Stem [{stem_key}]: {os.path.basename(found)}")

    # Stage 0: Convert stems to 16-bit PCM for CenterCutCL (and resample to target if needed)
    stems_16k = {}
    for key in ["dialogue", "music", "effects", "ambience"]:
        out_wav = os.path.join(work_dir, f"{key}_16k.wav")
        stems_16k[key] = out_wav
        if not os.path.isfile(out_wav):
            run_cmd([
                "ffmpeg", "-y", "-i", stem_files[key],
                "-ar", str(sample_rate), "-c:a", "pcm_s16le", out_wav
            ], desc=f"Converting {key} to 16-bit PCM ({sample_rate} Hz)")
        else:
            log(f"Using cached 16-bit PCM for {key}")

    # Stage 1-3: 3-Stage Phase Analysis using CenterCutCL
    extracted = {}
    for key in ["dialogue", "music", "effects"]:
        c_wav = os.path.join(work_dir, f"{key}_c.wav")
        s_wav = os.path.join(work_dir, f"{key}_s.wav")
        extracted[f"{key}_c"] = c_wav
        extracted[f"{key}_s"] = s_wav
        if not (os.path.isfile(c_wav) and os.path.isfile(s_wav)):
            run_cmd([
                "mono", centercut_bin, stems_16k[key],
                "-c", c_wav, "-s", s_wav, "-o"
            ], desc=f"Phase Analysis Stage [{key}]: CenterCutCL extraction")
        else:
            log(f"Using cached CenterCutCL extraction for {key}")

    # Stage 4: Process Center Channel
    # Apply Preset Center Boost and blend subtle anchors
    center_wav = os.path.join(work_dir, "ch_FC.wav")
    c_boost = preset["center_boost"]
    run_cmd([
        "ffmpeg", "-y",
        "-i", extracted["dialogue_c"],
        "-i", extracted["music_c"],
        "-i", extracted["effects_c"],
        "-filter_complex",
        f"[0:a]volume={c_boost}dB[v_c];"
        f"[1:a]volume=-6dB[m_c];"
        f"[2:a]volume=-3dB[e_c];"
        f"[v_c][m_c][e_c]amix=inputs=3:normalize=0[fc]",
        "-map", "[fc]", "-c:a", "pcm_s24le", center_wav
    ], desc=f"Building Front Center (FC) with +{c_boost} dB speech boost")

    # Stage 5: Process Surrounds (Crossover split + Decorrelation Delays)
    crossover = preset["crossover"]
    delay_l_sec = preset["delay_l"] / 1000.0
    delay_r_sec = preset["delay_r"] / 1000.0
    
    sl_wav = os.path.join(work_dir, "ch_SL.wav")
    sr_wav = os.path.join(work_dir, "ch_SR.wav")
    
    run_cmd([
        "ffmpeg", "-y",
        "-i", extracted["music_s"],
        "-i", extracted["effects_s"],
        "-i", stems_16k["ambience"],
        "-filter_complex",
        # Highpass crossover for spatial air/ambience
        f"[0:a]highpass=f={crossover}:p=2,volume=-3dB[m_surr];"
        f"[1:a]highpass=f={crossover}:p=2,volume=-3dB[e_surr];"
        f"[2:a]highpass=f=250:p=2,volume=-2dB[a_surr];"
        f"[m_surr][e_surr][a_surr]amix=inputs=3:normalize=0[surr_mix];"
        # Split into Left and Right surround feeds
        f"[surr_mix]channelsplit=channel_layout=stereo[sl_pre][sr_pre];"
        # Apply decorrelation delay (Left)
        f"[sl_pre]adelay={int(preset['delay_l'])}:all=1[sl];"
        # Apply decorrelation delay (Right)
        f"[sr_pre]adelay={int(preset['delay_r'])}:all=1[sr]",
        "-map", "[sl]", "-c:a", "pcm_s24le", sl_wav,
        "-map", "[sr]", "-c:a", "pcm_s24le", sr_wav
    ], desc=f"Building Surrounds (SL/SR) with {crossover} Hz crossover & {preset['delay_l']}/{preset['delay_r']} ms decorrelation")

    # Stage 6: Process Front Left & Front Right
    # Direct stereo components + anchored center fold + full body
    fl_wav = os.path.join(work_dir, "ch_FL.wav")
    fr_wav = os.path.join(work_dir, "ch_FR.wav")
    
    run_cmd([
        "ffmpeg", "-y",
        "-i", extracted["music_s"],
        "-i", extracted["music_c"],
        "-i", extracted["effects_s"],
        "-i", stems_16k["ambience"],
        "-filter_complex",
        # Music Front Left / Right
        f"[0:a]channelsplit=channel_layout=stereo[m_s_l][m_s_r];"
        f"[1:a]volume=-3dB,asplit=2[m_c_l][m_c_r];"
        # Effects Front Left / Right
        f"[2:a]channelsplit=channel_layout=stereo[e_s_l][e_s_r];"
        # Ambience Front Left / Right
        f"[3:a]channelsplit=channel_layout=stereo[a_s_l][a_s_r];"
        # Sum FL: music_side_L + music_center_fold + fx_L + amb_L
        f"[m_s_l][m_c_l][e_s_l][a_s_l]amix=inputs=4:normalize=0[fl];"
        # Sum FR: music_side_R + music_center_fold + fx_R + amb_R
        f"[m_s_r][m_c_r][e_s_r][a_s_r]amix=inputs=4:normalize=0[fr]",
        "-map", "[fl]", "-c:a", "pcm_s24le", fl_wav,
        "-map", "[fr]", "-c:a", "pcm_s24le", fr_wav
    ], desc="Building Front Left (FL) and Front Right (FR)")

    # Stage 7: Build LFE Subwoofer Channel
    # Derived from low frequencies (< 120 Hz) with 20 Hz subsonic cut
    lfe_wav = os.path.join(work_dir, "ch_LFE.wav")
    run_cmd([
        "ffmpeg", "-y",
        "-i", stems_16k["music"],
        "-i", stems_16k["effects"],
        "-i", stems_16k["ambience"],
        "-filter_complex",
        f"[0:a][1:a][2:a]amix=inputs=3:normalize=0,pan=mono|c0=0.5*c0+0.5*c1[mono_sub];"
        f"[mono_sub]highpass=f=20:p=2,lowpass=f=120:p=2,lowpass=f=120:p=2,volume=-3dB[lfe]",
        "-map", "[lfe]", "-c:a", "pcm_s24le", lfe_wav
    ], desc="Building Subwoofer (LFE) channel (20-120 Hz bandpass)")

    # Stage 8: Assemble 6 Discrete Channels into 5.1 FLAC Master with EBU R128 Loudness Matching
    # Channel Order: FL, FR, FC, LFE, SL, SR
    raw_51_flac = os.path.join(work_dir, "raw_5.1.flac")
    run_cmd([
        "ffmpeg", "-y",
        "-i", fl_wav,
        "-i", fr_wav,
        "-i", center_wav,
        "-i", lfe_wav,
        "-i", sl_wav,
        "-i", sr_wav,
        "-filter_complex",
        "[0:a][1:a][2:a][3:a][4:a][5:a]join=inputs=6:channel_layout=5.1[out51]",
        "-map", "[out51]",
        "-c:a", "flac", "-sample_fmt", "s32", raw_51_flac
    ], desc="Assembling 6 discrete channels into initial 5.1 FLAC")

    # Stage 9: EBU R128 Loudness Normalization & Peak Safety Limiting (-1.0 dBTP ceiling)
    log("Measuring EBU R128 integrated loudness & True-Peak...")
    loudness_cmd = [
        "ffmpeg", "-hide_banner", "-i", raw_51_flac,
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-"
    ]
    loud_res = subprocess.run(loudness_cmd, stderr=subprocess.PIPE, text=True)
    
    # Target -24 LUFS / -1.0 dBTP
    target_lufs = -24.0
    run_cmd([
        "ffmpeg", "-y", "-i", raw_51_flac,
        "-af", f"loudnorm=I={target_lufs}:TP=-1.0:LRA=11",
        "-ar", str(sample_rate),
        "-c:a", "flac", "-sample_fmt", "s32", output_path
    ], desc=f"Final EBU R128 normalization ({target_lufs} LUFS, -1.0 dBTP ceiling, {sample_rate} Hz)")

    total_time = time.time() - start_total
    log(f"=== Upmix Completed Successfully in {total_time/60:.2f} minutes! ===")
    log(f"Final 5.1 FLAC: {output_path} ({os.path.getsize(output_path)/(1024*1024):.2f} MB)")
    
    if clean_temp:
        log("Cleaning up intermediate work directory...")
        shutil.rmtree(work_dir, ignore_errors=True)
        log("Temporary files cleaned.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SurroundUpmix v3.1 Linux Engine")
    parser.add_argument("--stems", default="/home/ubuntu/hatim/phase9/stems", help="Path to stems directory")
    parser.add_argument("--out", default="/home/ubuntu/hatim/phase9/surround/06_surroundupmix_v3_movie.flac", help="Output FLAC path")
    parser.add_argument("--preset", default="Movie", choices=list(PRESETS.keys()), help="Upmix preset")
    parser.add_argument("--sr", type=int, default=48000, help="Output sample rate (Hz)")
    parser.add_argument("--no-clean", action="store_true", help="Keep intermediate files")
    
    args = parser.parse_args()
    upmix(args.stems, args.out, preset_name=args.preset, sample_rate=args.sr, clean_temp=not args.no_clean)
