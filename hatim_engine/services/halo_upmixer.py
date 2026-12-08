#!/usr/bin/env python3
"""
Halo Upmix Python Wrapper Service
Runs NUGEN Halo Upmix 64-bit VST3 headlessly on Linux via yabridge + Wine.
"""

import os
import sys
import argparse
import numpy as np
import soundfile as sf
import pedalboard

PLUGIN_PATH = "/home/ubuntu/.vst3/yabridge/NUGEN Halo Upmix 64bit.vst3"
PRESET_DIR = "/home/ubuntu/hatim/halo_extracted/app/Presets"

class HaloUpmixer:
    def __init__(self, plugin_path=PLUGIN_PATH):
        if not os.path.exists(plugin_path):
            raise FileNotFoundError(f"Halo Upmix VST3 not found at: {plugin_path}")
        self.plugin_path = plugin_path
        print(f"[*] Initializing Halo Upmix VST3 via yabridge: {plugin_path}")
        self.plugin = pedalboard.load_plugin(plugin_path)
        print(f"[+] Successfully loaded: {self.plugin.name} ({len(self.plugin.parameters)} parameters)")

    def set_parameters(self, **kwargs):
        """Set plugin parameters by name."""
        for param_name, val in kwargs.items():
            if param_name in self.plugin.parameters:
                self.plugin.parameters[param_name].value = val
                print(f"    - Set {param_name} = {val}")
            else:
                print(f"    [!] Warning: Parameter '{param_name}' not found.")

    def process_file(self, input_path, output_path, chunk_duration_sec=30.0, **param_overrides):
        """
        Process an entire audio file in streaming chunks through Halo Upmix.
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input file not found: {input_path}")

        info = sf.info(input_path)
        sr = info.samplerate
        total_samples = info.frames
        chunk_samples = int(chunk_duration_sec * sr)
        
        print(f"[*] Input: {input_path}")
        print(f"    Duration: {info.duration:.2f}s | Channels: {info.channels} | Rate: {sr} Hz")
        print(f"[*] Processing with Halo Upmix in {chunk_duration_sec}s chunks...")

        if param_overrides:
            self.set_parameters(**param_overrides)

        output_chunks = []
        with sf.SoundFile(input_path) as f_in:
            while f_in.tell() < total_samples:
                data = f_in.read(chunk_samples, dtype='float32')
                n_frames = len(data)
                bus_6ch = np.zeros((6, n_frames), dtype=np.float32)
                if data.ndim == 1:
                    bus_6ch[0] = data
                    bus_6ch[1] = data
                else:
                    bus_6ch[0] = data[:, 0]
                    bus_6ch[1] = data[:, 1]

                processed = self.plugin.process(bus_6ch, sample_rate=sr)
                output_chunks.append(processed.T)
                pct = (f_in.tell() / total_samples) * 100.0
                print(f"    Progress: {pct:5.1f}% ({f_in.tell():,} / {total_samples:,} samples)", end='\r')

        print(f"\n[+] Processing complete! Concatenating and writing to {output_path}...")
        full_output = np.concatenate(output_chunks, axis=0)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        sf.write(output_path, full_output, sr)
        out_info = sf.info(output_path)
        print(f"[+] Done: {output_path} ({out_info.channels} channels, {out_info.duration:.2f}s)")
        return output_path

def main():
    parser = argparse.ArgumentParser(description="Headless Halo Upmixer for Linux")
    parser.add_argument("--input", "-i", required=True, help="Input WAV/FLAC audio file")
    parser.add_argument("--output", "-o", required=True, help="Output WAV/FLAC audio file")
    parser.add_argument("--divergence", type=float, default=0.5, help="Front L/C/R divergence (0.0 to 1.0)")
    parser.add_argument("--space", type=float, default=0.8, help="Surround space spread (0.0 to 1.0)")
    parser.add_argument("--lfe", type=float, default=1.0, help="LFE subwoofer enable (0 or 1)")
    args = parser.parse_args()

    upmixer = HaloUpmixer()
    upmixer.process_file(
        args.input,
        args.output,
        divergence=args.divergence,
        space=args.space,
        lfe=args.lfe
    )

if __name__ == "__main__":
    main()
