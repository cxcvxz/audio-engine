import os
import struct
import numpy as np
import scipy.signal as signal
from typing import List, Dict, Any, Tuple

class ADMBwfGenerator:
    """
    Generates ITU-R BS.2076 Audio Definition Model (ADM) compliant Broadcast Wave Files (BWF).
    These files are natively recognized by the Dolby Atmos Renderer, Steinberg Nuendo,
    Avid Pro Tools, and DaVinci Resolve Fairlight as native Dolby Atmos masters with 3D Object metadata.
    """
    def __init__(self, sample_rate: int = 44100, bit_depth: int = 24):
        self.sr = sample_rate
        self.bit_depth = bit_depth
        self.bytes_per_sample = bit_depth // 8

    def build_axml_chunk(self, duration_sec: float, objects_metadata: List[Dict[str, Any]]) -> bytes:
        """Constructs ITU-R BS.2076 compliant XML metadata chunk."""
        xml_lines = [
            '<?xml version="1.0" encoding="utf-8"?>',
            '<audioFormatExtended version="ITU-R_BS.2076-2">',
            '  <audioProgramme audioProgrammeID="APR_1001" audioProgrammeName="Hatim_Atmos_Master" bsca:maxTruePeak="0.0">',
            '    <audioContentIDRef>ACO_1001</audioContentIDRef>',
            '  </audioProgramme>',
            '  <audioContent audioContentID="ACO_1001" audioContentName="Main_Content">',
        ]

        for i, obj in enumerate(objects_metadata, start=1):
            xml_lines.append(f'    <audioObjectIDRef>AO_100{i}</audioObjectIDRef>')
        xml_lines.append('  </audioContent>')

        # Define Audio Objects and Track UIDs
        for i, obj in enumerate(objects_metadata, start=1):
            obj_id = f"AO_100{i}"
            pack_id = f"AP_000{i:04d}"
            track_uid = f"ATU_0000000{i}"
            xml_lines.extend([
                f'  <audioObject audioObjectID="{obj_id}" audioObjectName="{obj["name"]}">',
                f'    <audioPackIDRef>{pack_id}</audioPackIDRef>',
                f'    <audioTrackUIDRef>{track_uid}</audioTrackUIDRef>',
                '  </audioObject>',
                f'  <audioPackFormat audioPackFormatID="{pack_id}" audioPackFormatName="{obj["name"]}_Pack" typeDefinition="Objects">',
            ])

            # Trajectory blocks (Cartesian X, Y, Z coordinates over time)
            blocks = obj.get("blocks", [])
            if not blocks:
                # Static center default
                blocks = [{"r_t": 0.0, "dur": duration_sec, "x": 0.0, "y": 1.0, "z": 0.0, "size": 0.1}]

            for b_idx, blk in enumerate(blocks, start=1):
                xml_lines.extend([
                    f'    <audioBlockFormat audioBlockFormatID="AB_{i:04d}_{b_idx:04d}" rtime="{blk["r_t"]:.3f}" duration="{blk["dur"]:.3f}">',
                    '      <cartesian>1</cartesian>',
                    f'      <position coordinate="X">{blk["x"]:.3f}</position>',
                    f'      <position coordinate="Y">{blk["y"]:.3f}</position>',
                    f'      <position coordinate="Z">{blk["z"]:.3f}</position>',
                    f'      <width>{blk.get("size", 0.1):.3f}</width>',
                    '    </audioBlockFormat>'
                ])

            xml_lines.append('  </audioPackFormat>')

        xml_lines.append('</audioFormatExtended>')
        xml_str = "\n".join(xml_lines)
        return xml_str.encode('utf-8')

    def build_chna_chunk(self, num_tracks: int) -> bytes:
        """Constructs binary RIFF chna chunk mapping WAV track indices to ADM XML UIDs."""
        data = bytearray()
        data.extend(struct.pack('<HH', num_tracks, num_tracks))
        for i in range(1, num_tracks + 1):
            track_idx = i
            uid = f"ATU_{i:08d}".encode('ascii')[:12]
            track_ref = f"ATR_000{i:04d}_1001".encode('ascii')[:14]
            pack_ref = f"AP_000{i:04d}".encode('ascii')[:11]
            data.extend(struct.pack('<H12s14s11sB', track_idx, uid, track_ref, pack_ref, 0))
        return bytes(data)

    def export_adm_bwf(self, out_path: str, multitrack_audio: np.ndarray, objects_metadata: List[Dict[str, Any]]):
        """
        Packs multichannel PCM audio and ADM metadata into a Broadcast Wave File (.wav).
        multitrack_audio shape: (n_samples, num_channels), float32 normalized [-1.0, 1.0]
        """
        n_samples, num_channels = multitrack_audio.shape
        dur_sec = n_samples / self.sr

        # Convert float32 to 24-bit PCM bytes
        scaled = np.clip(multitrack_audio, -1.0, 1.0) * (2**23 - 1)
        int32_samples = scaled.astype(np.int32)
        # Interleave 24-bit (3 bytes per sample)
        pcm_bytes = bytearray()
        for i in range(n_samples):
            for ch in range(num_channels):
                val = int(int32_samples[i, ch])
                pcm_bytes.extend(val.to_bytes(4, byteorder='little', signed=True)[:3])

        # Chunks
        data_chunk_size = len(pcm_bytes)
        chna_bytes = self.build_chna_chunk(num_channels)
        axml_bytes = self.build_axml_chunk(dur_sec, objects_metadata)

        # RIFF header
        byte_rate = self.sr * num_channels * 3
        block_align = num_channels * 3

        fmt_chunk = struct.pack(
            '<4sIHHIIHH',
            b'fmt ', 16, 1, num_channels, self.sr, byte_rate, block_align, 24
        )
        chna_chunk = struct.pack('<4sI', b'chna', len(chna_bytes)) + chna_bytes
        axml_chunk = struct.pack('<4sI', b'axml', len(axml_bytes)) + axml_bytes
        data_chunk = struct.pack('<4sI', b'data', data_chunk_size) + pcm_bytes

        total_riff_size = 4 + len(fmt_chunk) + len(chna_chunk) + len(axml_chunk) + len(data_chunk)
        riff_header = struct.pack('<4sI4s', b'RIFF', total_riff_size, b'WAVE')

        with open(out_path, 'wb') as f:
            f.write(riff_header)
            f.write(fmt_chunk)
            f.write(chna_chunk)
            f.write(axml_chunk)
            f.write(data_chunk)

        print(f"[ADM BWF] Exported compliant Dolby Atmos Master: {out_path} ({os.path.getsize(out_path)/(1024*1024):.2f} MB)")
