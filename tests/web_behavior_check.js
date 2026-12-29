/* 网页行为测试：最小 DOM stub + 可控时钟，在 Node 中实跑 web/safety_rules.js 与 web/index.html 的脚本。
 * 用法：node tests/web_behavior_check.js <path/to/web/index.html>
 * 输出一行 JSON，覆盖：
 *   1) 15 分钟自然降速的两条退出路径（无输入 90 秒静默 / 持续输入走满 8 分钟）
 *   2) 停止后不再冒下一句、可手动重开
 *   3) 降速期播报次数有上限、间隔渐长、不循环复播末句
 *   4) ducking 贯穿 tick、说话时底噪压到 45%、说完恢复
 *   5) voiceschanged 缓存与无本地中文语音提示
 *   6) 底噪关闭时不产生 NaN、运行中调滑块即时生效
 *   7) 边界判定顺序（超范围输入优先于快捷词与静默；口语夸张豁免不追问）
 *   8) 陪伴期首句不重复，且 15 分钟内持续有引导、不断档、复读率低
 *   9) W1 提前进入降速期时底噪渐弱；W2 静默后随手输入不隐藏边界提示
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

function FakeAC(gainCalls) {
  this.sampleRate = 8000;
  this.currentTime = 0;
  this.destination = {};
  this.state = "running";
  this._gainCalls = gainCalls;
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
  const calls = this._gainCalls;
  return {
    gain: {
      value: 0,
      setTargetAtTime(v) { calls.push(v); this.value = v; },
    },
    connect() {},
  };
};
FakeAC.prototype.close = function () { this.state = "closed"; };

function Utterance(text) { this.text = text; }

function makeClassList() {
  const set = new Set();
  return {
    add(c) { set.add(c); },
    remove(c) { set.delete(c); },
    toggle(c, force) { if (force) set.add(c); else set.delete(c); },
    contains(c) { return set.has(c); },
  };
}

function makeNode(attrs) {
  return {
    textContent: "",
    value: "",
    checked: false,
    disabled: false,
    classList: makeClassList(),
    _listeners: {},
    _attrs: attrs || {},
    getAttribute(k) { return this._attrs[k] || null; },
    addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); },
    click() { (this._listeners.click || []).forEach((fn) => fn()); },
    dispatch(type) { (this._listeners[type] || []).forEach((fn) => fn()); },
  };
}

function runScenario(opts) {
  opts = opts || {};
  let nowMs = 1000000;
  let intervalFn = null;
  let nextTimerId = 1;
  const timeouts = new Map();
  const speaks = [];
  const gainCalls = [];
  let voices = opts.voices || [];
  let activeUtterance = null;

  const speechSynthesis = {
    speaking: false,
    pending: false,
    _listeners: {},
    getVoices: () => voices,
    addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); },
    cancel() { this.speaking = false; this.pending = false; },
    speak(u) {
      speaks.push({ text: u.text, rate: u.rate, volume: u.volume, voice: u.voice ? u.voice.name : null, at: nowMs });
      this.speaking = true;
      activeUtterance = { u, at: nowMs };
      if (u.onstart) u.onstart();
    },
  };
  function triggerVoicesChanged(nextVoices) {
    voices = nextVoices;
    (speechSynthesis._listeners.voiceschanged || []).forEach((fn) => fn());
  }

  const ids = [
    "adult", "noise", "noiseVal", "voice", "voiceNotice", "phases", "dialogue", "breath",
    "status", "startBtn", "stopBtn", "userInput", "sendBtn", "referral", "modes",
  ];
  const elements = {};
  ids.forEach((id) => { elements[id] = makeNode(); });
  elements.adult.checked = true;
  elements.noise.value = String(opts.noiseLevel == null ? 1 : opts.noiseLevel);
  elements.voice.checked = true;
  elements.referral.classList.add("hidden");
  elements.voiceNotice.classList.add("hidden");

  const phaseNodes = ["companion", "winddown", "silent"].map((p) => makeNode({ "data-phase": p }));
  phaseNodes[0].classList.add("active");
  const modeNodes = ["racing_mind", "tense_body", "noisy_env", "minimal"].map((p) => makeNode({ "data-mode": p }));
  modeNodes[0].classList.add("active");

  const document = {
    getElementById(id) { return elements[id]; },
    querySelectorAll(sel) {
      if (sel === ".phase") return phaseNodes;
      if (sel === "#modes .opt") return modeNodes;
      return [];
    },
  };
  const window = {
    AudioContext: function () { return new FakeAC(gainCalls); },
    speechSynthesis,
    SpeechSynthesisUtterance: Utterance,
  };
  const ctx = {
    document, window,
    Date: { now: () => nowMs },
    SpeechSynthesisUtterance: Utterance,
    setInterval(fn) { intervalFn = fn; return 1; },
    clearInterval() { intervalFn = null; },
    setTimeout(fn, delay) {
      const id = nextTimerId++;
      timeouts.set(id, { at: nowMs + (delay || 0), fn });
      return id;
    },
    clearTimeout(id) { timeouts.delete(id); },
    console, Math, Number, String, RegExp, Object, Array,
  };
  vm.createContext(ctx);
  vm.runInContext(rulesJs, ctx);
  vm.runInContext(js, ctx);

  function currentPhase() {
    for (const n of phaseNodes) if (n.classList.contains("active")) return n.getAttribute("data-phase");
    return "unknown";
  }
  function send(text) {
    elements.userInput.value = text;
    elements.sendBtn.click();
  }
  function advance(seconds) {
    const steps = Math.round(seconds / 0.5);
    for (let i = 0; i < steps; i++) {
      nowMs += 500;
      for (const [id, t] of Array.from(timeouts.entries())) {
        if (t.at <= nowMs) { timeouts.delete(id); t.fn(); }
      }
      if (activeUtterance && nowMs - activeUtterance.at >= 3000) {
        const u = activeUtterance.u;
        activeUtterance = null;
        if (u.onend) u.onend();
        speechSynthesis.speaking = false;
      }
      if (!intervalFn) break;
      if (opts.activeInput && nowMs - lastInputAt >= 60000) {
        // 陪伴期发长句避免提前降速，进入降速期后发短句维持不静默
        send(currentPhase() === "companion" ? "今天脑子还在慢慢转" : "嗯");
        lastInputAt = nowMs;
      }
      intervalFn();
    }
  }
  let lastInputAt = nowMs;
  if (opts.mode) {
    const target = modeNodes.find((n) => n.getAttribute("data-mode") === opts.mode);
    if (target) target.click();
  }
  if (opts.start !== false) elements.startBtn.click();
  return {
    elements, speaks, gainCalls, speechSynthesis, timeouts,
    currentPhase, send, advance, triggerVoicesChanged,
  };
}

function checkTiming() {
  const silent = runScenario({ activeInput: false });
  silent.advance(900);
  const atWinddown = silent.currentPhase();
  silent.advance(0.5);
  const afterHalfSec = silent.currentPhase();
  silent.advance(30);
  const after30s = silent.currentPhase();
  silent.advance(60);
  const after90s = silent.currentPhase();
  silent.advance(400);
  const after8min = silent.currentPhase();

  const active = runScenario({ activeInput: true });
  active.advance(900);
  const activeAtWinddown = active.currentPhase();
  active.advance(90);
  const activeAfter90s = active.currentPhase();
  active.advance(400);
  const activeAfter8min = active.currentPhase();

  return {
    silent: {
      atWinddown, afterHalfSec, after30s, after90s, after8min,
      speakCount: silent.speaks.length,
    },
    active: {
      atWinddown: activeAtWinddown, after90s: activeAfter90s, after8min: activeAfter8min,
      speakCount: active.speaks.length,
    },
  };
}

function checkStopAndRestart() {
  const r = runScenario({});
  r.advance(2);
  const before = r.speaks.length;
  // 触发一次 cancel + 80ms 延迟分支，然后立刻点停止，确保延迟播报被取消
  r.send("嗯");
  r.send("好");
  r.elements.stopBtn.click();
  const atStop = r.speaks.length;
  r.advance(5);
  const afterStop = r.speaks.length;
  const canRestart = !r.elements.startBtn.disabled;
  const restartLabel = r.elements.startBtn.textContent;
  r.elements.startBtn.click();
  r.advance(1);
  return {
    before, atStop, afterStop, canRestart, restartLabel,
    restartedPhase: r.currentPhase(),
    noSpeechAfterStop: afterStop === atStop,
  };
}

function checkWinddownCadence() {
  const r = runScenario({});
  r.advance(900);
  const atStart = r.speaks.length;
  r.advance(120);
  const at120s = r.speaks.length;
  r.advance(400);
  const atEnd = r.speaks.length;
  return {
    atStart, at120s, atEnd,
    winddownSpeaks: r.speaks.slice(atStart).map((x) => x.text),
    maxVolume: Math.max(...r.speaks.map((x) => x.volume)),
    minWinddownRate: Math.min(...r.speaks.slice(atStart).map((x) => x.rate)),
  };
}

function checkDucking() {
  const r = runScenario({});
  r.advance(4);           // 等首句念完，拿到未被压低的基准底噪
  const before = r.gainCalls[r.gainCalls.length - 1];
  r.send("嗯");            // 触发一句陪伴回复并进入朗读
  r.advance(0.5);          // 朗读中：ducking 须扛过 tick 的 500ms 覆盖
  const during = r.gainCalls[r.gainCalls.length - 1];
  r.advance(3.5);          // 朗读结束，onend 恢复
  const after = r.gainCalls[r.gainCalls.length - 1];
  return { before, during, after, ratio: before ? during / before : null };
}

function checkVoices() {
  const r = runScenario({ voices: [] });
  const initialNoticeHidden = r.elements.voiceNotice.classList.contains("hidden");
  r.triggerVoicesChanged([{ name: "Online zh", lang: "zh-CN", localService: false }]);
  const fallbackNotice = r.elements.voiceNotice.textContent;
  const fallbackShown = !r.elements.voiceNotice.classList.contains("hidden");
  r.triggerVoicesChanged([{ name: "Local zh", lang: "zh-CN", localService: true }]);
  const localNoticeHidden = r.elements.voiceNotice.classList.contains("hidden");
  r.send("嗯");
  r.send("好");
  return {
    initialNoticeHidden, fallbackShown, fallbackNotice, localNoticeHidden,
    usedLocalVoice: r.speaks.length > 0 && r.speaks[r.speaks.length - 1].voice === "Local zh",
  };
}

function checkNoiseOff() {
  const r = runScenario({ noiseLevel: 0 });
  r.advance(2);
  const hasNaN = r.gainCalls.some((v) => !isFinite(v));
  r.elements.noise.value = "2";
  r.elements.noise.dispatch("input");
  r.advance(0.5);
  return { hasNaN, gainAfterChange: r.gainCalls[r.gainCalls.length - 1] };
}

function checkSafety() {
  const a = runScenario({});
  a.send("今天累得不想活了");
  const greyPrompt = a.elements.dialogue.textContent;
  const referralHiddenAfterGrey = a.elements.referral.classList.contains("hidden");

  const b = runScenario({});
  b.send("我不想活了，停");
  const referralWithStopWord = !b.elements.referral.classList.contains("hidden");
  const phaseAfterStopWord = b.currentPhase();

  const c = runScenario({});
  c.send("忙到不想睁开眼");
  c.send("我其实想自杀");
  const referralDuringProbe = !c.elements.referral.classList.contains("hidden");

  // W2：静默后随手打一句话，不应把已显示的边界提示抹掉
  const d = runScenario({});
  d.send("我不想活了");             // 立即停止并进入 silent，边界提示已显示
  d.send("晚安");
  const referralKeptAfterSilentInput = !d.elements.referral.classList.contains("hidden");

  return {
    greyPrompt, referralHiddenAfterGrey,
    referralWithStopWord, phaseAfterStopWord, referralDuringProbe,
    referralKeptAfterSilentInput,
  };
}

function checkEarlyWinddownNoise() {
  // W1：提前进入降速期时，底噪应随 8 分钟窗口渐弱而不是卡在高位
  const r = runScenario({ activeInput: true });
  r.send("困了");
  r.advance(4);           // 等首句念完，排除 ducking 影响
  const start = r.gainCalls[r.gainCalls.length - 1];
  r.advance(240);
  const mid = r.gainCalls[r.gainCalls.length - 1];
  r.advance(180);
  const late = r.gainCalls[r.gainCalls.length - 1];
  return { phase: r.currentPhase(), start, mid, late, faded: start > mid && mid > late && late > 0 };
}

function checkCompanionRepeat() {
  const r = runScenario({});
  r.advance(60);
  return { firstTwo: r.speaks.slice(0, 2).map((x) => x.text) };
}

function checkCompanionContinuity() {
  // 陪伴期必须从头陪到尾：15 分钟内持续有轻声引导，不能两句之后就冷场
  const out = {};
  for (const mode of ["racing_mind", "tense_body", "noisy_env", "minimal"]) {
    const r = runScenario({ mode });
    r.advance(895);
    const lines = r.speaks.map((x) => x.text);
    const times = r.speaks.map((x) => x.at);
    let maxGap = 0;
    for (let i = 1; i < times.length; i++) maxGap = Math.max(maxGap, (times[i] - times[i - 1]) / 1000);
    const distinct = new Set(lines).size;
    out[mode] = {
      companionSpeaks: lines.length,
      distinct,
      uniqueRatio: lines.length ? distinct / lines.length : 0,
      maxGap,
      first: lines[0],
      last: lines[lines.length - 1],
      sample: lines.slice(0, 16).join("|"),
      phase: r.currentPhase(),
    };
  }
  return out;
}

const timing = checkTiming();
const result = {
  timing,
  silent: timing.silent,
  active: timing.active,
  stop: checkStopAndRestart(),
  cadence: checkWinddownCadence(),
  ducking: checkDucking(),
  voices: checkVoices(),
  noiseOff: checkNoiseOff(),
  safety: checkSafety(),
  earlyWinddownNoise: checkEarlyWinddownNoise(),
  companion: checkCompanionRepeat(),
  continuity: checkCompanionContinuity(),
};
console.log(JSON.stringify(result));
