import React, { useState, useEffect, useCallback } from 'react';
import {
  X,
  Cookie,
  CheckCircle2,
  AlertTriangle,
  Upload,
  RefreshCw,
  ShieldCheck,
  Trash2,
  LogIn,
  FlaskConical,
  Loader2,
} from 'lucide-react';
import { apiClient, showToast } from '@/api/client';
import { useAuthStore } from '@/stores/useAuthStore';
import { useLockBodyScroll } from '@/hooks/useLockBodyScroll';
import type { YoutubeCookiesStatus } from '@/types';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertTitle, AlertDescription } from '@/components/ui/alert';
import { Card, CardContent } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { cn } from '@/lib/utils';

interface YouTubeCookiesModalProps {
  isOpen: boolean;
  onClose: () => void;
  onStatusChange?: (status: YoutubeCookiesStatus | null) => void;
}

export const YouTubeCookiesModal: React.FC<YouTubeCookiesModalProps> = ({
  isOpen,
  onClose,
  onStatusChange,
}) => {
  const { user, openAuthModal } = useAuthStore();

  const [status, setStatus] = useState<YoutubeCookiesStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [cookiesText, setCookiesText] = useState('');
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useLockBodyScroll(isOpen);

  const applyStatus = useCallback(
    (next: YoutubeCookiesStatus | null) => {
      setStatus(next);
      onStatusChange?.(next);
    },
    [onStatusChange]
  );

  const fetchStatus = useCallback(async () => {
    try {
      setLoading(true);
      const res = await apiClient.getYoutubeCookiesStatus();
      applyStatus(res);
    } catch {
      applyStatus(null);
    } finally {
      setLoading(false);
    }
  }, [applyStatus]);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;
    Promise.resolve()
      .then(() => {
        if (active) setLoading(true);
        return apiClient.getYoutubeCookiesStatus();
      })
      .then((res) => {
        if (active) applyStatus(res);
      })
      .catch(() => {
        if (active) applyStatus(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isOpen, user?.id, applyStatus]);

  const handleSave = async () => {
    if (!user) {
      openAuthModal('login');
      return;
    }
    if (!cookiesText.trim()) {
      showToast('Please paste valid Netscape format cookies text', 'warning');
      return;
    }
    try {
      setSaving(true);
      const res = await apiClient.uploadYoutubeCookies(cookiesText);
      showToast(res.message || 'YouTube cookies encrypted and saved!', 'success');
      applyStatus(res.status);
      setCookiesText('');
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to save cookies', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleLiveTest = async () => {
    if (!user) {
      openAuthModal('login');
      return;
    }
    try {
      setTesting(true);
      const res = await apiClient.testYoutubeCookies();
      applyStatus(res.status);
      showToast(res.message, res.valid ? 'success' : 'warning');
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Live cookie verification failed', 'error');
    } finally {
      setTesting(false);
    }
  };

  const handleDelete = async () => {
    if (!user) return;
    try {
      setDeleting(true);
      const res = await apiClient.deleteYoutubeCookies();
      applyStatus(res.status);
      showToast(res.message || 'Personal YouTube cookies removed', 'info');
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to clear cookies', 'error');
    } finally {
      setDeleting(false);
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result as string;
      if (content) {
        setCookiesText(content);
        showToast(`Loaded ${file.name} (${content.length} bytes)`, 'info');
      }
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  if (!isOpen) return null;

  const isPersonalStored = status?.source === 'user_db';
  const hasActiveAuth = Boolean(status?.has_youtube_auth);
  const expiryDisplay = status?.earliest_expiry
    ? new Date(status.earliest_expiry).toLocaleDateString()
    : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4 backdrop-blur-xl animate-in fade-in duration-200"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="youtube-cookies-modal-title"
        className="relative flex max-h-[90vh] w-full max-w-2xl flex-col gap-5 overflow-y-auto rounded-3xl border border-border bg-card p-6 shadow-2xl md:p-7"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-2xl border border-amber-500/30 bg-amber-500/15 text-amber-400">
              <Cookie className="size-5" />
            </div>
            <div>
              <h3 id="youtube-cookies-modal-title" className="text-base font-bold text-foreground">
                YouTube Cookies &amp; Deployment Auth
              </h3>
              <p className="text-xs text-muted-foreground">
                Encrypt and pass your personal YouTube session cookies to yt-dlp in cloud deployments
              </p>
            </div>
          </div>

          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close modal">
            <X />
          </Button>
        </div>

        <Separator />

        {/* Status Card */}
        <Card className="bg-background/60 shadow-none">
          <CardContent className="flex flex-col gap-3 p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <div
                  className={cn(
                    'flex size-9 shrink-0 items-center justify-center rounded-full',
                    hasActiveAuth
                      ? 'bg-emerald-500/20 text-emerald-400'
                      : 'bg-amber-500/20 text-amber-400'
                  )}
                >
                  {hasActiveAuth ? <CheckCircle2 className="size-5" /> : <AlertTriangle className="size-5" />}
                </div>
                <div className="flex flex-col gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-foreground">
                      {isPersonalStored
                        ? 'Personal Encrypted Cookies'
                        : status?.source === 'server_env'
                        ? 'Server Fallback Cookies'
                        : 'No YouTube Cookies Active'}
                    </span>
                    <Badge
                      variant={
                        hasActiveAuth
                          ? isPersonalStored
                            ? 'success'
                            : 'default'
                          : 'warning'
                      }
                      className="normal-case"
                    >
                      {isPersonalStored
                        ? 'Account Scoped'
                        : status?.source === 'server_env'
                        ? 'Server Env'
                        : 'Missing'}
                    </Badge>
                    {typeof status?.cookie_count === 'number' && status.cookie_count > 0 && (
                      <Badge variant="secondary" className="font-mono normal-case">
                        {status.cookie_count} cookies
                      </Badge>
                    )}
                    {expiryDisplay && (
                      <Badge variant="outline" className="font-mono normal-case">
                        Exp: {expiryDisplay}
                      </Badge>
                    )}
                  </div>
                  <p className="text-[11px] leading-relaxed text-muted-foreground">
                    {status?.message || 'Loading cookie diagnostics...'}
                  </p>
                </div>
              </div>

              <Button
                variant="secondary"
                size="icon-sm"
                onClick={fetchStatus}
                disabled={loading}
                title="Refresh status"
                aria-label="Refresh cookie status"
              >
                <RefreshCw className={cn(loading && 'animate-spin')} />
              </Button>
            </div>

            {status?.auth_cookie_names && status.auth_cookie_names.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <span className="text-[10px] font-semibold text-muted-foreground">Auth tokens:</span>
                {status.auth_cookie_names.map((name) => (
                  <Badge key={name} variant="outline" className="font-mono text-[10px] normal-case">
                    {name}
                  </Badge>
                ))}
              </div>
            )}

            {status?.last_tested_at && (
              <div className="flex items-center justify-between gap-2 rounded-xl border border-border bg-black/30 px-3 py-2 text-[11px]">
                <span className={cn('font-medium', status.last_test_ok ? 'text-emerald-300' : 'text-amber-300')}>
                  {status.last_test_message}
                </span>
                <span className="shrink-0 font-mono text-[10px] text-muted-foreground">
                  {new Date(status.last_tested_at).toLocaleTimeString()}
                </span>
              </div>
            )}

            {user && isPersonalStored && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleLiveTest}
                  disabled={testing || deleting}
                >
                  {testing ? <Loader2 data-icon="inline-start" className="animate-spin" /> : <FlaskConical data-icon="inline-start" />}
                  {testing ? 'Testing YouTube...' : 'Test Live Connection'}
                </Button>

                <Button
                  variant="destructive"
                  size="sm"
                  onClick={handleDelete}
                  disabled={deleting || testing}
                >
                  {deleting ? <Loader2 data-icon="inline-start" className="animate-spin" /> : <Trash2 data-icon="inline-start" />}
                  {deleting ? 'Removing...' : 'Revoke / Clear'}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>

        {!user ? (
          <Alert variant="warning">
            <ShieldCheck />
            <div className="flex flex-1 flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-col gap-1">
                <AlertTitle>Log in to manage personal YouTube cookies</AlertTitle>
                <AlertDescription>
                  Cookies are encrypted with Fernet and scoped to your ClipForge account in MongoDB so other users cannot access or overwrite your YouTube session.
                </AlertDescription>
              </div>
              <Button
                size="sm"
                className="shrink-0"
                onClick={() => {
                  onClose();
                  openAuthModal('login');
                }}
              >
                <LogIn data-icon="inline-start" />
                Log In
              </Button>
            </div>
          </Alert>
        ) : (
          <>
            <Alert>
              <ShieldCheck />
              <div className="flex flex-col gap-1">
                <AlertTitle>How to export Netscape cookies from YouTube</AlertTitle>
                <AlertDescription>
                  Sign into YouTube in Chrome/Firefox, export cookies in Netscape format (e.g. via{' '}
                  <span className="font-semibold text-foreground">Get cookies.txt LOCALLY</span>), and paste or upload the{' '}
                  <code className="font-mono text-foreground">.txt</code> content below. Cookies are encrypted at rest and never returned in API responses.
                </AlertDescription>
              </div>
            </Alert>

            <div className="flex flex-col gap-2.5">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="youtube-cookies-textarea" className="text-xs font-bold text-foreground">
                  Paste Netscape Cookies Text or Upload File
                </label>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-border bg-secondary px-3 py-1.5 text-[11px] font-semibold text-secondary-foreground transition-colors hover:bg-white/10">
                  <Upload className="size-3.5 text-blue-400" />
                  <span>Choose cookies.txt</span>
                  <input type="file" accept=".txt" className="hidden" onChange={handleFileUpload} />
                </label>
              </div>

              <textarea
                id="youtube-cookies-textarea"
                value={cookiesText}
                onChange={(e) => setCookiesText(e.target.value)}
                placeholder="# Netscape HTTP Cookie File&#10;.youtube.com&#9;TRUE&#9;/&#9;TRUE&#9;1830965742&#9;LOGIN_INFO&#9;...&#10;.youtube.com&#9;TRUE&#9;/&#9;TRUE&#9;1829070003&#9;SID&#9;..."
                rows={6}
                className="w-full resize-none rounded-2xl border border-input bg-black/40 px-4 py-3 font-mono text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </div>

            <Separator />

            <div className="flex items-center justify-end gap-2">
              <Button variant="secondary" onClick={onClose}>
                Cancel
              </Button>
              <Button
                variant="warning"
                onClick={handleSave}
                disabled={saving || !cookiesText.trim()}
              >
                {saving ? <Loader2 data-icon="inline-start" className="animate-spin" /> : <Cookie data-icon="inline-start" />}
                {saving ? 'Encrypting & Saving...' : 'Save & Encrypt Cookies'}
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
