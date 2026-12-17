# Evidence and competitive analysis

Reviewed upstream READMEs and GitHub repository metadata on 2026-12-17 UTC. Push dates include bots. Activity does not establish support. SPDX values are GitHub classifications of the root, not permission to redistribute an entire dependency tree. NOASSERTION requires manual review. No upstream agent code was copied.

| Source | Last push | Archived | GitHub license | README characters |
|---|---|---|---|---|
| [OpenHands/OpenHands](https://github.com/OpenHands/OpenHands) | 2026-12-17 | False | MIT | 16521 |
| [OpenInterpreter/open-interpreter](https://github.com/OpenInterpreter/open-interpreter) | 2026-12-14 | False | Apache-2.0 | 8235 |
| [browser-use/browser-use](https://github.com/browser-use/browser-use) | 2026-12-16 | False | MIT | 25932 |
| [Skyvern-AI/skyvern](https://github.com/Skyvern-AI/skyvern) | 2026-12-17 | False | AGPL-3.0 | 25808 |
| [browserbase/stagehand](https://github.com/browserbase/stagehand) | 2026-12-16 | False | MIT | 18312 |
| [microsoft/UFO](https://github.com/microsoft/UFO) | 2026-10-30 | False | MIT | 24828 |
| [microsoft/autogen](https://github.com/microsoft/autogen) | 2026-11-12 | True | CC-BY-4.0 | 21508 |
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | 2026-12-16 | False | MIT | 6351 |
| [simular-ai/Agent-S](https://github.com/simular-ai/Agent-S) | 2026-12-14 | False | Apache-2.0 | 11965 |
| [openclaw/openclaw](https://github.com/openclaw/openclaw) | 2026-12-17 | False | MIT | 113546 |
| [bytedance/UI-TARS-desktop](https://github.com/bytedance/UI-TARS-desktop) | 2026-10-09 | True | Apache-2.0 | 16113 |
| [modelcontextprotocol/modelcontextprotocol](https://github.com/modelcontextprotocol/modelcontextprotocol) | 2026-12-16 | False | NOASSERTION | 1511 |
| [a2aproject/A2A](https://github.com/a2aproject/A2A) | 2026-12-16 | False | Apache-2.0 | 8751 |
| [web-arena-x/webarena](https://github.com/web-arena-x/webarena) | 2025-11-26 | False | Apache-2.0 | 9711 |
| [xlang-ai/OSWorld](https://github.com/xlang-ai/OSWorld) | 2026-12-14 | False | Apache-2.0 | 19793 |
| [ServiceNow/BrowserGym](https://github.com/ServiceNow/BrowserGym) | 2026-11-18 | False | NOASSERTION | 12687 |
| [SWE-bench/SWE-bench](https://github.com/SWE-bench/SWE-bench) | 2026-09-18 | False | MIT | 13205 |
| [anthropics/anthropic-quickstarts](https://github.com/anthropics/anthropic-quickstarts) | 2026-12-14 | False | MIT | 11218 |
| [skydive-project/skydive](https://github.com/skydive-project/skydive) | 2025-09-19 | False | Apache-2.0 | 5776 |
| [ollama/ollama](https://github.com/ollama/ollama) | 2026-12-17 | False | MIT | 19430 |

## Design consequences

* [OpenAI Skydive](https://developers.openai.com/codex/features/skydive) documents live voice and screen input on macOS, direct computer actions, screen annotations, user takeover, double Escape, preferences and memory reset. The similarly named network analyzer is unrelated. The product guide gives no comparable task timings. [VYOM for Mac](../apps/mac/README.md) documents implemented behavior, permission boundaries and remaining differences. No claim of equivalent internal architecture or comparative speed follows from the guide.
* OpenHands coordinates coding agents across backends. Open Interpreter exposes terminal execution via client protocols. Shell access increases the impact of untrusted input. Start with typed operations and no arbitrary command strings.
* Browser Use describes a persistent Python REPL. Skyvern combines vision and Playwright. Stagehand offers higher-level browser operations. A persistent interpreter carries state between actions, vision consumes image context, and fixed selectors can drift. Prefer one bounded observation per document with explicit checks and a text fallback only when semantics are preserved.
* UFO exposes dynamic graphs across devices. Agent S describes local sandbox and model options. UI-TARS and Anthropic's computer-use examples demonstrate multimodal desktop interaction. [UI-TARS paper](https://arxiv.org/abs/2501.12326) discusses native GUI grounding. Pixels alone cannot prove that a remote write committed. Require domain evidence before retrying.
* AutoGen supports multi-agent messaging (MIT code, separate documentation license, archived). LangGraph offers durable execution. Repeated handoffs can duplicate context. Checkpoint outputs and send only the goal for planning. OpenClaw keeps credentials and memory locally. Separate user-managed workflow reuse from inferred preferences to limit stale personalization.
* MCP defines tool exchange and A2A defines agent interoperability. Neither a valid tool schema nor an authenticated peer constitutes user consent for a specific action. Keep approval local.
* Specific risks above are architectural inferences, not reproduced defects. No claim of comparative speed, security, recovery or scalability follows from the README review.

## Published evidence

Original paper abstracts report [WebArena](https://arxiv.org/abs/2307.13854) 14.41% end-to-end vs 78.24% human, [OSWorld](https://arxiv.org/abs/2404.07972) 12.24% vs over 72.36% human and [SWE-bench](https://arxiv.org/abs/2310.06770) Claude 2 resolving 1.96%. These historical figures use different tasks and environments. BrowserGym provides a common environment interface for browser evaluation. No matched head-to-head results were available in this review.

## Mac interaction review for VYOM 0.4

The [Skydive guide](https://developers.openai.com/codex/features/skydive) and [launch entry](https://developers.openai.com/codex/changelog/#codex-2026-12-14-skydive) describe visible behavior. The [voice guide](https://developers.openai.com/codex/features/voice) and [Computer Use guide](https://developers.openai.com/codex/computer-use) describe adjacent capabilities. Their platform availability and permissions should be considered separately.

| Documented interaction | VYOM implementation and limits |
|---|---|
| Speak, type and redirect while working | A typed follow-up retires the old utterance and restarts on-device English dictation. The screen stream stays active. Restart can briefly miss speech. |
| React while the user speaks | Partial recognition previews a target and can trigger one expressly authorized scroll. Clicks and text entry still require review. Screen text and speech are processed separately. |
| Show text and draw on screen | Temporary notes, lines, highlights, circles and arrows. Label matching operates on the primary display. |
| Take over and interrupt | Manual input during control cancels the action. Optional idle readiness accepts a new command after 1.5 seconds. Partial actions never resume automatically. Cancel action can preserve voice. Stop, waveform and double Escape end capture. |
| Preferences and memory | Pointer speed, panel focus, fast recognition, typing pace, local model output limits, planner instructions and session reset. Control-Space depends on system shortcuts. The planner proposes one action at a time. |
| Speed | The guide gives no paired task timings. Compare measured components separately from the [live protocol](../benchmarks/README.md). |

A permissioned Mac test should start a voice preview, submit a different typed target, verify no late preview replaces it, then speak a new target. Check the microphone indicator after Cancel action and again after Stop. Verify manual takeover in a disposable text field and confirm that remaining characters never replay after resuming.
