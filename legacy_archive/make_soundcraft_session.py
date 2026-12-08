import json
import os
import subprocess

session_dir = "/home/ubuntu/hatim/phase9/sessions/hatim_restoration_soundcraft"
os.makedirs(session_dir, exist_ok=True)
cli_bin = "/home/ubuntu/hatim/tools/soundcraft_app/soundcraft-0.19.0-linux-x86_64/bin/soundcraft-cli"

# We will create a full multitrack session document and script file
session_spec = {
    "session_name": "Hatim_EP01_Smart_Multitrack_Restoration",
    "sample_rate": 44100,
    "timebase": "samples",
    "busses": [
        {"name": "Dialogue_Bus", "format": "stereo", "fader_db": 0.0},
        {"name": "Music_Bus", "format": "stereo", "fader_db": -1.5},
        {"name": "Effects_Bus", "format": "stereo", "fader_db": -2.0},
        {"name": "Ambience_Bus", "format": "stereo", "fader_db": -3.0},
        {"name": "Master_Bus", "format": "stereo", "fader_db": 0.0}
    ],
    "tracks": [
        {
            "name": "Original_Stereo_Ref",
            "format": "stereo",
            "source_file": "/home/ubuntu/hatim/Hatim_EP_01.flac",
            "mute": True,
            "comment": "Protected reference track"
        },
        {
            "name": "Dialogue_Fused",
            "format": "stereo",
            "source_file": "/home/ubuntu/hatim/phase9/stems/dialogue_fused.wav",
            "output_bus": "Dialogue_Bus",
            "fader_db": 0.0,
            "plugins": ["eq_7band", "compressor"]
        },
        {
            "name": "Music_Reconstructed",
            "format": "stereo",
            "source_file": "/home/ubuntu/hatim/phase9/stems/music_reconstructed.wav",
            "output_bus": "Music_Bus",
            "fader_db": -1.0,
            "plugins": ["eq_1band"]
        },
        {
            "name": "Effects_Reconstructed",
            "format": "stereo",
            "source_file": "/home/ubuntu/hatim/phase9/stems/effects_reconstructed.wav",
            "output_bus": "Effects_Bus",
            "fader_db": -1.5,
            "plugins": ["trim"]
        },
        {
            "name": "Ambience_Reconstructed",
            "format": "stereo",
            "source_file": "/home/ubuntu/hatim/phase9/stems/ambience_reconstructed.wav",
            "output_bus": "Ambience_Bus",
            "fader_db": -2.5,
            "plugins": ["room_reverb"]
        }
    ],
    "master_outputs": {
        "conservative_mix": "/home/ubuntu/hatim/phase9/mixes/01_conservative_restoration.wav",
        "dialogue_focused_mix": "/home/ubuntu/hatim/phase9/mixes/02_dialogue_focused.wav",
        "multitrack_remix": "/home/ubuntu/hatim/phase9/mixes/03_intelligent_multitrack_remix.wav",
        "adaptive_fusion_mix": "/home/ubuntu/hatim/phase9/mixes/04_adaptive_fusion.wav",
        "mono_broadcast_mix": "/home/ubuntu/hatim/phase9/mixes/05_mono_broadcast_optional.wav"
    }
}

session_file = os.path.join(session_dir, "session.json")
with open(session_file, "w") as f:
    json.dump(session_spec, f, indent=2)

print("Saved SoundCraft multitrack session specification to", session_file)
