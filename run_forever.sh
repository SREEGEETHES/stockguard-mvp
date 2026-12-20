#!/bin/bash
export PATH="$HOME/.local/bin:$HOME/.opencode/bin:$PATH"
export GOOGLE_CLOUD_PROJECT="absolute-codex-509711-u0"
export GOOGLE_CLOUD_LOCATION="global"

ITERATION=1
touch PROGRESS.md QA_ISSUES.md

run_agent() {
  local PROMPT="$1"
  shift
  if ! opencode run -m google-vertex/gemini-3.1-pro-preview --auto "$@" "$PROMPT"; then
    echo ">>> 3.1 Pro hit rate limit or error, falling back to gemini-2.5-pro..." | tee -a loop.log
    opencode run -m google-vertex/gemini-2.5-pro --auto "$@" "$PROMPT"
  fi
}

while true; do
  echo "=== ITERATION $ITERATION: ARCHITECT & BUILDER ===" | tee -a loop.log
  run_agent "
You are the Lead Engineer (Iteration #$ITERATION).
STRICT RULES:
- Never use sudo. Use the existing local .venv for Python packages.
- ZERO MOCK DATA: Connect to real SQLite tables, real YOLOv8 inference, and real video frames.
- Inspect existing files first so you continue from whatever was already created.
- Read QA_ISSUES.md and fix every bug listed there before building new milestones.
- Build M0 through M7 cleanly per SPEC.md, run all tests, and update PROGRESS.md.
" --file SPEC.md --file PROGRESS.md --file QA_ISSUES.md 2>&1 | tee -a loop.log

  echo "=== ITERATION $ITERATION: HUMAN USER & QA CRITIC ===" | tee -a loop.log
  run_agent "
You are a skeptical Human User & Principal QA Auditor testing the live StockGuard app (Iteration #$ITERATION).
Do NOT write application features. Instead:
1. Run the test suite and start the FastAPI server briefly in the background to test /api/status, /api/stream, /api/dispatches, /api/alerts, and /api/settings with real curl/Python requests.
2. Check for any hardcoded mock data, broken UI elements from Section 25, or unhandled edge cases.
3. Write a brutally honest bug and improvement list into QA_ISSUES.md for the Engineer to fix next.
" --file SPEC.md --file PROGRESS.md 2>&1 | tee -a loop.log

  ITERATION=$((ITERATION+1))
  sleep 10
done
