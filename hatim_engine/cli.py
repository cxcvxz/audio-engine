#!/usr/bin/env python3
"""
hatim_engine/cli.py
Modern unified Command-Line Interface for Hatim Audio Restoration Suite.

Usage:
  python3 -m hatim_engine.cli analyze <input.aac>
  python3 -m hatim_engine.cli restore <input.aac>
  python3 -m hatim_engine.cli stems <input.aac>
  python3 -m hatim_engine.cli process <input.aac>
  python3 -m hatim_engine.cli batch <input_directory>
"""

import os
import sys
import json
import time
import argparse
import subprocess
import numpy as np
from typing import List

from .services import AnalyzerService, RestorationService, ExporterService

def cmd_analyze(args):
    print(f"\n[ANALYZER] Starting forensic scan of: {args.input}")
    svc = AnalyzerService()
    t0 = time.time()
    
    def on_progress(sec):
        sys.stdout.write(f"\r  Scanned {sec}s...")
        sys.stdout.flush()

    report, records = svc.analyze_stream(args.input, progress_callback=on_progress)
    print(f"\n[ANALYZER] Scan complete in {time.time()-t0:.1f}s!")

    out_dir = args.output_dir or os.path.dirname(args.input) or "."
    os.makedirs(out_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(args.input))[0]

    csv_path = os.path.join(out_dir, f"{base_name}_timeline.csv")
    json_path = os.path.join(out_dir, f"{base_name}_report.json")

    print(f"Exporting {csv_path}...")
    with open(csv_path, "w") as f:
        header = list(records[0].to_dict().keys())
        f.write(",".join(header) + "\n")
        for r in records:
            d = r.to_dict()
            f.write(",".join(str(d[k]) for k in header) + "\n")

    print(f"Exporting {json_path}...")
    with open(json_path, "w") as f:
        report_dict = {
            "audio_file": report.audio_file,
            "sha256": report.sha256,
            "duration_sec": round(report.metrics.total_duration_sec, 2),
            "mean_correlation": round(report.metrics.mean_correlation, 4),
            "median_correlation": round(report.metrics.median_correlation, 4),
            "speech_coherence": round(report.metrics.speech_coherence, 4),
            "side_to_mid_ratio_db": round(report.metrics.side_to_mid_ratio_db, 2),
            "state_breakdown_seconds": report.metrics.state_breakdown_seconds,
            "state_breakdown_percent": report.metrics.state_breakdown_percent,
            "channel_active_sec_L": report.channel_active_seconds_L,
            "channel_active_sec_R": report.channel_active_seconds_R,
            "channel_dead_sec_L": report.channel_dead_seconds_L,
            "channel_dead_sec_R": report.channel_dead_seconds_R
        }
        json.dump(report_dict, f, indent=2)

    print("\n--- Summary of Forensic Findings ---")
    print(f"  Duration           : {report.metrics.total_duration_sec:.1f}s")
    print(f"  Mean Correlation   : {report.metrics.mean_correlation:.4f}")
    print(f"  Left Active Time   : {report.channel_active_seconds_L:.0f}s ({report.channel_active_seconds_L/report.metrics.total_duration_sec*100:.1f}%)")
    print(f"  Right Active Time  : {report.channel_active_seconds_R:.0f}s ({report.channel_active_seconds_R/report.metrics.total_duration_sec*100:.1f}%)")
    print(f"  Left Dead Time     : {report.channel_dead_seconds_L:.0f}s ({report.channel_dead_seconds_L/report.metrics.total_duration_sec*100:.1f}%)")

def cmd_restore(args):
    print(f"\n[RESTORATION] Starting two-stem mastering for: {args.input}")
    out_dir = args.output_dir or os.path.dirname(args.input) or "."
    os.makedirs(out_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(args.input))[0]

    out_mp3 = os.path.join(out_dir, f"{base_name}_Restored_Master.mp3")
    out_flac = os.path.join(out_dir, f"{base_name}_Restored_Master.flac")

    t0 = time.time()
    restore_svc = RestorationService(sample_rate=44100)
    export_svc = ExporterService(sample_rate=44100)

    cmd_in = ["ffmpeg", "-hide_banner", "-i", args.input, "-f", "f32le", "-ac", "2", "-ar", "44100", "-"]
    proc_in = subprocess.Popen(cmd_in, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    meta = {
        "title": f"{base_name} (Restored Master)",
        "artist": "Sagar Arts / Star Plus",
        "album": "Hatim Series Remaster"
    }
    proc_out = export_svc.open_master_encoder(out_mp3, out_flac, metadata=meta)

    chunk_size = 44100
    bytes_chunk = chunk_size * 2 * 4
    sec_idx = 0

    while True:
        raw = proc_in.stdout.read(bytes_chunk)
        if not raw:
            break
        data = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        n = len(data)
        if n == 0:
            break
        t_s = sec_idx * 1.0
        t_e = t_s + (n / 44100)
        sec_idx += 1

        _, _, master = restore_svc.process_chunk(data, t_s, t_e)
        proc_out.stdin.write(master.tobytes())

        if sec_idx % 300 == 0:
            sys.stdout.write(f"\r  Processed {sec_idx}s...")
            sys.stdout.flush()

    proc_in.stdout.close()
    proc_in.wait()
    proc_out.stdin.close()
    proc_out.wait()

    print(f"\n[RESTORATION] Complete in {time.time()-t0:.1f}s!")
    print(f"  Rendered MP3 : {out_mp3} ({os.path.getsize(out_mp3)/(1024*1024):.2f} MB)")
    print(f"  Rendered FLAC: {out_flac} ({os.path.getsize(out_flac)/(1024*1024):.2f} MB)")

def cmd_stems(args):
    print(f"\n[STEMS] Exporting multitrack stems for: {args.input}")
    out_dir = args.output_dir or os.path.dirname(args.input) or "."
    os.makedirs(out_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(args.input))[0]

    out_dia = os.path.join(out_dir, f"{base_name}_Stem_Dialogue.flac")
    out_bgm_stereo = os.path.join(out_dir, f"{base_name}_Stem_BGM_Effects.flac")
    out_bgm_mono = os.path.join(out_dir, f"{base_name}_Stem_BGM_Dry_Mono.flac")

    t0 = time.time()
    restore_svc = RestorationService(sample_rate=44100)
    export_svc = ExporterService(sample_rate=44100)

    cmd_in = ["ffmpeg", "-hide_banner", "-i", args.input, "-f", "f32le", "-ac", "2", "-ar", "44100", "-"]
    proc_in = subprocess.Popen(cmd_in, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    proc_dia = export_svc.open_mono_stem_encoder(out_dia, title=f"{base_name} Dialogue")
    proc_bgm = export_svc.open_stereo_stem_encoder(out_bgm_stereo, title=f"{base_name} BGM Stereo")
    proc_mono = export_svc.open_mono_stem_encoder(out_bgm_mono, title=f"{base_name} BGM Dry Mono")

    chunk_size = 44100
    bytes_chunk = chunk_size * 2 * 4
    sec_idx = 0

    while True:
        raw = proc_in.stdout.read(bytes_chunk)
        if not raw:
            break
        data = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        n = len(data)
        if n == 0:
            break
        t_s = sec_idx * 1.0
        t_e = t_s + (n / 44100)
        sec_idx += 1

        dia, bgm_stereo, _ = restore_svc.process_chunk(data, t_s, t_e)
        proc_dia.stdin.write(dia.tobytes())
        proc_bgm.stdin.write(bgm_stereo.tobytes())
        proc_mono.stdin.write(data[:, 1].copy().tobytes()) # raw Right channel dry mono

        if sec_idx % 300 == 0:
            sys.stdout.write(f"\r  Processed {sec_idx}s...")
            sys.stdout.flush()

    proc_in.stdout.close()
    proc_in.wait()
    proc_dia.stdin.close()
    proc_dia.wait()
    proc_bgm.stdin.close()
    proc_bgm.wait()
    proc_mono.stdin.close()
    proc_mono.wait()

    print(f"\n[STEMS] Complete in {time.time()-t0:.1f}s!")
    print(f"  Dialogue Mono Stem : {out_dia} ({os.path.getsize(out_dia)/(1024*1024):.2f} MB)")
    print(f"  BGM Stereo Stem    : {out_bgm_stereo} ({os.path.getsize(out_bgm_stereo)/(1024*1024):.2f} MB)")
    print(f"  BGM Dry Mono Stem  : {out_bgm_mono} ({os.path.getsize(out_bgm_mono)/(1024*1024):.2f} MB)")

def cmd_batch(args):
    print(f"\n[BATCH] Scanning directory for audio files: {args.input_dir}")
    files = [os.path.join(args.input_dir, f) for f in os.listdir(args.input_dir) if f.lower().endswith(('.aac', '.m4a', '.flac', '.wav'))]
    files.sort()
    print(f"Found {len(files)} files to process.")
    for f in files:
        args.input = f
        print(f"\n>>> Processing: {os.path.basename(f)}")
        cmd_analyze(args)
        cmd_restore(args)
        cmd_stems(args)

def main():
    parser = argparse.ArgumentParser(description="Hatim Audio Restoration & Forensic Suite CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_an = subparsers.add_parser("analyze", help="Perform continuous forensic acoustic scan")
    p_an.add_argument("input", help="Path to input audio file")
    p_an.add_argument("-o", "--output-dir", help="Directory for analysis outputs")
    p_an.set_defaults(func=cmd_analyze)

    p_res = subparsers.add_parser("restore", help="Generate Master MP3 and Master FLAC")
    p_res.add_argument("input", help="Path to input audio file")
    p_res.add_argument("-o", "--output-dir", help="Directory for restored masters")
    p_res.set_defaults(func=cmd_restore)

    p_stem = subparsers.add_parser("stems", help="Export Dialogue, Stereo BGM, and Dry Mono BGM stems")
    p_stem.add_argument("input", help="Path to input audio file")
    p_stem.add_argument("-o", "--output-dir", help="Directory for stems")
    p_stem.set_defaults(func=cmd_stems)

    p_proc = subparsers.add_parser("process", help="All-in-one: analyze, restore master, and export stems")
    p_proc.add_argument("input", help="Path to input audio file")
    p_proc.add_argument("-o", "--output-dir", help="Output directory")
    def cmd_process(a):
        cmd_analyze(a)
        cmd_restore(a)
        cmd_stems(a)
    p_proc.set_defaults(func=cmd_process)

    p_bat = subparsers.add_parser("batch", help="Batch process an entire directory of episodes")
    p_bat.add_argument("input_dir", help="Directory containing audio files")
    p_bat.add_argument("-o", "--output-dir", help="Output directory")
    p_bat.set_defaults(func=cmd_batch)

    p_halo = subparsers.add_parser("upmix-halo", help="Process audio with NUGEN Halo Upmix VST3 via yabridge")
    p_halo.add_argument("input", help="Path to input audio file")
    p_halo.add_argument("-o", "--output", required=True, help="Path for output audio file")
    p_halo.add_argument("--divergence", type=float, default=0.5, help="Front L/C/R divergence (0.0 to 1.0)")
    p_halo.add_argument("--space", type=float, default=0.8, help="Surround space spread (0.0 to 1.0)")
    p_halo.add_argument("--lfe", type=float, default=1.0, help="LFE subwoofer enable (0 or 1)")
    def cmd_halo(a):
        from .services.halo_upmixer import HaloUpmixer
        upmixer = HaloUpmixer()
        upmixer.process_file(a.input, a.output, divergence=a.divergence, space=a.space, lfe=a.lfe)
    p_halo.set_defaults(func=cmd_halo)

    p_nat = subparsers.add_parser("upmix-native", help="Pure native Linux Halo Neural 5.1 upmix (Zero Wine)")
    p_nat.add_argument("input", help="Path to input audio file")
    p_nat.add_argument("-o", "--output", required=True, help="Path for output 5.1 audio file")
    p_nat.add_argument("--divergence", type=float, default=0.5, help="Front L/C/R divergence (0.0 to 1.0)")
    p_nat.add_argument("--space", type=float, default=0.85, help="Surround space spread (0.0 to 1.0)")
    def cmd_nat(a):
        from .services.halo_native_engine import HaloNativeEngine
        engine = HaloNativeEngine()
        engine.process_stereo_file(a.input, a.output, divergence=a.divergence, space=a.space)
    p_nat.set_defaults(func=cmd_nat)

    p_cpp = subparsers.add_parser("upmix-cpp", help="Ultra-fast C++ Native MVVM Halo Engine (130x-170x real-time)")
    p_cpp.add_argument("input", help="Path to input audio file")
    p_cpp.add_argument("-o", "--output", required=True, help="Path for output 5.1 audio file")
    p_cpp.add_argument("--profile", choices=["og_default", "cinema_enhanced"], default="og_default", help="Preset profile (og_default or cinema_enhanced)")
    p_cpp.add_argument("--preset", default=None, help="Path to NUGEN .nap XML preset file")
    p_cpp.add_argument("--surround", choices=["allpass", "haas"], default="allpass", help="Surround decorrelation mode")
    p_cpp.add_argument("--dialog-isolate", action="store_true", help="Isolate dialogue into Center channel")
    p_cpp.add_argument("--divergence", type=float, default=None, help="Front L/C/R divergence (0.0 to 1.0)")
    p_cpp.add_argument("--space", type=float, default=None, help="Surround space spread (0.0 to 1.0)")
    p_cpp.add_argument("--lfe-gain", type=float, default=None, help="Subwoofer LFE gain scalar")
    p_cpp.add_argument("--diffusion", type=float, default=None, help="Spatial diffusion fraction (0.0 to 1.0, Halo default: 0.70)")
    p_cpp.add_argument("--shelf-freq", type=float, default=None, help="Rear high shelf cutoff Hz (Halo default: 18000)")
    p_cpp.add_argument("--shelf-gain", type=float, default=None, help="Rear high shelf gain dB (Halo default: -0.50)")
    p_cpp.add_argument("--exact-downmix", action="store_true", default=None, help="Enforce exact Lt/Rt mathematical downmix conservation")
    def cmd_cpp(a):
        bin_path = "/home/ubuntu/hatim/hatim_engine/cpp_engine/halo_upmix_cpp"
        cmd = [bin_path, a.input, a.output, "--profile", a.profile, "--surround", a.surround]
        if a.preset:
            cmd += ["--preset", a.preset]
        if a.dialog_isolate:
            cmd.append("--dialog-isolate")
        if a.divergence is not None:
            cmd += ["--divergence", str(a.divergence)]
        if a.space is not None:
            cmd += ["--space", str(a.space)]
        if a.lfe_gain is not None:
            cmd += ["--lfe-gain", str(a.lfe_gain)]
        if a.diffusion is not None:
            cmd += ["--diffusion", str(a.diffusion)]
        if a.shelf_freq is not None:
            cmd += ["--shelf-freq", str(a.shelf_freq)]
        if a.shelf_gain is not None:
            cmd += ["--shelf-gain", str(a.shelf_gain)]
        if a.exact_downmix is not None and a.exact_downmix:
            cmd.append("--exact-downmix")
        subprocess.run(cmd, check=True)
    p_cpp.set_defaults(func=cmd_cpp)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
