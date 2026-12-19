// Cổng khoá cho các script Node: gọi đúng luật của studio/kiem_khoa.py (KHOA-BAT-BUOC.json). Thiếu khoá thì dừng.
const { spawnSync } = require('child_process');
const path = require('path');
const goc = path.resolve(__dirname, '..', '..');
const r = spawnSync('python3', ['-m', 'studio.kiem_khoa'], { cwd: path.join(goc, 'dia-danh-studio'), encoding: 'utf8' });
if (r.status !== 0) {
  process.stderr.write('⛔ Chưa nạp đủ khoá, script không chạy.\n' + (r.stdout || '') + (r.stderr || ''));
  process.exit(78);
}
