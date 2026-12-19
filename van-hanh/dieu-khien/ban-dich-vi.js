require('./kiem-khoa');
// Thêm bản dịch tiếng Việt (tiêu đề + mô tả + phụ đề) vào một video ĐÃ có trên kênh.
// Ngôn ngữ video giữ nguyên (en). Không in token.
'use strict';
const fs = require('fs');

async function themBanViet(yt, videoId, vi) {
  const warnings = [];
  if (vi.title || vi.description) {
    try {
      const cur = (await yt.videos.list({ part: ['snippet', 'localizations'], id: [videoId] })).data.items?.[0];
      if (!cur) throw new Error('không thấy video ' + videoId);
      const sn = cur.snippet;
      const loc = { ...(cur.localizations || {}) };
      loc.vi = { title: (vi.title || sn.title).slice(0, 100), description: (vi.description || '').slice(0, 4900) };
      await yt.videos.update({
        part: ['snippet', 'localizations'],
        requestBody: {
          id: videoId,
          snippet: { title: sn.title, description: (vi.description_en || sn.description).slice(0, 4900), tags: sn.tags, categoryId: sn.categoryId,
                     defaultLanguage: sn.defaultLanguage || 'en', defaultAudioLanguage: sn.defaultAudioLanguage },
          localizations: loc
        }
      });
    } catch (e) { warnings.push('tiêu đề/mô tả vi: ' + (e?.response?.data?.error?.message || e.message).slice(0, 150)); }
  }
  if (vi.srt && fs.existsSync(vi.srt)) {
    try {
      const caps = (await yt.captions.list({ part: ['snippet'], videoId })).data.items || [];
      const coSan = caps.some(c => c.snippet.language === 'vi' && c.snippet.trackKind !== 'asr');
      if (!coSan) {
        await yt.captions.insert({
          part: ['snippet'],
          requestBody: { snippet: { videoId, language: 'vi', name: 'Tiếng Việt' } },
          media: { body: fs.createReadStream(vi.srt) }
        });
      }
    } catch (e) { warnings.push('phụ đề vi: ' + (e?.response?.data?.error?.message || e.message).slice(0, 150)); }
  }
  return warnings;
}
module.exports = { themBanViet };

// Chạy riêng: node ban-dich-vi.js <vi.json>   vi = {videoId, title, description, srt, description_en?}
// description_en (tuỳ chọn): sửa luôn mô tả gốc tiếng Anh.
if (require.main === module) {
  const path = require('path');
  const APP = path.join(__dirname, 'youtube-automation-agent');
  const { google } = require(path.join(APP, 'node_modules', 'googleapis'));
  const vi = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const creds = require(path.join(APP, 'config', 'credentials.json')).youtube;
  const tokens = require(path.join(APP, 'config', 'tokens.json')).youtube;
  const auth = new google.auth.OAuth2(creds.client_id, creds.client_secret, creds.redirect_uris?.[0]);
  auth.setCredentials(tokens);
  const yt = google.youtube({ version: 'v3', auth });
  themBanViet(yt, vi.videoId, vi)
    .then(w => console.log(JSON.stringify({ ok: w.length === 0, videoId: vi.videoId, warnings: w })))
    .catch(e => console.log(JSON.stringify({ ok: false, error: String(e?.message || e).slice(0, 300) })));
}
