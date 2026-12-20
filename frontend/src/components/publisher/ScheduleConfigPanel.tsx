import React, { useState } from 'react';
import {
  Clock,
  Calendar,
  Repeat,
  ListChecks,
  Sliders,
  AlertTriangle,
  ArrowUpDown,
  ChevronDown,
  ChevronUp,
  Plus,
  X,
} from 'lucide-react';
import type { IntervalUnit, NativeScheduleStrategy } from '../../types';
import type { PublishItem } from '../../stores/usePublishStore';
import { cleanBaseClipTitle, extractPartNumber } from '../../utils/clipUtils';
import {
  formatScheduleBadgeDate,
  type ScheduleValidationResult,
} from '../../utils/scheduleUtils';

interface ScheduleConfigPanelProps {
  clips: PublishItem[];
  title: string;
  strategy: NativeScheduleStrategy;
  setStrategy: (s: NativeScheduleStrategy) => void;
  startDateTime: string;
  setStartDateTime: (val: string) => void;
  intervalValue: number;
  setIntervalValue: (val: number) => void;
  intervalUnit: IntervalUnit;
  setIntervalUnit: (u: IntervalUnit) => void;
  dailySlots: string[];
  setDailySlots: (slots: string[]) => void;
  customDateTimes: string[];
  setCustomDateTimes: (vals: string[]) => void;
  reverseOrder: boolean;
  setReverseOrder: (rev: boolean) => void;
  jitterMinutes: number;
  setJitterMinutes: (j: number) => void;
  ytOffsetMinutes: number;
  setYtOffsetMinutes: (m: number) => void;
  fbOffsetMinutes: number;
  setFbOffsetMinutes: (m: number) => void;
  fbAsReel: boolean;
  setFbAsReel: (v: boolean) => void;
  ytMadeForKids: boolean;
  setYtMadeForKids: (v: boolean) => void;
  hasYoutube: boolean;
  hasFacebook: boolean;
  hasInstagram: boolean;
  onDeselectInstagram: () => void;
  previewDates: (Date | null)[];
  validation: ScheduleValidationResult;
}

const STRATEGY_CARDS: Array<{
  id: NativeScheduleStrategy;
  label: string;
  desc: string;
  icon: React.FC<{ className?: string }>;
}> = [
  { id: 'same_time', label: 'Same Time', desc: '1-click all clips', icon: Calendar },
  { id: 'interval', label: 'Interval', desc: 'Start + gap', icon: Repeat },
  { id: 'daily_slots', label: 'Daily Slots', desc: 'Fixed times/day', icon: Clock },
  { id: 'custom', label: 'Custom', desc: 'Per-clip times', icon: ListChecks },
];

const INTERVAL_PRESETS: Array<{ label: string; value: number; unit: IntervalUnit }> = [
  { label: '30m', value: 30, unit: 'minutes' },
  { label: '1h', value: 1, unit: 'hours' },
  { label: '2h', value: 2, unit: 'hours' },
  { label: '4h', value: 4, unit: 'hours' },
  { label: '12h', value: 12, unit: 'hours' },
  { label: '1d', value: 1, unit: 'days' },
];

export const ScheduleConfigPanel: React.FC<ScheduleConfigPanelProps> = ({
  clips,
  title,
  strategy,
  setStrategy,
  startDateTime,
  setStartDateTime,
  intervalValue,
  setIntervalValue,
  intervalUnit,
  setIntervalUnit,
  dailySlots,
  setDailySlots,
  customDateTimes,
  setCustomDateTimes,
  reverseOrder,
  setReverseOrder,
  jitterMinutes,
  setJitterMinutes,
  ytOffsetMinutes,
  setYtOffsetMinutes,
  fbOffsetMinutes,
  setFbOffsetMinutes,
  fbAsReel,
  setFbAsReel,
  ytMadeForKids,
  setYtMadeForKids,
  hasYoutube,
  hasFacebook,
  hasInstagram,
  onDeselectInstagram,
  previewDates,
  validation,
}) => {
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [newSlotTime, setNewSlotTime] = useState('18:00');

  const orderedClips = reverseOrder ? [...clips].reverse() : clips;

  const addDailySlot = () => {
    if (!newSlotTime || dailySlots.includes(newSlotTime)) return;
    setDailySlots([...dailySlots, newSlotTime].sort());
  };

  const removeDailySlot = (slot: string) => {
    if (dailySlots.length <= 1) return;
    setDailySlots(dailySlots.filter((s) => s !== slot));
  };

  return (
    <div className="p-4 rounded-2xl border border-purple-500/30 bg-purple-950/20 animate-in fade-in space-y-4">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 text-xs font-bold text-purple-300">
          <Calendar className="w-4 h-4 text-purple-400" />
          Native Platform Schedule (YouTube &amp; Facebook)
        </div>
        <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-purple-500/15 border border-purple-500/30 text-purple-200">
          Uploads now • Platforms auto-publish
        </span>
      </div>

      {/* Strategy Picker */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {STRATEGY_CARDS.map((card) => {
          const Icon = card.icon;
          const active = strategy === card.id;
          return (
            <button
              key={card.id}
              type="button"
              onClick={() => setStrategy(card.id)}
              className={`p-2.5 rounded-xl border text-left transition-all cursor-pointer ${
                active
                  ? 'border-purple-400 bg-purple-600/25 text-white shadow-md shadow-purple-500/15'
                  : 'border-white/10 bg-slate-900/50 text-slate-400 hover:text-white hover:border-white/20'
              }`}
            >
              <div className="flex items-center gap-1.5 text-[11px] font-bold">
                <Icon className={`w-3.5 h-3.5 ${active ? 'text-purple-300' : 'text-slate-400'}`} />
                {card.label}
              </div>
              <div className="text-[10px] text-slate-400 mt-0.5">{card.desc}</div>
            </button>
          );
        })}
      </div>

      {/* Start / Target Date & Time */}
      {strategy !== 'custom' && (
        <div className="space-y-1.5">
          <label className="text-[11px] font-semibold text-slate-300 flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-purple-400" />
            {strategy === 'same_time'
              ? 'Publish Date & Time (All Clips)'
              : 'Start Date & Time (First Clip)'}
          </label>
          <input
            type="datetime-local"
            className="glass-input text-xs w-full font-mono"
            value={startDateTime}
            onChange={(e) => setStartDateTime(e.target.value)}
          />
        </div>
      )}

      {/* Strategy-specific controls */}
      {strategy === 'interval' && (
        <div className="space-y-2.5 p-3 rounded-xl bg-slate-950/60 border border-white/10">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="text-[11px] font-semibold text-slate-300">Interval Between Posts</span>
            <div className="flex flex-wrap gap-1">
              {INTERVAL_PRESETS.map((p) => {
                const isMatch = intervalValue === p.value && intervalUnit === p.unit;
                return (
                  <button
                    key={p.label}
                    type="button"
                    onClick={() => {
                      setIntervalValue(p.value);
                      setIntervalUnit(p.unit);
                    }}
                    className={`px-2 py-0.5 rounded-lg text-[10px] font-mono font-bold border transition-all cursor-pointer ${
                      isMatch
                        ? 'bg-purple-600 text-white border-purple-400'
                        : 'bg-white/5 text-slate-400 border-white/10 hover:text-white'
                    }`}
                  >
                    {p.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <input
              type="number"
              min={1}
              max={999}
              className="glass-input text-xs font-mono"
              value={intervalValue}
              onChange={(e) => setIntervalValue(Math.max(1, parseInt(e.target.value || '1', 10)))}
            />
            <select
              className="glass-input text-xs"
              value={intervalUnit}
              onChange={(e) => setIntervalUnit(e.target.value as IntervalUnit)}
            >
              <option value="minutes">Minutes</option>
              <option value="hours">Hours</option>
              <option value="days">Days</option>
            </select>
          </div>
        </div>
      )}

      {strategy === 'daily_slots' && (
        <div className="space-y-2.5 p-3 rounded-xl bg-slate-950/60 border border-white/10">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold text-slate-300">
              Daily Release Times (Local Time)
            </span>
            <span className="text-[10px] text-slate-400">{dailySlots.length} slot(s)/day</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {dailySlots.map((slot) => (
              <span
                key={slot}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-purple-500/20 border border-purple-500/30 text-xs font-mono text-purple-200"
              >
                {slot}
                {dailySlots.length > 1 && (
                  <button
                    type="button"
                    onClick={() => removeDailySlot(slot)}
                    className="text-purple-300 hover:text-white cursor-pointer"
                    title="Remove slot"
                  >
                    <X className="w-3 h-3" />
                  </button>
                )}
              </span>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <input
              type="time"
              className="glass-input text-xs font-mono flex-1"
              value={newSlotTime}
              onChange={(e) => setNewSlotTime(e.target.value)}
            />
            <button
              type="button"
              onClick={addDailySlot}
              className="px-3 py-1.5 rounded-xl bg-purple-600/30 hover:bg-purple-600/50 border border-purple-400/30 text-xs font-bold text-purple-200 flex items-center gap-1 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> Add Slot
            </button>
          </div>
        </div>
      )}

      {/* Advanced Platform & Cadence Options */}
      <div className="border-t border-white/10 pt-2.5">
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="w-full flex items-center justify-between text-[11px] font-bold text-slate-300 hover:text-white cursor-pointer"
        >
          <span className="flex items-center gap-1.5">
            <Sliders className="w-3.5 h-3.5 text-purple-400" />
            Platform Options, Order &amp; Cross-Platform Stagger
          </span>
          {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>

        {showAdvanced && (
          <div className="mt-3 space-y-3 p-3 rounded-xl bg-slate-950/60 border border-white/10 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {clips.length > 1 && (
                <div>
                  <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">
                    Clip Order
                  </label>
                  <button
                    type="button"
                    onClick={() => setReverseOrder(!reverseOrder)}
                    className="w-full px-3 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs text-slate-200 flex items-center justify-between cursor-pointer"
                  >
                    <span>{reverseOrder ? 'Reverse (Part N → 1)' : 'Sequential (Part 1 → N)'}</span>
                    <ArrowUpDown className="w-3.5 h-3.5 text-purple-400" />
                  </button>
                </div>
              )}

              {strategy !== 'custom' && (
                <div>
                  <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">
                    Random Jitter
                  </label>
                  <select
                    className="glass-input text-xs w-full"
                    value={jitterMinutes}
                    onChange={(e) => setJitterMinutes(Number(e.target.value))}
                  >
                    <option value={0}>Exact Time (No Jitter)</option>
                    <option value={5}>±5 Minutes</option>
                    <option value={10}>±10 Minutes</option>
                    <option value={15}>±15 Minutes</option>
                  </select>
                </div>
              )}
            </div>

            {(hasYoutube || hasFacebook) && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-white/5">
                {hasYoutube && (
                  <div>
                    <label className="text-[10px] font-bold uppercase text-rose-300 block mb-1">
                      YouTube Delay Offset (min)
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={1440}
                      className="glass-input text-xs w-full font-mono"
                      value={ytOffsetMinutes}
                      onChange={(e) => setYtOffsetMinutes(Math.max(0, Number(e.target.value || 0)))}
                    />
                  </div>
                )}
                {hasFacebook && (
                  <div>
                    <label className="text-[10px] font-bold uppercase text-blue-300 block mb-1">
                      Facebook Delay Offset (min)
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={1440}
                      className="glass-input text-xs w-full font-mono"
                      value={fbOffsetMinutes}
                      onChange={(e) => setFbOffsetMinutes(Math.max(0, Number(e.target.value || 0)))}
                    />
                  </div>
                )}
              </div>
            )}

            <div className="flex flex-wrap items-center gap-4 pt-2 border-t border-white/5">
              {hasFacebook && (
                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={fbAsReel}
                    onChange={(e) => setFbAsReel(e.target.checked)}
                    className="rounded border-white/20 bg-slate-900 text-blue-500"
                  />
                  <span>Facebook: Post as Reel (uncheck for Feed Video)</span>
                </label>
              )}
              {hasYoutube && (
                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={ytMadeForKids}
                    onChange={(e) => setYtMadeForKids(e.target.checked)}
                    className="rounded border-white/20 bg-slate-900 text-rose-500"
                  />
                  <span>YouTube: Made for Kids</span>
                </label>
              )}
            </div>

            {hasYoutube && (
              <p className="text-[10px] text-slate-400">
                Note: YouTube Data API v3 requires scheduled videos to upload as{' '}
                <code className="text-rose-300">private</code>; YouTube automatically flips them to{' '}
                <code className="text-emerald-300">public</code> at the scheduled time.
              </p>
            )}
          </div>
        )}
      </div>

      {/* Live Timeline Preview */}
      {orderedClips.length > 0 && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px] text-slate-300 font-semibold">
            <span>Schedule Preview ({orderedClips.length} clip{orderedClips.length > 1 ? 's' : ''})</span>
            {(ytOffsetMinutes > 0 || fbOffsetMinutes > 0) && (
              <span className="text-[10px] text-purple-300 font-mono">
                {hasYoutube && ytOffsetMinutes > 0 ? `YT +${ytOffsetMinutes}m ` : ''}
                {hasFacebook && fbOffsetMinutes > 0 ? `FB +${fbOffsetMinutes}m` : ''}
              </span>
            )}
          </div>
          <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
            {orderedClips.map((clip, idx) => {
              const partNum = extractPartNumber(clip.name) ?? idx + 1;
              const baseTitle = title.trim() || cleanBaseClipTitle(clip.name) || clip.name;
              const resolvedTitle =
                orderedClips.length > 1
                  ? baseTitle.includes('{part}') || baseTitle.includes('{n}')
                    ? baseTitle.replace(/\{part\}|\{n\}/gi, String(partNum))
                    : `${baseTitle} - Part ${partNum}`
                  : baseTitle;

              return (
                <div
                  key={clip.name + idx}
                  className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-xl bg-slate-950/70 border border-white/10 text-[11px]"
                >
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    <span className="px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300 font-mono text-[10px] shrink-0">
                      #{idx + 1}
                    </span>
                    <span className="truncate text-slate-200 font-medium" title={resolvedTitle}>
                      {resolvedTitle}
                    </span>
                  </div>

                  {strategy === 'custom' ? (
                    <input
                      type="datetime-local"
                      className="glass-input text-[10px] font-mono py-1 px-2 w-44 shrink-0"
                      value={customDateTimes[idx] || startDateTime}
                      onChange={(e) => {
                        const next = [...customDateTimes];
                        next[idx] = e.target.value;
                        setCustomDateTimes(next);
                      }}
                    />
                  ) : (
                    <span className="font-mono text-[10px] text-purple-300 shrink-0">
                      {formatScheduleBadgeDate(previewDates[idx] || null)}
                      {jitterMinutes > 0 ? ` ±${jitterMinutes}m` : ''}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Validation Errors & Warnings */}
      {hasInstagram && (
        <div className="p-2.5 rounded-xl bg-rose-950/50 border border-rose-500/40 text-[11px] text-rose-200 flex items-center justify-between gap-2">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <span>
              Instagram Graph API does not support native platform scheduling. Only YouTube &amp; Facebook support native scheduling.
            </span>
          </div>
          <button
            type="button"
            onClick={onDeselectInstagram}
            className="px-2.5 py-1 rounded-lg bg-rose-500/25 hover:bg-rose-500/40 border border-rose-400/40 text-[10px] font-bold text-white shrink-0 cursor-pointer"
          >
            Deselect IG
          </button>
        </div>
      )}

      {validation.errors
        .filter((e) => !e.toLowerCase().includes('instagram'))
        .map((err, i) => (
          <div
            key={i}
            className="p-2.5 rounded-xl bg-rose-950/40 border border-rose-500/30 text-[11px] text-rose-300 flex items-start gap-2"
          >
            <AlertTriangle className="w-3.5 h-3.5 text-rose-400 shrink-0 mt-0.5" />
            <span>{err}</span>
          </div>
        ))}

      {validation.warnings.map((warn, i) => (
        <div
          key={i}
          className="p-2.5 rounded-xl bg-amber-950/40 border border-amber-500/30 text-[11px] text-amber-200 flex items-start gap-2"
        >
          <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
          <span>{warn}</span>
        </div>
      ))}
    </div>
  );
};
