# Colab (no GPU needed)

```bash
git clone https://github.com/GauravSamrat/abundance-motion-studio.git   # after Episode 03 is pushed
cd abundance-motion-studio
pip -q install "Pillow==13.0.0" "numpy>=1.26" soundfile onnxruntime huggingface-hub "supertonic==1.3.1"
apt-get -qq install -y ffmpeg libfribidi0
cd projects/abundance_future_ep03

EP03_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration   # downloads Supertonic 3
python make_episode.py --stage project      # real durations, stems, project JSONs
python -m unittest discover -s tests -v
python validate.py
python render_episode.py --preset draft     # output/draft/
python validate.py
```
Listen to the draft and tick `narration_inspection.md`. To redo one line, delete its WAV in `audio/narration/`, then run the narration and project stages again.

After the owner approves: `python render_episode.py --preset final` (1080x1920), then `python validate.py`.

`--stage art` and `--stage text` are only needed after changing art or text (`config/shots.json`).
