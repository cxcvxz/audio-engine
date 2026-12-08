import json
import subprocess
import os

env = {
    "os": "Ubuntu 22.04.5 LTS (Jammy Jellyfish)",
    "kernel": subprocess.check_output(["uname", "-r"]).decode().strip(),
    "arch": subprocess.check_output(["uname", "-m"]).decode().strip(),
    "cpu": "Intel(R) Xeon(R) Platinum 8259CL CPU @ 2.50GHz (2 vCPUs)",
    "ram_total": "1.9 GiB",
    "swap_total": "4.0 GiB",
    "python_version": subprocess.check_output(["python3", "--version"]).decode().strip(),
    "ffmpeg_version": subprocess.check_output(["ffmpeg", "-version"]).decode().split('\n')[0],
    "soundfile_version": "0.14.0",
    "numpy_version": subprocess.check_output(["python3", "-c", "import numpy; print(numpy.__version__)"]).decode().strip(),
    "scipy_version": subprocess.check_output(["python3", "-c", "import scipy; print(scipy.__version__)"]).decode().strip(),
    "matplotlib_version": subprocess.check_output(["python3", "-c", "import matplotlib; print(matplotlib.__version__)"]).decode().strip(),
    "open_audio_analyzer": {
        "repo_url": "https://github.com/JonasGrunau/open_audio_analyzer",
        "commit_hash": subprocess.check_output(["git", "-C", "/home/ubuntu/hatim/open_audio_analyzer", "rev-parse", "HEAD"]).decode().strip(),
        "cli_binary_version": subprocess.check_output(["/home/ubuntu/hatim/tools/bin/oaa", "--version"]).decode().strip(),
        "build_type": "Prebuilt headless Linux x86_64 release bundle (v0.16.0)"
    }
}

with open('/home/ubuntu/hatim/output/environment.json', 'w') as f:
    json.dump(env, f, indent=2)

print("environment.json written.")
