#!/bin/sh
# Builds the Gemini CLI extension in a new directory: gemini-extension.sh <directory>
# The release workflow makes an archive of the directory, and the agent tests install it.
# The repository root cannot be the extension. Gemini CLI reads the hooks of an extension
# from hooks/hooks.json, and Claude Code also loads that file from the root of its plugin.
set -eu
tree=$(cd "$(dirname "$0")/.." && pwd)
out=${1:?usage: gemini-extension.sh <directory>}
mkdir "$out"
cp -R "$tree/LICENSE" "$tree/skills" "$tree/.gemini-extension/." "$out"
# The files that the hooks run and read.
mkdir -p "$out/src/hooks" "$out/evals" "$out/tools/ste-dictionary"
cp "$tree/src/hooks/cyber-simple-english-activate.js" "$tree/src/hooks/lint_hook.py" "$tree/src/hooks/package.json" "$out/src/hooks"
cp "$tree/evals/ste_lint.py" "$tree/evals/slop.tsv" "$out/evals"
cp "$tree/tools/ste-dictionary/ste_dict_lint.py" "$out/tools/ste-dictionary"
