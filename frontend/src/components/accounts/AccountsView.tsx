import React, { useEffect, useState } from 'react';
import {
  Radio,
  Plus,
  RefreshCw,
  Trash2,
  CheckCircle2,
  AlertTriangle,
  RotateCw,
  Key,
  BookOpen,
  Zap,
  Cookie,
} from 'lucide-react';
import { useAccountsStore } from '@/stores/useAccountsStore';
import { useAuthStore } from '@/stores/useAuthStore';
import { apiClient } from '@/api/client';
import type { YoutubeCookiesStatus } from '@/types';
import { YouTubeCookiesModal } from '@/components/accounts/YouTubeCookiesModal';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardFooter } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import {
  Empty,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
  EmptyDescription,
} from '@/components/ui/empty';
import { cn } from '@/lib/utils';

const PlatformIcon: React.FC<{ platform: string; className?: string }> = ({ platform, className = 'size-5' }) => {
  if (platform === 'youtube') {
    return (
      <svg className={className} viewBox="0 0 24 24" fill="currentColor">
        <path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z" />
      </svg>
    );
  }
  if (platform === 'instagram') {
    return (
      <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <rect width="20" height="20" x="2" y="2" rx="5" ry="5" />
        <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z" />
        <line x1="17.5" x2="17.51" y1="6.5" y2="6.5" />
      </svg>
    );
  }
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" />
    </svg>
  );
};

interface AccountsViewProps {
  onOpenGuidePage?: (tab?: 'instagram' | 'facebook' | 'youtube') => void;
}

export const AccountsView: React.FC<AccountsViewProps> = ({ onOpenGuidePage }) => {
  const {
    accounts,
    loadAccounts,
    testConnection,
    disconnectAccount,
    connectOAuth,
    openManualModal,
    openGuide,
    syncEnvAccounts,
    testingAccountId,
  } = useAccountsStore();

  const { user } = useAuthStore();
  const [showCookiesModal, setShowCookiesModal] = useState(false);
  const [cookiesStatus, setCookiesStatus] = useState<YoutubeCookiesStatus | null>(null);

  const handleOpenGuide = (tab: 'instagram' | 'facebook' | 'youtube' = 'instagram') => {
    if (onOpenGuidePage) {
      onOpenGuidePage(tab);
    } else {
      openGuide(tab);
    }
  };

  useEffect(() => {
    loadAccounts();
    apiClient
      .getYoutubeCookiesStatus()
      .then((res) => setCookiesStatus(res))
      .catch(() => setCookiesStatus(null));
  }, [loadAccounts, user?.id]);

  return (
    <div className="flex flex-col gap-6 pb-12 animate-in fade-in">
      {/* Header & Quick Action Buttons */}
      <div className="flex flex-col items-start justify-between gap-4 lg:flex-row lg:items-center">
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-2xl border border-blue-500/30 bg-blue-500/15 text-blue-400">
            <Radio className="size-5" />
          </div>
          <div>
            <h2 className="font-['Outfit'] text-lg font-bold text-foreground">Social Channel Hub</h2>
            <p className="text-xs text-muted-foreground">
              Manage authorized YouTube channels and Meta (Instagram & Facebook) publishing destinations.
            </p>
          </div>
        </div>

        {/* Action Buttons Toolbar */}
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            className="border-blue-500/30 bg-blue-500/10 text-blue-300 hover:bg-blue-500/20 hover:text-foreground"
            onClick={() => handleOpenGuide('instagram')}
            title="Open Step-by-Step Connection Guides & 1-Click Auto-Connector"
          >
            <BookOpen data-icon="inline-start" />
            Setup Guide
          </Button>

          <Button
            className="bg-gradient-to-r from-blue-600 to-cyan-600 text-white hover:from-blue-500 hover:to-cyan-500"
            onClick={() => handleOpenGuide('instagram')}
            title="Auto-discover and connect Facebook Pages and Instagram accounts from a single token"
          >
            <Zap data-icon="inline-start" className="text-amber-300" />
            1-Click Auto-Connect
          </Button>

          <Button
            className="bg-gradient-to-r from-pink-600 to-rose-600 text-white hover:from-pink-500 hover:to-rose-500"
            onClick={() => connectOAuth('instagram')}
          >
            <Plus data-icon="inline-start" />
            Meta / Instagram
          </Button>

          <Button
            className="bg-rose-600 text-white hover:bg-rose-500"
            onClick={() => connectOAuth('youtube')}
          >
            <Plus data-icon="inline-start" />
            YouTube
          </Button>

          <Button variant="secondary" onClick={openManualModal}>
            <Key data-icon="inline-start" />
            Manual Token
          </Button>

          <Button
            variant={cookiesStatus?.has_youtube_auth ? 'success' : 'warning'}
            onClick={() => setShowCookiesModal(true)}
            title="Configure encrypted YouTube cookies to bypass bot checks in deployment"
          >
            <Cookie data-icon="inline-start" />
            Cookies (Bot Bypass)
            {cookiesStatus?.source === 'user_db' && (
              <span className="size-1.5 rounded-full bg-emerald-400" aria-hidden="true" />
            )}
          </Button>

          <Button
            variant="secondary"
            size="icon"
            onClick={syncEnvAccounts}
            title="Import access tokens from local .env"
          >
            <RefreshCw />
          </Button>
        </div>
      </div>

      {/* Accounts Grid */}
      {accounts.length === 0 ? (
        <Empty>
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <Radio />
            </EmptyMedia>
            <EmptyTitle>No social accounts connected</EmptyTitle>
            <EmptyDescription>
              Authorize your YouTube channel or Instagram/Facebook Page using the buttons above to enable automated short-form reel distribution.
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {accounts.map((acc) => {
            const isTesting = testingAccountId === acc.id;

            return (
              <Card
                key={acc.id}
                className="flex flex-col justify-between p-5 hover:-translate-y-0.5 hover:border-blue-500/40 hover:shadow-xl hover:shadow-blue-500/10"
              >
                <CardContent className="flex flex-col gap-3 p-0">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      {acc.avatar_url ? (
                        <div className="relative shrink-0">
                          <img
                            src={acc.avatar_url}
                            alt={acc.alias || acc.name || 'Account'}
                            className="size-12 rounded-2xl border border-border object-cover"
                          />
                          <div
                            className={cn(
                              'absolute -bottom-1 -right-1 flex size-5 items-center justify-center rounded-full text-[10px] font-bold text-white shadow-md',
                              acc.platform === 'youtube'
                                ? 'bg-red-600'
                                : acc.platform === 'instagram'
                                ? 'bg-pink-600'
                                : 'bg-blue-600'
                            )}
                          >
                            {acc.platform === 'youtube' ? 'Y' : acc.platform === 'instagram' ? 'I' : 'F'}
                          </div>
                        </div>
                      ) : (
                        <div
                          className={cn(
                            'flex size-12 shrink-0 items-center justify-center rounded-2xl border text-sm font-bold',
                            acc.platform === 'youtube'
                              ? 'border-rose-500/30 bg-rose-500/15 text-rose-400'
                              : acc.platform === 'instagram'
                              ? 'border-pink-500/30 bg-pink-500/15 text-pink-400'
                              : 'border-blue-500/30 bg-blue-500/15 text-blue-400'
                          )}
                        >
                          <PlatformIcon platform={acc.platform} className="size-6" />
                        </div>
                      )}

                      <div className="min-w-0">
                        <h4 className="max-w-[160px] truncate text-sm font-bold text-foreground">
                          {acc.alias || acc.name || acc.channel_title || acc.page_name || 'Channel'}
                        </h4>
                        <div className="mt-0.5 flex items-center gap-1.5 text-[11px] capitalize text-muted-foreground">
                          <span
                            className={cn(
                              'size-1.5 rounded-full',
                              acc.is_valid ? 'bg-emerald-400' : 'bg-amber-400'
                            )}
                          />
                          <span>
                            {acc.platform} {acc.platform === 'youtube' ? 'Shorts' : 'Reels'}
                          </span>
                        </div>
                      </div>
                    </div>

                    <Badge variant={acc.is_valid ? 'success' : 'warning'} className="shrink-0 normal-case">
                      {acc.is_valid ? (
                        <>
                          <CheckCircle2 className="size-3" /> Active
                        </>
                      ) : (
                        <>
                          <AlertTriangle className="size-3" /> Check
                        </>
                      )}
                    </Badge>
                  </div>

                  {acc.status_message && (
                    <p className="rounded-xl border border-border bg-black/40 p-2.5 font-mono text-[11px] text-muted-foreground">
                      {acc.status_message}
                    </p>
                  )}
                </CardContent>

                <CardFooter className="mt-4 flex flex-col gap-3 p-0">
                  <Separator />
                  <div className="flex w-full items-center gap-2">
                    <Button
                      variant="secondary"
                      className="flex-1"
                      onClick={() => testConnection(acc.id)}
                      disabled={isTesting}
                    >
                      <RotateCw data-icon="inline-start" className={cn('text-blue-400', isTesting && 'animate-spin')} />
                      {isTesting ? 'Testing...' : 'Test Connection'}
                    </Button>

                    <Button
                      variant="secondary"
                      size="icon"
                      className="hover:border-rose-500/30 hover:bg-rose-500/15 hover:text-rose-400"
                      onClick={() => disconnectAccount(acc.id)}
                      title="Disconnect account"
                    >
                      <Trash2 />
                    </Button>
                  </div>
                </CardFooter>
              </Card>
            );
          })}
        </div>
      )}

      {/* YouTube Cookies Modal */}
      <YouTubeCookiesModal
        isOpen={showCookiesModal}
        onClose={() => setShowCookiesModal(false)}
        onStatusChange={setCookiesStatus}
      />
    </div>
  );
};
