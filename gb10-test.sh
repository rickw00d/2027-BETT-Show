#!/usr/bin/env bash
# Tests merged main on a GB10 without restarting services or touching class work.
# Run with no visitors: the model steps share the live tutor and grader.
# Usage: ./gb10-test.sh [repository folder]
set -uo pipefail
repo=$(cd "${1:-$(dirname "$0")}" && pwd) || exit 1
[[ $(uname -m) == aarch64 || ${ALLOW_ANY:-} ]] || { echo "This is $(uname -m), not a GB10."; exit 1; }
tree=$(mktemp -d)/main log=$HOME/bett-gb10-test-$(date +%Y%m%d-%H%M%S).log
py=$repo/classroom/.venv/bin/python
step() { echo; echo "== $1"; shift; "$@"; local rc=$?; ((rc)) && echo "RESULT failed ($rc)" || echo "RESULT ok"; return 0; }
main() {
  step "Host" bash -c 'hostname; uname -m; nvidia-smi -L; free -g | sed -n 2p'
  step "Deployed commit" bash -c "git -C '$repo' log -1 --oneline; git -C '$repo' status -sb"
  step "Services" systemctl --user is-active bett-classroom bett-fast-tutor bett-intranet
  step "Python packages" bash -c "'$py' -V; '$py' -m pip freeze"
  step "Fetch main" git -C "$repo" fetch origin main
  git -C "$repo" worktree add -q --detach "$tree" FETCH_HEAD || return 1
  ln -s "$repo/classroom/.venv" "$tree/classroom/.venv"
  cd "$tree/classroom" || return 1
  git log -1 --oneline
  step "Backend tests" "$py" -m unittest discover -s tests
  step "1,440 example questions" node tests/check_examples.cjs
  step "Stream tests" node tests/tutor-stream.test.cjs
  step "50-pupil isolation" "$py" stress_sync.py
  export BETT_TUTOR_KEY_FILE=$HOME/.config/bett-classroom/fast-tutor.key
  step "50 text questions, new prompt, 3 rounds" "$py" run_class_test.py --device GB10 \
    --base-url http://127.0.0.1:18181/v1 --model qwen2.5vl:7b --count 50 --parallel 50 --fresh --rounds 3
  work=$repo/classroom/reports/synthetic-20271237
  if [[ -f $work/truth.csv ]]; then
    step "50 pupils with 20 photos" "$py" hybrid_benchmark.py run --work "$work" \
      --graders gemma4 --pupils 50 --photos 20 --all-mixed
  else
    echo "SKIPPED mixed load: $work is not on this GB10"
  fi
  # Keep the CSV files before the temporary copy is removed.
  if [[ -d reports ]]; then cp -r reports "${log%.log}-reports"; fi
}
main 2>&1 | tee "$log"
if [[ -d $tree ]]; then git -C "$repo" worktree remove --force "$tree"; fi
echo; echo "Log: $log"
