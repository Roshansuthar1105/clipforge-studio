import test from 'node:test';
import assert from 'node:assert/strict';
import {
  calculateMaxClipsForRange,
  cleanBaseClipTitle,
  escapeRegExp,
  extractFolderPathFromClipUrl,
  extractPartNumber,
  isIgnoredClipFilename,
  isWordPreviewHighlighted,
  normalizeSubtitleStyle,
  sortClipsByPart,
  syncCueWords,
  toLocalDateTimeInputValue,
} from '../src/utils/clipUtils.ts';
import type { SubtitleStyle } from '../src/types/index.ts';

test('extractPartNumber extracts part and trailing numbers accurately', () => {
  assert.equal(extractPartNumber('My Video Part 12.mp4'), 12);
  assert.equal(extractPartNumber('My_Video_part_3.mp4'), 3);
  assert.equal(extractPartNumber('Clip viral #7.mp4'), 7);
  assert.equal(extractPartNumber('plain_clip.mp4'), undefined);
});

test('sortClipsByPart performs natural numeric ordering', () => {
  const input = [
    { name: 'Comedy Part 10.mp4' },
    { name: 'Comedy Part 2.mp4' },
    { name: 'Comedy Part 1.mp4' },
  ];
  const sorted = sortClipsByPart(input);
  assert.deepEqual(
    sorted.map((c) => c.name),
    ['Comedy Part 1.mp4', 'Comedy Part 2.mp4', 'Comedy Part 10.mp4']
  );
});

test('cleanBaseClipTitle strips extension, underscores, and part suffix', () => {
  assert.equal(cleanBaseClipTitle('Funny_Standup_Part_4.mp4'), 'Funny Standup');
  assert.equal(cleanBaseClipTitle('Viral_Hook_12.mp4'), 'Viral Hook');
});

test('normalizeSubtitleStyle maps legacy font_name, margin_v, and text_transform', () => {
  const baseStyle: SubtitleStyle = {
    preset_name: 'hormozi',
    font_family: 'Arial Black',
    font_size: 48,
    text_color: '#FFFFFF',
    primary_color: '#FFFFFF',
    highlight_color: '#FACC15',
    outline_color: '#000000',
    outline_width: 0.5,
    shadow_depth: 1.5,
    position_preset: 'safe',
    position_percent: 83,
    position_y: 1594,
    uppercase: true,
    words_per_screen: 3,
  };

  const normalized = normalizeSubtitleStyle(
    { font_name: 'Impact', margin_v: 192, text_transform: 'lowercase' },
    baseStyle
  );
  assert.equal(normalized.font_family, 'Impact');
  assert.equal(normalized.position_percent, 90);
  assert.equal(normalized.uppercase, false);
});

test('escapeRegExp safely escapes regex metacharacters', () => {
  const regex = new RegExp(escapeRegExp('foo.bar[1]?'), 'g');
  assert.equal('fooXbar1'.match(regex), null);
  assert.equal('foo.bar[1]?'.match(regex)?.length, 1);
});

test('toLocalDateTimeInputValue formats YYYY-MM-DDTHH:mm', () => {
  const sample = new Date(2026, 4, 9, 7, 5);
  assert.equal(toLocalDateTimeInputValue(sample), '2026-05-09T07:05');
});

test('syncCueWords keeps words synced with edited text and preserves highlights', () => {
  const updated = syncCueWords(
    'hello [secret] world!',
    0,
    3,
    [
      { word: 'hello', start: 0, end: 1, is_highlighted: true },
      { word: 'old', start: 1, end: 2, is_highlighted: false },
      { word: 'world', start: 2, end: 3, is_highlighted: false },
    ]
  );
  assert.equal(updated.length, 3);
  assert.equal(updated[0].word, 'hello');
  assert.equal(updated[0].is_highlighted, true);
  assert.equal(updated[1].word, 'secret');
  assert.equal(updated[1].is_highlighted, true);
  assert.equal(updated[2].word, 'world!');
  assert.equal(updated[2].is_highlighted, false);
});

test('isIgnoredClipFilename hides raw and temp burn duplicates', () => {
  assert.equal(isIgnoredClipFilename('Show Part 1.raw.mp4'), true);
  assert.equal(isIgnoredClipFilename('Show Part 1_raw.mp4'), true);
  assert.equal(isIgnoredClipFilename('Show Part 1_burn_temp.mp4'), true);
  assert.equal(isIgnoredClipFilename('Show Part 1_temp_burn.mp4'), true);
  assert.equal(isIgnoredClipFilename('Show Part 1.mp4'), false);
});

test('isWordPreviewHighlighted respects highlight_mode across active_word, static, and disabled', () => {
  const manualWord = { word: 'secret', start: 5, end: 6, is_highlighted: true };
  const activeWord = { word: 'hello', start: 0, end: 1, is_highlighted: false };

  assert.equal(isWordPreviewHighlighted(manualWord, 0.5, { highlight_mode: 'active_word' }), true);
  assert.equal(isWordPreviewHighlighted(activeWord, 0.5, { highlight_mode: 'active_word' }), true);

  assert.equal(isWordPreviewHighlighted(manualWord, 0.5, { highlight_mode: 'static' }), true);
  assert.equal(isWordPreviewHighlighted(activeWord, 0.5, { highlight_mode: 'static' }), false);

  assert.equal(isWordPreviewHighlighted(manualWord, 0.5, { highlight_mode: 'disabled' }), false);
  assert.equal(isWordPreviewHighlighted(activeWord, 0.5, { highlight_mode: 'disabled' }), false);
});

test('calculateMaxClipsForRange computes max clips from duration range and clipLength', () => {
  assert.equal(calculateMaxClipsForRange(0, 600, 60), 10);
  assert.equal(calculateMaxClipsForRange(0, 600, 30), 20);
  assert.equal(calculateMaxClipsForRange(60, 240, 45), 4);
  assert.equal(calculateMaxClipsForRange(0, 2000, 15), 100);
  assert.equal(calculateMaxClipsForRange(0, 0, 60, 300), 5);
});

test('normalizeSubtitleStyle handles highlight_style and upgrades legacy outline default', () => {
  const baseStyle: SubtitleStyle = {
    preset_name: 'hormozi',
    font_family: 'Arial Black',
    font_size: 48,
    text_color: '#FFFFFF',
    primary_color: '#FFFFFF',
    highlight_color: '#FACC15',
    highlight_mode: 'active_word',
    highlight_style: 'pop',
    outline_color: '#000000',
    outline_width: 3,
    shadow_depth: 1.5,
    position_preset: 'safe',
    position_percent: 83,
    position_y: 1594,
    uppercase: true,
    words_per_screen: 3,
  };

  const normalized = normalizeSubtitleStyle({ highlight_style: 'pill', outline_width: 4 }, baseStyle);
  assert.equal(normalized.highlight_style, 'pill');
  assert.equal(normalized.outline_width, 4);

  // Overlapping word timestamps must be monotonic after syncCueWords
  const synced = syncCueWords('one two', 0, 2, [
    { word: 'one', start: 0.2, end: 1.4, is_highlighted: true },
    { word: 'two', start: 1.1, end: 2.0, is_highlighted: false },
  ]);
  assert.ok(synced[0].end <= synced[1].start);
  assert.equal(synced[0].is_highlighted, true);
});

test('extractFolderPathFromClipUrl extracts decoded folder path from media clip URL', () => {
  assert.equal(
    extractFolderPathFromClipUrl('/media/clips/my%20clips/Harsh%20Gujral/Part%201.mp4?t=123'),
    'my clips/Harsh Gujral'
  );
  assert.equal(
    extractFolderPathFromClipUrl('http://localhost:10000/media/clips/ShowFolder/Part%202.mp4'),
    'ShowFolder'
  );
  assert.equal(extractFolderPathFromClipUrl('/media/clips/SingleRootClip.mp4', 'General'), 'General');
});
