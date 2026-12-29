# Sleep Companion · Wind-Down (sleep-companion)

[![Live demo](https://img.shields.io/badge/Live%20demo-GitHub%20Pages-42617d)](https://joge11791-web.github.io/sleep-companion/)
[![License: MIT](https://img.shields.io/badge/License-MIT-7f9fc4)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.3.1-42617d)](CHANGELOG.md)

👉 **[Try it live](https://joge11791-web.github.io/sleep-companion/)** · [简体中文](README.md) · [Install guide](INSTALL.md) · [Changelog](CHANGELOG.md)

![Sleep Companion · Wind-Down](assets/sleep-companion-cover.png)

Put the phone down, let the noise in your head soften. Fifteen minutes of quiet company, then it falls silent.

An offline-first bedtime relaxation companion **Skill + runnable agent** for **adults 18+**.
The core idea is not "an AI that chats all night" — it is **a companion that knows when to slow down and fall silent**.

> **v0.3.1**: the companion phase no longer goes quiet after two lines. The offline page and CLI now run a full guidance script — about one gentle line every 20 seconds for 15 minutes, a distinct track per tonight-mode (letting thoughts pass / body scan / sound receding / minimal breathing), a one-line response when you speak, and a 34-line non-repeating wind-down pool with gaps stretching from 20s to 34s.

> **Scope boundary**: This is a relaxation / wind-down companion tool, **not a medical device**. It does not diagnose, treat, or alleviate insomnia disorder, and does not provide CBT-I prescription programs. It outputs *quiet*, not *clinical efficacy*. If you have persistent insomnia, please see a doctor.

## Design principles

- **No gender split**: Sleep onset mechanisms do not differ by gender; gender-based script defaults are both presumptuous and at odds with anti-discrimination requirements in China's *Interim Measures for Generative AI Services*. Voice tone is an optional preference, never inferred from gender.
- **Age: one hard line only**: Adults 18+ only. No age or birthdate is collected; minors are not served.
- **Segment by tonight's state, not demographics**: racing mind / tense body / noisy environment / minimal presence.
- **Proactive wind-down state machine**: companionship ≤15 min → wind-down ≤8 min → complete silence overnight → one gentle suggestion next morning, no sleep scores.
- **Deliberately outside anthropomorphic-interaction regulation**: no virtual persona, no character name, no cross-session memory, no proactive recall, ≤2–3 short sentences per reply, active fade-out within 15 minutes. See `references/05_安全与合规.md` for the regulatory boundary under the *Interim Measures for Anthropomorphic AI Interaction Services* (effective 2026-07-15).
- **Clear boundaries**: only bedtime relaxation companionship. If a conversation goes beyond that scope, it stops and offers one gentle, fixed message — no analysis, no follow-up questions.

## Three ways to use it

### 1. Command-line agent (offline, zero cost, try tonight)

```bash
python scripts/agent.py --demo          # full wind-down walkthrough
python scripts/agent.py --interactive   # interactive session
```

Python standard library only — no LLM API, no network, no disk writes. Replies come from fixed short templates to validate the *pacing and restraint* itself; in Skill mode, the host LLM provides the conversation.

### 2. Offline web prototype

Open `web/index.html` directly in a browser (also hosted on GitHub Pages):

- 18+ gate + four "tonight" states + adjustable ambient sound (Web Audio real-time synthesis, no audio files, no copyright issues)
- **Local speech narration**: prefers a system-local Chinese voice (falls back to the browser default with an on-page notice), rate `0.85` in companionship and `0.75→0.65` in wind-down, decreasing volume, 45% noise ducking while speaking, growing gaps between wind-down lines until they stop, and immediate cancellation with no late speech on stop; gracefully degrades to text when TTS is unavailable
- 15 min companionship → 8 min wind-down with breathing cadence → overnight silence, with live state visualization
- Local boundaries: out-of-scope input stops immediately with one gentle fixed message; everyday exaggeration is not misread
- No app network requests, no accounts, no localStorage, no sleep scoring

### 3. Install as a Skill (portable)

`SKILL.md` frontmatter keeps only `name` and `description` at the top level. Import the zip (`SKILL.md` at the archive root) into **Doubao Work / Feishu / WorkBuddy / Cursor / Claude Code**. See [INSTALL.md](INSTALL.md) for platform entry points.

## Project layout

```text
.
├── SKILL.md                        # Skill definition (portable frontmatter + host capability fallbacks)
├── INSTALL.md                      # Multi-platform install guide
├── CHANGELOG.md                    # Release notes
├── index.html                      # Root redirect to the web prototype
├── references/
│   ├── 01_人群与模式设定.md          # Audience and mode selection
│   ├── 02_陪伴期.md                  # Companionship phase
│   ├── 03_降速期.md                  # Wind-down phase
│   ├── 04_静默与晨间.md              # Silence and morning note
│   └── 05_安全与合规.md              # Guardrails, compliance and referrals
├── scripts/
│   ├── state_machine.py            # Four-phase state machine (stdlib only)
│   ├── safety_check.py             # Whitelist / grey / red-line and banned-phrase checks
│   └── agent.py                    # CLI agent
├── web/index.html                  # Offline web agent (GitHub Pages ready)
├── web/safety_rules.js             # Internal boundary rules (code-only, never displayed)
├── tests/test_dialogue.py          # Boundary, state-machine and parity self-tests
├── tests/web_behavior_check.js     # Controllable-clock web behavior tests
├── tests/check_public_copy.py      # Public-copy cleanliness and marketplace schema check
└── LICENSE                         # MIT
```

## Self-tests

```bash
python -m unittest discover -s tests -v
python scripts/safety_check.py
python tests/check_public_copy.py
```

Self-tests cover the 18+ gate, multi-turn interactive input and automatic silence with no input, out-of-scope priority over shortcut words, 15-minute auto wind-down, silence after 90 seconds of quiet, colloquial-exaggeration exemption, banned-phrase detection, Python/web rule parity, controllable-clock web behavior (timing, speech cadence, ducking, voice fallback, no speech after stop, noise fade on early wind-down, noise-off NaN safety, and offline guarantees), and public-copy cleanliness.

## Privacy & compliance

- No gender, age, birthdate, or identity data is collected. Conversations are not persisted by default and can be cleared with one click.
- Bedtime voice or text may contain sensitive personal information; before offering this to the public, obtain separate consent, apply data minimization, and label AI-generated content conspicuously.
- If adapted into a standalone public product with anthropomorphic companion elements, you must add service terms, age verification, AI labeling, easy exit, complaint channels, and a pre-launch security assessment under the *Interim Measures for Anthropomorphic AI Interaction Services*.
- Audio assets must be self-synthesized or properly licensed. API keys belong in environment variables only and must never be committed.
- This repository and its compliance notes are not legal advice. Consult qualified counsel and re-check local regulatory requirements before any public launch.

[简体中文](README.md) · [MIT License](LICENSE)
