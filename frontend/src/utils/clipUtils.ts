import type { SubtitleStyle, SubtitleWord } from '../types';

const PART_PATTERN = /(?:part[_\s-]*|viral[_\s-]*#?|[_\s-])(\d+)$/i;
const TRAILING_NUM_PATTERN = /(\d+)$/;
const IGNORED_CLIP_SUFFIXES = ['_temp_burn.mp4', '_burn_temp.mp4', '.raw.mp4', '_raw.mp4'];

export function isIgnoredClipFilename(name: string): boolean {
  if (!name) return false;
  const lower = name.toLowerCase();
  return IGNORED_CLIP_SUFFIXES.some((suffix) => lower.endsWith(suffix));
}

export function extractPartNumber(name: string): number | undefined {
  if (!name) return undefined;
  const stem = name.replace(/\.[^/.]+$/, '');
  const match = stem.match(PART_PATTERN) || stem.match(TRAILING_NUM_PATTERN);
  return match ? parseInt(match[1], 10) : undefined;
}

export function sortClipsByPart<T extends { name: string; part_number?: number | null }>(clips: T[]): T[] {
  return [...clips].sort((a, b) => {
    const numA = typeof a.part_number === 'number' ? a.part_number : (extractPartNumber(a.name) ?? 999999);
    const numB = typeof b.part_number === 'number' ? b.part_number : (extractPartNumber(b.name) ?? 999999);
    if (numA !== numB) return numA - numB;
    return a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' });
  });
}

export function cleanBaseClipTitle(name: string): string {
  if (!name) return '';
  let s = name.replace(/\.[^/.]+$/, '').replace(/_/g, ' ');
  s = s.replace(/[\s-_]+(?:part|viral)[\s-_]*\d*$/i, '');
  s = s.replace(/[\s-_]+\d+$/, '');
  const cleaned = s.replace(/\s+/g, ' ').trim();
  return cleaned || name.replace(/\.[^/.]+$/, '').replace(/_/g, ' ');
}

export function normalizeSubtitleStyle(
  rawStyles: (Partial<SubtitleStyle> & Record<string, unknown>) | undefined,
  defaultStyle: SubtitleStyle
): SubtitleStyle {
  const raw = rawStyles || {};
  const fontFamily = (raw.font_family || raw.font_name || defaultStyle.font_family) as string;
  const textColor = (raw.text_color || raw.primary_color || defaultStyle.text_color) as string;
  const primaryColor = (raw.primary_color || raw.text_color || defaultStyle.primary_color) as string;

  const positionPercent =
    typeof raw.position_percent === 'number'
      ? raw.position_percent
      : typeof raw.margin_v === 'number'
        ? Math.round((1 - raw.margin_v / 1920) * 100)
        : defaultStyle.position_percent;

  const uppercase =
    typeof raw.uppercase === 'boolean'
      ? raw.uppercase
      : raw.text_transform
        ? raw.text_transform === 'uppercase'
        : defaultStyle.uppercase;

  const rawHighlightMode = raw.highlight_mode;
  const highlightMode: 'active_word' | 'static' | 'disabled' =
    rawHighlightMode === 'static' || rawHighlightMode === 'disabled' || rawHighlightMode === 'active_word'
      ? rawHighlightMode
      : rawHighlightMode === 'voice_synced'
        ? 'active_word'
        : (defaultStyle.highlight_mode ?? 'active_word');

  const rawHighlightStyle = raw.highlight_style;
  const highlightStyle: 'color' | 'pop' | 'pill' =
    rawHighlightStyle === 'color' || rawHighlightStyle === 'pop' || rawHighlightStyle === 'pill'
      ? rawHighlightStyle
      : (defaultStyle.highlight_style ?? 'pop');

  return {
    ...defaultStyle,
    ...(raw as Partial<SubtitleStyle>),
    font_family: fontFamily,
    font_size: typeof raw.font_size === 'number' ? raw.font_size : defaultStyle.font_size,
    text_color: textColor,
    primary_color: primaryColor,
    highlight_color: (raw.highlight_color as string) || defaultStyle.highlight_color,
    highlight_mode: highlightMode,
    highlight_style: highlightStyle,
    outline_color: (raw.outline_color as string) || defaultStyle.outline_color,
    outline_width: typeof raw.outline_width === 'number' ? raw.outline_width : defaultStyle.outline_width,
    shadow_depth: typeof raw.shadow_depth === 'number' ? raw.shadow_depth : defaultStyle.shadow_depth,
    position_percent: positionPercent,
    uppercase,
    text_transform: uppercase ? 'uppercase' : 'none',
  };
}

export function cleanHighlightToken(token: string): { word: string; marked: boolean } {
  const hadBracket = token.includes('[') && token.includes(']');
  const hadAsterisk = token.startsWith('*') && token.endsWith('*') && token.length > 2;
  const cleaned = token.replace(/[[\]*]/g, '').trim();
  return { word: cleaned, marked: hadBracket || hadAsterisk };
}

export function normalizeWordTimings(
  words: SubtitleWord[],
  minStart?: number,
  maxEnd?: number,
  minDur: number = 0.05
): SubtitleWord[] {
  const cleaned = words
    .map((w) => {
      let st = Number.isFinite(w.start) ? w.start : 0;
      let en = Number.isFinite(w.end) ? w.end : st + minDur;
      if (minStart !== undefined) st = Math.max(minStart, st);
      if (maxEnd !== undefined && maxEnd > (minStart ?? 0)) {
        en = Math.min(maxEnd, en);
        st = Math.min(st, Math.max(minStart ?? 0, maxEnd - minDur));
      }
      if (en < st + minDur) {
        en = st + minDur;
        if (maxEnd !== undefined && en > maxEnd) en = maxEnd;
      }
      return {
        ...w,
        start: +st.toFixed(3),
        end: +Math.max(st + 0.01, en).toFixed(3),
      };
    })
    .filter((w) => w.word.trim().length > 0)
    .sort((a, b) => a.start - b.start);

  for (let i = 0; i < cleaned.length - 1; i++) {
    const cur = cleaned[i];
    const nxt = cleaned[i + 1];
    if (cur.end > nxt.start) {
      const mid = +((cur.end + nxt.start) / 2).toFixed(3);
      const low = +(cur.start + minDur).toFixed(3);
      const high = +Math.max(low, nxt.end - minDur).toFixed(3);
      const boundary = Math.max(low, Math.min(high, mid));
      cur.end = boundary;
      if (nxt.start < boundary) nxt.start = boundary;
      if (nxt.end <= nxt.start) nxt.end = +(nxt.start + minDur).toFixed(3);
    }
  }
  return cleaned;
}

export function syncCueWords(
  text: string,
  start: number,
  end: number,
  existingWords?: SubtitleWord[]
): SubtitleWord[] {
  const rawTokens = text
    .split(/\s+/)
    .map((t) => cleanHighlightToken(t))
    .filter((t) => t.word.length > 0);

  if (rawTokens.length === 0) return [];

  const safeStart = Math.max(0, start);
  const safeEnd = Math.max(safeStart + 0.1, end);
  const normOrig = existingWords ? normalizeWordTimings(existingWords, safeStart, safeEnd) : [];
  const reuseTimings = normOrig.length === rawTokens.length;
  const spanStart = normOrig.length > 0 ? normOrig[0].start : safeStart;
  const spanEnd = normOrig.length > 0 ? Math.max(spanStart + 0.1, normOrig[normOrig.length - 1].end) : safeEnd;
  const step = (spanEnd - spanStart) / rawTokens.length;

  const built = rawTokens.map((tok, idx) => {
    const prevByIdx = normOrig[idx];
    const isHighlighted = tok.marked || Boolean(prevByIdx?.is_highlighted);

    return {
      word: tok.word,
      start: reuseTimings && prevByIdx ? prevByIdx.start : +(spanStart + idx * step).toFixed(3),
      end: reuseTimings && prevByIdx ? prevByIdx.end : +(spanStart + (idx + 1) * step).toFixed(3),
      is_highlighted: isHighlighted,
    };
  });

  return normalizeWordTimings(built, safeStart, safeEnd);
}

export function getWordPreviewState(
  word: SubtitleWord,
  currentTime: number,
  style: Pick<SubtitleStyle, 'highlight_mode'>
): { isHighlighted: boolean; isSpokenActive: boolean } {
  const mode = style.highlight_mode || 'active_word';
  if (mode === 'disabled') return { isHighlighted: false, isSpokenActive: false };
  if (mode === 'static') return { isHighlighted: Boolean(word.is_highlighted), isSpokenActive: false };
  const isSpokenActive = currentTime >= word.start && currentTime <= word.end;
  return {
    isHighlighted: Boolean(word.is_highlighted) || isSpokenActive,
    isSpokenActive,
  };
}

export function isWordPreviewHighlighted(
  word: SubtitleWord,
  currentTime: number,
  style: Pick<SubtitleStyle, 'highlight_mode'>
): boolean {
  return getWordPreviewState(word, currentTime, style).isHighlighted;
}

export function calculateMaxClipsForRange(
  startTime: number,
  endTime: number,
  clipLength: number,
  fallbackDuration: number = 300
): number {
  const safeClipLen = Math.max(1, clipLength || 60);
  const effectiveDuration =
    endTime > startTime ? endTime - startTime : Math.max(safeClipLen, fallbackDuration || 300);
  return Math.min(100, Math.max(1, Math.ceil(effectiveDuration / safeClipLen)));
}

export function extractFolderPathFromClipUrl(
  clipUrl: string,
  fallbackFolder: string = ''
): string {
  if (!clipUrl) return fallbackFolder;
  const noQuery = clipUrl.split('?')[0];
  const idx = noQuery.indexOf('/media/clips/');
  if (idx === -1) return fallbackFolder;
  const rawRel = noQuery.slice(idx + '/media/clips/'.length).replace(/^\/+/, '');
  let decodedRel = rawRel;
  try {
    decodedRel = decodeURIComponent(rawRel);
  } catch {
    decodedRel = rawRel;
  }
  const parts = decodedRel.split('/').filter(Boolean);
  if (parts.length <= 1) return fallbackFolder;
  parts.pop();
  return parts.join('/');
}

export function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export function toLocalDateTimeInputValue(date: Date = new Date(Date.now() + 60 * 60 * 1000)): string {
  const pad = (n: number) => (n < 10 ? `0${n}` : `${n}`);
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
