#!/usr/bin/env bash
# Smoke test for Toolbox CLI — exercises all major commands end-to-end.
set -euo pipefail

PASS=0
FAIL=0

ok()  { echo "[PASS] $*"; PASS=$((PASS+1)); }
fail(){ echo "[FAIL] $*"; FAIL=$((FAIL+1)); }

assert_contains() {
  local label="$1" expected="$2" actual="$3"
  if echo "$actual" | grep -qF "$expected"; then
    ok "$label"
  else
    fail "$label (expected to find: '$expected' in output)"
    echo "  Output was: $actual"
  fi
}

# ── Setup ──────────────────────────────────────────────────────────────────
TMPDIR="$(mktemp -d)"
REPO_DIR="$TMPDIR/my-tools-repo"
SCRIPT="$TMPDIR/hello.sh"
PY_SCRIPT="$TMPDIR/greet.py"

export TOOLBOX_CONFIG_DIR="$TMPDIR/config"
export TOOLBOX_ENVS_DIR="$TMPDIR/envs"

cat > "$SCRIPT" <<'EOF'
#!/usr/bin/env bash
echo "Hello from hello.sh $*"
EOF
chmod +x "$SCRIPT"

cat > "$PY_SCRIPT" <<'EOF'
import sys
print("Hello from greet.py", " ".join(sys.argv[1:]))
EOF

cleanup() { rm -rf "$TMPDIR"; }
trap cleanup EXIT

echo ""
echo "=== Toolbox Smoke Test ==="
echo "Temp dir: $TMPDIR"
echo ""

# ── repo init ──────────────────────────────────────────────────────────────
OUT="$(toolbox repo init --path "$REPO_DIR" --branch main 2>&1)"
assert_contains "repo init" "Config updated" "$OUT"

# ── add tools ──────────────────────────────────────────────────────────────
toolbox add hello --path "$SCRIPT" --type bash --desc "Say hello" --tags "demo,test"
OUT="$(toolbox add hello --path "$SCRIPT" --type bash --desc "Say hello" 2>&1 || true)"
assert_contains "add duplicate rejected" "already exists" "$OUT"

toolbox add greet --path "$PY_SCRIPT" --type python --desc "Python greeter" --tags "demo"

OUT="$(toolbox list)"
assert_contains "list shows hello" "hello" "$OUT"
assert_contains "list shows greet" "greet" "$OUT"

# ── show ───────────────────────────────────────────────────────────────────
OUT="$(toolbox show hello)"
assert_contains "show tool" "Say hello" "$OUT"

# ── search ─────────────────────────────────────────────────────────────────
OUT="$(toolbox search demo)"
assert_contains "search by tag" "hello" "$OUT"

# ── alias ──────────────────────────────────────────────────────────────────
toolbox alias add hi hello
OUT="$(toolbox alias list)"
assert_contains "alias list" "hi" "$OUT"

# ── run by name ────────────────────────────────────────────────────────────
OUT="$(toolbox run hello -- world 2>&1)"
assert_contains "run by name" "Hello from hello.sh world" "$OUT"

# ── run by alias ───────────────────────────────────────────────────────────
OUT="$(toolbox run hi -- alias-test 2>&1)"
assert_contains "run by alias" "Hello from hello.sh alias-test" "$OUT"

# ── snippet ────────────────────────────────────────────────────────────────
toolbox snippet add hello --title "Quick hello" --cmd "toolbox run hello -- world"
OUT="$(toolbox snippet list hello)"
assert_contains "snippet list" "Quick hello" "$OUT"

toolbox snippet remove hello snip-1
OUT="$(toolbox snippet list hello 2>&1)"
assert_contains "snippet removed" "No snippets" "$OUT"

# ── recipe ─────────────────────────────────────────────────────────────────
toolbox recipe add hello prod --cmd "bash $SCRIPT --env prod" --env LOG_LEVEL=info
OUT="$(toolbox recipe list hello)"
assert_contains "recipe list" "prod" "$OUT"

OUT="$(toolbox recipe run hello:prod 2>&1)"
assert_contains "recipe run" "Hello from hello.sh" "$OUT"

toolbox recipe remove hello prod
OUT="$(toolbox recipe list hello 2>&1)"
assert_contains "recipe removed" "No recipes" "$OUT"

# ── backup ─────────────────────────────────────────────────────────────────
toolbox backup hello --copy
OUT="$(toolbox status hello)"
assert_contains "status managed" "yes" "$OUT"

# ── run after backup (repo-authoritative) ──────────────────────────────────
OUT="$(toolbox run hello -- after-backup 2>&1)"
assert_contains "run after backup" "Hello from hello.sh after-backup" "$OUT"

# ── history ────────────────────────────────────────────────────────────────
OUT="$(toolbox history hello)"
assert_contains "history" "onboard(tool)" "$OUT"

# ── doctor ─────────────────────────────────────────────────────────────────
OUT="$(toolbox doctor 2>&1)"
assert_contains "doctor passes" "All checks passed" "$OUT"

# ── alias remove ───────────────────────────────────────────────────────────
toolbox alias remove hi
OUT="$(toolbox alias list 2>&1)"
assert_contains "alias remove" "No aliases" "$OUT"

# ── remove tool ────────────────────────────────────────────────────────────
toolbox remove greet --yes
OUT="$(toolbox list)"
# greet should be gone
if echo "$OUT" | grep -qF "greet"; then
  fail "remove tool (greet still listed)"
else
  ok "remove tool"
fi

# ── unknown tool suggestion ────────────────────────────────────────────────
OUT="$(toolbox run helo 2>&1 || true)"
assert_contains "unknown tool suggestion" "Did you mean" "$OUT"

# ── env init / status / remove ─────────────────────────────────────────────
toolbox env init greet 2>/dev/null || true  # greet was removed, expect error

toolbox add greet2 --path "$PY_SCRIPT" --type python --desc "Greeter2"
toolbox env init greet2
OUT="$(toolbox env status greet2)"
assert_contains "env status exists" "yes" "$OUT"

toolbox env remove greet2 --yes
OUT="$(toolbox env status greet2)"
assert_contains "env removed" "no" "$OUT"

# ── gc originals ───────────────────────────────────────────────────────────
toolbox gc originals --yes
# original should now be .legacy
if [ -f "${SCRIPT}.legacy" ]; then
  ok "gc originals"
else
  fail "gc originals (expected .legacy file)"
fi

# ── Summary ────────────────────────────────────────────────────────────────
echo ""
echo "=== Results: $PASS passed, $FAIL failed ==="
[ "$FAIL" -eq 0 ] && exit 0 || exit 1
