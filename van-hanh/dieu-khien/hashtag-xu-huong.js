require('./kiem-khoa');
// Tìm hashtag đang thịnh hành theo chủ đề: lấy các video YouTube 30 ngày gần nhất nhiều lượt xem nhất
// cho từ khoá, đếm hashtag trong tiêu đề + mô tả, chấm điểm theo số video dùng và lượt xem.
// Dùng: node hashtag-xu-huong.js "<từ khoá>" [ngày=30]  → in 1 dòng JSON {ok, keyword, hashtags:[{tag,videos,views}]}
'use strict';
const path = require('path');
const APP = path.join(__dirname, 'youtube-automation-agent');
const { google } = require(path.join(APP, 'node_modules', 'googleapis'));

async function main() {
  const kw = process.argv[2]; const days = Number(process.argv[3] || 30); const lang = process.argv[4] || 'en';
  const creds = require(path.join(APP, 'config', 'credentials.json')).youtube;
  const tokens = require(path.join(APP, 'config', 'tokens.json')).youtube;
  const auth = new google.auth.OAuth2(creds.client_id, creds.client_secret, creds.redirect_uris?.[0]);
  auth.setCredentials(tokens);
  const yt = google.youtube({ version: 'v3', auth });
  const after = new Date(Date.now() - days * 864e5).toISOString();
  const s = await yt.search.list({ part: ['id'], q: kw, type: ['video'], order: 'viewCount', publishedAfter: after,
    maxResults: 50, relevanceLanguage: lang, ...(lang === 'vi' ? { regionCode: 'VN' } : {}) });
  const ids = (s.data.items || []).map(i => i.id.videoId).filter(Boolean);
  if (!ids.length) return console.log(JSON.stringify({ ok: true, keyword: kw, hashtags: [] }));
  const v = await yt.videos.list({ part: ['snippet', 'statistics'], id: ids });
  const score = {};
  for (const it of v.data.items || []) {
    const views = Number(it.statistics?.viewCount || 0);
    const text = `${it.snippet.title}\n${it.snippet.description}`;
    const seen = new Set((text.match(/#[\p{L}\p{N}_]{2,40}/gu) || []).map(t => t.toLowerCase()));
    for (const t of seen) {
      const e = score[t] || (score[t] = { tag: t, videos: 0, views: 0 });
      e.videos += 1; e.views += views;
    }
  }
  const list = Object.values(score).filter(e => e.videos >= 2)
    .sort((a, b) => (b.videos * Math.log10(b.views + 10)) - (a.videos * Math.log10(a.views + 10)));
  console.log(JSON.stringify({ ok: true, keyword: kw, sampled: ids.length, hashtags: list.slice(0, 40) }));
}
main().catch(e => console.log(JSON.stringify({ ok: false, error: String(e?.response?.data?.error?.message || e.message).slice(0, 300) })));
