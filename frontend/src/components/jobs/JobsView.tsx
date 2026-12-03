import React, { useEffect, useState } from 'react';
import {
  ListChecks,
  History,
  Trash2,
  X,
  ExternalLink,
  Calendar,
  Clock,
  Layers,
  Edit3,
  Play,
  Pause,
  RotateCcw,
  SkipForward,
  CheckCircle2,
  AlertTriangle,
  Loader2,
  Eye,
} from 'lucide-react';
import { useJobsStore } from '@/stores/useJobsStore';
import { useScheduleStore } from '@/stores/useScheduleStore';
import { useSubtitleStore } from '@/stores/useSubtitleStore';
import { PublishDetailsModal } from '@/components/publisher/PublishDetailsModal';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { cn } from '@/lib/utils';
import type { PublishRecord, ScheduledPost } from '@/types';

export const JobsView: React.FC = () => {
  const {
    jobsList,
    publishHistory,
    loadJobsList,
    loadPublishHistory,
    cancelActiveJob,
    pauseActiveJob,
    resumeActiveJob,
    retryJob,
    skipBatchJob,
    deleteJob,
    clearCompletedJobs,
    deletePublishRecord,
    clearPublishHistory,
    activeJobFilter,
    setJobFilter,
    activePublishFilter,
    setPublishFilter,
  } = useJobsStore();

  const {
    isBurning: isSubtitleBurning,
    isPaused: isSubtitlePaused,
    isFailed: isSubtitleFailed,
    activeSubtitleJobId,
    burnProgress,
    currentClipProgress: subtitleClipProgress,
    currentClipIndex: subtitleClipIndex,
    totalClips: subtitleTotalClips,
    currentClipName: subtitleClipName,
    burnStageMsg,
    pauseSubtitleJob,
    resumeSubtitleJob,
    retrySubtitleJob,
    cancelSubtitleJob,
    dismissSubtitleJob,
  } = useSubtitleStore();

  const {
    scheduledPosts,
    schedulerPaused,
    loadScheduledPosts,
    loadSchedulerStatus,
    pauseScheduler,
    resumeScheduler,
    openEditModal,
    cancelSchedule,
    publishNow,
    pauseSchedule,
    resumeSchedule,
    retrySchedule,
    activeFilter: scheduleFilter,
    setFilter: setScheduleFilter,
  } = useScheduleStore();

  const [activeTab, setActiveTab] = useState<'jobs' | 'scheduled' | 'history'>('jobs');
  const [selectedHistoryRecord, setSelectedHistoryRecord] = useState<PublishRecord | null>(null);
  const [selectedScheduledPost, setSelectedScheduledPost] = useState<ScheduledPost | null>(null);
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    loadJobsList();
    loadPublishHistory();
    loadScheduledPosts();
    loadSchedulerStatus();

    const handleRefreshJobs = () => loadJobsList();
    window.addEventListener('clipforge:refresh-jobs', handleRefreshJobs);

    const timer = setInterval(() => {
      loadScheduledPosts();
      loadJobsList();
      loadSchedulerStatus();
      setNowMs(Date.now());
    }, 10000);
    return () => {
      window.removeEventListener('clipforge:refresh-jobs', handleRefreshJobs);
      clearInterval(timer);
    };
  }, [loadJobsList, loadPublishHistory, loadScheduledPosts, loadSchedulerStatus]);

  const filteredJobs = jobsList.filter((j) => {
    if (activeJobFilter === 'running')
      return (
        j.status === 'queued' ||
        j.status === 'pending' ||
        j.status === 'downloading' ||
        j.status === 'slicing' ||
        j.status === 'processing' ||
        j.status === 'uploading' ||
        j.status === 'running' ||
        j.status === 'paused' ||
        j.status === 'paused_on_failure'
      );
    if (activeJobFilter === 'completed') return j.status === 'completed';
    if (activeJobFilter === 'error')
      return (
        j.status === 'error' ||
        j.status === 'failed' ||
        j.status === 'cancelled' ||
        j.status === 'partial'
      );
    return true;
  });

  const filteredHistory = publishHistory.filter((h) => {
    if (activePublishFilter === 'all') return true;
    if (h.platform === activePublishFilter) return true;
    return h.targets?.some((t) => t.platform === activePublishFilter);
  });

  const pendingScheduledCount = scheduledPosts.filter((p) => p.status === 'scheduled').length;

  const formatScheduledCountdown = (isoString: string) => {
    try {
      const target = new Date(isoString).getTime();
      const diffMs = target - nowMs;

      if (diffMs <= 0) {
        return 'Due now (auto-publishing...)';
      }

      const diffMins = Math.floor(diffMs / (1000 * 60));
      const diffHours = Math.floor(diffMins / 60);
      const diffDays = Math.floor(diffHours / 24);

      if (diffDays > 0) {
        return `In ${diffDays} day${diffDays > 1 ? 's' : ''}, ${diffHours % 24} hr`;
      }
      if (diffHours > 0) {
        return `In ${diffHours} hr, ${diffMins % 60} min`;
      }
      return `In ${diffMins} min`;
    } catch {
      return isoString;
    }
  };

  return (
    <div className="flex flex-col gap-6 pb-12 animate-in fade-in">
      {/* Top Header & Segmented Tabs */}
      <div className="flex flex-col items-stretch justify-between gap-4 sm:flex-row sm:items-center">
        <div className="inline-flex self-start rounded-2xl border border-border bg-slate-900/80 p-1.5 shadow-inner backdrop-blur-md">
          <button
            type="button"
            className={cn(
              'flex cursor-pointer items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition-all',
              activeTab === 'jobs'
                ? 'bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-lg shadow-indigo-500/25'
                : 'text-slate-400 hover:bg-white/5 hover:text-white'
            )}
            onClick={() => setActiveTab('jobs')}
          >
            <ListChecks className="size-4" />
            <span>Background Jobs</span>
            <span className="rounded-full bg-white/20 px-2 py-0.5 font-mono text-[10px] font-bold">
              {jobsList.length}
            </span>
          </button>

          <button
            type="button"
            className={cn(
              'flex cursor-pointer items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition-all',
              activeTab === 'scheduled'
                ? 'bg-gradient-to-r from-purple-600 to-pink-600 text-white shadow-lg shadow-purple-500/25'
                : 'text-slate-400 hover:bg-white/5 hover:text-white'
            )}
            onClick={() => setActiveTab('scheduled')}
          >
            <Calendar className="size-4" />
            <span>Scheduled Posts</span>
            {pendingScheduledCount > 0 ? (
              <span className="animate-pulse rounded-full bg-pink-500 px-2 py-0.5 font-mono text-[10px] font-extrabold text-white">
                {pendingScheduledCount}
              </span>
            ) : (
              <span className="rounded-full bg-white/20 px-2 py-0.5 font-mono text-[10px] font-bold">
                {scheduledPosts.length}
              </span>
            )}
          </button>

          <button
            type="button"
            className={cn(
              'flex cursor-pointer items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition-all',
              activeTab === 'history'
                ? 'bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-lg shadow-indigo-500/25'
                : 'text-slate-400 hover:bg-white/5 hover:text-white'
            )}
            onClick={() => setActiveTab('history')}
          >
            <History className="size-4" />
            <span>Publish Audit Log</span>
            <span className="rounded-full bg-white/20 px-2 py-0.5 font-mono text-[10px] font-bold">
              {publishHistory.length}
            </span>
          </button>
        </div>

        {/* Clear Action Buttons */}
        <div className="flex items-center gap-2">
          {activeTab === 'jobs' && jobsList.length > 0 && (
            <Button variant="secondary" onClick={clearCompletedJobs}>
              <Trash2 data-icon="inline-start" />
              Clear Completed
            </Button>
          )}

          {activeTab === 'history' && publishHistory.length > 0 && (
            <Button variant="destructive" onClick={clearPublishHistory}>
              <Trash2 data-icon="inline-start" />
              Clear Audit Log
            </Button>
          )}
        </div>
      </div>

      {/* Tab 1: Background Jobs */}
      {activeTab === 'jobs' && (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-2">
            {(['all', 'running', 'completed', 'error'] as const).map((f) => (
              <Button
                key={f}
                variant={activeJobFilter === f ? 'default' : 'outline'}
                size="sm"
                className="capitalize"
                onClick={() => setJobFilter(f)}
              >
                {f}
              </Button>
            ))}
          </div>

          {/* Active Subtitle Mounting Card fallback only if not already merged in jobsList */}
          {(isSubtitleBurning || isSubtitlePaused || isSubtitleFailed || (activeSubtitleJobId && burnProgress > 0 && burnProgress < 100)) &&
            !jobsList.some((j) => j.id === activeSubtitleJobId) && (
              <Card className="relative overflow-hidden border-amber-500/40 bg-amber-950/20 p-5">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="warning" className="font-mono">
                        SUBTITLE-JOB
                      </Badge>
                      <Badge variant={isSubtitleFailed ? 'destructive' : 'warning'}>
                        {isSubtitlePaused ? 'Paused' : isSubtitleFailed ? 'Failed' : 'Mounting Subtitles'}
                      </Badge>
                      {subtitleTotalClips > 1 && (
                        <Badge variant="warning" className="font-mono">
                          Reel {subtitleClipIndex}/{subtitleTotalClips}
                        </Badge>
                      )}
                    </div>

                    <h4 className="mt-2 truncate text-sm font-bold text-foreground">
                      {subtitleClipName || 'Subtitle Mounting Pipeline'}
                    </h4>
                    <p className="mt-1 flex items-center gap-1.5 font-mono text-xs text-amber-300">
                      {isSubtitleBurning && <Loader2 className="size-3.5 animate-spin text-amber-400" />}
                      <span className="truncate">{burnStageMsg || 'Rendering and burning subtitles...'}</span>
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <span className="font-mono text-base font-extrabold text-amber-300 mr-1">
                      {burnProgress}%
                    </span>
                    {isSubtitleBurning && (
                      <>
                        <Button variant="warning" size="sm" onClick={() => pauseSubtitleJob()}>
                          <Pause data-icon="inline-start" /> Pause
                        </Button>
                        <Button variant="destructive" size="sm" onClick={() => cancelSubtitleJob()}>
                          <X data-icon="inline-start" /> Cancel
                        </Button>
                      </>
                    )}
                    {isSubtitlePaused && (
                      <>
                        <Button variant="success" size="sm" onClick={() => resumeSubtitleJob()}>
                          <Play data-icon="inline-start" /> Resume
                        </Button>
                        <Button variant="destructive" size="sm" onClick={() => cancelSubtitleJob()}>
                          <X data-icon="inline-start" /> Cancel
                        </Button>
                      </>
                    )}
                    {isSubtitleFailed && (
                      <Button variant="warning" size="sm" onClick={() => retrySubtitleJob()}>
                        <RotateCcw data-icon="inline-start" /> Retry
                      </Button>
                    )}
                    <Button variant="ghost" size="icon-sm" onClick={() => dismissSubtitleJob()} title="Dismiss notification">
                      <X />
                    </Button>
                  </div>
                </div>

                <div className="mt-4 flex flex-col gap-1.5">
                  {subtitleTotalClips > 1 && (
                    <div>
                      <div className="mb-0.5 flex justify-between font-mono text-[10px] text-amber-300">
                        <span>Current Reel: {subtitleClipName || `Reel ${subtitleClipIndex}`}</span>
                        <span>{subtitleClipProgress}%</span>
                      </div>
                      <Progress
                        value={Math.max(5, subtitleClipProgress)}
                        className="h-1.5"
                        indicatorClassName="bg-amber-400 from-amber-400 to-amber-400"
                      />
                    </div>
                  )}
                  <Progress
                    value={burnProgress}
                    indicatorClassName="from-amber-500 to-yellow-400"
                  />
                </div>
              </Card>
            )}

          {filteredJobs.length === 0 ? (
            <Card className="p-16 text-center bg-slate-900/30">
              <div className="mx-auto mb-4 flex size-16 items-center justify-center rounded-3xl border border-indigo-500/20 bg-indigo-500/10 text-indigo-400">
                <Layers className="size-8" />
              </div>
              <h3 className="text-base font-bold text-foreground">No jobs found</h3>
              <p className="mx-auto mt-1 max-w-sm text-xs text-muted-foreground">
                Trigger a video slice in the Studio tab to watch background rendering progress here in real-time.
              </p>
            </Card>
          ) : (
            <div className="flex flex-col gap-3">
              {filteredJobs.map((job) => {
                const isActivelyRunning =
                  job.status === 'queued' ||
                  job.status === 'pending' ||
                  job.status === 'downloading' ||
                  job.status === 'slicing' ||
                  job.status === 'processing' ||
                  job.status === 'uploading' ||
                  job.status === 'running';
                const isPaused = job.status === 'paused';
                const isPausedOnFailure = job.status === 'paused_on_failure';
                const isFailedOrPartial =
                  job.status === 'error' ||
                  job.status === 'failed' ||
                  job.status === 'partial';
                const isDownloading = job.status === 'downloading' || job.stage === 'downloading';
                const isClipping = (job.status === 'slicing' || job.status === 'processing') && job.stage === 'clipping';
                const stageLabel = job.failed_stage || job.last_stage || job.stage;

                return (
                  <Card
                    key={job.id}
                    className="p-5 hover:border-indigo-500/40"
                  >
                    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                      <div className="flex-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-lg border border-indigo-500/20 bg-indigo-500/10 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-400">
                            #{job.id.slice(0, 8)}
                          </span>
                          {job.kind === 'subtitle' && (
                            <Badge variant="warning">Subtitles</Badge>
                          )}
                          {job.kind === 'publish' && (
                            <Badge variant="pink">Publish</Badge>
                          )}
                          <Badge
                            variant={
                              job.status === 'completed'
                                ? 'success'
                                : isFailedOrPartial || job.status === 'cancelled' || isPausedOnFailure
                                ? 'destructive'
                                : isPaused || isDownloading
                                ? 'warning'
                                : 'default'
                            }
                          >
                            {isDownloading
                              ? 'Downloading'
                              : isClipping
                              ? 'Clipping'
                              : isPausedOnFailure
                              ? 'Paused (Failure)'
                              : isPaused
                              ? 'Paused'
                              : job.status}
                          </Badge>
                          {(isPaused || isFailedOrPartial || isPausedOnFailure) && stageLabel && (
                            <Badge variant="outline">
                              {isFailedOrPartial ? `Failed at: ${stageLabel}` : `Stage: ${stageLabel}`}
                            </Badge>
                          )}
                          {job.current_clip && job.total_clips && (
                            <Badge variant="purple" className="font-mono">
                              Clip {job.current_clip}/{job.total_clips}
                            </Badge>
                          )}
                          {job.download_details && isDownloading && (
                            <Badge variant="warning" className="font-mono">
                              {job.download_details.downloaded_mb}/{job.download_details.total_mb} MB ({job.download_details.pct}%)
                              {job.download_details.speed ? ` • ${job.download_details.speed}` : ''}
                            </Badge>
                          )}
                        </div>

                        <h4 className="mt-2 truncate text-sm font-bold text-foreground">
                          {job.title || job.url || 'Video Slice Job'}
                        </h4>
                        <p
                          className="mt-1 flex items-center gap-1.5 truncate font-mono text-xs text-slate-300"
                          title={job.stage_msg || job.message}
                        >
                          {isActivelyRunning && <Loader2 className="size-3.5 shrink-0 animate-spin text-indigo-400" />}
                          {isPaused && <Pause className="size-3.5 shrink-0 text-amber-400" />}
                          {(isFailedOrPartial || isPausedOnFailure) && (
                            <AlertTriangle className="size-3.5 shrink-0 text-rose-400" />
                          )}
                          <span className="truncate">{job.stage_msg || job.message || 'Processing...'}</span>
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center justify-end gap-2 self-end sm:self-center shrink-0">
                        <div className="mr-1 text-right">
                          <span className="font-mono text-base font-extrabold text-foreground">
                            {Math.round(job.progress)}%
                          </span>
                          {isActivelyRunning && job.stage_progress !== undefined && job.stage_progress > 0 && (
                            <span className="block font-mono text-[10px] text-muted-foreground">
                              Step: {Math.round(job.stage_progress)}%
                            </span>
                          )}
                        </div>

                        {isActivelyRunning && (
                          <>
                            <Button
                              variant="warning"
                              size="sm"
                              onClick={() => pauseActiveJob(job.id)}
                              title="Pause job at current stage"
                            >
                              <Pause data-icon="inline-start" />
                              Pause
                            </Button>
                            <Button
                              variant="destructive"
                              size="icon"
                              onClick={() => cancelActiveJob(job.id)}
                              title="Cancel Job"
                            >
                              <X />
                            </Button>
                          </>
                        )}

                        {isPaused && (
                          <>
                            <Button
                              variant="success"
                              size="sm"
                              onClick={() => resumeActiveJob(job.id)}
                              title={`Resume from ${stageLabel || 'last stage'}`}
                            >
                              <Play data-icon="inline-start" />
                              Resume
                            </Button>
                            <Button
                              variant="destructive"
                              size="icon"
                              onClick={() => cancelActiveJob(job.id)}
                              title="Cancel Job"
                            >
                              <X />
                            </Button>
                          </>
                        )}

                        {isPausedOnFailure && (
                          <>
                            <Button
                              variant="warning"
                              size="sm"
                              onClick={() => retryJob(job.id)}
                              title="Retry failed clip from last stage"
                            >
                              <RotateCcw data-icon="inline-start" />
                              Retry Part
                            </Button>
                            <Button
                              variant="default"
                              size="sm"
                              onClick={() => skipBatchJob(job.id)}
                              title="Skip failed clip and continue batch"
                            >
                              <SkipForward data-icon="inline-start" />
                              Skip Part
                            </Button>
                            <Button
                              variant="destructive"
                              size="icon"
                              onClick={() => cancelActiveJob(job.id)}
                              title="Cancel Job"
                            >
                              <X />
                            </Button>
                          </>
                        )}

                        {isFailedOrPartial && (
                          <>
                            <Button
                              variant="warning"
                              size="sm"
                              onClick={() => retryJob(job.id)}
                              title={`Retry from ${stageLabel || 'last failed stage'}`}
                            >
                              <RotateCcw data-icon="inline-start" />
                              Retry
                            </Button>
                            <Button
                              variant="secondary"
                              size="icon"
                              onClick={() => deleteJob(job.id)}
                              title="Delete from list"
                            >
                              <Trash2 />
                            </Button>
                          </>
                        )}

                        {!isActivelyRunning && !isPaused && !isPausedOnFailure && !isFailedOrPartial && (
                          <Button
                            variant="secondary"
                            size="icon"
                            onClick={() => deleteJob(job.id)}
                            title="Delete from list"
                          >
                            <Trash2 />
                          </Button>
                        )}
                      </div>
                    </div>

                    {/* Progress Bars */}
                    <div className="mt-3.5 flex flex-col gap-1.5">
                      {isActivelyRunning && job.stage_progress !== undefined && job.stage_progress > 0 && (
                        <div>
                          <div className="mb-0.5 flex justify-between font-mono text-[10px] text-purple-300">
                            <span>{isClipping ? `Clip ${job.current_clip || 1} Progress` : 'Stage Progress'}</span>
                            <span>{job.stage_progress}%</span>
                          </div>
                          <Progress
                            value={job.stage_progress}
                            className="h-1.5"
                            indicatorClassName="bg-purple-500 from-purple-500 to-purple-500"
                          />
                        </div>
                      )}

                      <Progress value={job.progress} />
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Scheduled Posts (Auto-Publishing Queue) */}
      {activeTab === 'scheduled' && (
        <div className="flex flex-col gap-4">
          <div className="flex flex-col items-stretch justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex flex-wrap gap-2">
              {(['all', 'scheduled', 'paused', 'completed', 'failed'] as const).map((f) => (
                <Button
                  key={f}
                  variant={scheduleFilter === f ? 'default' : 'outline'}
                  size="sm"
                  className={cn('capitalize', scheduleFilter === f && 'bg-purple-600 hover:bg-purple-500')}
                  onClick={() => setScheduleFilter(f)}
                >
                  {f}
                </Button>
              ))}
            </div>

            {/* Global Auto-Scheduler Pause / Resume Control */}
            <div className="flex items-center gap-2 self-start sm:self-auto">
              <Badge variant={schedulerPaused ? 'warning' : 'success'}>
                {schedulerPaused ? 'Auto-Scheduler: Paused' : 'Auto-Scheduler: Active'}
              </Badge>
              {schedulerPaused ? (
                <Button variant="success" size="sm" onClick={resumeScheduler}>
                  <Play data-icon="inline-start" />
                  Resume Scheduler
                </Button>
              ) : (
                <Button variant="warning" size="sm" onClick={pauseScheduler}>
                  <Pause data-icon="inline-start" />
                  Pause Scheduler
                </Button>
              )}
            </div>
          </div>

          {scheduledPosts.length === 0 ? (
            <Card className="p-16 text-center bg-slate-900/30">
              <div className="mx-auto mb-4 flex size-16 items-center justify-center rounded-3xl border border-purple-500/20 bg-purple-500/10 text-purple-400">
                <Calendar className="size-8" />
              </div>
              <h3 className="text-base font-bold text-foreground">No scheduled posts found</h3>
              <p className="mx-auto mt-1 max-w-sm text-xs text-muted-foreground">
                Select any clip in the Library, click Publish, and choose "Schedule for Later" to set automated social posting times.
              </p>
            </Card>
          ) : (
            <div className="flex flex-col gap-3">
              {scheduledPosts.map((post) => {
                const isPending = post.status === 'scheduled';
                const isPaused = post.status === 'paused';
                const isPublishing = post.status === 'publishing';
                const isFailed = post.status === 'failed';

                return (
                  <Card
                    key={post.id}
                    className="flex flex-col items-start justify-between gap-4 p-5 hover:border-purple-500/40 lg:flex-row lg:items-center"
                  >
                    <div className="flex flex-1 items-start gap-4 min-w-0">
                      {/* Left Status Icon */}
                      <div
                        className={cn(
                          'flex size-12 shrink-0 items-center justify-center rounded-2xl border',
                          isPending
                            ? 'border-purple-500/30 bg-purple-500/15 text-purple-400'
                            : isPaused
                            ? 'border-amber-500/30 bg-amber-500/15 text-amber-400'
                            : post.status === 'completed'
                            ? 'border-emerald-500/30 bg-emerald-500/15 text-emerald-400'
                            : 'border-rose-500/30 bg-rose-500/15 text-rose-400'
                        )}
                      >
                        {isPublishing ? (
                          <Loader2 className="size-6 animate-spin" />
                        ) : isPaused ? (
                          <Pause className="size-6" />
                        ) : isPending ? (
                          <Calendar className="size-6" />
                        ) : post.status === 'completed' ? (
                          <CheckCircle2 className="size-6" />
                        ) : (
                          <AlertTriangle className="size-6" />
                        )}
                      </div>

                      {/* Post Details */}
                      <div className="flex-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <h4 className="max-w-md truncate text-sm font-bold text-foreground">
                            {post.title || post.clip_name}
                          </h4>
                          <Badge
                            variant={
                              isPending
                                ? 'purple'
                                : isPaused
                                ? 'warning'
                                : post.status === 'completed'
                                ? 'success'
                                : 'destructive'
                            }
                          >
                            {post.status}
                          </Badge>
                          {(isPaused || isFailed) && (post.failed_stage || post.last_stage) && (
                            <Badge variant="outline">
                              {isFailed ? `Failed at: ${post.failed_stage || post.last_stage}` : `Stage: ${post.last_stage}`}
                            </Badge>
                          )}
                        </div>

                        {/* Scheduled Countdown & Time */}
                        <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs font-medium text-purple-300">
                          <span className="flex items-center gap-1.5 rounded-lg border border-purple-500/20 bg-purple-500/10 px-2.5 py-0.5">
                            <Clock className="size-3.5 text-purple-400" />
                            {isPaused ? 'Schedule paused' : formatScheduledCountdown(post.scheduled_time)}
                          </span>
                          <span className="text-slate-500">•</span>
                          <span className="font-mono text-[11px] text-muted-foreground">
                            {new Date(post.scheduled_time).toLocaleString()}
                          </span>
                        </div>

                        {/* Target Channels */}
                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          <span className="text-[11px] text-muted-foreground">Targets:</span>
                          {post.targets.map((t, idx) => (
                            <span
                              key={idx}
                              className={cn(
                                'inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-0.5 text-[10px] font-bold',
                                t.platform === 'youtube'
                                  ? 'border-rose-500/30 bg-rose-500/15 text-rose-300'
                                  : t.platform === 'instagram'
                                  ? 'border-pink-500/30 bg-pink-500/15 text-pink-300'
                                  : 'border-blue-500/30 bg-blue-500/15 text-blue-300'
                              )}
                            >
                              {t.avatar_url && (
                                <img src={t.avatar_url} alt="" className="size-3.5 rounded-full object-cover" />
                              )}
                              <span>{t.account_alias || t.platform}</span>
                            </span>
                          ))}
                        </div>

                        {/* Error message callout if failed */}
                        {post.error_message && (
                          <div className="mt-2 rounded-xl border border-rose-500/20 bg-rose-950/40 p-2 font-mono text-xs text-rose-300">
                            {post.error_message}
                          </div>
                        )}

                        {/* Published URLs if completed */}
                        {post.published_urls && post.published_urls.length > 0 && (
                          <div className="mt-2 flex flex-wrap items-center gap-2">
                            {post.published_urls.map((url, uidx) => (
                              <a
                                key={uidx}
                                href={url}
                                target="_blank"
                                rel="noreferrer"
                                className="flex items-center gap-1 rounded-lg border border-indigo-500/30 bg-indigo-500/15 px-2.5 py-1 text-xs font-bold text-indigo-300 transition-all hover:bg-indigo-500/25"
                              >
                                <ExternalLink className="size-3" /> View Post
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Actions */}
                    <div className="flex flex-wrap items-center gap-2 self-end lg:self-center shrink-0">
                      <Button
                        variant="secondary"
                        onClick={() => {
                          setSelectedScheduledPost(post);
                          setSelectedHistoryRecord(null);
                          setIsDetailsModalOpen(true);
                        }}
                        title="View complete upload & scheduling details"
                      >
                        <Eye data-icon="inline-start" />
                        Details
                      </Button>

                      {(isPending || isPaused) && (
                        <Button
                          variant="secondary"
                          onClick={() => openEditModal(post)}
                          title="Edit scheduled time, title, caption, or targets"
                        >
                          <Edit3 data-icon="inline-start" />
                          Edit
                        </Button>
                      )}

                      {(isPending || isPublishing) && (
                        <Button
                          variant="warning"
                          onClick={() => pauseSchedule(post.id)}
                          title="Pause this scheduled post"
                        >
                          <Pause data-icon="inline-start" />
                          Pause
                        </Button>
                      )}

                      {isPaused && (
                        <Button
                          variant="success"
                          onClick={() => resumeSchedule(post.id)}
                          title="Resume this scheduled post"
                        >
                          <Play data-icon="inline-start" />
                          Resume
                        </Button>
                      )}

                      {isPending && (
                        <Button
                          className="bg-gradient-to-r from-emerald-600 to-teal-600 text-white hover:from-emerald-500 hover:to-teal-500"
                          onClick={() => publishNow(post.id)}
                          title="Bypass timer and publish immediately"
                        >
                          <Play data-icon="inline-start" className="fill-current" />
                          Publish Now
                        </Button>
                      )}

                      {isFailed && (
                        <Button
                          variant="warning"
                          onClick={() => retrySchedule(post.id)}
                          title="Retry publishing from the failed stage/channels"
                        >
                          <RotateCcw data-icon="inline-start" />
                          Retry
                        </Button>
                      )}

                      <Button
                        variant="secondary"
                        size="icon"
                        className="hover:border-rose-500/30 hover:bg-rose-500/15 hover:text-rose-400"
                        onClick={() => cancelSchedule(post.id)}
                        title="Cancel scheduled post"
                      >
                        <Trash2 />
                      </Button>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Publish Audit Log */}
      {activeTab === 'history' && (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-2">
            {(['all', 'youtube', 'instagram', 'facebook'] as const).map((p) => (
              <Button
                key={p}
                variant={activePublishFilter === p ? 'default' : 'outline'}
                size="sm"
                className="capitalize"
                onClick={() => setPublishFilter(p)}
              >
                {p}
              </Button>
            ))}
          </div>

          {filteredHistory.length === 0 ? (
            <Card className="p-16 text-center bg-slate-900/30">
              <div className="mx-auto mb-4 flex size-16 items-center justify-center rounded-3xl border border-indigo-500/20 bg-indigo-500/10 text-indigo-400">
                <History className="size-8" />
              </div>
              <h3 className="text-base font-bold text-foreground">No publish records yet</h3>
              <p className="mx-auto mt-1 max-w-sm text-xs text-muted-foreground">
                Publish a clip from the Library or wait for an automated scheduler post to see verified audit records and direct post links here.
              </p>
            </Card>
          ) : (
            <div className="flex flex-col gap-3">
              {filteredHistory.map((rec, i) => {
                const targets = rec.targets && rec.targets.length > 0 ? rec.targets : [];
                const anySuccess = targets.some((t) => t.status === 'success' || t.url);
                const allSuccess = targets.length > 0 && targets.every((t) => t.status === 'success');
                const allFailed = targets.length > 0 && targets.every((t) => t.status === 'failed');
                const overallStatus =
                  rec.status ||
                  (allSuccess ? 'completed' : allFailed ? 'failed' : anySuccess ? 'partial' : 'completed');

                return (
                  <Card
                    key={rec.job_id || i}
                    className="flex flex-col gap-3.5 p-5 hover:border-indigo-500/30"
                  >
                    {/* Top Row: Title, Job ID, Status, Timestamp & Action Buttons */}
                    <div className="flex flex-col items-start justify-between gap-3 border-b border-white/5 pb-3 sm:flex-row sm:items-center">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <h4 className="max-w-md truncate text-sm font-bold text-foreground">
                            {rec.title || rec.clip_name}
                          </h4>
                          <Badge
                            variant={
                              overallStatus === 'completed' || overallStatus === 'published'
                                ? 'success'
                                : overallStatus === 'failed'
                                ? 'destructive'
                                : 'warning'
                            }
                          >
                            {overallStatus}
                          </Badge>
                          {rec.job_id && (
                            <span className="font-mono text-[10px] text-slate-500">
                              #{rec.job_id.slice(0, 8)}
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 flex items-center gap-2 text-[11px] text-muted-foreground">
                          <span className="max-w-xs truncate font-mono text-slate-500">{rec.clip_name}</span>
                          <span>•</span>
                          <span>
                            {rec.published_at ? new Date(rec.published_at).toLocaleString() : 'Recently'}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            setSelectedHistoryRecord(rec);
                            setSelectedScheduledPost(null);
                            setIsDetailsModalOpen(true);
                          }}
                          title="View complete upload report and parameters"
                        >
                          <Eye data-icon="inline-start" />
                          Details
                        </Button>

                        <Button
                          variant="secondary"
                          size="icon-sm"
                          className="hover:border-rose-500/30 hover:bg-rose-500/15 hover:text-rose-400"
                          onClick={() => deletePublishRecord(rec.job_id)}
                          title="Delete from history"
                        >
                          <Trash2 />
                        </Button>
                      </div>
                    </div>

                    {/* Channels & Targets List */}
                    <div className="flex flex-col gap-2">
                      <span className="block text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                        Destinations & Published Links ({targets.length})
                      </span>

                      <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                        {targets.map((tgt, tidx) => {
                          const isTargetSuccess = tgt.status === 'success';
                          const isTargetFailed = tgt.status === 'failed';

                          return (
                            <div
                              key={tidx}
                              className="flex flex-col gap-1.5 rounded-xl border border-white/5 bg-slate-900/60 p-2.5"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <div className="flex items-center gap-2 min-w-0">
                                  <span
                                    className={cn(
                                      'shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold uppercase',
                                      tgt.platform === 'youtube'
                                        ? 'bg-rose-500/20 text-rose-400'
                                        : tgt.platform === 'instagram'
                                        ? 'bg-pink-500/20 text-pink-400'
                                        : 'bg-blue-500/20 text-blue-400'
                                    )}
                                  >
                                    {tgt.platform}
                                  </span>
                                  <span className="truncate text-xs font-semibold text-foreground">
                                    {tgt.account_alias || tgt.platform}
                                  </span>
                                </div>

                                <Badge
                                  variant={
                                    isTargetSuccess
                                      ? 'success'
                                      : isTargetFailed
                                      ? 'destructive'
                                      : 'default'
                                  }
                                  className="text-[9px]"
                                >
                                  {tgt.status}
                                </Badge>
                              </div>

                              {tgt.error && (
                                <p className="line-clamp-2 rounded bg-rose-950/30 p-1.5 font-mono text-[10px] text-rose-300">
                                  {tgt.error}
                                </p>
                              )}

                              {tgt.url && (
                                <a
                                  href={tgt.url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="flex items-center gap-1 self-start pt-0.5 text-xs font-bold text-indigo-400 transition-colors hover:text-indigo-300"
                                >
                                  <ExternalLink className="size-3" /> View Post
                                </a>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Upload Details Inspector Modal */}
      <PublishDetailsModal
        isOpen={isDetailsModalOpen}
        onClose={() => setIsDetailsModalOpen(false)}
        record={selectedHistoryRecord}
        scheduledPost={selectedScheduledPost}
      />
    </div>
  );
};
