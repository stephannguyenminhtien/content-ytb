#!/usr/bin/env node
require('./kiem-khoa');
// Read-only YouTube numbers the local app does not expose: views per day for the
// last days YouTube Analytics has, and the best video of the 28-day window.
// Uses the app's saved sign-in (config/credentials.json + config/tokens.json).
// Prints one JSON object. Never prints tokens or keys. Uploads nothing.
'use strict';
const path = require('path');
const APP = path.join(__dirname, 'youtube-automation-agent');
const { google } = require(path.join(APP, 'node_modules', 'googleapis'));

const day = 24 * 60 * 60 * 1000;
const iso = d => d.toISOString().split('T')[0];

async function main() {
  const creds = require(path.join(APP, 'config', 'credentials.json')).youtube;
  const tokens = require(path.join(APP, 'config', 'tokens.json')).youtube;
  const auth = new google.auth.OAuth2(creds.client_id, creds.client_secret, creds.redirect_uris?.[0]);
  auth.setCredentials(tokens);
  const analytics = google.youtubeAnalytics({ version: 'v2', auth });
  const youtube = google.youtube({ version: 'v3', auth });

  const out = { ok: true };
  const end = new Date(Date.now() - day);          // yesterday
  const start7 = new Date(end.getTime() - 6 * day);
  const daily = await analytics.reports.query({
    ids: 'channel==MINE', startDate: iso(start7), endDate: iso(end),
    metrics: 'views,estimatedMinutesWatched,subscribersGained,subscribersLost', dimensions: 'day', sort: 'day'
  });
  const rows = daily.data.rows || [];
  out.days = rows.map(r => ({ date: r[0], views: r[1], watchHours: Math.round(r[2] / 6) / 10, netSubscribers: r[3] - r[4] }));

  const s28 = new Date(end.getTime() - 27 * day);
  const top = await analytics.reports.query({
    ids: 'channel==MINE', startDate: iso(s28), endDate: iso(end),
    metrics: 'views,estimatedMinutesWatched', dimensions: 'video', sort: '-views', maxResults: 1
  });
  const t = top.data.rows?.[0];
  if (t && t[1] > 0) {
    const v = await youtube.videos.list({ part: ['snippet'], id: [t[0]] });
    out.topVideo = { id: t[0], title: v.data.items?.[0]?.snippet?.title || t[0], views: t[1], watchHours: Math.round(t[2] / 6) / 10 };
  }

  // Every upload with its lifetime counters (Data API, not delayed), newest first.
  const ch = await youtube.channels.list({ part: ['contentDetails'], mine: true });
  const uploads = ch.data.items?.[0]?.contentDetails?.relatedPlaylists?.uploads;
  if (uploads) {
    const pl = await youtube.playlistItems.list({ part: ['contentDetails'], playlistId: uploads, maxResults: 50 });
    const ids = (pl.data.items || []).map(i => i.contentDetails.videoId);
    if (ids.length) {
      const vs = await youtube.videos.list({ part: ['snippet', 'statistics', 'status', 'contentDetails'], id: ids });
      out.videos = (vs.data.items || []).map(v => ({
        id: v.id, title: v.snippet.title, publishedAt: v.snippet.publishedAt?.slice(0, 10),
        privacy: v.status?.privacyStatus, uploadStatus: v.status?.uploadStatus, rejection: v.status?.rejectionReason || null,
        duration: v.contentDetails?.duration, licensedContent: v.contentDetails?.licensedContent,
        regionBlocked: Boolean(v.contentDetails?.regionRestriction?.blocked?.length),
        views: Number(v.statistics?.viewCount || 0), likes: Number(v.statistics?.likeCount || 0),
        comments: Number(v.statistics?.commentCount || 0)
      }));
    }
  }
  console.log(JSON.stringify(out));
}

main().catch(e => {
  const msg = (e?.response?.data?.error?.message || e?.message || String(e)).slice(0, 200);
  console.log(JSON.stringify({ ok: false, error: msg }));
});
