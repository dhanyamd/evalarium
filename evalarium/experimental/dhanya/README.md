# Local Evaluation Core (`evalarium.experimental.dhanya`)

Local, zero-cloud task orchestration, isolated post-run verification, and typed
`Treekle` trial receipts built directly on top of
`evalarium.experimental.community.campaign.Campaign`, `configgle`, and `treekle`.

## Modules

- `models.py` — `TrialResult`, `Score`, `ScoreReason`, `TrialStatus`, `Validity`,
  SHA-256 prompt/skill digests, and atomic JSONL receipt helpers.
- `runtime.py` — Local implementations of `community.types`: `LocalEnvironment`
  (offline sandbox + `SubprocessShell`), `ResourceBudget`, `MessageBus`, and
  `CommandAgent` / `render_agent_prompt` for plugging in any CLI agent
  (`sagent`, `claude`, `codex`, `gemini`).
- `contracts.py` — `WorkspaceSetup` (`DirectorySetup`) and isolated `Verifier`
  implementations (`CommandVerifier` with hidden-test staging and positive test
  execution checks, `FileArtifactVerifier`, `CompositeVerifier`, and
  vendor-neutral `RubricJudgeVerifier` / `JudgeBackend`).
- `trial.py` — `TaskSpec` and `TrialRunner` orchestrating
  `setup -> Campaign -> isolated Verifier` while separating candidate failures
  from infrastructure/verifier errors.
