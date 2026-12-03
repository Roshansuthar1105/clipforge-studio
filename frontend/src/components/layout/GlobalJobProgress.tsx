import React, { useEffect } from 'react';
import {
  Loader2,
  X,
  Check,
  ArrowDown,
  Scissors,
  Rocket,
  Share2,
  ExternalLink,
  Flame,
  RotateCcw,
  SkipForward,
  Pause,
  Play,
  AlertTriangle,
} from 'lucide-react';
import { useJobsStore } from '@/stores/useJobsStore';
import { usePublishStore } from '@/stores/usePublishStore';
import { useSubtitleStore } from '@/stores/useSubtitleStore';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { cn } from '@/lib/utils';

export const GlobalJobProgress: React.FC = () => {
  const {
    activeJob,
    activeJobId,
    cancelActiveJob,
    pauseActiveJob,
    resumeActiveJob,
    retryJob,
    dismissActiveJob,
  } = useJobsStore();
  const {
    isPublishing: isPublishActive,
    isPaused: isPublishManualPaused,
    isFailed: isPublishFailed,
    pausedOnFailure: isPublishPaused,
    pausedErrorMessage: publishPausedError,
    activeBatchId,
    activeJobId: activePublishJobId,
    activeClipName,
    overallProgress: publishOverallProgress,
    currentClipProgress: publishClipProgress,
    currentBatchIndex,
    totalBatchCount,
    batchStageMsg,
    targetProgress,
    cancelActivePublishJob,
    pauseActivePublishJob,
    resumeActivePublishJob,
    retryFailedPublishJob,
    retryPausedBatch,
    skipPausedBatch,
    dismissPublishJob,
  } = usePublishStore();
  const {
    isBurning: isSubtitleBurning,
    isPaused: isSubtitlePaused,
    isFailed: isSubtitleFailed,
    activeSubtitleJobId,
    activeSubtitleJobName,
    burnProgress,
    currentClipProgress: subtitleClipProgress,
    currentClipIndex: subtitleClipIndex,
    totalClips: subtitleTotalClips,
    currentClipName: subtitleClipName,
    burnStageMsg,
    cancelSubtitleJob,
    pauseSubtitleJob,
    resumeSubtitleJob,
    retrySubtitleJob,
    dismissSubtitleJob,
  } = useSubtitleStore();

  const status = activeJob?.status || 'pending';
  const isVideoPaused = status === 'paused';
  const isVideoFailed = status === 'failed' || status === 'error';
  const isVideoCompleted = status === 'completed';
  const isVideoCancelled = status === 'cancelled';
  const isVideoRunning = !isVideoPaused && !isVideoFailed && !isVideoCompleted && !isVideoCancelled;

  // Auto-dismiss completed video job notification after 15 seconds
  useEffect(() => {
    if (status === 'completed') {
      const timer = setTimeout(() => {
        dismissActiveJob();
      }, 15000);
      return () => clearTimeout(timer);
    }
  }, [status, dismissActiveJob]);

  // Auto-dismiss completed publish notification after 15 seconds
  useEffect(() => {
    if (
      !isPublishActive &&
      !isPublishPaused &&
      !isPublishManualPaused &&
      !isPublishFailed &&
      (activePublishJobId || activeBatchId) &&
      publishOverallProgress === 100
    ) {
      const timer = setTimeout(() => {
        dismissPublishJob();
      }, 15000);
      return () => clearTimeout(timer);
    }
  }, [
    isPublishActive,
    isPublishPaused,
    isPublishManualPaused,
    isPublishFailed,
    activePublishJobId,
    activeBatchId,
    publishOverallProgress,
    dismissPublishJob,
  ]);

  // Auto-dismiss completed subtitle burn notification after 15 seconds
  useEffect(() => {
    if (!isSubtitleBurning && !isSubtitlePaused && !isSubtitleFailed && activeSubtitleJobId && burnProgress === 100) {
      const timer = setTimeout(() => {
        dismissSubtitleJob();
      }, 15000);
      return () => clearTimeout(timer);
    }
  }, [isSubtitleBurning, isSubtitlePaused, isSubtitleFailed, activeSubtitleJobId, burnProgress, dismissSubtitleJob]);

  const showVideoJob = Boolean(activeJobId || activeJob);
  const showPublishJob = Boolean(
    isPublishActive ||
      isPublishPaused ||
      isPublishManualPaused ||
      isPublishFailed ||
      (activePublishJobId && targetProgress.length > 0) ||
      (activeBatchId && publishOverallProgress > 0)
  );
  const showSubtitleJob = Boolean(
    isSubtitleBurning || isSubtitlePaused || isSubtitleFailed || (activeSubtitleJobId && burnProgress > 0)
  );

  if (!showVideoJob && !showPublishJob && !showSubtitleJob) return null;

  const pct = activeJob?.progress || 0;
  const stageMsg =
    status === 'completed'
      ? 'All reels sliced and ready! View them in your library or publish now.'
      : activeJob?.stage_msg || activeJob?.message || 'Processing job in background...';

  let step = 1;
  if (status === 'downloading') step = 2;
  else if (status === 'slicing' || status === 'processing') step = 3;
  else if (status === 'completed') step = 4;

  const isDownloading = status === 'downloading' || activeJob?.stage === 'downloading';
  const isClipping = (status === 'slicing' || status === 'processing') && activeJob?.stage === 'clipping';
  const isBatchPublish = Boolean(activeBatchId || totalBatchCount > 1);

  return (
    <div className="mx-auto mt-4 flex w-full max-w-7xl flex-col gap-3 px-4 sm:px-6 lg:px-8 animate-in fade-in slide-in-from-top-3">
      {/* 1. Active Video Slicing / Downloading Job */}
      {showVideoJob && (
        <Card className="relative overflow-hidden border-indigo-500/30 p-4 sm:p-5 shadow-2xl shadow-indigo-950/40">
          <div className="pointer-events-none absolute top-0 right-0 h-32 w-72 rounded-full bg-indigo-500/10 blur-3xl" />

          <div className="relative z-10 mb-3.5 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex size-9 shrink-0 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/20 text-indigo-400">
                {isVideoRunning ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : isVideoPaused ? (
                  <Pause className="size-4 text-amber-400" />
                ) : isVideoFailed ? (
                  <AlertTriangle className="size-4 text-rose-400" />
                ) : (
                  <Rocket className="size-4 text-emerald-400" />
                )}
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-foreground">Video Processing Job</span>
                  <Badge
                    variant={
                      isVideoCompleted
                        ? 'success'
                        : isVideoFailed
                        ? 'destructive'
                        : isVideoPaused || isDownloading
                        ? 'warning'
                        : 'default'
                    }
                  >
                    {isVideoPaused
                      ? 'Paused'
                      : isDownloading
                      ? 'Downloading'
                      : isClipping
                      ? 'Clipping'
                      : status}
                  </Badge>
                  {(isVideoPaused || isVideoFailed) && (activeJob?.failed_stage || activeJob?.last_stage || activeJob?.stage) && (
                    <Badge variant="outline">
                      Stage: {activeJob?.failed_stage || activeJob?.last_stage || activeJob?.stage}
                    </Badge>
                  )}
                  {activeJob?.current_clip && activeJob?.total_clips && (
                    <Badge variant="purple" className="font-mono">
                      Clip {activeJob.current_clip}/{activeJob.total_clips}
                    </Badge>
                  )}
                </div>
                <p className="mt-1 max-w-2xl truncate font-mono text-xs text-slate-300" title={stageMsg}>
                  {stageMsg}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-2 self-end sm:self-center shrink-0">
              <div className="text-right mr-1">
                <span className="font-mono text-xl font-black tracking-tight text-indigo-300">
                  {Math.round(pct)}%
                </span>
                {activeJob?.stage_progress !== undefined && activeJob.stage_progress > 0 && isVideoRunning && (
                  <span className="block font-mono text-[10px] text-muted-foreground">
                    Step: {Math.round(activeJob.stage_progress)}%
                  </span>
                )}
              </div>

              {isVideoRunning && (
                <>
                  <Button
                    variant="warning"
                    size="sm"
                    onClick={() => pauseActiveJob(activeJob?.id || activeJobId || undefined)}
                    title="Pause job at current stage"
                  >
                    <Pause data-icon="inline-start" />
                    Pause
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => cancelActiveJob()}
                  >
                    <X data-icon="inline-start" />
                    Cancel
                  </Button>
                </>
              )}

              {isVideoPaused && (
                <>
                  <Button
                    variant="success"
                    size="sm"
                    onClick={() => resumeActiveJob(activeJob?.id || activeJobId || undefined)}
                    title="Resume job from paused stage"
                  >
                    <Play data-icon="inline-start" />
                    Resume
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => cancelActiveJob()}
                  >
                    <X data-icon="inline-start" />
                    Cancel
                  </Button>
                </>
              )}

              {isVideoFailed && activeJobId && (
                <Button
                  variant="warning"
                  size="sm"
                  onClick={() => retryJob(activeJob?.id || activeJobId)}
                  title="Retry from the last stage where it failed"
                >
                  <RotateCcw data-icon="inline-start" />
                  Retry Stage
                </Button>
              )}

              {isVideoCompleted && (
                <Button
                  variant="success"
                  size="sm"
                  onClick={() => dismissActiveJob()}
                  title="Dismiss notification"
                >
                  <Check data-icon="inline-start" />
                  Dismiss
                </Button>
              )}

              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => dismissActiveJob()}
                title="Close notification"
              >
                <X />
              </Button>
            </div>
          </div>

          {/* Progress Bars */}
          <div className="relative z-10 flex flex-col gap-1.5">
            {isClipping && activeJob?.stage_progress !== undefined && (
              <div>
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-purple-300">
                  <span>Current Clip Progress ({activeJob.current_clip_name || `Clip ${activeJob.current_clip}`})</span>
                  <span>{activeJob.stage_progress}%</span>
                </div>
                <Progress
                  value={activeJob.stage_progress}
                  className="h-1.5"
                  indicatorClassName="bg-purple-500 from-purple-500 to-purple-500"
                />
              </div>
            )}

            {isDownloading && activeJob?.stage_progress !== undefined && activeJob.stage_progress > 0 && (
              <div>
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-amber-300">
                  <span>Source Video Download</span>
                  <span>{activeJob.stage_progress}%</span>
                </div>
                <Progress
                  value={activeJob.stage_progress}
                  className="h-1.5"
                  indicatorClassName="bg-amber-500 from-amber-500 to-amber-500"
                />
              </div>
            )}

            <div>
              {(isClipping || isDownloading) && (
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-muted-foreground">
                  <span>Overall Job Completion</span>
                  <span>{Math.round(pct)}%</span>
                </div>
              )}
              <Progress value={pct} />
            </div>
          </div>

          {/* 4-Step Stepper */}
          <div className="relative z-10 mt-3.5 grid grid-cols-2 gap-2 border-t border-white/5 pt-3 text-[11px] font-bold sm:grid-cols-4">
            <div className={cn('flex items-center gap-1.5', step >= 1 ? 'text-indigo-400' : 'text-slate-500')}>
              <div className={cn('flex size-4 items-center justify-center rounded-full text-[9px]', step >= 1 ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-500')}>
                <Check className="size-2.5" />
              </div>
              <span>1. Queue</span>
            </div>
            <div className={cn('flex items-center gap-1.5', step >= 2 ? 'text-indigo-400' : 'text-slate-500')}>
              <div className={cn('flex size-4 items-center justify-center rounded-full text-[9px]', step >= 2 ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-500')}>
                <ArrowDown className="size-2.5" />
              </div>
              <span>2. Download</span>
            </div>
            <div className={cn('flex items-center gap-1.5', step >= 3 ? 'text-indigo-400' : 'text-slate-500')}>
              <div className={cn('flex size-4 items-center justify-center rounded-full text-[9px]', step >= 3 ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-500')}>
                <Scissors className="size-2.5" />
              </div>
              <span>3. Slice Reels</span>
            </div>
            <div className={cn('flex items-center gap-1.5', step >= 4 ? 'text-emerald-400' : 'text-slate-500')}>
              <div className={cn('flex size-4 items-center justify-center rounded-full text-[9px]', step >= 4 ? 'bg-emerald-600 text-white' : 'bg-slate-800 text-slate-500')}>
                <Rocket className="size-2.5" />
              </div>
              <span>4. Ready</span>
            </div>
          </div>
        </Card>
      )}

      {/* 2. Active Subtitle Mounting Job */}
      {showSubtitleJob && (
        <Card className="relative overflow-hidden border-amber-500/30 p-4 sm:p-5 shadow-2xl shadow-amber-950/40">
          <div className="pointer-events-none absolute top-0 right-0 h-32 w-72 rounded-full bg-amber-500/10 blur-3xl" />

          <div className="relative z-10 mb-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex size-9 shrink-0 items-center justify-center rounded-xl border border-amber-500/30 bg-amber-500/20 text-amber-400">
                {isSubtitleBurning ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : isSubtitlePaused ? (
                  <Pause className="size-4 text-amber-400" />
                ) : isSubtitleFailed ? (
                  <AlertTriangle className="size-4 text-rose-400" />
                ) : (
                  <Flame className="size-4 text-emerald-400" />
                )}
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-foreground">Subtitle Mounting Engine</span>
                  <Badge
                    variant={
                      isSubtitleFailed
                        ? 'destructive'
                        : isSubtitlePaused
                        ? 'warning'
                        : !isSubtitleBurning && burnProgress === 100
                        ? 'success'
                        : 'warning'
                    }
                  >
                    {isSubtitlePaused
                      ? 'Paused'
                      : isSubtitleFailed
                      ? 'Failed'
                      : isSubtitleBurning
                      ? 'Mounting Subtitles'
                      : 'Completed'}
                  </Badge>
                  {subtitleTotalClips > 1 && (
                    <Badge variant="warning" className="font-mono">
                      Reel {subtitleClipIndex}/{subtitleTotalClips}
                    </Badge>
                  )}
                </div>
                <p className="mt-1 max-w-2xl truncate font-mono text-xs text-slate-300">
                  {burnStageMsg || `Mounting subtitles to ${subtitleClipName || activeSubtitleJobName || 'reel'}...`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-2 self-end sm:self-center shrink-0">
              <div className="text-right mr-1">
                <span className="font-mono text-xl font-black tracking-tight text-amber-300">
                  {burnProgress}%
                </span>
                {subtitleTotalClips > 1 && subtitleClipProgress > 0 && (
                  <span className="block font-mono text-[10px] text-muted-foreground">
                    Reel: {subtitleClipProgress}%
                  </span>
                )}
              </div>

              {isSubtitleBurning && (
                <>
                  <Button variant="warning" size="sm" onClick={() => pauseSubtitleJob()} title="Pause subtitle job">
                    <Pause data-icon="inline-start" />
                    Pause
                  </Button>
                  <Button variant="destructive" size="sm" onClick={() => cancelSubtitleJob()} title="Cancel subtitle job">
                    <X data-icon="inline-start" />
                    Cancel
                  </Button>
                </>
              )}

              {isSubtitlePaused && (
                <>
                  <Button variant="success" size="sm" onClick={() => resumeSubtitleJob()} title="Resume subtitle job">
                    <Play data-icon="inline-start" />
                    Resume
                  </Button>
                  <Button variant="destructive" size="sm" onClick={() => cancelSubtitleJob()} title="Cancel subtitle job">
                    <X data-icon="inline-start" />
                    Cancel
                  </Button>
                </>
              )}

              {isSubtitleFailed && (
                <Button variant="warning" size="sm" onClick={() => retrySubtitleJob()} title="Retry from failed stage/reel">
                  <RotateCcw data-icon="inline-start" />
                  Retry Stage
                </Button>
              )}

              <Button variant="ghost" size="icon-sm" onClick={() => dismissSubtitleJob()} title="Dismiss banner">
                <X />
              </Button>
            </div>
          </div>

          {/* Dual Subtitle Progress Tracks */}
          <div className="relative z-10 flex flex-col gap-1.5">
            {subtitleTotalClips > 1 && (
              <div>
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-amber-300">
                  <span>Current Reel Progress ({subtitleClipName || `Reel ${subtitleClipIndex}`})</span>
                  <span>{subtitleClipProgress}%</span>
                </div>
                <Progress
                  value={Math.max(5, subtitleClipProgress)}
                  className="h-1.5"
                  indicatorClassName="bg-amber-400 from-amber-400 to-amber-400"
                />
              </div>
            )}

            <div>
              {subtitleTotalClips > 1 && (
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-muted-foreground">
                  <span>Overall Folder Progress</span>
                  <span>{burnProgress}%</span>
                </div>
              )}
              <Progress
                value={Math.max(5, burnProgress)}
                indicatorClassName="from-amber-500 via-yellow-500 to-orange-500"
              />
            </div>
          </div>
        </Card>
      )}

      {/* 3. Active Publishing to Social Channels */}
      {showPublishJob && (
        <Card className="relative overflow-hidden border-pink-500/30 p-4 sm:p-5 shadow-2xl shadow-pink-950/40">
          <div className="pointer-events-none absolute top-0 right-0 h-32 w-72 rounded-full bg-pink-500/10 blur-3xl" />

          <div className="relative z-10 mb-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex size-9 shrink-0 items-center justify-center rounded-xl border border-pink-500/30 bg-pink-500/20 text-pink-400">
                {isPublishActive ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : isPublishManualPaused ? (
                  <Pause className="size-4 text-amber-400" />
                ) : isPublishPaused || isPublishFailed ? (
                  <AlertTriangle className="size-4 text-rose-400" />
                ) : (
                  <Share2 className="size-4 text-emerald-400" />
                )}
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-foreground">Social Media Publishing</span>
                  <Badge
                    variant={
                      isPublishPaused || isPublishFailed
                        ? 'destructive'
                        : isPublishManualPaused
                        ? 'warning'
                        : !isPublishActive && publishOverallProgress === 100
                        ? 'success'
                        : 'pink'
                    }
                  >
                    {isPublishPaused
                      ? 'Paused (Failure)'
                      : isPublishManualPaused
                      ? 'Paused'
                      : isPublishFailed
                      ? 'Failed'
                      : isPublishActive
                      ? isBatchPublish
                        ? 'Batch Posting'
                        : 'Publishing...'
                      : 'Completed'}
                  </Badge>
                  {isBatchPublish && totalBatchCount > 1 && (
                    <Badge variant="pink" className="font-mono">
                      File {currentBatchIndex}/{totalBatchCount}
                    </Badge>
                  )}
                </div>
                <p className="mt-1 max-w-2xl truncate font-mono text-xs text-slate-300">
                  {isPublishPaused && publishPausedError
                    ? publishPausedError
                    : batchStageMsg ||
                      (isBatchPublish
                        ? `Posting files ${currentBatchIndex}/${totalBatchCount}: ${activeClipName || 'reel'}...`
                        : activeClipName
                        ? `Publishing "${activeClipName}" across selected channels...`
                        : 'Uploading reels across channels...')}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-2 self-end sm:self-center shrink-0">
              <div className="text-right mr-1">
                <span className="font-mono text-xl font-black tracking-tight text-pink-300">
                  {publishOverallProgress}%
                </span>
                {isBatchPublish && publishClipProgress > 0 && (
                  <span className="block font-mono text-[10px] text-muted-foreground">
                    File: {publishClipProgress}%
                  </span>
                )}
              </div>

              {isPublishActive && (
                <Button variant="warning" size="sm" onClick={() => pauseActivePublishJob()} title="Pause publish job">
                  <Pause data-icon="inline-start" />
                  Pause
                </Button>
              )}

              {isPublishManualPaused && (
                <Button variant="success" size="sm" onClick={() => resumeActivePublishJob()} title="Resume publish job">
                  <Play data-icon="inline-start" />
                  Resume
                </Button>
              )}

              {isPublishPaused && activeBatchId && (
                <>
                  <Button variant="warning" size="sm" onClick={() => retryPausedBatch()} title="Retry failed clip">
                    <RotateCcw data-icon="inline-start" />
                    Retry Part
                  </Button>
                  <Button variant="default" size="sm" onClick={() => skipPausedBatch()} title="Skip failed clip and continue batch">
                    <SkipForward data-icon="inline-start" />
                    Skip Part
                  </Button>
                </>
              )}

              {isPublishFailed && !isPublishPaused && (
                <Button variant="warning" size="sm" onClick={() => retryFailedPublishJob()} title="Retry failed channels">
                  <RotateCcw data-icon="inline-start" />
                  Retry Failed
                </Button>
              )}

              {(isPublishActive || isPublishPaused || isPublishManualPaused) && (
                <Button variant="destructive" size="sm" onClick={() => cancelActivePublishJob()} title="Cancel publish job">
                  <X data-icon="inline-start" />
                  Cancel
                </Button>
              )}

              <Button variant="ghost" size="icon-sm" onClick={() => dismissPublishJob()} title="Dismiss banner">
                <X />
              </Button>
            </div>
          </div>

          {/* Progress Tracks */}
          <div className="relative z-10 flex flex-col gap-1.5">
            {isBatchPublish && totalBatchCount > 1 && (
              <div>
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-pink-300">
                  <span>Current File Upload ({activeClipName || `Part ${currentBatchIndex}`})</span>
                  <span>{publishClipProgress}%</span>
                </div>
                <Progress
                  value={Math.max(5, publishClipProgress)}
                  className="h-1.5"
                  indicatorClassName="bg-pink-500 from-pink-500 to-pink-500"
                />
              </div>
            )}

            <div>
              {isBatchPublish && totalBatchCount > 1 && (
                <div className="mb-0.5 flex justify-between font-mono text-[10px] text-muted-foreground">
                  <span>Overall Batch Sequence Progress</span>
                  <span>{publishOverallProgress}%</span>
                </div>
              )}
              <Progress
                value={Math.max(5, publishOverallProgress)}
                indicatorClassName="from-pink-500 via-rose-500 to-indigo-500"
              />
            </div>
          </div>

          {/* Destination Target Pills */}
          {targetProgress.length > 0 && (
            <div className="relative z-10 mt-3 flex flex-wrap items-center gap-2 border-t border-white/5 pt-2.5">
              <span className="text-[10px] font-bold uppercase text-slate-500">Channels:</span>
              {targetProgress.map((tgt, i) => (
                <div
                  key={i}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-black/40 px-2.5 py-1 text-xs font-semibold text-slate-300"
                >
                  <span
                    className={cn(
                      'size-2 rounded-full',
                      tgt.status === 'success'
                        ? 'bg-emerald-400'
                        : tgt.status === 'failed'
                        ? 'bg-rose-400'
                        : tgt.status === 'paused'
                        ? 'bg-amber-400'
                        : 'bg-amber-400 animate-ping'
                    )}
                  />
                  <span>{tgt.account_alias || tgt.platform}</span>
                  {tgt.progress !== undefined && tgt.progress > 0 && tgt.status !== 'success' && (
                    <span className="font-mono text-[10px] text-pink-300">({tgt.progress}%)</span>
                  )}
                  {tgt.url && (
                    <a
                      href={tgt.url}
                      target="_blank"
                      rel="noreferrer"
                      className="ml-1 text-pink-400 hover:text-pink-300"
                      title="View Post"
                    >
                      <ExternalLink className="size-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
};
