#!/usr/bin/env node
require('./kiem-khoa');
// 19/12: số liệu giữ chân người xem từng video (đọc, không sửa gì). Dùng cho vòng tự học tuần.
// In JSON: mỗi video {id,title,publishedAt,views,avgViewPct,avgViewSec,durationSec,curve[{t,ratio}]}. Không in token.
'use strict';
const path = require('path');
const APP = path.join(__dirname, 'youtube-automation-agent');
const { google } = require(path.join(APP, 'node_modules', 'googleapis'));
const iso = d => d.toISOString().split('T')[0];
const sec = s => { const m = /PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/.exec(s || '') || []; return (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0); };
(async () => {
  const creds = require(path.join(APP, 'config', 'credentials.json')).youtube;
  const auth = new google.auth.OAuth2(creds.client_id, creds.client_secret, creds.redirect_uris?.[0]);
  auth.setCredentials(require(path.join(APP, 'config', 'tokens.json')).youtube);
  const yt = google.youtube({ version: 'v3', auth }), an = google.youtubeAnalytics({ version: 'v2', auth });
  const ch = await yt.channels.list({ part: 'contentDetails', mine: true });
  const up = ch.data.items[0].contentDetails.relatedPlaylists.uploads;
  const pl = await yt.playlistItems.list({ part: 'contentDetails', playlistId: up, maxResults: 50 });
  const ids = pl.data.items.map(i => i.contentDetails.videoId);
  const vs = ids.length ? (await yt.videos.list({ part: 'snippet,statistics,contentDetails', id: ids.join(',') })).data.items : [];
  const end = iso(new Date(Date.now() - 86400000)), start = '2026-01-01';
  const out = [];
  for (const v of vs) {
    const r = { id: v.id, title: v.snippet.title, publishedAt: v.snippet.publishedAt.slice(0, 10),
      views: +v.statistics.viewCount || 0, durationSec: sec(v.contentDetails.duration) };
    try {
      const a = await an.reports.query({ ids: 'channel==MINE', startDate: start, endDate: end,
        metrics: 'averageViewPercentage,averageViewDuration', filters: `video==${v.id}` });
      const row = (a.data.rows || [])[0] || []; r.avgViewPct = row[0] ?? null; r.avgViewSec = row[1] ?? null;
      const c = await an.reports.query({ ids: 'channel==MINE', startDate: start, endDate: end,
        metrics: 'audienceWatchRatio', dimensions: 'elapsedVideoTimeRatio', filters: `video==${v.id}` });
      r.curve = (c.data.rows || []).filter((_, i) => i % 5 === 0).map(x => ({ t: x[0], ratio: Math.round(x[1] * 100) / 100 }));
    } catch (e) { r.loi = String(e.message).slice(0, 120); }
    out.push(r);
  }
  console.log(JSON.stringify({ ok: true, videos: out }, null, 1));
})().catch(e => { console.log(JSON.stringify({ ok: false, loi: String(e.message).slice(0, 200) })); });
