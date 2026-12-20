"""Only built-in, reviewed alerts are eligible for the persistent local voice cache."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import wave


def phrases():
    path = Path(__file__).resolve().parents[1] / 'frontend' / 'src' / 'audio' / 'alertPhrases.json'
    return tuple(json.loads(path.read_text('utf8')).values()) if path.is_file() else ()


def wav_bytes(pcm, rate):
    data = BytesIO()
    with wave.open(data, 'wb') as audio:
        audio.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        audio.writeframes(pcm)
    return data.getvalue()


class AlertCache:
    def __init__(self, directory, revision, speaker, allowed):
        self.directory = Path(directory)
        self.directory.mkdir(exist_ok=True, parents=True)
        self.namespace = f'qwen-alert-v3/{revision}/{speaker}/'
        self.allowed = frozenset(allowed)
        self.saved = {}

    def path(self, phrase):
        return self.directory / (sha256((self.namespace + phrase).encode()).hexdigest() + '.wav')

    def get(self, phrase):
        if phrase not in self.allowed:
            return None
        if phrase not in self.saved:
            try:
                path = self.path(phrase)
                if not 44 < path.stat().st_size <= 4_000_000:
                    return None
                with wave.open(str(path), 'rb') as audio:
                    rate = audio.getframerate()
                    if audio.getnchannels() != 1 or audio.getsampwidth() != 2 or not 16000 <= rate <= 48000:
                        return None
                    pcm = audio.readframes(audio.getnframes())
                    if not pcm or len(pcm) != audio.getnframes()*2:
                        return None
                    self.saved[phrase] = (pcm, rate)
            except (OSError, wave.Error, EOFError, ValueError):
                return None
        return self.saved[phrase]

    def put(self, phrase, pcm, rate):
        if phrase not in self.allowed or not pcm or len(pcm) % 2 or len(pcm) > 3_999_956:
            return
        self.saved[phrase] = (pcm, rate)
        with tempfile.NamedTemporaryFile(dir=self.directory, suffix='.part', delete=False) as writer:
            path = Path(writer.name)
            writer.write(wav_bytes(pcm, rate))
        try:
            os.replace(path, self.path(phrase))
        finally:
            path.unlink(missing_ok=True)
