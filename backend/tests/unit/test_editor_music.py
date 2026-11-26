import hashlib
from pathlib import Path
import subprocess
import wave

import numpy as np
import pytest

from src import editor_music
from src.editor_document import EditDocument, render_document
from src.editor_music import import_music, speech_intervals, validate_music


def audio_file(path: Path, seconds=3):
    samples = np.arange(round(seconds * 48000)) / 48000
    pcm = (np.sin(samples * 2 * np.pi * 880) * 12000).astype('<i2')
    with wave.open(str(path), 'wb') as audio:
        audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(48000); audio.writeframes(pcm.tobytes())


@pytest.fixture
def music(tmp_path, monkeypatch):
    monkeypatch.setattr(editor_music, 'music_enabled', lambda: True)
    audio_file(tmp_path / 'track.wav')
    return import_music(tmp_path / 'track.wav', tmp_path, 'Demo music.wav')


def draft(music, **changes):
    return EditDocument.model_validate({
        'segments': [{'id': 'main', 'start': 0, 'end': 3}, {'id': 'replay', 'start': 1, 'end': 2}],
        'words': [{'id': 'speech', 'start': 1, 'end': 2, 'text': 'Demo speech'}],
        'captions': {'enabled': False}, 'framing': {'aspect': 'original', 'fit': 'contain'},
        'music': {**music, 'volume': .5, 'fadeIn': 0, 'fadeOut': 0, 'duckVolume': .2}, **changes,
    })


def test_import_owns_and_normalizes_audio_and_rejects_forged_duration(tmp_path, music):
    doc = draft(music)
    path = validate_music(tmp_path, doc)
    with wave.open(str(path), 'rb') as track:
        assert (track.getnchannels(), track.getframerate(), track.getsampwidth()) == (2, 48000, 2)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == music['track']
    assert (tmp_path / 'track.wav').exists()
    assert import_music(tmp_path / 'track.wav', tmp_path, 'Demo music.wav')['track'] == music['track']
    with pytest.raises(ValueError, match='duration changed'):
        validate_music(tmp_path, draft({**music, 'duration': 4}))
    with pytest.raises(ValueError, match='unavailable'):
        validate_music(tmp_path / 'another-session', doc)
    assert not list((tmp_path / 'music').glob('.import-*'))


def test_no_network_formats_or_symlink_music(tmp_path, music):
    with pytest.raises(ValueError, match='Choose'):
        import_music(tmp_path / 'track.wav', tmp_path, 'playlist.m3u8')
    path = tmp_path / 'music' / (music['track'] + '.wav')
    path.unlink(); path.symlink_to(tmp_path / 'track.wav')
    with pytest.raises(ValueError, match='unavailable'):
        validate_music(tmp_path, draft(music))


def test_speech_envelope_maps_replays_and_ignores_muted_original(music):
    assert speech_intervals(draft(music)) == [(1, 2), (3, 4)]
    assert speech_intervals(draft(music, muted=True)) == []
    assert speech_intervals(draft(music), has_audio=False) == []
    for patch in [{'track': '../other'}, {'offset': 3}, {'duckVolume': float('nan')}, {'duration': 601}]:
        with pytest.raises(ValueError):
            EditDocument.model_validate({**draft(music).model_dump(), "music": {**music, **patch}})


@pytest.mark.parametrize('source_audio,muted', [(True, False), (True, True), (False, False)])
def test_real_mix_ducks_speech_and_replay_but_not_silent_original(tmp_path, music, source_audio, muted):
    args = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=blue:s=160x90:r=30:d=3']
    if source_audio:
        args += ['-f', 'lavfi', '-i', 'sine=f=220:r=48000:d=3']
    subprocess.run(args + ['-c:v', 'libx264', '-c:a', 'aac', str(tmp_path / 'clean.mp4')], check=True, capture_output=True)
    render_document(tmp_path, 'music-demo', draft(music, muted=muted), 'reels')
    pcm = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(tmp_path / 'export-music-demo.mp4'), '-vn', '-ac', '2', '-ar', '48000', '-f', 'f32le', '-']), dtype='<f4').reshape(-1, 2)[:, 0]
    def amplitude(start):
        window = pcm[round(start * 48000):round((start + .2) * 48000)]
        return abs(np.sum(window * np.exp(-2j * np.pi * 880 * np.arange(len(window)) / 48000))) / len(window)
    baseline = amplitude(.4)
    expected = .2 if source_audio and not muted else 1
    assert baseline == pytest.approx(12000 / 32768 * .5 / 2, abs=.003)
    assert amplitude(1.3) / baseline == pytest.approx(expected, abs=.04)
    assert amplitude(3.3) / baseline == pytest.approx(expected, abs=.04)
    assert 4 <= len(pcm) / 48000 <= 4.06
    assert not list(tmp_path.glob('music-duck-*.txt'))


def test_nonlooping_offset_and_fades_end_cleanly(tmp_path, music):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=blue:s=160x90:r=30:d=3', '-c:v', 'libx264', str(tmp_path / 'clean.mp4')], check=True, capture_output=True)
    doc = draft({**music, 'offset': 2, 'loop': False, 'fadeIn': .2, 'fadeOut': .2, 'volume': .5})
    # draft() sets defaults for comparison tests; explicitly retain these fades.
    doc.music.fadeIn = doc.music.fadeOut = .2
    render_document(tmp_path, 'fade-demo', doc, 'reels')
    pcm = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(tmp_path / 'export-fade-demo.mp4'), '-vn', '-ac', '2', '-ar', '48000', '-f', 'f32le', '-']), dtype='<f4').reshape(-1, 2)[:, 0]
    rms = lambda start, end: float(np.sqrt(np.mean(pcm[round(start * 48000):round(end * 48000)] ** 2)))
    assert rms(.01, .04) < rms(.4, .5) * .3
    assert rms(.96, .99) < rms(.4, .5) * .3
    assert rms(1.2, 2.2) < .001
