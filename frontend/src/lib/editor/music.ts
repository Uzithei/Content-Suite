import { clamp, editDuration, mappedWords, type EditDocument, type MusicBed } from "./document";

function musicWindow(music: MusicBed) {
  const first = Math.ceil(music.offset * 48000 - 1e-7);
  return { offset: first / 48000, remaining: (Math.round(music.duration * 48000) - first) / 48000 };
}

const envelopes = new WeakMap<EditDocument, { duration: number; intervals: [number, number][] }>();
function envelope(doc: EditDocument) {
  let cached = envelopes.get(doc);
  if (cached) return cached;
  const intervals: [number, number][] = [];
  if (doc.music?.duck && !doc.muted && doc.volume > 0) {
    for (const word of mappedWords(doc).sort((a, b) => a.start - b.start)) {
      const previous = intervals.at(-1);
      if (previous && word.start - previous[1] <= .3) previous[1] = Math.max(previous[1], word.end);
      else intervals.push([word.start, word.end]);
    }
  }
  cached = { duration: editDuration(doc), intervals };
  envelopes.set(doc, cached);
  return cached;
}

/** Output-time automation; independent of whether captions are displayed. */
export function musicGain(doc: EditDocument, time: number, hasAudio = true): number {
  const music = doc.music;
  if (!music || time < 0) return 0;
  const { duration, intervals } = envelope(doc);
  const length = music.loop ? duration : Math.min(duration, musicWindow(music).remaining);
  if (time >= length) return 0;
  let gain = music.volume;
  if (music.fadeIn) gain *= clamp(time / Math.min(music.fadeIn, length), 0, 1);
  if (music.fadeOut) gain *= clamp((length - time) / Math.min(music.fadeOut, length), 0, 1);
  if (hasAudio) {
    let low = 0, high = intervals.length;
    while (low < high) {
      const mid = (low + high) >>> 1;
      if (intervals[mid][1] + .2 <= time) low = mid + 1;
      else high = mid;
    }
    const interval = intervals[low];
    if (interval) {
      const [start, end] = interval, attack = Math.max(0, start - .08);
      if (time >= attack && time < end + .2) {
        const factor = time < start ? (start - time) / (start - attack) : time <= end ? 0 : (time - end) / .2;
        gain *= music.duckVolume + (1 - music.duckVolume) * factor;
      }
    }
  }
  return gain;
}

export function musicTime(doc: EditDocument, time: number): number | null {
  const music = doc.music;
  if (!music || time < 0 || time >= envelope(doc).duration) return null;
  const { offset, remaining } = musicWindow(music);
  if (remaining <= 0 || (!music.loop && time >= remaining)) return null;
  return offset + time % remaining;
}

/** Add a decoded local bed to an interleaved audio block without buffering the whole edit. */
export function mixMusic(data: Float32Array, channels: number, sampleRate: number, start: number, music: AudioBuffer, doc: EditDocument, hasAudio: boolean) {
  const left = music.getChannelData(0), right = music.getChannelData(Math.min(1, music.numberOfChannels - 1));
  for (let frame = 0; frame < data.length / channels; frame++) {
    const time = start + frame / sampleRate;
    const position = musicTime(doc, time);
    if (position === null) continue;
    const at = Math.min(left.length - 1, position * music.sampleRate);
    const index = Math.floor(at), next = Math.min(left.length - 1, index + 1), fraction = at - index;
    const gain = musicGain(doc, time, hasAudio);
    const l = (left[index] * (1 - fraction) + left[next] * fraction) * gain;
    const r = (right[index] * (1 - fraction) + right[next] * fraction) * gain;
    if (channels === 1) data[frame] = clamp(data[frame] + (l + r) / 2, -1, 1);
    else {
      data[frame * channels] = clamp(data[frame * channels] + l, -1, 1);
      data[frame * channels + 1] = clamp(data[frame * channels + 1] + r, -1, 1);
    }
  }
}
