import os
import subprocess
import numpy as np
from typing import Dict, Optional

class ExporterService:
    """Manages high-fidelity FFmpeg multi-stream encoding pipes for FLAC, MP3, and Stems."""
    def __init__(self, sample_rate: int = 44100):
        self.sr = sample_rate

    def open_master_encoder(self, out_mp3: str, out_flac: str, metadata: Optional[Dict[str, str]] = None) -> subprocess.Popen:
        """Opens a simultaneous encoder pipe for Master MP3 (320k) and Master FLAC."""
        meta_args = []
        if metadata:
            for k, v in metadata.items():
                meta_args.extend(["-metadata", f"{k}={v}"])

        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-f", "f32le", "-ar", str(self.sr), "-ac", "2", "-i", "-",
            "-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3",
            *meta_args, out_mp3,
            "-c:a", "flac", "-compression_level", "8",
            *meta_args, out_flac
        ]
        return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def open_mono_stem_encoder(self, out_flac: str, title: str) -> subprocess.Popen:
        """Opens an encoder pipe for 24-bit/16-bit Mono FLAC."""
        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-f", "f32le", "-ar", str(self.sr), "-ac", "1", "-i", "-",
            "-c:a", "flac", "-compression_level", "8",
            "-metadata", f"title={title}",
            out_flac
        ]
        return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def open_stereo_stem_encoder(self, out_flac: str, title: str) -> subprocess.Popen:
        """Opens an encoder pipe for Stereo FLAC."""
        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-f", "f32le", "-ar", str(self.sr), "-ac", "2", "-i", "-",
            "-c:a", "flac", "-compression_level", "8",
            "-metadata", f"title={title}",
            out_flac
        ]
        return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
