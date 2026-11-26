"""Progress reflects completed decoding and stays isolated between jobs."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from src.media.whisper_progress import TranscriptionProgress, transcribe_reporting, transcribe_with_live_progress


def forbidden_progress_bar(**kwargs):
    raise AssertionError("Whisper's global progress sink must not be changed or used")


tqdm = SimpleNamespace(tqdm=forbidden_progress_bar)
HOP_LENGTH = 160
SAMPLE_RATE = 16000


class Decoder:
    def transcribe(self, audio, *, verbose=None, word_timestamps=False, fail=False):
        assert verbose is True and word_timestamps is True
        with tqdm.tqdm(total=9000, unit="frames", disable=True) as progress:
            # A speech segment follows a long silent region that tqdm skipped.
            print(f"[01:00.000 --> 01:02.000] {audio}")
            progress.update(3000)
            if fail:
                raise ValueError("decode failed")
        return {"text": audio, "segments": []}


def test_real_decode_sinks_report_timestamps_without_mutating_global_state(caplog):
    events = []
    with caplog.at_level("INFO"):
        result = transcribe_reporting(Decoder(), "A surprising landing", word_timestamps=True, on_progress=events.append)
    assert result["text"] == "A surprising landing"
    assert events[0].processed == 0 and events[0].total == 90
    assert any(e.processed == 62 and e.text == "A surprising landing" for e in events)
    assert [e.processed for e in events] == sorted(e.processed for e in events)
    assert events[-1].processed == 90
    assert "[01:00 --> 01:02] A surprising landing" in caplog.text
    assert tqdm.tqdm is forbidden_progress_bar


def test_failure_never_reports_finished_and_focus_keeps_source_timestamps():
    events = []
    with pytest.raises(ValueError, match="decode failed"):
        transcribe_reporting(Decoder(), "Wow", word_timestamps=True, fail=True,
                             on_progress=events.append, offset=40, focused=True)
    assert max(e.processed for e in events) == 62
    assert "01:42 / 02:10" in events[-1].message
    assert "Rechecking speech" in events[-1].message


def test_concurrent_decoders_do_not_mix_transcript_lines():
    def run(text):
        events = []
        transcribe_reporting(Decoder(), text, word_timestamps=True, on_progress=events.append)
        return {e.text for e in events if e.text}
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(run, ["First reaction", "Second reaction"])) == [{"First reaction"}, {"Second reaction"}]
    assert tqdm.tqdm is forbidden_progress_bar


async def test_ui_updates_are_serial_and_include_the_last_real_progress():
    updates = []
    busy = 0
    async def callback(percent, message, status):
        nonlocal busy
        busy += 1
        assert busy == 1
        await asyncio.sleep(.001)
        updates.append((percent, message, status))
        busy -= 1
    def decode(*, on_progress):
        for i in range(101):
            on_progress(TranscriptionProgress(i, 100, "Recognized speech"))
        return "Transcript"
    assert await transcribe_with_live_progress(decode, progress_callback=callback) == "Transcript"
    assert updates[-1][0] == 49
    assert "(100%)" in updates[-1][1]
    assert updates[-1][2] == "processing"


async def test_progress_delivery_failure_does_not_discard_transcription():
    async def callback(*args):
        raise RuntimeError("temporary status write failure")
    def decode(*, on_progress):
        on_progress(TranscriptionProgress(10, 10))
        return "Preserved transcript"
    assert await transcribe_with_live_progress(decode, progress_callback=callback) == "Preserved transcript"
