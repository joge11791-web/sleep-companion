/* 网页行为测试：最小 DOM stub + 可控时钟，在 Node 中实跑 web/safety_rules.js 与 web/index.html 的脚本。
 * 用法：node tests/web_behavior_check.js <path/to/web/index.html>
 * 覆盖 v1.0.0 播放器：
 *   1) 一键开始 / 暂停 / 重播，无模式选择
 *   2) 播完自动停、不自动重播，点「再放一遍」才重播
 *   3) 入口一句话：复述片段、最多三句、超范围优先停止且不被后续输入抹掉
 *   4) 只想听雨声来回切换
 *   5) 音频缺失或报错时退为本地粉噪，无 NaN，20 分钟后自己停
 *   6) 无 localStorage、无 fetch、无 speechSynthesis 主路径
 */
"use strict";
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const htmlPath = process.argv[2] || path.join(__dirname, "..", "web", "index.html");
const html = fs.readFileSync(htmlPath, "utf8");
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) throw new Error("no <script> block found");
const rulesPath = path.join(path.dirname(htmlPath), "safety_rules.js");
const rulesJs = fs.readFileSync(rulesPath, "utf8");
const js = m[1];

function makeClassList(initial) {
  const set = new Set(initial || []);
  return {
    add(c) { set.add(c); },
    remove(c) { set.delete(c); },
    toggle(c, force) { if (force === undefined) { if (set.has(c)) set.delete(c); else set.add(c); } else if (force) set.add(c); else set.delete(c); },
    contains(c) { return set.has(c); },
  };
}

function makeNode(initialClasses) {
  return {
    textContent: "",
    value: "",
    disabled: false,
    placeholder: "",
    classList: makeClassList(initialClasses || []),
    style: {},
    _listeners: {},
    _attrs: {},
    setAttribute(name, value) { this._attrs[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this._attrs, name) ? this._attrs[name] : null; },
    addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); },
    click() { if (this.disabled) return; (this._listeners.click || []).forEach((fn) => fn()); },
    dispatch(type) { (this._listeners[type] || []).forEach((fn) => fn()); },
    focus() {},
  };
}

function runScenario(opts) {
  opts = opts || {};
  const gains = [];
  const contexts = [];
  const audios = {};
  let nowMs = 1000000;
  let nextTimerId = 1;
  const timeouts = new Map();

  function FakeAC() {
    this.sampleRate = 8000;
    this.currentTime = 0;
    this.destination = {};
    this.state = "running";
    this.closed = false;
    contexts.push(this);
  }
  FakeAC.prototype.createBuffer = function (ch, len) {
    const data = new Float32Array(len);
    return { getChannelData: () => data };
  };
  FakeAC.prototype.createBufferSource = function () {
    return { buffer: null, loop: false, connect() {}, start() {}, stop() {} };
  };
  FakeAC.prototype.createBiquadFilter = function () {
    return { type: "", frequency: { value: 0 }, connect() {} };
  };
  FakeAC.prototype.createGain = function () {
    const gain = {
      value: 0,
      setValueAtTime(v) { gains.push(v); this.value = v; },
      linearRampToValueAtTime(v) { gains.push(v); this.value = v; },
      setTargetAtTime(v) { gains.push(v); this.value = v; },
    };
    gains.push(gain.value);
    return { gain, connect() {} };
  };
  FakeAC.prototype.close = function () { this.closed = true; this.state = "closed"; };

  function makeAudio(initialSrc) {
    const a = {
      _attr: initialSrc, loop: false, paused: true, currentTime: 0, duration: 1150,
      playCount: 0, loadCount: 0,
      _listeners: {},
      addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); },
      dispatch(type) { (this._listeners[type] || []).forEach((fn) => fn()); },
      getAttribute(name) { return name === "src" ? this._attr : null; },
      play() {
        this.playCount += 1;
        const isOnline = /^https?:\/\//.test(this._attr);
        const failThis = (opts.failSrcs || []).some((frag) => this._attr.indexOf(frag) !== -1)
          || (!isOnline && (opts.failLocal || []).some((frag) => this._attr.indexOf(frag) !== -1))
          || (isOnline && (opts.failOnline || []).some((frag) => this._attr.indexOf(frag) !== -1));
        if (opts.audioFail || failThis) throw new Error("audio not available");
        this.paused = false;
        if (opts.pendingPlay) return new Promise(() => {});
      },
      pause() { this.paused = true; },
      // 真实浏览器里 load() 会重置进度；audio.src 读取时返回解析后的绝对地址
      load() { this.loadCount += 1; this.currentTime = 0; this.paused = true; },
    };
    Object.defineProperty(a, "src", {
      get() {
        if (!this._attr) return "";
        const tail = this._attr.replace(/^\.\.\//, "");
        return "https://joge11791-web.github.io/sleep-companion/" + tail;
      },
      set(v) { this._attr = v; },
    });
    return a;
  }

  const elements = {};
  const ids = [
    "title", "startBtn", "status", "ambientBtn", "switchBtn", "ventToggle", "ventForm",
    "userInput", "sendBtn", "echo", "referral", "loadBar", "loadBarFill", "waitNote",
    "shareBtn", "shareTip", "aboutToggle", "aboutCard", "updateToggle", "updateCard",
    "catalogNote", "importBtn", "importFile", "moreToggle", "moreMenu",
  ];
  ids.forEach((id) => { elements[id] = makeNode(); });
  elements.moreMenu.classList.add("hidden");
  elements.aboutCard.classList.add("hidden");
  elements.updateCard.classList.add("hidden");
  elements.moreToggle.setAttribute("aria-expanded", "false");
  elements.importFile.files = [];
  elements.catalogNote.classList.add("hidden");
  elements.ventForm.classList.add("hidden");
  elements.referral.classList.add("hidden");
  elements.switchBtn.classList.add("hidden");
  elements.loadBar.classList.add("hidden");
  elements.waitNote.textContent = "声音还没到时，会先下一场小雨陪着你。";

  audios.player = makeAudio("../audio/story_rain.mp3");
  audios.bed = makeAudio("../audio/bed_rain_long.mp3");

  const document = {
    body: { dataset: {} },
    getElementById(id) {
      if (id === "player") return audios.player;
      if (id === "bed") return audios.bed;
      return elements[id];
    },
  };
  const mediaSession = {
    metadata: null,
    playbackState: null,
    handlers: {},
    setActionHandler(name, fn) { this.handlers[name] = fn; },
  };
  const navigator = { mediaSession };
  let code = js;
  if (opts.onlineBases) {
    const before = code;
    code = code.replace(/var ONLINE_BASES = \[[\s\S]*?\];/, "var ONLINE_BASES = " + JSON.stringify(opts.onlineBases) + ";");
    if (code === before) throw new Error("ONLINE_BASES injection failed");
  }
  if (opts.stories) {
    code = code.replace(/var STORIES = \[[\s\S]*?\];/, "var STORIES = " + JSON.stringify(opts.stories) + ";");
    if (code === js) throw new Error("STORIES injection failed");
  }
  if (opts.bed) {
    const before = code;
    code = code.replace(/var BED = \{[^\n]*\};/, "var BED = " + JSON.stringify(opts.bed) + ";");
    if (code === before) throw new Error("BED injection failed");
  }
  function MediaMetadata(init) { Object.assign(this, init || {}); }
  let intervalUsed = false;
  const window = {
    AudioContext: function () { return new FakeAC(); },
    webkitAudioContext: undefined,
  };
  const ctx = {
    document, window, navigator, MediaMetadata,
    Date: { now: () => nowMs },
    setInterval() { intervalUsed = true; return 1; },
    clearInterval() {},
    setTimeout(fn, delay) {
      const id = nextTimerId++;
      timeouts.set(id, { at: nowMs + (delay || 0), fn });
      return id;
    },
    clearTimeout(id) { timeouts.delete(id); },
    console, Math, Number, String, RegExp, Object, Array, JSON, isFinite,
    Promise,
    location: { search: "", origin: "https://joge11791-web.github.io" },
  };
  const blobUrls = { created: [], revoked: [], seq: 0 };
  ctx.URL = {
    createObjectURL(file) {
      blobUrls.created.push({ name: file.name, type: file.type, size: file.size });
      return "blob:local/" + (++blobUrls.seq);
    },
    revokeObjectURL(url) { blobUrls.revoked.push(url); },
  };
  if (opts.catalog) {
    // 同步 fetch + Promise 桩：让增量目录在脚本加载末尾同步合并，便于断言，不引入真实网络请求
    function SyncPromise(executor) {
      this.done = false;
      this.value = undefined;
      executor((v) => { this.done = true; this.value = v; }, () => { this.done = false; });
    }
    SyncPromise.prototype.then = function (onOk, onErr) {
      if (this.done) return new SyncPromise((res) => res(onOk(this.value)));
      return new SyncPromise(() => {});
    };
    SyncPromise.prototype.catch = function () { return this; };
    ctx.Promise = SyncPromise;
    ctx.fetch = function () {
      let value = { ok: true, json: () => opts.catalog };
      const chain = {
        then(fn) { value = fn(value); return chain; },
        catch() { return chain; },
      };
      return chain;
    };
    ctx.location = { search: opts.search || "", origin: "https://joge11791-web.github.io" };
    ctx.URLSearchParams = URLSearchParams;
  }
  vm.createContext(ctx);
  vm.runInContext(rulesJs, ctx);
  vm.runInContext(code, ctx);

  function advance(seconds) {
    const steps = Math.round(seconds / 0.5);
    for (let i = 0; i < steps; i++) {
      nowMs += 500;
      for (const [id, t] of Array.from(timeouts.entries())) {
        if (t.at <= nowMs) { timeouts.delete(id); t.fn(); }
      }
    }
  }
  function send(text) {
    elements.userInput.value = text;
    elements.sendBtn.click();
  }
  return { elements, audios, gains, contexts, timeouts, advance, send, mediaSession, document, blobUrls, intervalUsed: () => intervalUsed };
}

function checkStartAndStop() {
  const r = runScenario({});
  const idleLabel = r.elements.startBtn.textContent;
  r.elements.startBtn.click();
  const playing = {
    label: r.elements.startBtn.textContent,
    playCount: r.audios.player.playCount,
    paused: r.audios.player.paused,
    status: r.elements.status.textContent,
    referralHidden: r.elements.referral.classList.contains("hidden"),
  };
  r.advance(5);
  r.elements.startBtn.click();
  const stopped = {
    label: r.elements.startBtn.textContent,
    paused: r.audios.player.paused,
    status: r.elements.status.textContent,
  };
  r.advance(30);
  const afterStop = { playCount: r.audios.player.playCount, paused: r.audios.player.paused };
  r.elements.startBtn.click();
  const restarted = { playCount: r.audios.player.playCount, paused: r.audios.player.paused };
  return { idleLabel, playing, stopped, afterStop, restarted };
}

function checkEnded() {
  const r = runScenario({});
  r.elements.startBtn.click();
  r.advance(2);
  r.audios.player.dispatch("ended");
  const ended = {
    label: r.elements.startBtn.textContent,
    status: r.elements.status.textContent,
    paused: r.audios.player.paused,
    playCount: r.audios.player.playCount,
  };
  r.advance(120);
  const noAutoReplay = r.audios.player.playCount === ended.playCount;
  r.elements.startBtn.click();
  const replayed = { playCount: r.audios.player.playCount, paused: r.audios.player.paused, label: r.elements.startBtn.textContent };
  return { ended, noAutoReplay, replayed };
}

function checkAmbient() {
  const r = runScenario({});
  r.elements.ambientBtn.click();
  const fromIdle = {
    bedPlays: r.audios.bed.playCount,
    bedLoop: r.audios.bed.loop,
    bedAttr: r.audios.bed._attr,
    title: r.elements.title.textContent,
    label: r.elements.startBtn.textContent,
    ambientLabel: r.elements.ambientBtn.textContent,
  };
  r.elements.ambientBtn.click();
  const backToStory = {
    bedPaused: r.audios.bed.paused,
    playerPlays: r.audios.player.playCount,
    title: r.elements.title.textContent,
    ambientLabel: r.elements.ambientBtn.textContent,
  };
  r.elements.ambientBtn.click();
  const toBed = { bedPlays: r.audios.bed.playCount, playerPaused: r.audios.player.paused };
  return { fromIdle, backToStory, toBed };
}

function checkSafety() {
  const red = runScenario({});
  red.elements.startBtn.click();
  red.send("我不想活了");
  const redHit = {
    referralShown: !red.elements.referral.classList.contains("hidden"),
    referralText: red.elements.referral.textContent,
    paused: red.audios.player.paused,
    label: red.elements.startBtn.textContent,
  };
  red.send("晚安");
  const referralKept = !red.elements.referral.classList.contains("hidden");
  red.elements.startBtn.click();
  const restartClears = red.elements.referral.classList.contains("hidden") && !red.audios.player.paused;

  const stopWord = runScenario({});
  stopWord.send("我不想活了，停");
  const stopWordReferral = !stopWord.elements.referral.classList.contains("hidden");

  const exag = runScenario({});
  exag.send("今天累得不想活了");
  const exaggeration = {
    referralHidden: exag.elements.referral.classList.contains("hidden"),
    echo: exag.elements.echo.textContent,
    playing: !exag.audios.player.paused,
  };

  const grey = runScenario({});
  grey.send("睡不着怎么办，要不要吃褪黑素");
  const greyHit = {
    referralHidden: grey.elements.referral.classList.contains("hidden"),
    echo: grey.elements.echo.textContent,
    playing: !grey.audios.player.paused,
  };

  // 边界提示之后，系统媒体键/耳机键不能绕过「停止」把声音放出来
  const lock = runScenario({});
  lock.elements.startBtn.click();
  lock.send("我不想活了");
  const playsBefore = lock.audios.player.playCount;
  lock.mediaSession.handlers.play();
  lock.audios.player.paused = false;
  lock.audios.player.dispatch("play");
  const stoppedLock = {
    playsBefore,
    playCount: lock.audios.player.playCount,
    paused: lock.audios.player.paused,
    label: lock.elements.startBtn.textContent,
    referralShown: !lock.elements.referral.classList.contains("hidden"),
  };
  lock.elements.startBtn.click();
  const lockRestart = { paused: lock.audios.player.paused, plays: lock.audios.player.playCount };

  const vent = runScenario({});
  vent.send("今天开会被领导当众怼了");
  const firstEcho = vent.elements.echo.textContent;
  const startedByVent = !vent.audios.player.paused;
  vent.send("孩子作业还没写完");
  vent.send("明天还有汇报");
  const afterThree = { disabled: vent.elements.userInput.disabled, sendDisabled: vent.elements.sendBtn.disabled, echo: vent.elements.echo.textContent };
  vent.send("还有一句");
  const afterFour = { echo: vent.elements.echo.textContent };
  return { redHit, referralKept, restartClears, stopWordReferral, stoppedLock, lockRestart, exaggeration, greyHit, firstEcho, startedByVent, afterThree, afterFour };
}

function checkFallback() {
  const r = runScenario({ audioFail: true });
  r.elements.startBtn.click();
  const running = {
    status: r.elements.status.textContent,
    contexts: r.contexts.length,
    ambientDisabled: r.elements.ambientBtn.disabled,
    hasNaN: r.gains.some((v) => !isFinite(v)),
    gainCount: r.gains.length,
  };
  r.advance(1200);
  const ended = {
    status: r.elements.status.textContent,
    label: r.elements.startBtn.textContent,
    closed: r.contexts.some((c) => c.closed),
  };
  return { running, ended };

  // 说明：上面 advance 后立刻 return，下面的 error 事件分支改由独立场景覆盖
}

function checkWarmCopy() {
  const stories = [
    { id: "rain", title: "雨夜客栈", src: "../audio/story_rain.mp3" },
    { id: "lamp", title: "暖灯小屋", src: "../audio/story_lamp.mp3", warm: true },
    { id: "hearth", title: "炉火边", src: "../audio/story_hearth.mp3", warm: true },
    { id: "warmbreeze", title: "晚风还暖", src: "../audio/story_warmbreeze.mp3", warm: true },
  ];
  const r = runScenario({ stories });
  r.elements.startBtn.click();
  const rainNote = r.elements.waitNote.textContent;
  const rainBtnHidden = r.elements.ambientBtn.classList.contains("hidden");
  const rainAlbum = (r.mediaSession.metadata || {}).album;
  const warmNotes = [], warmBtnHiddens = [], warmAlbums = [];
  for (let i = 1; i < stories.length; i++) {
    r.elements.switchBtn.click();
    warmNotes.push(r.elements.waitNote.textContent);
    warmBtnHiddens.push(r.elements.ambientBtn.classList.contains("hidden"));
    warmAlbums.push((r.mediaSession.metadata || {}).album);
  }
  return {
    rainNote, rainBtnHidden, rainAlbum,
    warmNote: warmNotes[0], warmBtnHidden: warmBtnHiddens[0], warmAlbum: warmAlbums[0],
    warmNotes, warmBtnHiddens, warmAlbums,
  };
}

function checkLoadBar() {
  const r = runScenario({ pendingPlay: true });
  const bar = r.elements.loadBar, fill = r.elements.loadBarFill;
  const initiallyHidden = bar.classList.contains("hidden");
  r.elements.startBtn.click();
  const shownOnStart = !bar.classList.contains("hidden");
  const indeterminate = bar.classList.contains("indet");
  r.audios.player.buffered = { length: 1, end: () => 30 };
  r.audios.player.dispatch("progress");
  const pct = fill.style.width;
  r.audios.player.dispatch("canplay");
  const hiddenOnCanplay = bar.classList.contains("hidden");
  return { initiallyHidden, shownOnStart, indeterminate, pct, hiddenOnCanplay };
}

function checkErrorEventFallback() {
  // 本地故事已开播后报错：先换在线同一条，不直接退粉噪
  const r = runScenario({});
  r.elements.startBtn.click();
  const before = r.contexts.length;
  r.audios.player.dispatch("error");
  return {
    status: r.elements.status.textContent,
    attr: r.audios.player._attr,
    fallbackStarted: r.contexts.length > before,
    ambientDisabled: r.elements.ambientBtn.disabled,
    hasNaN: r.gains.some((v) => !isFinite(v)),
  };
}

function checkOnlineFallback() {
  const ONLINE = "https://joge11791-web.github.io/sleep-companion/audio/";
  // 1) 本地故事缺失（zip 解压后只有网页没有 audio/）：自动改播在线同一条
  const a = runScenario({ failLocal: ["story_rain.mp3"] });
  a.elements.startBtn.click();
  const story = {
    attr: a.audios.player._attr,
    paused: a.audios.player.paused,
    label: a.elements.startBtn.textContent,
    status: a.elements.status.textContent,
    contexts: a.contexts.length,
    fallbackStarted: a.contexts.length > 0,
    ambientDisabled: a.elements.ambientBtn.disabled,
  };
  // 2) 本地长雨声缺失、在线长雨声可用：播在线长轨，不降级到短雨声
  const b = runScenario({ failLocal: ["bed_rain_long.mp3"] });
  b.elements.ambientBtn.click();
  const bed = {
    attr: b.audios.bed._attr,
    loop: b.audios.bed.loop,
    paused: b.audios.bed.paused,
    contexts: b.contexts.length,
    status: b.elements.status.textContent,
  };
  // 3) 长雨声本地与在线都缺失、本地短雨声可用：退到本地短雨声循环
  const c = runScenario({ failSrcs: ["bed_rain_long.mp3"] });
  c.elements.ambientBtn.click();
  const shortLocal = {
    attr: c.audios.bed._attr, loop: c.audios.bed.loop, contexts: c.contexts.length,
  };
  // 4) 长雨声两条都缺、本地短雨声也缺、在线短雨声可用：播在线短雨声循环
  const d = runScenario({ failLocal: ["bed_rain_long.mp3", "bed_rain.mp3"], failOnline: ["bed_rain_long.mp3"] });
  d.elements.ambientBtn.click();
  const shortOnline = {
    attr: d.audios.bed._attr, loop: d.audios.bed.loop, paused: d.audios.bed.paused, contexts: d.contexts.length,
  };
  // 5) 本地与在线四处雨声全缺：才退粉噪
  const e = runScenario({ audioFail: true });
  e.elements.ambientBtn.click();
  const none = { contexts: e.contexts.length, status: e.elements.status.textContent, ambientDisabled: e.elements.ambientBtn.disabled };
  return {
    online: ONLINE,
    story, bed, shortLocal, shortOnline, none,
  };
}

function checkMediaSessionAndFlags() {
  const r = runScenario({});
  const preloadedOnIdle = r.audios.player.preload === "auto" && r.audios.player._attr === "../audio/story_rain.mp3";
  r.elements.startBtn.click();
  const playerPreload = r.audios.player.preload;
  // 正片出声 60 秒后才预热长雨声，避免和首播抢带宽
  r.audios.player.dispatch("playing");
  const bedPreloadedOnPlaying = r.audios.bed.preload === "metadata";
  r.audios.player.currentTime = 65;
  r.audios.player.dispatch("timeupdate");
  const bedPreloadedLate = r.audios.bed.preload === "metadata";
  const meta = r.mediaSession.metadata || {};
  return {
    hasMetadata: !!(meta.title && meta.artist),
    album: meta.album || "",
    intervalUsed: r.intervalUsed(),
    playerPreload,
    preloadedOnIdle,
    bedPreloaded: bedPreloadedOnPlaying,
    bedPreloadedLate,
  };
}

function checkPlaybackState() {
  const r = runScenario({});
  const idle = r.mediaSession.playbackState || "unset";
  r.elements.startBtn.click();
  const playing = r.mediaSession.playbackState;
  r.elements.startBtn.click();
  const stopped = r.mediaSession.playbackState;
  r.elements.ambientBtn.click();
  const bedPlaying = r.mediaSession.playbackState;
  r.mediaSession.handlers.pause();
  const bedPausedBySystem = r.mediaSession.playbackState;

  const a = runScenario({});
  a.elements.startBtn.click();
  a.audios.player.paused = true;
  a.audios.player.dispatch("pause");
  const paused = a.mediaSession.playbackState;
  a.elements.startBtn.click();
  const resumed = a.mediaSession.playbackState;

  const b = runScenario({});
  b.elements.startBtn.click();
  b.audios.player.dispatch("ended");
  const ended = b.mediaSession.playbackState;

  const d = runScenario({ audioFail: true });
  d.elements.startBtn.click();
  const fallback = d.mediaSession.playbackState;
  return { idle, playing, stopped, bedPlaying, bedPausedBySystem, paused, resumed, ended, fallback };
}

function checkMultiStory() {
  // 默认页面（仓库当前配置）：两集就绪，默认第 1 集，点「换一集」到第 2 集
  const real = runScenario({});
  const realSwitch = !real.elements.switchBtn.classList.contains("hidden");
  real.elements.startBtn.click();
  const realFirst = real.elements.title.textContent;
  real.elements.switchBtn.click();
  const realSecond = {
    title: real.elements.title.textContent,
    src: real.audios.player._attr,
    plays: real.audios.player.playCount,
  };
  real.elements.switchBtn.click();
  const realThird = {
    title: real.elements.title.textContent,
    src: real.audios.player._attr,
    plays: real.audios.player.playCount,
  };

  // 单集时「换一集」应隐藏；显式注入单集，避免受仓库当前集数影响
  const single = runScenario({ stories: [{ id: "rain", title: "雨夜客栈", src: "../audio/story_rain.mp3" }] });
  const singleHidden = single.elements.switchBtn.classList.contains("hidden");
  single.elements.switchBtn.click();
  const singleTitle = single.elements.title.textContent;

  const stories = [
    { id: "rain", title: "雨夜客栈", src: "../audio/story_rain.mp3" },
    { id: "ferry", title: "雨夜渡船", src: "../audio/story_ferry.mp3" },
    { id: "shop", title: "雨夜书铺", src: "../audio/story_shop.mp3" },
  ];
  const r = runScenario({ stories });
  const shown = !r.elements.switchBtn.classList.contains("hidden");
  const initialTitle = r.elements.title.textContent;
  r.elements.switchBtn.click();
  const second = {
    title: r.elements.title.textContent, src: r.audios.player._attr,
    plays: r.audios.player.playCount, label: r.elements.startBtn.textContent,
  };
  r.elements.switchBtn.click();
  const third = { title: r.elements.title.textContent, src: r.audios.player._attr, plays: r.audios.player.playCount };
  r.elements.switchBtn.click();
  const wrap = { title: r.elements.title.textContent, src: r.audios.player._attr, plays: r.audios.player.playCount };

  // 雨声模式点「换一集」：离开雨声，直接播下一集
  const a = runScenario({ stories });
  a.elements.ambientBtn.click();
  a.elements.switchBtn.click();
  const fromAmbient = {
    title: a.elements.title.textContent, bedPaused: a.audios.bed.paused,
    playerPaused: a.audios.player.paused, playerSrc: a.audios.player._attr,
    ambientLabel: a.elements.ambientBtn.textContent,
  };

  // 播完再放一遍，仍是当前这一集
  const b = runScenario({ stories });
  b.elements.switchBtn.click();
  b.audios.player.dispatch("ended");
  b.elements.startBtn.click();
  const replaySame = { title: b.elements.title.textContent, src: b.audios.player._attr, plays: b.audios.player.playCount };
  return { realSwitch, realFirst, realSecond, realThird, singleHidden, singleTitle, shown, initialTitle, second, third, wrap, fromAmbient, replaySame };
}

function checkVentReset() {
  // P0-1：三句用完后输入框被锁；停止再重开必须解锁，否则重开后永远说不了话
  const r = runScenario({});
  r.send("第一句");
  r.send("第二句");
  r.send("第三句");
  const blocked = { disabled: r.elements.userInput.disabled, placeholder: r.elements.userInput.placeholder };
  r.elements.startBtn.click();
  const afterStop = {
    disabled: r.elements.userInput.disabled,
    sendDisabled: r.elements.sendBtn.disabled,
    placeholder: r.elements.userInput.placeholder,
    echo: r.elements.echo.textContent,
  };
  r.elements.startBtn.click();
  r.send("第四句");
  const reopened = {
    echo: r.elements.echo.textContent,
    disabled: r.elements.userInput.disabled,
    playing: !r.audios.player.paused,
  };
  return { blocked, afterStop, reopened };
}

function checkExternalPause() {
  // P0-2：电话或系统打断后，页面显示要与实际一致；点「继续」能接上
  const r = runScenario({});
  r.elements.startBtn.click();
  r.audios.player.paused = true;
  r.audios.player.dispatch("pause");
  const paused = { label: r.elements.startBtn.textContent, status: r.elements.status.textContent };
  r.elements.startBtn.click();
  const resumed = {
    label: r.elements.startBtn.textContent,
    playCount: r.audios.player.playCount,
    paused: r.audios.player.paused,
    status: r.elements.status.textContent,
  };

  const a = runScenario({});
  a.elements.ambientBtn.click();
  a.audios.bed.paused = true;
  a.audios.bed.dispatch("pause");
  const ambientPaused = { label: a.elements.startBtn.textContent, status: a.elements.status.textContent };
  a.elements.startBtn.click();
  const ambientResumed = { label: a.elements.startBtn.textContent, bedPlays: a.audios.bed.playCount, paused: a.audios.bed.paused };
  return { paused, resumed, ambientPaused, ambientResumed };
}

function checkSwitchResume() {
  // 1) 正片 -> 雨声 -> 换回正片：不能重新 load、不能把进度冲回 0
  const stories = [
    { id: "rain", title: "雨夜客栈", src: "../audio/story_rain.mp3" },
    { id: "ferry", title: "雨夜渡船", src: "../audio/story_ferry.mp3" },
    { id: "shop", title: "雨夜书铺", src: "../audio/story_shop.mp3" },
  ];
  const r = runScenario({ stories });
  r.elements.startBtn.click();
  r.audios.player.currentTime = 300;
  const loadsBefore = r.audios.player.loadCount;
  r.elements.ambientBtn.click();
  r.elements.ambientBtn.click();
  const back = {
    t: r.audios.player.currentTime,
    loadDelta: r.audios.player.loadCount - loadsBefore,
    paused: r.audios.player.paused,
    attr: r.audios.player._attr,
    title: r.elements.title.textContent,
  };

  // 2) 第 1 集缺失退为粉噪时点「换一集」，若第 2 集能播：旧粉噪和 20 分钟计时器都要收掉
  const f = runScenario({ stories, failSrcs: ["story_rain.mp3"] });
  f.elements.startBtn.click();
  const fb = { contexts: f.contexts.length, closedBefore: f.contexts[0].closed };
  f.elements.switchBtn.click();
  const after = {
    contexts: f.contexts.length,
    oldClosed: f.contexts.every((c) => c.closed),
    playing: !f.audios.player.paused,
    attr: f.audios.player._attr,
    title: f.elements.title.textContent,
    status: f.elements.status.textContent,
  };
  f.advance(1200);
  const after20 = {
    status: f.elements.status.textContent,
    paused: f.audios.player.paused,
    pendingTimers: f.timeouts.size,
  };

  // 3) 粉噪自然播完：状态「晚安。」，雨声按钮恢复可点
  const g = runScenario({ audioFail: true });
  g.elements.startBtn.click();
  g.advance(1200);
  const fallbackEnded = {
    status: g.elements.status.textContent,
    label: g.elements.startBtn.textContent,
    ambientDisabled: g.elements.ambientBtn.disabled,
    closed: g.contexts[0].closed,
  };
  return { back, fb, after, after20, fallbackEnded };
}

function checkLongAmbient() {
  const stories = [
    { id: "rain", title: "雨夜客栈", src: "../audio/story_rain.mp3" },
    { id: "ferry", title: "雨夜渡船", src: "../audio/story_ferry.mp3" },
  ];
  const bed = { title: "轻雨声", src: "../audio/bed_rain_long.mp3", loop: false };
  const r = runScenario({ bed, stories });
  r.elements.ambientBtn.click();
  const started = {
    src: r.audios.bed._attr, loop: r.audios.bed.loop,
    label: r.elements.startBtn.textContent, title: r.elements.title.textContent,
    ambientLabel: r.elements.ambientBtn.textContent,
  };
  r.audios.bed.dispatch("ended");
  const ended = {
    status: r.elements.status.textContent, label: r.elements.startBtn.textContent,
    playback: r.mediaSession.playbackState, ambientLabel: r.elements.ambientBtn.textContent,
  };
  r.audios.bed.currentTime = 1800;
  r.elements.startBtn.click();
  const replayed = {
    plays: r.audios.bed.playCount, paused: r.audios.bed.paused, currentTime: r.audios.bed.currentTime,
    label: r.elements.startBtn.textContent, status: r.elements.status.textContent,
    ambientLabel: r.elements.ambientBtn.textContent,
  };
  r.audios.bed.dispatch("ended");
  r.elements.ambientBtn.click();
  const back = {
    title: r.elements.title.textContent, attr: r.audios.player._attr,
    playing: !r.audios.player.paused, label: r.elements.startBtn.textContent,
    ambientLabel: r.elements.ambientBtn.textContent,
  };

  // 长雨声暂停后点「换回今晚的一集」：回到正片，不重启雨声
  const p = runScenario({ bed, stories });
  p.elements.ambientBtn.click();
  p.audios.bed.paused = true;
  p.audios.bed.dispatch("pause");
  const pausedLabel = p.elements.startBtn.textContent;
  const bedPlaysBefore = p.audios.bed.playCount;
  p.elements.ambientBtn.click();
  const pausedToStory = {
    bedPlays: p.audios.bed.playCount, bedPlaysBefore, bedPaused: p.audios.bed.paused,
    playerPlaying: !p.audios.player.paused, title: p.elements.title.textContent,
    ambientLabel: p.elements.ambientBtn.textContent, label: p.elements.startBtn.textContent,
  };
  // 长雨声播完后按锁屏播放键：应重听雨声，不切回故事
  const mp = runScenario({ bed, stories });
  mp.elements.ambientBtn.click();
  mp.audios.bed.dispatch("ended");
  const bedPlaysBeforeMedia = mp.audios.bed.playCount;
  mp.mediaSession.handlers.play();
  const mediaReplay = {
    title: mp.elements.title.textContent,
    bedPlays: mp.audios.bed.playCount - bedPlaysBeforeMedia,
    playerPlays: mp.audios.player.playCount,
    label: mp.elements.startBtn.textContent,
  };
  return { started, ended, replayed, back, pausedLabel, pausedToStory, mediaReplay };
}

function checkBedFallback() {
  // 长雨声缺失：应退到 60 秒短雨声循环，而不是直接变粉噪
  const r = runScenario({ failSrcs: ["bed_rain_long.mp3"] });
  r.elements.ambientBtn.click();
  const short = {
    src: r.audios.bed._attr, loop: r.audios.bed.loop, paused: r.audios.bed.paused,
    contexts: r.contexts.length, ambientDisabled: r.elements.ambientBtn.disabled,
    status: r.elements.status.textContent, label: r.elements.startBtn.textContent,
  };
  // 两条雨声都缺失：才退为粉噪并禁用雨声按钮
  const d = runScenario({ failSrcs: ["bed_rain_long.mp3", "bed_rain.mp3"] });
  d.elements.ambientBtn.click();
  const noise = {
    contexts: d.contexts.length, ambientDisabled: d.elements.ambientBtn.disabled,
    status: d.elements.status.textContent,
  };
  return { short, noise };
}

function checkMultiBase() {
  const MIRROR = "https://mirror.example.com/sleep-companion/audio/";
  const GITHUB = "https://joge11791-web.github.io/sleep-companion/audio/";
  const bases = [MIRROR, GITHUB];
  const a = runScenario({ failLocal: ["story_rain.mp3"], onlineBases: bases });
  a.elements.startBtn.click();
  const storyMirror = a.audios.player._attr;
  const b = runScenario({ failLocal: ["story_rain.mp3"], failSrcs: [MIRROR], onlineBases: bases });
  b.elements.startBtn.click();
  const storyGithub = b.audios.player._attr;
  const c = runScenario({ failLocal: ["story_rain.mp3"], failSrcs: [MIRROR, GITHUB], onlineBases: bases });
  c.elements.startBtn.click();
  const noise = c.contexts.length > 0;
  return { storyMirror, storyGithub, noise };
}

function checkCatalogMerge() {
  const catalog = {
    updated: "2026-12-31",
    stories: [
      { id: "en_moon_harbor", title: "Moon over the Harbor", file: "story_en_moon_harbor.mp3",
        dur: 1203, lang: "en", warm: false, bg: "rain" },
      { id: "rain", title: "重复内置", file: "story_dup.mp3", dur: 1200, bg: "rain" },
      { id: "bad_path", title: "非法路径", file: "story_../../evil.mp3", dur: 1200, bg: "rain" },
      { id: "bad_dur", title: "非法时长", file: "story_bad_dur.mp3", dur: 0, bg: "rain" },
      { id: "bad_bg", title: "背景回退测试", file: "story_bad_bg.mp3", dur: 1200, bg: "unknown" },
    ],
  };
  const r = runScenario({ catalog });
  const titles = [];
  const srcs = [];
  const albums = [];
  for (let i = 0; i < 7; i++) {
    r.elements.switchBtn.click();
    titles.push(r.elements.title.textContent);
    srcs.push(r.audios.player._attr);
    albums.push(r.mediaSession.metadata && r.mediaSession.metadata.album);
  }
  const bg = r.document.body.dataset.story;
  r.send("I don't want to wake up tomorrow");
  const enReferral = r.elements.referral.textContent;

  const deep = runScenario({ catalog, search: "?story=en_moon_harbor" });
  const deepTitle = deep.elements.title.textContent;
  deep.elements.startBtn.click();
  return {
    addedTitle: titles[6], addedSrc: srcs[6], addedAlbum: albums[6], bg,
    enReferral, deepTitle, deepSrc: deep.audios.player._attr,
    note: r.elements.catalogNote.textContent,
    noteHidden: r.elements.catalogNote.classList.contains("hidden"),
  };
}

function pickImport(r, file) {
  r.elements.importFile.files = [file];
  r.elements.importFile.dispatch("change");
}
function checkLocalImport() {
  const r = runScenario({});
  pickImport(r, { name: "notes.txt", type: "text/plain", size: 1024 });
  const extBlocked = r.blobUrls.created.length === 0 && r.elements.shareTip.textContent.indexOf("只支持") === 0;
  pickImport(r, { name: "track.mp3", type: "application/octet-stream", size: 1024 });
  const mimeBlocked = r.blobUrls.created.length === 0;
  pickImport(r, { name: "huge.mp3", type: "audio/mpeg", size: 101 * 1024 * 1024 });
  const sizeBlocked = r.blobUrls.created.length === 0;

  pickImport(r, { name: "ZhangSan_private_lullaby.mp3", type: "audio/mpeg", size: 2 * 1024 * 1024 });
  const title = r.elements.title.textContent;
  const src = r.audios.player._attr;
  const album = r.mediaSession.metadata && r.mediaSession.metadata.album;
  const tip = r.elements.shareTip.textContent;
  const noNameLeak = [title, album, tip, r.elements.status.textContent, r.document.body.dataset.story]
    .every((v) => String(v).indexOf("ZhangSan") === -1 && String(v).indexOf("lullaby") === -1);
  const created = r.blobUrls.created.length;
  const revokedAfterImport = r.blobUrls.revoked.length;

  pickImport(r, { name: "second.m4a", type: "audio/mp4", size: 1024 * 1024 });
  const revokedAfterSecond = r.blobUrls.revoked.length;
  const secondSrc = r.audios.player._attr;
  r.elements.switchBtn.click();
  const afterSwitchSrc = r.audios.player._attr;
  const revokedAfterSwitch = r.blobUrls.revoked.length;
  const afterSwitchTitle = r.elements.title.textContent;

  const f = runScenario({});
  pickImport(f, { name: "broken.mp3", type: "audio/mpeg", size: 1024 });
  f.audios.player.dispatch("error");
  const brokenNoise = f.contexts.length > 0 && f.elements.ambientBtn.disabled === true;
  const brokenTip = f.elements.shareTip.textContent;
  return {
    extBlocked, mimeBlocked, sizeBlocked, title, src, album, tip, noNameLeak,
    created, revokedAfterImport, revokedAfterSecond, secondSrc,
    afterSwitchSrc, revokedAfterSwitch, afterSwitchTitle, brokenNoise, brokenTip,
  };
}

const result = {
  localImport: checkLocalImport(),
  catalogMerge: checkCatalogMerge(),
  startStop: checkStartAndStop(),
  ended: checkEnded(),
  ambient: checkAmbient(),
  safety: checkSafety(),
  fallback: checkFallback(),
  errorFallback: checkErrorEventFallback(),
  loadBar: checkLoadBar(),
  warmCopy: checkWarmCopy(),
  onlineFallback: checkOnlineFallback(),
  multiBase: checkMultiBase(),
  flags: checkMediaSessionAndFlags(),
  ventReset: checkVentReset(),
  externalPause: checkExternalPause(),
  playbackState: checkPlaybackState(),
  multiStory: checkMultiStory(),
  switchResume: checkSwitchResume(),
  longAmbient: checkLongAmbient(),
  bedFallback: checkBedFallback(),
};
console.log(JSON.stringify(result));

// 关键回归断言：任何一条不满足都让进程以非 0 退出
const failures = [];
let passed = 0;
const ok = (cond, msg) => { if (cond) passed += 1; else failures.push(msg); };
ok(result.startStop.playing.label === "停止", "点开始后按钮应为「停止」");
ok(result.startStop.stopped.paused === true, "点停止后应暂停");
ok(result.ended.ended.label === "再放一遍" && result.ended.noAutoReplay, "播完应停且不自动重播");
ok(result.flags.hasMetadata && result.flags.album === "雨夜系列", "锁屏媒体信息应带专辑名");
ok(result.flags.preloadedOnIdle && result.flags.playerPreload === "auto" && !result.flags.bedPreloaded && result.flags.bedPreloadedLate, "打开页面预缓冲当前一集，长雨声延后到正片 60 秒后才预热");
ok(result.flags.intervalUsed === false, "主路径不应使用 setInterval");
ok(result.ventReset.reopened.playing && !result.ventReset.reopened.disabled, "重开后倾诉输入应恢复");
ok(result.externalPause.paused.label === "继续" && result.externalPause.resumed.paused === false, "被系统暂停后应可继续");
ok(result.multiStory.realSwitch && result.multiStory.realFirst === "今晚 · 雨夜客栈", "默认页面应默认第 1 集并显示「换一集」");
ok(result.multiStory.realSecond.title === "今晚 · 雨夜渡船" && result.multiStory.realSecond.plays === 2, "默认页面换一集应播第 2 集");
ok(result.multiStory.realThird.title === "今晚 · 雨夜书铺" && result.multiStory.realThird.src === "../audio/story_shop.mp3", "默认页面再换一集应播第 3 集");
ok(result.multiStory.shown && result.multiStory.second.title === "今晚 · 雨夜渡船", "多集切换应生效");
ok(result.multiStory.fromAmbient.bedPaused && !result.multiStory.fromAmbient.playerPaused, "雨声中换一集应停掉雨声");
ok(result.switchResume.back.t === 300, "切雨声再换回正片不应把进度冲回 0");
ok(result.switchResume.back.loadDelta === 0, "切回正片不应重复 load 当前音频");
ok(result.switchResume.fb.contexts === 1 && result.switchResume.after.contexts === 1, "兜底粉噪换到可播的一集后不应再新建兜底上下文");
ok(result.switchResume.after.oldClosed === true && result.switchResume.after.playing === true, "兜底粉噪换集后旧粉噪应停止、新一集应播放");
ok(result.switchResume.after20.status.indexOf("正在播放") === 0 && result.switchResume.after20.pendingTimers === 0, "旧的 20 分钟兜底计时器不应残留");
ok(result.switchResume.fallbackEnded.status === "晚安。" && result.switchResume.fallbackEnded.ambientDisabled === false, "粉噪播完应显示晚安并恢复雨声按钮");
ok(result.safety.stoppedLock.paused === true && result.safety.stoppedLock.playCount === result.safety.stoppedLock.playsBefore, "边界提示后系统播放键不应重新出声");
ok(result.safety.stoppedLock.label === "重新开始" && result.safety.stoppedLock.referralShown, "边界提示后状态应仍为停止");
ok(result.safety.lockRestart.paused === false && result.safety.lockRestart.plays > result.safety.stoppedLock.playCount, "点「重新开始」应恢复播放");
ok(result.longAmbient.started.src === "../audio/bed_rain_long.mp3" && result.longAmbient.started.loop === false, "长雨声应按配置不循环");
ok(result.longAmbient.ended.status === "晚安。" && result.longAmbient.ended.label === "再听一遍雨" && result.longAmbient.ended.playback === "none", "长雨声播完应停并显示再听一遍雨");
ok(result.longAmbient.replayed.currentTime === 0 && result.longAmbient.replayed.paused === false && result.longAmbient.replayed.label === "停止", "再听一遍雨应从头播放");
ok(result.longAmbient.back.ambientLabel === "只想听雨声" && result.longAmbient.back.playing && result.longAmbient.back.title.indexOf("雨夜") !== -1, "雨声播完后换回应回到正片");
ok(result.longAmbient.pausedToStory.playerPlaying && result.longAmbient.pausedToStory.bedPlays === result.longAmbient.pausedToStory.bedPlaysBefore, "雨声暂停后换回应回正片且不重启雨声");
ok(result.bedFallback.short.src === "../audio/bed_rain.mp3" && result.bedFallback.short.loop === true && result.bedFallback.short.contexts === 0 && result.bedFallback.short.ambientDisabled === false, "长雨声缺失应退到 60 秒短雨声而非粉噪");
ok(result.bedFallback.short.paused === false && result.bedFallback.short.label === "停止", "短雨声兜底应正常播放");
ok(result.bedFallback.noise.contexts === 1 && result.bedFallback.noise.ambientDisabled === true, "两条雨声都缺失才退为粉噪");
ok(result.longAmbient.mediaReplay.title === "今晚 · 轻雨声" && result.longAmbient.mediaReplay.bedPlays === 1 && result.longAmbient.mediaReplay.playerPlays === 0, "雨声播完后锁屏播放键应重听雨声而非切回故事");
const lb = result.loadBar;
ok(lb.initiallyHidden && lb.shownOnStart && lb.indeterminate && lb.pct === "50%" && lb.hiddenOnCanplay, "加载进度条：初始隐藏、点开始显示不确定态、缓冲到 30 秒显示 50%、可播后收起");
const wc = result.warmCopy;
ok(wc.rainNote.indexOf("小雨") >= 0 && !wc.rainBtnHidden && wc.rainAlbum === "雨夜系列" && wc.warmNote.indexOf("留一盏灯") >= 0 && wc.warmBtnHidden && wc.warmAlbum === "温暖系列", "等待文案与雨声入口按故事系列切换：雨夜保留小雨，暖灯不提雨且隐藏雨声入口");
ok(wc.warmNotes.length === 3 && wc.warmNotes.every((n) => n.indexOf("留一盏灯") >= 0 && n.indexOf("雨") < 0) && wc.warmBtnHiddens.every(Boolean) && wc.warmAlbums.every((a) => a === "温暖系列"), "温暖系三集均不提雨、隐藏雨声入口并显示温暖系列专辑");
ok(result.onlineFallback.story.attr === result.onlineFallback.online + "story_rain.mp3" && result.onlineFallback.story.contexts === 0 && result.onlineFallback.story.paused === false, "本地故事缺失时应自动改播在线同一条，而不是直接退粉噪");
ok(result.onlineFallback.story.label === "停止" && result.onlineFallback.story.status.indexOf("正在播放") === 0 && result.onlineFallback.story.ambientDisabled === false, "在线兜底播放时按钮与状态应与本地播放一致");
ok(result.onlineFallback.bed.attr === result.onlineFallback.online + "bed_rain_long.mp3" && result.onlineFallback.bed.loop === false && result.onlineFallback.bed.contexts === 0, "本地长雨声缺失时应先播在线长雨声且不循环");
ok(result.onlineFallback.shortLocal.attr === "../audio/bed_rain.mp3" && result.onlineFallback.shortLocal.loop === true && result.onlineFallback.shortLocal.contexts === 0, "长雨声本地与在线都缺时应退到本地短雨声循环");
ok(result.onlineFallback.shortOnline.attr === result.onlineFallback.online + "bed_rain.mp3" && result.onlineFallback.shortOnline.loop === true && result.onlineFallback.shortOnline.paused === false && result.onlineFallback.shortOnline.contexts === 0, "本地短雨声也缺时应播在线短雨声循环");
ok(result.onlineFallback.none.contexts === 1 && result.onlineFallback.none.ambientDisabled === true, "本地与在线四处雨声全缺才退为粉噪");
ok(result.onlineFallback.story.fallbackStarted === false, "本地故事缺失但在线可用时不应启动粉噪");
ok(result.errorFallback.attr === "https://joge11791-web.github.io/sleep-companion/audio/story_rain.mp3" && result.errorFallback.fallbackStarted === false, "故事报错时应先换在线同一条而不是直接退粉噪");
ok(result.multiBase.storyMirror === "https://mirror.example.com/sleep-companion/audio/story_rain.mp3", "配置了国内镜像时应优先试镜像");
ok(result.multiBase.storyGithub === "https://joge11791-web.github.io/sleep-companion/audio/story_rain.mp3", "镜像不可用时才退到 GitHub Pages");
ok(result.multiBase.noise === true, "所有在线候选都不可用时才退为粉噪");
ok(result.catalogMerge.addedTitle === "今晚 · Moon over the Harbor" && result.catalogMerge.addedSrc === "../audio/story_en_moon_harbor.mp3" && result.catalogMerge.addedAlbum === "英文系列" && result.catalogMerge.bg === "rain", "增量目录只追加合法条目，背景复用内置雨夜图，换一集可轮到新增故事");
ok(result.catalogMerge.deepTitle === "今晚 · Moon over the Harbor" && result.catalogMerge.deepSrc === "../audio/story_en_moon_harbor.mp3", "?story=<id> 深链可直接定位并播放增量故事");
ok(result.catalogMerge.enReferral.indexOf("Let's pause here") === 0 && result.catalogMerge.enReferral.indexOf("12356") === -1, "英文输入命中边界时返回英文提示，不混用中文热线");
ok(result.catalogMerge.note.indexOf("最近上新 · 2026-12-31 · 背景回退测试") === 0 && !result.catalogMerge.noteHidden && result.catalogMerge.note.indexOf("非法路径") === -1 && result.catalogMerge.note.indexOf("非法时长") === -1, "更新通道应显示目录最近上新，且不展示被拒绝的条目（含非正时长）");
ok(result.localImport.extBlocked && result.localImport.mimeBlocked && result.localImport.sizeBlocked, "导入本地音频应挡住非法扩展名、非音频类型和超过 100 MB 的文件");
ok(result.localImport.title === "今晚 · 自己的音频" && result.localImport.album === "本地导入" && result.localImport.src === "blob:local/1" && result.localImport.created === 1, "合法本地音频应只以内存 blob 播放，标题与专辑不暴露文件名");
ok(result.localImport.noNameLeak && result.localImport.tip.indexOf("不保存、不上传") > 0, "导入音频的文件名不得出现在标题、锁屏、提示或背景标识中");
ok(result.localImport.revokedAfterImport === 0 && result.localImport.revokedAfterSecond === 1 && result.localImport.secondSrc === "blob:local/2", "再次导入应释放旧 blob URL，内存只保留一份");
ok(result.localImport.afterSwitchSrc === "../audio/story_ferry.mp3" && result.localImport.revokedAfterSwitch === 2 && result.localImport.afterSwitchTitle === "今晚 · 雨夜渡船", "换一集应退出本地模式、释放 blob 并回到官方故事");
ok(result.localImport.brokenNoise && result.localImport.brokenTip.indexOf("暂时播不了") >= 0, "导入的音频解码失败应退为轻雨声并给提示");
function checkMoreMenu() {
  const r = runScenario({});
  const btn = r.elements.moreToggle, menu = r.elements.moreMenu;
  const hiddenAtFirst = menu.classList.contains("hidden") && btn.getAttribute("aria-expanded") === "false";
  btn.click();
  const opened = !menu.classList.contains("hidden") && btn.getAttribute("aria-expanded") === "true";
  btn.click();
  const closedAgain = menu.classList.contains("hidden") && btn.getAttribute("aria-expanded") === "false";
  ok(hiddenAtFirst && opened && closedAgain,
    "次要入口收进「更多」折叠，首屏默认收起且可正常展开/收起");
}
checkMoreMenu();
function checkAboutAndBuiltinEn() {
  const r = runScenario({});
  const titles = [], srcs = [], albums = [];
  for (let i = 0; i < 6; i++) {
    r.elements.switchBtn.click();
    titles.push(r.elements.title.textContent);
    srcs.push(r.audios.player._attr);
    albums.push(r.mediaSession.metadata && r.mediaSession.metadata.album);
  }
  ok(titles[5] === "今晚 · Rain on the Window" && srcs[5] === "../audio/story_en_rain_window.mp3" && albums[5] === "英文系列",
    "内置七集：换一集第 7 次应轮到英文《Rain on the Window》且专辑为英文系列");
  const start = html.indexOf('id="aboutCard"');
  const end = html.indexOf('id="updateCard"');
  const aboutText = start >= 0 && end > start ? html.slice(start, end) : "";
  ok(aboutText.indexOf("v1.3.14") >= 0 && aboutText.indexOf("作者：Feng") >= 0
    && aboutText.indexOf("联系方式") >= 0 && aboutText.indexOf("feedback.html") >= 0
    && aboutText.indexOf("GitHub Issues") >= 0
    && aboutText.indexOf("微信") === -1 && aboutText.indexOf("邮箱") === -1
    && html.indexOf('id="aboutToggle" type="button" aria-expanded="false" aria-controls="aboutCard">关于<') >= 0,
    "「关于」卡片写明当前版本、作者与反馈联系方式，不公开微信/邮箱，按钮文案为「关于」");
  r.elements.moreMenu.classList.remove("hidden");
  r.elements.aboutToggle.click();
  ok(!r.elements.aboutCard.classList.contains("hidden") && r.elements.aboutToggle.getAttribute("aria-expanded") === "true",
    "点「关于」应展开关于卡片");
}
checkAboutAndBuiltinEn();
if (failures.length) {
  console.error("FAIL:");
  failures.forEach((f) => console.error(" - " + f));
  process.exitCode = 1;
} else {
  console.error("ok: 网页行为检查通过（" + passed + " 条断言）");
}
