import json
import shutil
import subprocess

import pytest

from src.project_assembly import AssemblyRequest, render_assembly


def test_assembly_rejects_unbounded_or_empty_request():
    for entries in [[], [{'clip_id': 'demo', 'title': 'Demo'}], [{'clip_id': 'demo', 'title': 'Demo'}] * 21]:
        with pytest.raises(ValueError):
            AssemblyRequest(title='Highlights', entries=entries)


def test_assembly_keeps_order_adds_silence_and_normalizes_frame(tmp_path):
    if not shutil.which('ffmpeg'):
        pytest.skip('ffmpeg required')
    inputs = []
    for index, size in enumerate(['320x180', '180x320']):
        path = tmp_path / f'input-{index}.mp4'
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', f'color=c={"red" if index == 0 else "blue"}:size={size}:r=12:d=1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-y', str(path)], check=True)
        inputs.append({'path': str(path), 'title': f'Chapter {index + 1}'})
    output, chapters, duration = render_assembly(inputs, 'landscape', tmp_path, 'demo-render')
    assert 1.9 <= duration <= 2.2
    assert chapters[0] == {'start': 0.0, 'title': 'Chapter 1'}
    assert .95 <= chapters[1]['start'] <= 1.1
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(output)]))
    video = next(stream for stream in info['streams'] if stream['codec_type'] == 'video')
    assert (video['width'], video['height']) == (1920, 1080)
    assert any(stream['codec_type'] == 'audio' for stream in info['streams'])
    # Confirm the two source frames really retain their order and colors.
    for second, channel in [(.2, 0), (1.2, 2)]:
        rgb = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', str(second), '-i', str(output), '-frames:v', '1', '-vf', 'crop=2:2:960:540', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
        assert rgb[channel] > 200 and rgb[2 if channel == 0 else 0] < 50
