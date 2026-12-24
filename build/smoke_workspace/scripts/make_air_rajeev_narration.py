
from pathlib import Path
from supertonic import TTS

text = Path('projects/air_rajeev_hostel.txt').read_text(encoding='utf-8')
output_path = Path('audio/air_rajeev_narration.wav')

# Initialize Supertonic
tts = TTS(auto_download=True)
style = tts.get_voice_style(voice_name='M1') # Ep02 mein M1/F1 use hota hai

# Synthesize
wav, duration = tts.synthesize(text, voice_style=style, lang='hi', speed=1.0)
tts.save_audio(wav, str(output_path))
print(f'Narration saved at {output_path}')
