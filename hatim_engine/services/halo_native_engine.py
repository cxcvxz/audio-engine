#!/usr/bin/env python3
"""
halo_native_engine.py
Native Linux implementation of NUGEN Halo Upmix Dialogue Neural Engine (dialog.net).
Zero Wine, zero iLok/PACE, 100% native Linux DSP & Neural Network.
"""

import os
import sys
import ctypes
import numpy as np
import soundfile as sf
from scipy import signal

MODEL_PATH = "/home/ubuntu/hatim/halo_extracted/app/dialog_unix.net"

class HaloNativeEngine:
    def __init__(self, model_path=MODEL_PATH):
        if not os.path.exists(model_path):
            # If dialog_unix.net does not exist, build it from dialog.net
            src_net = "/home/ubuntu/hatim/halo_extracted/app/dialog.net"
            if os.path.exists(src_net):
                with open(src_net, 'rb') as f_in:
                    raw = f_in.read().replace(b'\r\n', b'\n')
                with open(model_path, 'wb') as f_out:
                    f_out.write(raw)
            else:
                raise FileNotFoundError(f"dialog.net not found at: {src_net}")

        self.model_path = model_path
        self._load_fann()

    def _load_fann(self):
        """Loads libfann.so and initializes the neural network."""
        try:
            self.fann = ctypes.CDLL("libfann.so.2")
        except OSError:
            raise RuntimeError("libfann.so.2 not found. Install it with: sudo apt install libfann2")

        self.fann.fann_create_from_file.argtypes = [ctypes.c_char_p]
        self.fann.fann_create_from_file.restype = ctypes.c_void_p

        self.fann.fann_run.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float)]
        self.fann.fann_run.restype = ctypes.POINTER(ctypes.c_float)

        self.fann.fann_get_num_input.argtypes = [ctypes.c_void_p]
        self.fann.fann_get_num_input.restype = ctypes.c_uint

        self.fann.fann_get_num_output.argtypes = [ctypes.c_void_p]
        self.fann.fann_get_num_output.restype = ctypes.c_uint

        self.fann.fann_destroy.argtypes = [ctypes.c_void_p]
        self.fann.fann_destroy.restype = None

        self.ann = self.fann.fann_create_from_file(self.model_path.encode('utf-8'))
        if not self.ann:
            raise RuntimeError(f"Failed to load FANN neural model from {self.model_path}")

        self.num_in = self.fann.fann_get_num_input(self.ann)
        self.num_out = self.fann.fann_get_num_output(self.ann)
        print(f"[+] Native Halo Neural Model loaded: {self.num_in} inputs -> {self.num_out} output")

    def __del__(self):
        if hasattr(self, 'ann') and self.ann:
            self.fann.fann_destroy(self.ann)

    def predict_mask(self, features: np.ndarray) -> float:
        """Runs one forward pass of the FANN network for 37 features."""
        c_in = (ctypes.c_float * self.num_in)(*features[:self.num_in])
        out_ptr = self.fann.fann_run(self.ann, c_in)
        return float(out_ptr[0])

    def process_stereo_file(self, input_path: str, output_path: str,
                            divergence=0.5, space=0.85, lfe_gain=1.0):
        """
        Processes a stereo audio file into a 6-channel 5.1 surround master
        using the native Halo neural dialogue model and spatial upmixing.
        """
        print(f"[*] Reading audio from: {input_path}")
        audio, sr = sf.read(input_path, dtype='float32')
        if audio.ndim == 1:
            l_in = audio
            r_in = audio
        else:
            l_in = audio[:, 0]
            r_in = audio[:, 1]

        total_samples = len(l_in)
        print(f"    Duration: {total_samples/sr:.2f}s | Sample Rate: {sr} Hz")

        # 1. Mid / Side Decomposition
        mid = (l_in + r_in) * 0.707106
        side = (l_in - r_in) * 0.707106

        # 2. Short-Time Fourier Transform for 37-band sub-band feature extraction
        n_fft = 2048
        hop_size = 512
        f, t, Zxx_l = signal.stft(l_in, fs=sr, nperseg=n_fft, noverlap=n_fft - hop_size)
        _, _, Zxx_r = signal.stft(r_in, fs=sr, nperseg=n_fft, noverlap=n_fft - hop_size)
        _, _, Zxx_mid = signal.stft(mid, fs=sr, nperseg=n_fft, noverlap=n_fft - hop_size)

        num_frames = Zxx_l.shape[1]
        print(f"[*] Computing 37 psychoacoustic sub-bands across {num_frames} STFT time-frames...")

        # Construct 37 log-spaced frequency band boundaries between 80 Hz and 18 kHz
        band_edges = np.geomspace(80.0, min(18000.0, sr / 2.0 - 100), num=self.num_in + 1)
        band_bins = [np.where((f >= band_edges[b]) & (f < band_edges[b + 1]))[0] for b in range(self.num_in)]

        # Preallocate dialogue mask matrix (same shape as STFT frames)
        dialogue_time_weights = np.zeros(num_frames, dtype=np.float32)

        # Batch forward pass: compute feature vectors and query dialog.net
        print("[*] Running native FANN neural dialogue forward pass...")
        step = max(1, num_frames // 20)
        for i in range(num_frames):
            frame_features = np.zeros(self.num_in, dtype=np.float32)
            for b in range(self.num_in):
                idx = band_bins[b]
                if len(idx) > 0:
                    pow_l = np.sum(np.abs(Zxx_l[idx, i]) ** 2)
                    pow_r = np.sum(np.abs(Zxx_r[idx, i]) ** 2)
                    pow_mid = np.sum(np.abs(Zxx_mid[idx, i]) ** 2)
                    # Mid-to-total coherence feature normalized between -1 and +1
                    tot = pow_l + pow_r + 1e-9
                    frame_features[b] = np.clip((pow_mid - (tot * 0.5)) / (tot * 0.5 + 1e-9), -1.0, 1.0)

            dialogue_time_weights[i] = self.predict_mask(frame_features)
            if i % step == 0 or i == num_frames - 1:
                pct = (i + 1) / num_frames * 100.0
                print(f"    Progress: {pct:5.1f}% ({i+1}/{num_frames} frames)", end='\r')

        print("\n[+] Neural mask calculation complete! Synthesizing 5.1 surround soundstage...")

        # Interpolate frame weights back to sample domain with smooth windowing
        sample_weights = np.interp(
            np.arange(total_samples),
            np.linspace(0, total_samples, num_frames),
            dialogue_time_weights
        ).astype(np.float32)

        # Smooth mask with 15ms moving average to prevent clipping/pumping
        smooth_len = int(0.015 * sr)
        smooth_kernel = np.ones(smooth_len, dtype=np.float32) / smooth_len
        sample_weights = np.convolve(sample_weights, smooth_kernel, mode='same')
        sample_weights = np.clip(sample_weights, 0.0, 1.0)

        # 3. Channel Matrix Synthesis
        # Center: Extracted speech from Mid channel
        center = mid * sample_weights * 1.15

        # Front L & R: Front stereo minus center speech pocket
        pocket_dip = sample_weights * (1.0 - divergence)
        l_front = l_in - 0.5 * mid * pocket_dip
        r_front = r_in - 0.5 * mid * pocket_dip

        # LFE Subwoofer (<120 Hz 4th-order Butterworth low-pass filter)
        sos_lfe = signal.butter(4, 120.0 / (sr / 2.0), btype='lowpass', output='sos')
        mono_bass = (l_in + r_in) * 0.5
        lfe = signal.sosfilt(sos_lfe, mono_bass) * 1.414 * lfe_gain

        # Surrounds (Ls & Rs): Diffuse side ambience with asymmetric Haas delays
        sos_shelf = signal.butter(2, 7000.0 / (sr / 2.0), btype='lowpass', output='sos')
        ambience = side * (1.0 - sample_weights * 0.5)

        delay_ls = int(0.015 * sr)
        ls = np.zeros_like(ambience)
        ls[delay_ls:] = ambience[:-delay_ls]
        ls = signal.sosfilt(sos_shelf, ls) * 0.707 * space

        delay_rs = int(0.018 * sr)
        rs = np.zeros_like(ambience)
        rs[delay_rs:] = ambience[:-delay_rs]
        rs = signal.sosfilt(sos_shelf, rs) * 0.707 * space

        # Assemble 6 channels: [L, R, C, LFE, Ls, Rs]
        channels_51 = [l_front, r_front, center, lfe, ls, rs]
        max_p = max(np.max(np.abs(ch)) for ch in channels_51)
        print(f"[*] 5.1 Raw Peak: {max_p:.4f} ({20*np.log10(max(max_p, 1e-6)):.2f} dBFS)")
        if max_p > 0.94:
            scale = 0.94 / max_p
            print(f"[*] Scaling headroom by {scale:.4f}...")
            channels_51 = [ch * scale for ch in channels_51]

        audio_51 = np.stack(channels_51, axis=1).astype(np.float32)

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        sf.write(output_path, audio_51, sr)
        print(f"[+] Done! Successfully exported 6-channel 5.1 master to: {output_path}")
        return output_path

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Native Linux Halo Neural Upmixer (Zero Wine)")
    parser.add_argument("--input", "-i", required=True, help="Input stereo audio file")
    parser.add_argument("--output", "-o", required=True, help="Output 5.1 multichannel audio file")
    parser.add_argument("--divergence", type=float, default=0.5, help="Front L/C/R divergence (0.0 to 1.0)")
    parser.add_argument("--space", type=float, default=0.85, help="Surround space spread (0.0 to 1.0)")
    args = parser.parse_args()

    engine = HaloNativeEngine()
    engine.process_stereo_file(args.input, args.output, divergence=args.divergence, space=args.space)

if __name__ == "__main__":
    main()
