import { clamp, uid, type EditDocument, type FrameRegion } from "./document";

export function sourceTimeAt(doc: EditDocument, time: number) {
  let cursor = 0;
  for (const segment of doc.segments) {
    const length = segment.end - segment.start;
    if (time < cursor + length) return segment.start + Math.max(0, time - cursor);
    cursor += length;
  }
  return doc.segments.at(-1)!.end;
}

export function framingAt(doc: EditDocument, outputTime: number) {
  const at = sourceTimeAt(doc, outputTime);
  const cue = doc.zooms?.find(cue => at >= cue.start && at < cue.end);
  return cue ? { ...doc.framing, zoom: cue.zoom, x: cue.x, y: cue.y } : doc.framing;
}

export function pixelRegion(region: FrameRegion, width: number, height: number) {
  const w = Math.max(2, Math.floor(region.width * width / 2) * 2);
  const h = Math.max(2, Math.floor(region.height * height / 2) * 2);
  return {
    x: Math.min(Math.floor(region.x * width / 2) * 2, width - w),
    y: Math.min(Math.floor(region.y * height / 2) * 2, height - h),
    width: w, height: h,
  };
}

export function updateRegion(region: FrameRegion, key: keyof FrameRegion, value: number): FrameRegion {
  const next = { ...region, [key]: value };
  next.width = clamp(next.width, .02, 1);
  next.height = clamp(next.height, .02, 1);
  next.x = clamp(next.x, 0, 1 - next.width);
  next.y = clamp(next.y, 0, 1 - next.height);
  return next;
}

/** Insert an immediate replay of a range from the selected cut, without altering its source. */
export function insertReplay(doc: EditDocument, index: number, start: number, end: number): EditDocument {
  const segment = doc.segments[index];
  if (!segment || doc.segments.length >= 100 || !Number.isFinite(start) || !Number.isFinite(end)) return doc;
  start = clamp(start, segment.start, segment.end);
  end = clamp(end, start, segment.end);
  if (end - start < .04) return doc;
  const pieces = [{ ...segment, end }, { id: uid(), start, end }];
  if (segment.end - end >= .04) pieces.push({ id: uid(), start: end, end: segment.end });
  else pieces[0].end = segment.end;
  if (doc.segments.length - 1 + pieces.length > 100) return doc;
  return { ...doc, segments: [...doc.segments.slice(0, index), ...pieces, ...doc.segments.slice(index + 1)] };
}
