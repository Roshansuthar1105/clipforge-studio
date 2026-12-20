import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computeSchedulePreviewDates,
  validateNativeScheduleDates,
} from '../src/utils/scheduleUtils.ts';

test('computeSchedulePreviewDates handles same_time strategy', () => {
  const start = '2026-12-10T10:00';
  const dates = computeSchedulePreviewDates({
    count: 3,
    strategy: 'same_time',
    startDateTimeLocal: start,
    intervalValue: 2,
    intervalUnit: 'hours',
    dailySlots: ['10:00'],
    customDateTimes: [],
  });
  assert.equal(dates.length, 3);
  assert.equal(dates[0]?.getTime(), dates[1]?.getTime());
  assert.equal(dates[1]?.getTime(), dates[2]?.getTime());
});

test('computeSchedulePreviewDates handles interval strategy across hours and days', () => {
  const start = '2026-12-10T10:00';
  const dates = computeSchedulePreviewDates({
    count: 3,
    strategy: 'interval',
    startDateTimeLocal: start,
    intervalValue: 3,
    intervalUnit: 'hours',
    dailySlots: [],
    customDateTimes: [],
  });
  assert.equal((dates[1]!.getTime() - dates[0]!.getTime()) / 3600000, 3);
  assert.equal((dates[2]!.getTime() - dates[0]!.getTime()) / 3600000, 6);
});

test('computeSchedulePreviewDates handles daily_slots across days', () => {
  const dates = computeSchedulePreviewDates({
    count: 4,
    strategy: 'daily_slots',
    startDateTimeLocal: '2026-12-10T14:00',
    intervalValue: 1,
    intervalUnit: 'hours',
    dailySlots: ['10:00', '18:00'],
    customDateTimes: [],
  });
  assert.equal(dates.length, 4);
  assert.equal(dates[0]!.getDate(), 10);
  assert.equal(dates[0]!.getHours(), 18);
  assert.equal(dates[1]!.getDate(), 11);
  assert.equal(dates[1]!.getHours(), 10);
  assert.equal(dates[2]!.getDate(), 11);
  assert.equal(dates[2]!.getHours(), 18);
  assert.equal(dates[3]!.getDate(), 12);
  assert.equal(dates[3]!.getHours(), 10);
});

test('validateNativeScheduleDates enforces FB 10m..29d, IG block, and YT quota warning', () => {
  const nowMs = new Date('2026-12-10T10:00:00Z').getTime();

  const tooSoon = new Date(nowMs + 5 * 60 * 1000);
  const resFb = validateNativeScheduleDates([tooSoon], {
    hasYoutube: true,
    hasFacebook: true,
    hasInstagram: false,
    fbAsReel: true,
    nowMs,
  });
  assert.equal(resFb.errors.length, 1);
  assert.match(resFb.errors[0], /10 minutes/);

  const resIg = validateNativeScheduleDates([new Date(nowMs + 3600 * 1000)], {
    hasYoutube: true,
    hasFacebook: false,
    hasInstagram: true,
    fbAsReel: true,
    nowMs,
  });
  assert.equal(resIg.errors.length, 1);
  assert.match(resIg.errors[0], /Instagram/);

  const sevenDates = Array.from({ length: 7 }, (_, i) => new Date(nowMs + (i + 1) * 3600 * 1000));
  const resQuota = validateNativeScheduleDates(sevenDates, {
    hasYoutube: true,
    hasFacebook: true,
    hasInstagram: false,
    fbAsReel: true,
    nowMs,
  });
  assert.equal(resQuota.errors.length, 0);
  assert.equal(resQuota.warnings.length, 1);
  assert.match(resQuota.warnings[0], /6 uploads/);
});
