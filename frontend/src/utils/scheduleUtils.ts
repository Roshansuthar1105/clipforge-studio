import type { IntervalUnit, NativeScheduleStrategy } from '../types';

export interface SchedulePreviewInput {
  count: number;
  strategy: NativeScheduleStrategy;
  startDateTimeLocal: string;
  intervalValue: number;
  intervalUnit: IntervalUnit;
  dailySlots: string[];
  customDateTimes: string[];
}

export interface ScheduleValidationResult {
  errors: string[];
  warnings: string[];
}

/**
 * Compute local Date objects for each clip index (0..count-1) based on the chosen strategy.
 */
export function computeSchedulePreviewDates(input: SchedulePreviewInput): (Date | null)[] {
  const {
    count,
    strategy,
    startDateTimeLocal,
    intervalValue,
    intervalUnit,
    dailySlots,
    customDateTimes,
  } = input;

  if (count <= 0) return [];

  const parsedStart = startDateTimeLocal ? new Date(startDateTimeLocal) : null;
  const validStart = parsedStart && !Number.isNaN(parsedStart.getTime()) ? parsedStart : null;

  if (strategy === 'same_time') {
    return Array.from({ length: count }, () => (validStart ? new Date(validStart.getTime()) : null));
  }

  if (strategy === 'interval') {
    if (!validStart) return Array.from({ length: count }, () => null);
    const safeVal = Math.max(1, Math.floor(intervalValue || 1));
    const unitMs =
      intervalUnit === 'minutes'
        ? 60 * 1000
        : intervalUnit === 'days'
        ? 24 * 60 * 60 * 1000
        : 60 * 60 * 1000;
    const stepMs = safeVal * unitMs;
    return Array.from({ length: count }, (_, idx) => new Date(validStart.getTime() + idx * stepMs));
  }

  if (strategy === 'daily_slots') {
    if (!validStart) return Array.from({ length: count }, () => null);
    const parsedSlots = Array.from(
      new Set(
        dailySlots
          .map((s) => s.trim())
          .filter((s) => /^\d{1,2}:\d{2}$/.test(s))
      )
    )
      .map((s) => {
        const [hhStr, mmStr] = s.split(':');
        const hh = Number(hhStr);
        const mm = Number(mmStr);
        return { hh, mm };
      })
      .filter(({ hh, mm }) => hh >= 0 && hh <= 23 && mm >= 0 && mm <= 59)
      .sort((a, b) => (a.hh !== b.hh ? a.hh - b.hh : a.mm - b.mm));

    if (parsedSlots.length === 0) return Array.from({ length: count }, () => null);

    const results: Date[] = [];
    const cursorDate = new Date(
      validStart.getFullYear(),
      validStart.getMonth(),
      validStart.getDate(),
      0,
      0,
      0,
      0
    );

    let safetyDays = 0;
    while (results.length < count && safetyDays < 365) {
      for (const slot of parsedSlots) {
        const cand = new Date(
          cursorDate.getFullYear(),
          cursorDate.getMonth(),
          cursorDate.getDate(),
          slot.hh,
          slot.mm,
          0,
          0
        );
        if (cand.getTime() >= validStart.getTime()) {
          results.push(cand);
          if (results.length >= count) break;
        }
      }
      cursorDate.setDate(cursorDate.getDate() + 1);
      safetyDays++;
    }
    while (results.length < count) {
      results.push(new Date(validStart.getTime()));
    }
    return results;
  }

  // 'custom'
  return Array.from({ length: count }, (_, idx) => {
    const raw = customDateTimes[idx] || startDateTimeLocal;
    if (!raw) return null;
    const d = new Date(raw);
    return Number.isNaN(d.getTime()) ? null : d;
  });
}

/**
 * Validate native platform constraints for YouTube and Facebook before starting upload.
 */
export function validateNativeScheduleDates(
  dates: (Date | null)[],
  opts: {
    hasYoutube: boolean;
    hasFacebook: boolean;
    hasInstagram: boolean;
    fbAsReel: boolean;
    platformOffsetsMinutes?: { youtube?: number; facebook?: number };
    nowMs?: number;
  }
): ScheduleValidationResult {
  const errors: string[] = [];
  const warnings: string[] = [];
  const now = opts.nowMs ?? Date.now();

  if (opts.hasInstagram) {
    errors.push(
      'Instagram Graph API does not support native platform scheduling. Deselect Instagram for native scheduling, or use "Publish Immediately".'
    );
  }

  if (dates.some((d) => d === null)) {
    errors.push('Please select a valid future date & time for every clip.');
    return { errors, warnings };
  }

  const validDates = dates as Date[];

  if (opts.hasFacebook) {
    const fbOffsetMs = (opts.platformOffsetsMinutes?.facebook || 0) * 60 * 1000;
    const minFbMs = now + 10 * 60 * 1000;
    const maxDays = opts.fbAsReel ? 29 : 180;
    const maxFbMs = now + maxDays * 24 * 60 * 60 * 1000;

    const tooSoon = validDates.some((d) => d.getTime() + fbOffsetMs < minFbMs);
    if (tooSoon) {
      errors.push('Facebook requires scheduled posts to be at least 10 minutes in the future.');
    }
    const tooFar = validDates.some((d) => d.getTime() + fbOffsetMs > maxFbMs);
    if (tooFar) {
      errors.push(
        `Facebook ${opts.fbAsReel ? 'Reels' : 'Videos'} cannot be scheduled more than ${maxDays} days ahead.`
      );
    }
    if (opts.fbAsReel && validDates.length > 30) {
      warnings.push(
        `Meta limits Facebook Reels API uploads to 30 posts per 24h (${validDates.length} selected).`
      );
    }
  }

  if (opts.hasYoutube) {
    const ytOffsetMs = (opts.platformOffsetsMinutes?.youtube || 0) * 60 * 1000;
    const minYtMs = now + 60 * 1000;
    const tooSoonYt = validDates.some((d) => d.getTime() + ytOffsetMs < minYtMs);
    if (tooSoonYt && !opts.hasFacebook) {
      errors.push('YouTube scheduled publishAt time must be at least 1 minute in the future.');
    }
    if (validDates.length > 6) {
      warnings.push(
        `YouTube's default API quota allows ~6 uploads per day; uploading ${validDates.length} clips now may hit daily quota.`
      );
    }
  }

  return { errors, warnings };
}

export function formatScheduleBadgeDate(d: Date | null): string {
  if (!d || Number.isNaN(d.getTime())) return 'Invalid time';
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}
