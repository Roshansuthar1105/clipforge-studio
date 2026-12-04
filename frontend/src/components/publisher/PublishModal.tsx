import React, { useState } from 'react';
import {
  X,
  Share2,
  Loader2,
  Calendar,
  Zap,
  Clock,
  Check,
  Sparkles,
} from 'lucide-react';
import { usePublishStore } from '../../stores/usePublishStore';
import { useAccountsStore } from '../../stores/useAccountsStore';
import { useScheduleStore } from '../../stores/useScheduleStore';
import { apiClient, showToast } from '../../api/client';
import { useLockBodyScroll } from '../../hooks/useLockBodyScroll';
import { toLocalDateTimeInputValue } from '../../utils/clipUtils';

export const PublishModal: React.FC = () => {
  const {
    modalOpen,
    closePublishModal,
    clips,
    selectedAccountIds,
    toggleAccountSelection,
    title,
    setTitle,
    caption,
    setCaption,
    appendHashtag,
    isDispatching,
    executePublish,
  } = usePublishStore();

  useLockBodyScroll(modalOpen);

  const { accounts } = useAccountsStore();
  const { createSchedule } = useScheduleStore();

  // Mode: 'now' vs 'schedule'
  const [publishMode, setPublishMode] = useState<'now' | 'schedule'>('now');

  const [scheduledDateTime, setScheduledDateTime] = useState<string>(() => toLocalDateTimeInputValue());
  const [isScheduling, setIsScheduling] = useState(false);
  const [isGeneratingCaption, setIsGeneratingCaption] = useState(false);

  if (!modalOpen) return null;

  const HASHTAG_PRESETS = ['shorts', 'reels', 'viral', 'trending', 'fyp', 'clipforge'];

  const handleGenerateAiCaption = async () => {
    setIsGeneratingCaption(true);
    try {
      const selectedAccs = accounts.filter((a) => selectedAccountIds.has(a.id));
      const hasIg = selectedAccs.some((a) => a.platform === 'instagram');
      const platform = hasIg ? 'instagram' : 'youtube';
      const baseTitle =
        title.trim() ||
        clips[0]?.name?.replace(/\.[^/.]+$/, '').replace(/_/g, ' ') ||
        'Viral Video Clip';
      const res = await apiClient.generatePublishCaption({
        title: baseTitle,
        platform,
        context: caption.trim(),
      });
      if (res?.formatted_caption) {
        setCaption(res.formatted_caption);
        showToast('AI caption & hashtags generated!', 'success');
      }
    } catch (err: any) {
      showToast(err?.response?.data?.detail || 'Failed to generate AI caption', 'error');
    } finally {
      setIsGeneratingCaption(false);
    }
  };

  const handleAction = async () => {
    if (selectedAccountIds.size === 0) {
      showToast('Please select at least one social media channel', 'warning');
      return;
    }

    if (publishMode === 'now') {
      await executePublish();
    } else {
      // Schedule mode
      if (!scheduledDateTime) {
        showToast('Please select a valid scheduled date & time', 'warning');
        return;
      }

      setIsScheduling(true);
      const isoTime = new Date(scheduledDateTime).toISOString();

      const targets = Array.from(selectedAccountIds).map((accId) => {
        const acc = accounts.find((a) => a.id === accId);
        return {
          account_id: accId,
          platform: acc?.platform || 'youtube',
        };
      });

      // Schedule each selected clip
      let successCount = 0;
      for (let i = 0; i < clips.length; i++) {
        const clip = clips[i];
        let schedTitle = title || clip.name.replace(/\.[^/.]+$/, '').replace(/_/g, ' ');
        if (clips.length > 1) {
          if (schedTitle.includes('{part}') || schedTitle.includes('{n}')) {
            schedTitle = schedTitle.replace(/\{part\}|\{n\}/gi, String(i + 1));
          } else if (!schedTitle.toLowerCase().endsWith(`part ${i + 1}`)) {
            schedTitle = `${schedTitle.trim()} - Part ${i + 1}`;
          }
        }
        const ok = await createSchedule({
          clip_path: clip.name,
          targets,
          title: schedTitle,
          caption: caption.replace(/\{part\}|\{n\}/gi, String(i + 1)),
          privacy: 'public',
          scheduled_time: isoTime,
        });
        if (ok) successCount++;
      }

      setIsScheduling(false);
      if (successCount > 0) {
        closePublishModal();
      }
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-xl p-4 animate-in fade-in">
      <div
        className="w-full max-w-xl max-h-[92vh] rounded-3xl border border-white/10 bg-slate-950 flex flex-col overflow-hidden shadow-2xl relative"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="p-5 bg-slate-900/90 border-b border-white/10 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-pink-500/15 border border-pink-500/30 flex items-center justify-center text-pink-400">
              <Share2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">
                {clips.length > 1 ? `Batch Dispatch (${clips.length} Clips)` : 'Publish / Schedule Reel'}
              </h3>
              <p className="text-[11px] text-slate-400">
                Distribute directly to YouTube Shorts, Instagram Reels, and Facebook Pages.
              </p>
            </div>
          </div>
          <button
            type="button"
            className="p-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-slate-400 hover:text-white transition-all cursor-pointer"
            onClick={closePublishModal}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 flex-1 overflow-y-auto space-y-5">
          {/* Dispatch Timing Mode Toggle */}
          <div>
            <label className="text-xs font-bold text-slate-400 uppercase tracking-wider block mb-2.5">
              Dispatch Mode
            </label>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                className={`p-3.5 rounded-2xl border text-left flex items-center gap-3 transition-all cursor-pointer ${
                  publishMode === 'now'
                    ? 'border-indigo-500 bg-indigo-950/40 text-white shadow-lg shadow-indigo-500/15 ring-1 ring-indigo-500/50'
                    : 'border-white/10 bg-slate-900/40 text-slate-400 hover:text-white hover:border-white/20'
                }`}
                onClick={() => setPublishMode('now')}
              >
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center ${
                    publishMode === 'now' ? 'bg-indigo-600 text-white' : 'bg-white/5 text-slate-400'
                  }`}
                >
                  <Zap className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-white">Publish Immediately</div>
                  <div className="text-[11px] text-slate-400">Upload to channels right now</div>
                </div>
              </button>

              <button
                type="button"
                className={`p-3.5 rounded-2xl border text-left flex items-center gap-3 transition-all cursor-pointer ${
                  publishMode === 'schedule'
                    ? 'border-purple-500 bg-purple-950/40 text-white shadow-lg shadow-purple-500/15 ring-1 ring-purple-500/50'
                    : 'border-white/10 bg-slate-900/40 text-slate-400 hover:text-white hover:border-white/20'
                }`}
                onClick={() => setPublishMode('schedule')}
              >
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center ${
                    publishMode === 'schedule' ? 'bg-purple-600 text-white' : 'bg-white/5 text-slate-400'
                  }`}
                >
                  <Calendar className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-white">Schedule for Later</div>
                  <div className="text-[11px] text-slate-400">Auto-publish at specific time</div>
                </div>
              </button>
            </div>
          </div>

          {/* Schedule Date & Time Picker */}
          {publishMode === 'schedule' && (
            <div className="p-4 rounded-2xl border border-purple-500/30 bg-purple-950/20 animate-in fade-in space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-bold text-purple-300">
                <Clock className="w-4 h-4 text-purple-400" /> Pick Auto-Publish Date & Time (Local Time)
              </div>
              <input
                type="datetime-local"
                className="glass-input text-xs w-full font-mono"
                value={scheduledDateTime}
                onChange={(e) => setScheduledDateTime(e.target.value)}
              />
              <p className="text-[11px] text-slate-400">
                ClipForge Studio's background auto-scheduler will automatically trigger and upload this clip to your selected channels when this time arrives.
              </p>
            </div>
          )}

          {/* Destination Channels */}
          <div>
            <label className="text-xs font-bold text-slate-400 uppercase tracking-wider block mb-2.5">
              Select Destination Channels
            </label>
            {accounts.length === 0 ? (
              <div className="p-4 text-xs text-amber-300 border border-amber-500/25 rounded-2xl bg-amber-950/20">
                No accounts connected. Go to the "Accounts" tab to connect YouTube or Instagram.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {accounts.map((acc) => {
                  const isSelected = selectedAccountIds.has(acc.id);
                  const channelTitle = acc.alias || acc.name || acc.channel_title || acc.page_name || acc.account_name || 'Channel';
                  const platformLabel = acc.platform === 'youtube' ? 'YouTube Shorts' : acc.platform === 'facebook' ? 'Facebook Reels' : 'Instagram Reels';

                  return (
                    <div
                      key={acc.id}
                      className={`p-3.5 rounded-2xl border flex items-center gap-3 cursor-pointer transition-all ${
                        isSelected
                          ? 'border-indigo-500 bg-indigo-950/40 text-white shadow-md shadow-indigo-500/10'
                          : 'border-white/10 bg-slate-900/40 text-slate-400 hover:text-white hover:border-white/20'
                      }`}
                      onClick={() => toggleAccountSelection(acc.id)}
                    >
                      <div
                        className={`w-6 h-6 rounded-lg flex items-center justify-center border transition-all shrink-0 ${
                          isSelected
                            ? 'bg-indigo-600 border-indigo-400 text-white shadow-md shadow-indigo-500/30'
                            : 'bg-black/40 border-white/20 text-transparent'
                        }`}
                      >
                        <Check className="w-3.5 h-3.5 stroke-[3]" />
                      </div>
                      {acc.avatar_url && (
                        <img
                          src={acc.avatar_url}
                          alt={channelTitle}
                          className="w-8 h-8 rounded-xl object-cover border border-white/10 shrink-0"
                        />
                      )}
                      <div className="truncate flex-1 min-w-0">
                        <div className="text-xs font-bold truncate text-white" title={channelTitle}>
                          {channelTitle}
                        </div>
                        <div className="text-[10px] text-slate-400 mt-0.5">
                          {platformLabel}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Title */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-xs text-slate-300 font-semibold">
                YouTube / Reel Upload Title
              </label>
              {clips.length > 1 && (
                <span className="text-[10px] text-slate-400">
                  Supports <code className="text-indigo-300 bg-white/5 px-1 py-0.5 rounded font-mono">{"{part}"}</code> placeholder
                </span>
              )}
            </div>
            <input
              type="text"
              className="glass-input text-xs w-full"
              placeholder="e.g. Adventure - Stand-up Comedy by Ravi Gupta"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />

            {clips.length > 1 && (
              <div className="mt-2.5 p-3 rounded-2xl bg-slate-900/60 border border-white/5 text-xs space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-slate-400 font-medium">
                  <span>Sequential Title Preview (Uploading Part 1 to {clips.length})</span>
                  <span className="font-mono text-indigo-400 text-[10px]">{clips.length} parts queued</span>
                </div>
                <div className="font-medium text-white text-xs flex items-center gap-2">
                  <span className="px-1.5 py-0.5 rounded-md bg-indigo-500/20 text-indigo-300 text-[10px] font-mono shrink-0">
                    Part 1
                  </span>
                  <span className="truncate">
                    {title.includes('{part}') || title.includes('{n}')
                      ? title.replace(/\{part\}|\{n\}/gi, '1')
                      : `${title.trim() || 'Video'} - Part 1`}
                  </span>
                </div>
                <div className="font-medium text-slate-400 text-xs flex items-center gap-2">
                  <span className="px-1.5 py-0.5 rounded-md bg-white/10 text-slate-400 text-[10px] font-mono shrink-0">
                    Part {clips.length}
                  </span>
                  <span className="truncate">
                    {title.includes('{part}') || title.includes('{n}')
                      ? title.replace(/\{part\}|\{n\}/gi, String(clips.length))
                      : `${title.trim() || 'Video'} - Part ${clips.length}`}
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* Caption & Hashtags */}
          <div>
            <div className="flex items-center justify-between mb-2 gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <label className="text-xs text-slate-400 font-semibold">Caption & Description</label>
                <button
                  type="button"
                  disabled={isGeneratingCaption}
                  onClick={handleGenerateAiCaption}
                  className="inline-flex items-center gap-1 text-[10px] px-2.5 py-0.5 rounded-lg bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-500/30 text-indigo-300 transition-all cursor-pointer font-semibold disabled:opacity-50"
                >
                  {isGeneratingCaption ? (
                    <Loader2 className="w-3 h-3 animate-spin" />
                  ) : (
                    <Sparkles className="w-3 h-3" />
                  )}
                  {isGeneratingCaption ? 'Generating...' : 'AI Generate'}
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {HASHTAG_PRESETS.map((tag) => (
                  <button
                    key={tag}
                    type="button"
                    className="text-[10px] px-2 py-0.5 rounded-lg bg-white/5 hover:bg-pink-500/20 border border-white/10 hover:border-pink-500/30 text-slate-400 hover:text-pink-300 transition-all cursor-pointer font-medium"
                    onClick={() => appendHashtag(tag)}
                  >
                    #{tag}
                  </button>
                ))}
              </div>
            </div>
            <textarea
              className="glass-input text-xs leading-relaxed w-full font-sans"
              rows={4}
              placeholder="Add your caption, hashtags, and CTA here..."
              value={caption}
              onChange={(e) => setCaption(e.target.value)}
            />
          </div>

          {publishMode === 'now' && (
            <div className="p-3 rounded-2xl border border-pink-500/20 bg-pink-950/15 text-[11px] text-slate-300 flex items-center gap-2.5">
              <Zap className="w-4 h-4 text-pink-400 shrink-0" />
              <span>
                Uploads run non-blocking in the background — this dialog closes automatically so you can keep working while tracking live channel progress in the top bar &amp; Jobs tab.
              </span>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 bg-slate-900/90 border-t border-white/10 flex justify-end gap-3">
          <button
            type="button"
            className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-slate-300 transition-all cursor-pointer"
            onClick={closePublishModal}
          >
            Cancel
          </button>
          <button
            type="button"
            className={`px-5 py-2 rounded-xl text-xs font-bold text-white shadow-lg transition-all cursor-pointer flex items-center gap-1.5 ${
              publishMode === 'schedule'
                ? 'bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 shadow-purple-500/20'
                : 'bg-gradient-to-r from-pink-600 to-rose-600 hover:from-pink-500 hover:to-rose-500 shadow-pink-500/20'
            }`}
            onClick={handleAction}
            disabled={isDispatching || isScheduling || selectedAccountIds.size === 0}
          >
            {isDispatching || isScheduling ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {publishMode === 'schedule' ? 'Scheduling...' : 'Starting...'}
              </>
            ) : publishMode === 'schedule' ? (
              <>
                <Calendar className="w-3.5 h-3.5" />
                {clips.length > 1
                  ? `Schedule ${clips.length} Clips`
                  : 'Schedule Auto-Publish'}
              </>
            ) : (
              <>
                <Share2 className="w-3.5 h-3.5" />
                {clips.length > 1
                  ? `Publish ${clips.length} Clips Now`
                  : 'Publish to Selected Channels'}
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
