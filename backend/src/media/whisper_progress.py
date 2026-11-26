"""Per-call progress reporting for Whisper's synchronous Python decoder.

Whisper exposes text through print and progress through tqdm, not callbacks.
A private function namespace intercepts those two sinks without redirecting
process stdout or monkey-patching Whisper/tqdm for other worker threads.
"""
from dataclasses import dataclass
import logging
import re
from types import FunctionType, SimpleNamespace
from typing import Callable

logger = logging.getLogger(__name__)
_SEGMENT = re.compile(r"^\[([\d:.]+) --> ([\d:.]+)\]\s*(.*)$")


def _seconds(stamp: str) -> float:
    result = 0.0
    for part in stamp.split(":"):
        result = result * 60 + float(part)
    return result


def timestamp(seconds: float) -> str:
    value = max(0, int(seconds))
    hours, rest = divmod(value, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02}:{minutes:02}:{secs:02}" if hours else f"{minutes:02}:{secs:02}"


@dataclass(frozen=True)
class TranscriptionProgress:
    processed: float
    total: float
    text: str = ""
    offset: float = 0.0
    focused: bool = False

    @property
    def message(self) -> str:
        label = "Rechecking speech" if self.focused else "Transcribing"
        fraction = min(1.0, self.processed / self.total) if self.total > 0 else 0.0
        position = f"{timestamp(self.offset + self.processed)} / {timestamp(self.offset + self.total)}"
        detail = " ".join(self.text.split())[:180]
        return f"{label} {position} ({int(fraction * 100)}%)" + (f" — {detail}" if detail else "")


def transcribe_reporting(model, audio, *, on_progress: Callable[[TranscriptionProgress], None] | None = None,
                         offset: float = 0.0, focused: bool = False, **options):
    """Keep decoding unchanged; report completed windows, never estimated work."""
    method = model.transcribe
    function = getattr(method, "__func__", None)
    if not isinstance(function, FunctionType) or "tqdm" not in function.__globals__:
        # Alternate implementations can still expose their normal console log.
        return method(audio, verbose=True, **options)

    total = processed = frames = 0.0
    latest_text = ""
    last_event = None
    frame_seconds = function.__globals__.get("HOP_LENGTH", 160) / function.__globals__.get("SAMPLE_RATE", 16000)

    def emit():
        nonlocal last_event
        event = TranscriptionProgress(processed, total, latest_text, offset, focused)
        if event == last_event:
            return
        last_event = event
        logger.info("%s", event.message)
        if on_progress:
            on_progress(event)

    class ProgressBar:
        def __init__(self, *, total: float, **kwargs):
            self.total = total

        def __enter__(self):
            nonlocal total
            total = self.total * frame_seconds
            emit()
            return self

        def __exit__(self, *args):
            return False

        def update(self, amount):
            nonlocal frames, processed
            frames += amount
            # Whisper can skip silent windows without updating tqdm. Segment
            # timestamps supply the actual source position after those gaps.
            processed = min(total, max(processed, frames * frame_seconds))
            emit()

    def report_text(*values, **kwargs):
        nonlocal processed, latest_text
        line = " ".join(str(value) for value in values)
        match = _SEGMENT.match(line)
        if match:
            start, end = _seconds(match[1]), _seconds(match[2])
            latest_text = match[3].strip()
            if not latest_text or end <= start:
                return
            processed = min(total, max(processed, end)) if total else end
            logger.info("Whisper%s [%s --> %s] %s", " focus" if focused else "",
                        timestamp(offset + start), timestamp(offset + end), latest_text)
            emit()
        else:
            logger.info("Whisper: %s", line)

    namespace = {**function.__globals__, "print": report_text, "tqdm": SimpleNamespace(tqdm=ProgressBar)}
    decoder = FunctionType(function.__code__, namespace, function.__name__, function.__defaults__, function.__closure__)
    decoder.__kwdefaults__ = function.__kwdefaults__
    result = decoder(model, audio, verbose=True, **options)
    processed = total
    emit()
    return result


async def transcribe_with_live_progress(function, *args, progress_callback, progress_offset=0.0, **kwargs):
    """Bridge a decoding thread to sequential async task updates, keeping the latest event."""
    import asyncio
    from contextlib import suppress
    from ..utils.async_helpers import run_in_thread

    loop = asyncio.get_running_loop()
    queue = asyncio.Queue(maxsize=1)
    active = True

    def enqueue(event):
        if not active:
            return
        if queue.full():
            queue.get_nowait()
            queue.task_done()
        queue.put_nowait(event)

    def report(event):
        if active:
            if progress_offset:
                from dataclasses import replace
                event = replace(event, offset=event.offset + progress_offset)
            loop.call_soon_threadsafe(enqueue, event)

    async def consume():
        while True:
            event = await queue.get()
            try:
                fraction = min(1.0, max(0.0, event.processed / event.total)) if event.total > 0 else 0.0
                progress = 49 if event.focused else 30 + int(19 * fraction)
                await progress_callback(progress, event.message, "processing")
            except Exception:
                # Losing a UI update must not discard completed transcription.
                logger.warning("Could not publish transcription progress; decoding continues", exc_info=True)
            finally:
                queue.task_done()

    consumer = asyncio.create_task(consume())
    try:
        result = await run_in_thread(function, *args, on_progress=report, **kwargs)
        await asyncio.sleep(0)  # Drain callbacks scheduled by the decoding thread.
        await queue.join()
        return result
    finally:
        active = False
        consumer.cancel()
        with suppress(asyncio.CancelledError):
            await consumer
