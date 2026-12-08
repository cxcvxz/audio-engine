import soundfile as sf
import numpy as np
import os

def extract_excerpts():
    flac_path = "/home/ubuntu/hatim/Hatim_EP_01.flac"
    excerpts_dir = "/home/ubuntu/hatim/output/excerpts"
    os.makedirs(excerpts_dir, exist_ok=True)
    
    # Excerpts to extract:
    # 1. Dialogue scene (both active): t = 160s, dur = 15s
    # 2. Action / Effects scene (both active): t = 360s, dur = 15s
    # 3. Music passage (both active): t = 530s, dur = 15s
    # 4. Long Left-dropout scene (Right active, Left silent): t = 1000s, dur = 15s
    # 5. Transition into dropout: t = 220s, dur = 15s
    
    scenes = [
        {"id": "01_dialogue_both_active", "start": 160.0, "dur": 15.0},
        {"id": "02_action_fx_both_active", "start": 360.0, "dur": 15.0},
        {"id": "03_music_both_active", "start": 530.0, "dur": 15.0},
        {"id": "04_dropout_right_only", "start": 1000.0, "dur": 15.0},
        {"id": "05_transition_into_dropout", "start": 220.0, "dur": 15.0}
    ]
    
    sr = 44100
    with sf.SoundFile(flac_path) as f:
        for sc in scenes:
            f.seek(int(sc["start"] * sr))
            chunk = f.read(int(sc["dur"] * sr), dtype='float32')
            
            # 1. Original stereo
            stereo_path = os.path.join(excerpts_dir, f"{sc['id']}_stereo.wav")
            sf.write(stereo_path, chunk, sr)
            
            # 2. Isolated Left (mono file)
            left_path = os.path.join(excerpts_dir, f"{sc['id']}_left.wav")
            sf.write(left_path, chunk[:, 0], sr)
            
            # 3. Isolated Right (mono file)
            right_path = os.path.join(excerpts_dir, f"{sc['id']}_right.wav")
            sf.write(right_path, chunk[:, 1], sr)
            
            print(f"Extracted excerpt: {sc['id']}")

if __name__ == "__main__":
    extract_excerpts()
