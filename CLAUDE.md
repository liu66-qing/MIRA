# Claude Code Project Guide

This project is an AI full-stack application for the ByteDance full-stack challenge. Treat it as both a competition entry and a portfolio project for job applications. The goal is a working, polished, defensible product, not just a demo that barely runs.

## Local Claude Configuration

- User Claude settings file: `C:\Users\liujunqing\.claude\settings.json`
- Current default model: `claude-sonnet-4-6`
- Current provider variables are configured through Claude settings, not through OpenAI or Codex config.
- Do not modify `C:\Users\liujunqing\.codex\config.toml`.
- Do not modify VS Code Codex settings.
- Do not set or reuse `OPENAI_API_KEY` / `OPENAI_BASE_URL` for this project.

Use the default model for normal development:

```powershell
claude
```

For high-stakes architecture, difficult debugging, complex cross-module refactors, or final pre-submission review, ask the user to start a separate Opus session:

```powershell
claude --model claude-opus-4-7
```

Do not silently change the global model in `settings.json` unless the user explicitly asks.

## Development Principles

- Build the smallest complete vertical slice first: frontend screen, backend API, agent workflow, persistence if needed, and a runnable demo path.
- Prefer boring, reliable engineering over clever abstractions.
- Make changes small, reviewable, and easy to verify.
- Read relevant files before editing. Do not rewrite unrelated modules.
- Preserve user changes. Never revert files unless explicitly asked.
- Keep API contracts typed and documented.
- Add validation at boundaries: request payloads, tool inputs, model outputs, and external API responses.
- Every major feature should have an obvious demo path and a failure state.
- Avoid fake functionality. If something is mocked, label it clearly in code and plan the real implementation.

## Competition And Portfolio Quality

- The product should show a clear agent capability, not just a chat wrapper.
- Prioritize a polished end-to-end workflow that judges and recruiters can understand within minutes.
- The UI should be dense, practical, and demo-friendly. Avoid generic landing-page filler.
- Include evidence of engineering rigor: typed APIs, tests where valuable, clear error states, reproducible setup, and a concise README.
- Prefer visible product moments: progress state, tool execution trace, result comparison, generated artifacts, or evaluation metrics.
- Keep sensitive keys out of the repo. Use `.env.local` for local secrets and `.env.example` for documented placeholders.

## Context And Memory Management

- Before broad work, inspect the project tree and identify the minimum files needed.
- Do not load the entire repository into context unless the task truly requires it.
- Maintain durable project knowledge in repository docs, not in long chat history.
- Use these files when they exist:
  - `README.md`: setup, scripts, demo flow, project positioning.
  - `docs/ARCHITECTURE.md`: system design, agent flow, data flow, major tradeoffs.
  - `docs/DECISIONS.md`: important technical decisions and why they were made.
  - `docs/TODO.md`: current milestone checklist and known gaps.
- If a decision affects future implementation, update the relevant doc in the same change.
- Keep docs concise. Do not turn them into chat transcripts.

## Model Usage Policy

Default to `claude-sonnet-4-6` for:

- Normal full-stack implementation.
- UI iteration.
- Backend endpoints.
- Agent tool integration.
- Tests and bug fixes.
- Documentation.

Escalate to `claude-opus-4-7` only for:

- Choosing or revising the core architecture.
- Debugging a hard cross-stack failure after Sonnet has narrowed the issue.
- Reviewing security, data consistency, or agent reliability risks before submission.
- Final competition/portfolio readiness review.

When Opus is needed, explain why and ask the user to launch:

```powershell
claude --model claude-opus-4-7
```

Do not use Opus for routine file edits, formatting, simple UI polish, or obvious bug fixes.

## Agent Engineering Rules

- Define the agent's job, inputs, outputs, tools, and failure behavior explicitly.
- Keep tool schemas narrow and typed.
- Prefer deterministic code for orchestration, validation, ranking, filtering, and persistence.
- Use the LLM for judgment, synthesis, planning, and language-heavy tasks.
- Log enough intermediate state to debug agent behavior without leaking secrets.
- Add guardrails for runaway loops, invalid tool calls, empty outputs, and partial failures.
- If using retrieval, document what is indexed, how chunks are selected, and how citations or evidence are shown.

## Frontend Rules

- Build the actual app experience as the first screen, not a marketing landing page.
- Use clear navigation, practical layouts, and strong empty/loading/error states.
- Keep important actions visible and predictable.
- Use responsive constraints so text, cards, toolbars, and result panels do not overlap.
- Make demo data realistic and relevant to the challenge.
- Avoid decorative UI that does not help explain the product.

## Backend Rules

- Keep routes, services, agent orchestration, and data access separated.
- Validate all external inputs.
- Return structured errors that the frontend can display.
- Add health or diagnostics endpoints when useful for demos.
- Avoid hiding important failures behind generic 500 responses.

## Verification

After code changes, run the narrowest relevant check:

- Type check for TypeScript changes.
- Unit tests for logic changes.
- API smoke test for backend route changes.
- Build check before important demo milestones.
- Browser check for significant frontend changes.

If a check cannot be run, state exactly why and what remains unverified.

## Git Hygiene

- Keep commits focused by feature or fix.
- Before major changes, inspect `git status`.
- Do not commit secrets, local caches, build output, or large generated artifacts.
- Prefer meaningful commit messages that explain user-visible impact.

