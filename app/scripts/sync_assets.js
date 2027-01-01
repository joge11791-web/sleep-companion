// 把仓库里的网页与正式音频同步进 Capacitor 的 www/（离线内置）。
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const WWW = path.resolve(__dirname, "..", "www");
const CATALOG = path.join(ROOT, "audio", "catalog.json");
// 以后新增的增量语音包只走在线：清单随 App 发出，mp3 不进 APK；
// 内置七集（含英文《Rain on the Window》）在 audio/manifest.json 与 STORIES 中，随完整包离线内置
const REMOTE_FILES = new Set(
  fs.existsSync(CATALOG)
    ? JSON.parse(fs.readFileSync(CATALOG, "utf8")).stories.map((s) => s.file)
    : []
);

function copyDir(from, to, filter) {
  if (!fs.existsSync(from)) throw new Error("缺少目录: " + from);
  fs.mkdirSync(to, { recursive: true });
  for (const entry of fs.readdirSync(from, { withFileTypes: true })) {
    const src = path.join(from, entry.name);
    const dst = path.join(to, entry.name);
    if (filter && !filter(src)) continue;
    if (entry.isDirectory()) copyDir(src, dst, filter);
    else if (entry.isFile()) fs.copyFileSync(src, dst);
  }
}

function main() {
  fs.rmSync(WWW, { recursive: true, force: true });
  fs.mkdirSync(WWW, { recursive: true });

  copyDir(path.join(ROOT, "web"), path.join(WWW, "web"));
  copyDir(path.join(ROOT, "invite"), path.join(WWW, "invite"));
  copyDir(path.join(ROOT, "audio"), path.join(WWW, "audio"), (src) => {
    const name = path.basename(src);
    return !name.endsWith(".wav") && !name.startsWith("audition") && !REMOTE_FILES.has(name);
  });
  fs.mkdirSync(path.join(WWW, "assets"), { recursive: true });
  for (const f of ["invite-poster-lamp.png", "invite-poster.png"]) {
    const src = path.join(ROOT, "assets", f);
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(WWW, "assets", f));
  }

  fs.writeFileSync(
    path.join(WWW, "index.html"),
    "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">" +
      "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">" +
      "<title>睡前陪伴 · 今晚一集</title>" +
      "<meta http-equiv=\"refresh\" content=\"0;url=./web/index.html\">" +
      "</head><body><a href=\"./web/index.html\">点这里开始</a>" +
      "<script>location.replace('./web/index.html');</script></body></html>\n",
    "utf8"
  );

  // CI 只跑 npm run sync，不跑 npx cap sync；原生配置需一并同步到 assets，
  // 否则 allowNavigation 等项会停留在旧值，导致 App 内公网链接打不开
  const capConfig = path.join(__dirname, "..", "capacitor.config.json");
  const capAssets = path.join(__dirname, "..", "android", "app", "src", "main", "assets", "capacitor.config.json");
  if (fs.existsSync(capConfig)) {
    fs.mkdirSync(path.dirname(capAssets), { recursive: true });
    fs.copyFileSync(capConfig, capAssets);
  }

  const expected = [
    "story_rain.mp3", "story_ferry.mp3", "story_shop.mp3",
    "story_lamp.mp3", "story_hearth.mp3", "story_warmbreeze.mp3",
    "story_en_rain_window.mp3",
    "bed_rain_long.mp3", "bed_rain.mp3",
    "teaser_lamp.mp3", "teaser_rain.mp3",
  ];
  const files = fs.readdirSync(path.join(WWW, "audio")).filter((f) => f.endsWith(".mp3"));
  const missing = expected.filter((f) => !files.includes(f));
  console.log("www 同步完成：音频 " + files.length + " 条（10 条正式 + teaser_rain 留档）");
  if (missing.length) throw new Error("缺少音频: " + missing.join(", "));
}

main();
