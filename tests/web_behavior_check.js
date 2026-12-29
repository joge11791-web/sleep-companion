/* 网页行为测试：用最小 DOM stub + 可控时钟在 Node 中实跑 web/index.html 的脚本。
 * 用法：node tests/web_behavior_check.js <path/to/web/index.html>
 * 输出一行 JSON，覆盖两条退出路径：
 *   1) 15 分钟到点自然降速后无输入 → 90 秒内不被掐死，满 90 秒静默
 *   2) 降速期持续有输入 → 走满 8 分钟才静默
 */
"use strict";
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const htmlPath = process.argv[2] || path.join(__dirname, "..", "web", "index.html");
const html = fs.readFileSync(htmlPath, "utf8");
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) throw new Error("no <script> block found");
const js = m[1];

function FakeAC() {
  this.sampleRate = 8000;
  this.currentTime = 0;
  this.destination = {};
  this.state = "running";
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
  return { gain: { value: 0, setTargetAtTime() {} }, connect() {} };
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
  };
}

function runScenario(activeInput) {
  let nowMs = 1000000;
  let intervalFn = null;
  const speaks = [];
  const speechSynthesis = {
    speaking: false,
    pending: false,
    getVoices: () => [],
    cancel() {},
    speak(u) { speaks.push(u.text); },
  };

  const ids = [
    "adult", "noise", "noiseVal", "voice", "phases", "dialogue", "breath",
    "status", "startBtn", "stopBtn", "userInput", "sendBtn", "referral", "modes",
  ];
  const elements = {};
  ids.forEach((id) => { elements[id] = makeNode(); });
  elements.adult.checked = true;
  elements.noise.value = "1";
  elements.voice.checked = true;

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
  const window = { AudioContext: FakeAC, speechSynthesis, SpeechSynthesisUtterance: Utterance };
  const ctx = {
    document, window,
    Date: { now: () => nowMs },
    SpeechSynthesisUtterance: Utterance,
    setInterval(fn) { intervalFn = fn; return 1; },
    clearInterval() { intervalFn = null; },
    setTimeout() { return 1; },
    clearTimeout() {},
    console, Math, Number, String, RegExp, Object, Array,
  };
  vm.createContext(ctx);
  vm.runInContext(js, ctx);
  elements.startBtn.click();
  if (!intervalFn) throw new Error("tick interval not started");

  function currentPhase() {
    for (const n of phaseNodes) if (n.classList.contains("active")) return n.getAttribute("data-phase");
    return "unknown";
  }
  let lastInputAt = nowMs;
  function advance(seconds) {
    const steps = Math.round(seconds / 0.5);
    for (let i = 0; i < steps; i++) {
      nowMs += 500;
      if (!intervalFn) break;
      if (activeInput && nowMs - lastInputAt >= 60000) {
        elements.userInput.value = "嗯";
        elements.sendBtn.click();
        lastInputAt = nowMs;
      }
      intervalFn();
    }
  }

  advance(900);
  const atWinddown = currentPhase();
  advance(0.5);
  const afterHalfSec = currentPhase();
  advance(30);
  const after30s = currentPhase();
  advance(60);
  const after90s = currentPhase();
  advance(400);
  const after8min = currentPhase();
  return { atWinddown, afterHalfSec, after30s, after90s, after8min, speakCount: speaks.length };
}

console.log(JSON.stringify({ silent: runScenario(false), active: runScenario(true) }));
