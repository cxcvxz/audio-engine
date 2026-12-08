import soundfile as sf
import numpy as np
import os

def create_previews():
    previews_dir = "/home/ubuntu/hatim/phase9/previews"
    mixes_dir = "/home/ubuntu/hatim/phase9/mixes"
    orig_file = "/home/ubuntu/hatim/Hatim_EP_01.flac"
    os.makedirs(previews_dir, exist_ok=True)
    
    # 4 Representative Scenes:
    # 1. Dialogue Scene (both active): t = 160.0s, dur = 20.0s
    # 2. Action / FX Scene (both active): t = 360.0s, dur = 20.0s
    # 3. Music Scene (both active): t = 530.0s, dur = 20.0s
    # 4. Transition into Inactive Scene: t = 45.0s, dur = 20.0s
    scenes = [
        {"name": "dialogue_comparison", "start": 160.0, "dur": 20.0},
        {"name": "action_comparison", "start": 360.0, "dur": 20.0},
        {"name": "music_comparison", "start": 530.0, "dur": 20.0},
        {"name": "transition_comparison", "start": 45.0, "dur": 20.0}
    ]
    
    tracks_to_include = [
        ("orig", orig_file),
        ("m1_conservative", os.path.join(mixes_dir, "01_conservative_restoration.wav")),
        ("m2_dialogue", os.path.join(mixes_dir, "02_dialogue_focused.wav")),
        ("m3_remix", os.path.join(mixes_dir, "03_intelligent_multitrack_remix.wav")),
        ("m4_adaptive", os.path.join(mixes_dir, "04_adaptive_fusion.wav")),
        ("m5_mono", os.path.join(mixes_dir, "05_mono_broadcast_optional.wav"))
    ]
    
    sr = 44100
    for sc in scenes:
        start_frame = int(sc["start"] * sr)
        dur_frames = int(sc["dur"] * sr)
        
        # We will extract each track for this scene
        for label, path in tracks_to_include:
            with sf.SoundFile(path) as f:
                f.seek(start_frame)
                audio = f.read(dur_frames, dtype='float32')
                out_path = os.path.join(previews_dir, f"{sc['name']}_{label}.wav")
                sf.write(out_path, audio, sr, subtype='PCM_24')
                
        # Also create a combined preview: 5s Original -> 5s Mix01 -> 5s Mix02 -> 5s Mix03
        combined_audio = []
        seg_frames = int(5.0 * sr)
        labels_seq = [
            ("orig", 0),
            ("m1_conservative", 1),
            ("m2_dialogue", 2),
            ("m3_remix", 3)
        ]
        for label, seg_idx in labels_seq:
            path = dict(tracks_to_include)[label]
            with sf.SoundFile(path) as f:
                f.seek(start_frame + seg_idx * seg_frames)
                part = f.read(seg_frames, dtype='float32')
                combined_audio.append(part)
        combined_audio = np.vstack(combined_audio)
        out_comp = os.path.join(previews_dir, f"{sc['name']}.wav")
        sf.write(out_comp, combined_audio, sr, subtype='PCM_24')
        print(f"Created scene preview: {sc['name']}")

if __name__ == '__main__':
    create_previews()
