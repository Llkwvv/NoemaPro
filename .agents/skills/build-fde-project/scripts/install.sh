#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd -P)
# Resolve the central repository, not a distributed business-project snapshot.
[[ -d "$repo/.git" && -d "$repo/skills" ]] || { echo '请从中央 Git 仓库运行安装脚本' >&2; exit 1; }
mkdir -p "$HOME/.local/bin"
target="$HOME/.local/bin/fde-project"
[[ ! -e "$target" || -L "$target" ]] || { echo '入口为普通文件，拒绝覆盖' >&2; exit 1; }
ln -sfn "$repo/skills/build-fde-project/scripts/fde-project.sh" "$target"
printf '已安装：%s\n' "$target"
