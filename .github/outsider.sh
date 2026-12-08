#!/usr/bin/env bash
# Clean-install check: acts as a stranger on a bare machine (fresh HOME, empty working directory, bare PATH, nothing from this
# checkout). Installs the latest published release into a fresh virtualenv, runs the README quickstart once, then `agent-checks doctor`.
# The release's wheel is used when the release carries one (verified against its SHA256SUMS); a release without assets is installed from
# the source archive of its tag, which is what `uv tool install git+...@<tag>` does too. No published release is a failure, not a skip.
# Optional: GH_TOKEN raises the GitHub API rate limit; it is never required.
set -euo pipefail

repo=Egoushka/agent-checks
binary=agent-checks

fail() { echo "outsider: FAIL: $*" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export HOME="$work/home"
mkdir -p "$HOME" "$work/cwd"
cd "$work/cwd"
export PATH=/usr/local/bin:/usr/bin:/bin
unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME PIP_INDEX_URL PIP_REQUIRE_VIRTUALENV

command -v curl >/dev/null || fail "curl is required on the machine"
command -v git >/dev/null || fail "git is required on the machine"

auth=()
[ -z "${GH_TOKEN:-}" ] || auth=(-H "Authorization: Bearer $GH_TOKEN")

echo "== latest release of $repo"
code=$(curl -sS -o "$work/latest.json" -w '%{http_code}' ${auth[@]+"${auth[@]}"} \
  -H 'Accept: application/vnd.github+json' "https://api.github.com/repos/$repo/releases/latest") \
  || fail "could not reach the GitHub API"
case "$code" in
  200) ;;
  404) fail "$repo has no published release yet; there is nothing to install" ;;
  403 | 429) fail "GitHub API rate limit (HTTP $code); set GH_TOKEN and retry" ;;
  *) fail "GitHub API answered HTTP $code" ;;
esac
tag=$(sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' "$work/latest.json" | head -n 1)
[ -n "$tag" ] || fail "the latest release has no tag_name"
echo "latest: $tag"

echo "== virtualenv"
# The README asks for Python 3.11 or later. Use the machine's own python3 when it can make a virtualenv; a bare machine has none, so
# fall back to uv, which fetches a suitable Python itself (the route the README's `uv tool install` takes too).
pip_install() { "$work/venv/bin/pip" install --quiet "$@"; }
if command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' && python3 -m venv "$work/venv" 2>/dev/null; then
  echo "python: $(python3 --version)"
else
  rm -rf "$work/venv"
  echo "no usable python3 (3.11 or later with venv); bootstrapping uv"
  curl -fsSL https://astral.sh/uv/install.sh -o "$work/uv-install.sh" || fail "could not download the uv installer"
  UV_NO_MODIFY_PATH=1 UV_INSTALL_DIR="$HOME/.local/bin" sh "$work/uv-install.sh" >/dev/null || fail "the uv installer failed"
  export PATH="$HOME/.local/bin:$PATH"
  uv venv --quiet --seed "$work/venv" || fail "uv could not create a virtualenv"
fi

wheel_url=$(sed -n 's/.*"browser_download_url": *"\([^"]*\.whl\)".*/\1/p' "$work/latest.json" | head -n 1)
if [ -n "$wheel_url" ]; then
  echo "== install the release wheel"
  wheel_name=${wheel_url##*/}
  mkdir "$work/dl"
  curl -fsSL "$wheel_url" -o "$work/dl/$wheel_name" || fail "could not download $wheel_name"
  curl -fsSL "https://github.com/$repo/releases/download/$tag/SHA256SUMS" -o "$work/dl/SHA256SUMS" \
    || fail "release $tag has a wheel but no SHA256SUMS"
  (cd "$work/dl" && grep -F "$wheel_name" SHA256SUMS | sha256sum -c -) || fail "checksum of $wheel_name does not match SHA256SUMS"
  pip_install "$work/dl/$wheel_name" || fail "pip could not install $wheel_name"
else
  echo "== install the source archive of $tag (the release has no wheel)"
  pip_install "https://github.com/$repo/archive/refs/tags/$tag.tar.gz" || fail "pip could not install the archive of $tag"
fi
export PATH="$work/venv/bin:$PATH"
command -v "$binary" >/dev/null || fail "$binary is not on PATH after install"

echo "== version"
version=$("$binary" --version)
echo "$version"
[ "$version" = "$binary ${tag#v}" ] || fail "installed '$version' does not match the release $tag"

echo "== first run: a staged file with two mistakes fails, the fixed file passes"
git init -q -b main sample
cd sample
git config user.email outsider@example.com
git config user.name outsider
cat > sample.py <<'PY'
import pytest

@pytest.mark.skip
def test_add():
    assert 1 + 1 == 2

def load(path):
    try:
        return open(path).read()
    except Exception:
        pass
PY
git add sample.py
rc=0
"$binary" check --staged || rc=$?
[ "$rc" -eq 1 ] || fail "the bad file should exit 1, got $rc"
cat > sample.py <<'PY'
def test_add():
    assert 1 + 1 == 2

def load(path):
    with open(path) as f:
        return f.read()
PY
git add sample.py
"$binary" check --staged || fail "the fixed file should pass"

echo "== doctor"
"$binary" doctor || fail "agent-checks doctor reported a failing check"
echo "outsider: OK"
