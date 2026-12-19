#!/usr/bin/env node
require('./kiem-khoa');
// Upload one finished episode to the signed-in channel (youtube-automation-agent's sign-in).
// Usage: node dang-video.js <meta.json>   meta = {video, thumbnail?, srt?, title, description, tags[], language, privacy}
// Prints one JSON line: {ok, id, url, privacy} or {ok:false, error}. Never prints tokens.
'use strict';
const fs = require('fs');
const path = require('path');
const APP = path.join(__dirname, 'youtube-automation-agent');
const { google } = require(path.join(APP, 'node_modules', 'googleapis'));
const { themBanViet } = require('./ban-dich-vi');

async function main() {
  const meta = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const creds = require(path.join(APP, 'config', 'credentials.json')).youtube;
  const tokens = require(path.join(APP, 'config', 'tokens.json')).youtube;
  const auth = new google.auth.OAuth2(creds.client_id, creds.client_secret, creds.redirect_uris?.[0]);
  auth.setCredentials(tokens);
  const yt = google.youtube({ version: 'v3', auth });

  const res = await yt.videos.insert({
    part: ['snippet', 'status'],
    requestBody: {
      snippet: {
        title: meta.title.slice(0, 100),
        description: meta.description.slice(0, 4900),
        tags: meta.tags || [],
        categoryId: '19', // Travel & Events
        defaultLanguage: meta.language || 'en',
        defaultAudioLanguage: meta.language || 'en'
      },
      status: { privacyStatus: meta.privacy || 'private', selfDeclaredMadeForKids: false }
    },
    media: { body: fs.createReadStream(meta.video) }
  });
  const id = res.data.id;
  const out = { ok: true, id, url: `https://youtu.be/${id}`, privacy: res.data.status?.privacyStatus, warnings: [] };

  if (meta.thumbnail && fs.existsSync(meta.thumbnail)) {
    try { await yt.thumbnails.set({ videoId: id, media: { body: fs.createReadStream(meta.thumbnail) } }); }
    catch (e) { out.warnings.push('thumbnail: ' + (e?.response?.data?.error?.message || e.message).slice(0, 150)); }
  }
  if (meta.srt && fs.existsSync(meta.srt)) {
    try {
      await yt.captions.insert({
        part: ['snippet'],
        requestBody: { snippet: { videoId: id, language: meta.language || 'en', name: (meta.language || 'en') === 'en' ? 'English' : (meta.language || 'en') } },
        media: { body: fs.createReadStream(meta.srt) }
      });
    } catch (e) { out.warnings.push('captions: ' + (e?.response?.data?.error?.message || e.message).slice(0, 150)); }
  }
  if (meta.vi) {  // 19/12: bản dịch tiếng Việt (tiêu đề, mô tả, phụ đề); ngôn ngữ video giữ nguyên
    for (const w of await themBanViet(yt, id, meta.vi)) out.warnings.push(w);
  }
  console.log(JSON.stringify(out));
}

main().catch(e => {
  console.log(JSON.stringify({ ok: false, error: (e?.response?.data?.error?.message || e?.message || String(e)).slice(0, 300) }));
});
