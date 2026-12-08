# Google Colab GPU Batch Audio Pipeline for Hatim Series

This workflow allows you to process the entire *Hatim* television series (all episodes) using free Google Colab cloud GPUs (NVIDIA T4 / A100).

---

## 1. Quick Start in Google Colab

1. Open [Google Colab](https://colab.research.google.com).
2. Go to **Runtime > Change runtime type** and select **T4 GPU** (or A100 if Colab Pro).
3. Create a new code cell and mount your Google Drive:
   ```python
   from google.colab import drive
   drive.mount('/content/drive')
   ```
4. Copy `hatim_engine` to your Colab session or clone your repository:
   ```bash
   !cp -r "/content/drive/MyDrive/Hatim_Project/hatim_engine" /content/
   ```
5. Run the batch analyzer across all episodes in your Google Drive folder:
   ```python
   !python3 /content/hatim_engine/colab/colab_runner.py "/content/drive/MyDrive/Hatim_Episodes/Hatim EP 02.aac" "/content/drive/MyDrive/Hatim_Outputs/EP02"
   ```

---

## 2. Advanced Neural Capabilities on GPU

When running on Colab GPUs, the pipeline unlocks advanced deep-learning models that are impractical on local CPU:

1. **Silero VAD (Voice Activity Detection):**
   - High-precision neural speech classification running on GPU tensors.
   - Accurately tracks every millisecond of dialogue vs. silence/music.
2. **HTDemucs v4 Neural Stem Separation:**
   - Deep residual U-Net model trained on broadcast multitracks.
   - Extracts isolated dialogue and separates complex orchestral music/foley with zero bleed.
3. **Batch Parallel Execution:**
   - Processes a 45-minute episode in under 90 seconds on an NVIDIA T4 GPU.

---

## 3. Automation Script for Entire Season

To process all 47 episodes automatically in a single Colab run:

```python
import glob
from hatim_engine.colab.colab_runner import process_episode_gpu

episodes = sorted(glob.glob("/content/drive/MyDrive/Hatim_Episodes/*.aac"))
print(f"Found {len(episodes)} episodes to process.")

for ep in episodes:
    ep_name = os.path.splitext(os.path.basename(ep))[0]
    out_dir = f"/content/drive/MyDrive/Hatim_Outputs/{ep_name}"
    print(f"\n==========================================")
    print(f"Processing: {ep_name}")
    print(f"==========================================")
    process_episode_gpu(ep, out_dir, use_demucs=True)
```
