#!/usr/bin/env bash
# Ubuntu 24.04 — create/reset an FDE workspace, safely synchronize GitHub.
set -Eeuo pipefail
export GH_HOST=github.com
export PYTHONDONTWRITEBYTECODE=1
export GIT_OPTIONAL_LOCKS=0
export GIT_TERMINAL_PROMPT=0
umask 077
SKILLS_SOURCE=${FDE_SKILLS_SOURCE:-"$HOME/usr_local_project/fde-skills"}
DEFAULT_BRANCH=main
COMMIT_MSG='Initial commit'
die() { printf '错误：%s\n' "$*" >&2; exit 1; }
usage() { cat <<'EOF'
用法：fde-project [WORKSPACE] [--public-name NAME] [--summary TEXT] [--repo OWNER/REPO] [--local-skills] [--dry-run]
默认使用当前目录；也接受 --workspace PATH。
--local-skills 使用本地开发版本，不访问或同步远程 Skills。
--local-only PROJECT 仅补齐本地开发骨架，保留已有文件。
工作区必须为 PascalCase + Pro（如 RoamPro），内层项目自动为 Roam。
本地非空则确认、归档、重置；不存在或为空则新建；远程存在则确认后覆盖默认分支。
--dry-run 仅读取并展示计划，不创建文件、不修改远程。
环境变量：FDE_SKILLS_SOURCE（默认 ~/usr_local_project/fde-skills）；模板固定从同一仓库 skills/ 获取。
EOF
}
WORKSPACE='' PUBLIC_NAME='' SUMMARY='' REPO='' DRY_RUN=false LOCAL_SKILLS=false LOCAL_ONLY=false
while (($#)); do
    case "$1" in
        --help|-h) usage; exit 0;;
        --local-only) LOCAL_ONLY=true; shift;;
        --local-skills) LOCAL_SKILLS=true; shift;;
        --dry-run) DRY_RUN=true; shift;;
        --workspace|--public-name|--summary|--repo)
            (($# >= 2)) || die "参数缺值：$1"
            case "$1" in
                --workspace) [[ -z "$WORKSPACE" ]] || die '重复指定工作区'; WORKSPACE=$2;;
                --public-name) PUBLIC_NAME=$2;; --summary) SUMMARY=$2;; --repo) REPO=$2;;
            esac; shift 2;;
        -*) die "未知参数：$1";;
        *) [[ -z "$WORKSPACE" ]] || die '只能指定一个工作区'; WORKSPACE=$1; shift;;
    esac
done
if [[ "$LOCAL_ONLY" == true ]]; then
    [[ -z "$REPO" && -n "$PUBLIC_NAME" && -n "$SUMMARY" ]] || die '--local-only 需要产品名和定位且不支持 --repo'
    SCRIPT_DIR=$(dirname -- "$(realpath -e -- "${BASH_SOURCE[0]}")")
    SOURCE_ARGS=("$SKILLS_SOURCE")
    [[ "$LOCAL_SKILLS" == false ]] || SOURCE_ARGS+=(--local-skills)
    [[ "$DRY_RUN" == false ]] || SOURCE_ARGS+=(--dry-run)
    SOURCE_METADATA=$(python3 "$SCRIPT_DIR/skills_source.py" "${SOURCE_ARGS[@]}")
    ASSETS="$SKILLS_SOURCE/skills/build-fde-project/assets"
    [[ -z ${FDE_PROJECT_ASSETS:-} || $(realpath -e -- "$FDE_PROJECT_ASSETS") == "$ASSETS" ]] || die '禁止混用模板来源'
    INIT_ARGS=("${WORKSPACE:-$(pwd -P)}" --public-name "$PUBLIC_NAME" --summary "$SUMMARY")
    [[ "$DRY_RUN" == false ]] || INIT_ARGS+=(--dry-run)
    printf 'Skills source: %s\n' "$SOURCE_METADATA" >&2
    python3 "$SKILLS_SOURCE/skills/build-fde-project/scripts/init_project.py" "${INIT_ARGS[@]}"
    exit 0
fi
for cmd in git gh rsync tar gzip python3 mktemp realpath find flock awk grep; do command -v "$cmd" >/dev/null || die "缺少命令：$cmd"; done
for var in GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_NAMESPACE GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS; do
    [[ ! -v $var ]] || die "请先取消环境变量 $var"
done
WORKSPACE=${WORKSPACE:-$(pwd -P)}
ROOT=$(realpath -ms -- "$WORKSPACE")
[[ $(realpath -m -- "$WORKSPACE") == "$ROOT" ]] || die '工作区路径不能经过符号链接'
PARENT=$(dirname -- "$ROOT"); BASE=$(basename -- "$ROOT"); HOME_REAL=$(realpath -e -- "$HOME")
[[ "$ROOT" != "$HOME_REAL" && "$ROOT/" == "$HOME_REAL/"* && "$BASE" =~ ^[A-Z][A-Za-z0-9]*Pro$ ]] || die '工作区必须位于 HOME 下，名称为 PascalCase + Pro（例如 RoamPro）'
PROJECT_NAME=${BASE%Pro}
[[ "$PROJECT_NAME" != Raw ]] || die '内层项目名不能为 Raw'
[[ -d "$PARENT" ]] || die '工作区父目录必须已存在'
[[ ! -e "$ROOT" || -d "$ROOT" ]] || die '工作区路径不是目录'
PUBLIC_NAME=${PUBLIC_NAME:-'待确认（正式对外产品名）'}
SUMMARY=${SUMMARY:-'待确认（一句话产品定位）'}
[[ "$PUBLIC_NAME" =~ [^[:space:]] && "$SUMMARY" =~ [^[:space:]] ]] || die '产品名和定位不能仅为空白'
[[ "$PUBLIC_NAME" != *$'\n'* && "$PUBLIC_NAME" != *$'\r'* && "$SUMMARY" != *$'\n'* && "$SUMMARY" != *$'\r'* ]] || die '产品名和定位必须为单行文本'
[[ -d "$SKILLS_SOURCE" ]] || die "Skills 源目录不存在：$SKILLS_SOURCE"
SKILLS_SOURCE=$(realpath -e -- "$SKILLS_SOURCE")
[[ "$SKILLS_SOURCE/" != "$ROOT/"* && "$ROOT/" != "$SKILLS_SOURCE/"* ]] || die '工作区与 Skills 源不能互相包含'
SCRIPT_DIR=$(dirname -- "$(realpath -e -- "${BASH_SOURCE[0]}")")
[[ "$SCRIPT_DIR/" != "$ROOT/"* ]] || die '请将管理脚本放在工作区之外再运行'
# Synchronize and validate before locks, archives, remote writes or workspace mutation.
SOURCE_ARGS=("$SKILLS_SOURCE")
[[ "$LOCAL_SKILLS" == false ]] || SOURCE_ARGS+=(--local-skills)
[[ "$DRY_RUN" == false ]] || SOURCE_ARGS+=(--dry-run)
SOURCE_METADATA=$(python3 "$SCRIPT_DIR/skills_source.py" "${SOURCE_ARGS[@]}")
SKILLS_REPO=$SKILLS_SOURCE
SKILLS_SOURCE="$SKILLS_REPO/skills"
ASSETS="$SKILLS_SOURCE/build-fde-project/assets"
[[ -z ${FDE_PROJECT_ASSETS:-} || $(realpath -e -- "$FDE_PROJECT_ASSETS") == "$ASSETS" ]] || die 'FDE_PROJECT_ASSETS 不得混用其他来源模板'
printf 'Skills mode: %s\n' "$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["mode"],d["commit"],"dirty="+str(d["dirty"]))' <<< "$SOURCE_METADATA")"
# Only one writer per workspace. Do not unlink the lock inode (waiters could hold it).
if [[ "$DRY_RUN" == false ]]; then
    LOCK="$PARENT/.${BASE}.fde.lock"
    [[ ! -L "$LOCK" && ( ! -e "$LOCK" || -f "$LOCK" ) ]] || die '锁文件路径异常'
    exec 9>>"$LOCK"
    flock -n 9 || die '该工作区已有初始化/重置任务'
fi
# Reject nested workspaces, inner development roots, and mount/socket hazards.
if git -C "$PARENT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then die '工作区不得位于其他 Git 仓库内'; fi
ancestor=$PARENT
while [[ "$ancestor/" == "$HOME_REAL/"* ]]; do
    if [[ -d "$ancestor/Raw" && -d "$ancestor/.agents/skills" ]]; then die "不得嵌套在已有 FDE 工作区内：$ancestor"; fi
    [[ "$ancestor" != "$HOME_REAL" ]] || break
    ancestor=$(dirname -- "$ancestor")
done
check_local() {
    [[ ! -L "$ROOT" && $(realpath -m -- "$ROOT") == "$ROOT" && ( ! -e "$ROOT" || -d "$ROOT" ) ]] || die '工作区路径已变化'
    if [[ -d "$ROOT" ]]; then
        [[ ! ( -f "$ROOT/docs/PRD.md" && ( -d "$ROOT/frontend" || -d "$ROOT/backend" ) ) ]] || die '目标是开发项目根目录，不是外层工作区'
        python3 - "$ROOT" <<'PY' || die '工作区包含挂载点，或无法验证挂载边界'
import re, sys
root = sys.argv[1]
with open('/proc/self/mountinfo') as f:
    for line in f:
        path = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), line.split()[4])
        if path == root or path.startswith(root + '/'):
            print('挂载点：' + path, file=sys.stderr)
            sys.exit(1)
PY
        [[ -z $(find "$ROOT" -type s -print -quit) ]] || die '工作区包含 Unix socket，请先停止服务'
    fi
}
check_local
MODE=create
if [[ -d "$ROOT" && -n $(find "$ROOT" -mindepth 1 -maxdepth 1 -print -quit) ]]; then MODE=reset; fi
ROOT_EXISTED=false; [[ ! -d "$ROOT" ]] || ROOT_EXISTED=true
OLD_REMOTE=''
if [[ -e "$ROOT/.git" || -L "$ROOT/.git" ]]; then
    [[ -d "$ROOT/.git" && ! -L "$ROOT/.git" ]] || die '不支持 linked worktree 或 .git 符号链接'
    [[ $(git -C "$ROOT" rev-parse --show-toplevel) == "$ROOT" ]] || die 'Git 根目录不匹配'
    [[ $(git -C "$ROOT" worktree list --porcelain | grep -c '^worktree ') == 1 ]] || die '仓库存在关联 worktree'
    OLD_REMOTE=$(git -C "$ROOT" config --get remote.origin.url 2>/dev/null || true)
    GIT_NAME=$(git -C "$ROOT" config user.name || true); GIT_EMAIL=$(git -C "$ROOT" config user.email || true)
else
    GIT_NAME=$(git config --global user.name || true); GIT_EMAIL=$(git config --global user.email || true)
fi
[[ -n "$GIT_NAME" && -n "$GIT_EMAIL" ]] || die '请先配置 Git user.name 和 user.email'
gh auth status --hostname github.com >/dev/null 2>&1 || die '请先执行 gh auth login'
GITHUB_USER=$(gh api --hostname github.com user --jq '.login')
if [[ -z "$REPO" ]]; then
    if [[ "$OLD_REMOTE" =~ ^https://github\.com/(.+)$ || "$OLD_REMOTE" =~ ^git@github\.com:(.+)$ || "$OLD_REMOTE" =~ ^ssh://git@github\.com/(.+)$ ]]; then REPO=${BASH_REMATCH[1]%.git}
    elif [[ -n "$OLD_REMOTE" ]]; then die '旧 origin 非标准 GitHub URL，请显式指定 --repo'
    else REPO="$GITHUB_USER/$BASE"; fi
fi
[[ "$REPO" == */* ]] || REPO="$GITHUB_USER/$REPO"
[[ "$REPO" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$ && "${REPO#*/}" == "$BASE" ]] || die "GitHub 仓库名必须与工作区名称一致：$BASE"
REMOTE_URL="https://github.com/$REPO.git"
# Use gh's credential helper per command; do not change global Git configuration.
remote_git() { git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"; }
REMOTE_SHA=''
if API_RESULT=$(gh api --hostname github.com --include "repos/$REPO" 2>&1); then
    EXISTS=true
    BRANCH=$(gh api --hostname github.com "repos/$REPO" --jq '.default_branch')
    REFS=$(remote_git ls-remote --heads "$REMOTE_URL" "refs/heads/$BRANCH")
    REMOTE_SHA=$(awk 'NR==1 {print $1}' <<< "$REFS")
    ACTION='覆盖远程默认分支（其他分支、标签和设置保留）'
else
    HTTP_CODE=$(awk '/^HTTP\// {print $2; exit}' <<< "$API_RESULT")
    [[ "$HTTP_CODE" == 404 || "$API_RESULT" == *'(HTTP 404)'* ]] || die '远程检测失败（请核对网络和权限）'
    EXISTS=false; BRANCH=$DEFAULT_BRANCH; ACTION='创建私有仓库（404 也可能表示无访问权限）'
fi
[[ -n "$BRANCH" && "$BRANCH" != null ]] || die '无法确定远程默认分支'
git check-ref-format --branch "$BRANCH" >/dev/null
STAMP=$(date +%Y%m%d-%H%M%S)
ARCHIVE_PATH=''; BUNDLE_PATH=''
if [[ "$MODE" == reset ]]; then ARCHIVE_PATH="$PARENT/$BASE-archive-$STAMP.tar.gz"; fi
if [[ -n "$REMOTE_SHA" ]]; then BUNDLE_PATH="$PARENT/$BASE-remote-$STAMP.bundle"; fi
for dest in "$ARCHIVE_PATH" "$BUNDLE_PATH"; do [[ -z "$dest" || ( ! -e "$dest" && ! -L "$dest" ) ]] || die "备份路径已存在：$dest"; done
printf '\n模式：%s\n工作区：%s\n开发项目：%s/%s\nRaw：%s/Raw\nSkills：%s\n产品名：%s\n定位：%s\n本地归档：%s\n远程备份：%s\nGitHub：%s\n分支：%s\n远程操作：%s\n' "$MODE" "$ROOT" "$ROOT" "$PROJECT_NAME" "$ROOT" "$SKILLS_SOURCE" "$PUBLIC_NAME" "$SUMMARY" "${ARCHIVE_PATH:-无需归档}" "${BUNDLE_PATH:-无需备份}" "$REPO" "$BRANCH" "$ACTION"
if [[ "$DRY_RUN" == true ]]; then echo 'Dry-run：未创建文件或修改远程。'; exit 0; fi
if [[ "$MODE" == reset || "$EXISTS" == true ]]; then
    printf '警告：本地重置会移除旧源码、Raw、隐藏文件和 Git 历史；远程已有默认分支可能被覆盖。请先停止写入程序。\n'
    read -r -p "请输入 RESET $REPO 确认：" CONFIRM || die '未取得确认'
    [[ "$CONFIRM" == "RESET $REPO" ]] || { echo '已取消'; exit 0; }
fi
WORK=$(mktemp -d -- "$PARENT/.${BASE}-fde.XXXXXXXX")
PHASE=prepare; REMOTE_CREATED=false
rollback_local() {
    # During old-moving, root still contains old entries; during new-moving, root contains only new entries.
    if [[ "$PHASE" == new-moving ]]; then
        mkdir -p "$WORK/failed-new" || return 1
        find "$ROOT" -mindepth 1 -maxdepth 1 -exec mv -t "$WORK/failed-new" -- {} + || return 1
    fi
    find "$WORK/old" -mindepth 1 -maxdepth 1 -exec mv -t "$ROOT" -- {} + || return 1
    if [[ "$ROOT_EXISTED" == false ]]; then rmdir -- "$ROOT" || return 1; fi
}
cleanup() {
    local status=$?; trap - EXIT; trap '' INT TERM
    if [[ "$PHASE" == old-moving || "$PHASE" == new-moving ]]; then
        if rollback_local; then printf '本地替换失败，已恢复原工作区。\n' >&2; PHASE=prepare
        else printf '自动恢复失败，请保留归档和临时目录。\n' >&2; fi
    fi
    if [[ "$PHASE" == prepare || "$PHASE" == done ]]; then
        rm -rf --one-file-system -- "$WORK" || printf '请检查临时目录：%s\n' "$WORK" >&2
    else
        printf '操作未完成，保留临时目录：%s\n旧文件暂存：%s/old\n请核实本地与远程状态，不要直接重试。\n' "$WORK" "$WORK" >&2
    fi
    if [[ "$status" != 0 ]]; then
        printf '本地归档：%s\n远程备份：%s\n' "${ARCHIVE_PATH:-无}" "${BUNDLE_PATH:-无}" >&2
        if [[ "$REMOTE_CREATED" == true ]]; then printf '本轮已创建远程仓库 %s；未自动删除。\n' "$REPO" >&2; fi
    fi
    exit "$status"
}
trap cleanup EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
STAGE="$WORK/new"; mkdir -p "$STAGE/.agents/skills" "$WORK/old"
# Copy trusted Skills, excluding nested VCS, common credentials and runtime caches.
rsync -a --exclude='.git' --include='.env.example' --exclude='.env' --exclude='.env.*' --exclude='.venv' --exclude='node_modules' --exclude='__pycache__' "$SKILLS_SOURCE/" "$STAGE/.agents/skills/"
printf '%s\n' "$SOURCE_METADATA" > "$STAGE/.agents/skills-source.json"
python3 - "$STAGE/.agents/skills" "$SOURCE_METADATA" "$SCRIPT_DIR" <<'PY_VERIFY'
import json, sys
sys.path.insert(0, sys.argv[3])
from skills_source import inventory
if inventory(__import__('pathlib').Path(sys.argv[1])) != json.loads(sys.argv[2])['files']:
    raise SystemExit('Skills 复制期间发生变化，拒绝初始化')
PY_VERIFY
ASSETS="$STAGE/.agents/skills/build-fde-project/assets"
# Do not accept links or special files in the new repository.
[[ -z $(find "$STAGE" ! -type d ! -type f -print -quit) ]] || die 'Skills 包含符号链接或特殊文件，请先清理源目录'
# Constructor is embedded and independent of the build-fde-project SKILL.md / init_project.py.
python3 - "$STAGE" "$ASSETS" "$PROJECT_NAME" "$PUBLIC_NAME" "$SUMMARY" <<'PY'
import sys, re
from pathlib import Path
from datetime import date
stage, assets = map(Path, sys.argv[1:3])
name, public, summary = sys.argv[3:]
project = stage / name
skills = stage / '.agents/skills'
for rel in ('business-agreements', 'communication-records', 'customer-requirements'):
    p = stage / 'Raw/confirmed-requirements' / rel
    p.mkdir(parents=True)
    (p / '.gitkeep').touch()
for rel in ('frontend', 'backend', 'docs/specs', 'docs/architecture', 'docs/verification'):
    p = project / rel
    p.mkdir(parents=True)
    if rel in ('frontend', 'backend', 'docs/verification'):
        (p / '.gitkeep').touch()
templates = {
    'README.md': assets / 'README.template.md',
    'AGENTS.md': assets / 'AGENTS.template.md',
    'docs/architecture/architecture.md': assets / 'architecture.template.md',
    'docs/PRD.md': skills / 'product-prd/assets/PRD.template.md',
    'docs/specs/product-spec.md': skills / 'product-spec/assets/product-spec.template.md',
    'docs/specs/feature-map.md': skills / 'feature-spec-planning/assets/feature-map.template.md',
}
values = {'PROJECT_DIR_NAME': name, 'PUBLIC_NAME': public, 'SUMMARY': summary, 'DATE': date.today().isoformat()}
for rel, src in templates.items():
    content = re.sub(r'\{\{(PROJECT_DIR_NAME|PUBLIC_NAME|SUMMARY|DATE)\}\}', lambda m: values[m[1]], src.read_text(encoding='utf-8'))
    (project / rel).write_text(content, encoding='utf-8')
(project / 'CLAUDE.md').write_text('@AGENTS.md\n', encoding='utf-8')
PY
cat > "$STAGE/.gitignore" <<'IGNORE'
# Customer source material stays local; keep empty directory skeleton.
/Raw/**
!/Raw/**/
!/Raw/confirmed-requirements/business-agreements/.gitkeep
!/Raw/confirmed-requirements/communication-records/.gitkeep
!/Raw/confirmed-requirements/customer-requirements/.gitkeep
.env
.env.*
!.env.example
*.pem
*.key
*.p12
*.pfx
credentials.json
node_modules/
.venv/
__pycache__/
*.tar.gz
*.bundle
IGNORE
verify_layout() {
    local root=$1 d f n
    for d in Raw .agents .agents/skills "$PROJECT_NAME" "$PROJECT_NAME/frontend" "$PROJECT_NAME/backend" "$PROJECT_NAME/docs/specs" "$PROJECT_NAME/docs/architecture" "$PROJECT_NAME/docs/verification"; do
        [[ -d "$root/$d" && $(realpath -e -- "$root/$d") == "$root/$d" ]] || die "目录结构错误：$root/$d"
    done
    for n in business-agreements communication-records customer-requirements; do
        [[ -f "$root/Raw/confirmed-requirements/$n/.gitkeep" ]] || die "Raw 目录缺失：$n"
    done
    for f in README.md AGENTS.md CLAUDE.md docs/PRD.md docs/specs/product-spec.md docs/specs/feature-map.md docs/architecture/architecture.md; do
        [[ -f "$root/$PROJECT_NAME/$f" && ! -L "$root/$PROJECT_NAME/$f" ]] || die "缺少文件：$f"
    done
    for d in Raw .agents "$PROJECT_NAME" .git; do
        [[ ! -e "$root/$PROJECT_NAME/$d" && ! -L "$root/$PROJECT_NAME/$d" ]] || die "开发项目中存在错误嵌套：$d"
    done
    python3 - "$root" "$PROJECT_NAME" <<'PY'
import sys
from pathlib import Path
root = Path(sys.argv[1]); name = sys.argv[2]
allowed = {'Raw', '.agents', '.gitignore', '.git', name}
actual = {p.name for p in root.iterdir()}
if not actual <= allowed or not {'Raw', '.agents', '.gitignore', name} <= actual:
    raise SystemExit('工作区顶层结构错误：' + str(sorted(actual)))
PY
}
verify_layout "$STAGE"
git -C "$STAGE" init -b "$BRANCH"
git -C "$STAGE" config user.name "$GIT_NAME"; git -C "$STAGE" config user.email "$GIT_EMAIL"
git -C "$STAGE" add -A
for n in business-agreements communication-records customer-requirements; do
    git -C "$STAGE" ls-files --error-unmatch "Raw/confirmed-requirements/$n/.gitkeep" >/dev/null
done
while IFS= read -r -d '' skill; do
    git -C "$STAGE" ls-files --error-unmatch "${skill#"$STAGE/"}" >/dev/null || die "Skill 被忽略：$skill"
done < <(find "$STAGE/.agents/skills" -name SKILL.md -type f -print0)
for f in README.md AGENTS.md CLAUDE.md docs/PRD.md docs/specs/product-spec.md docs/specs/feature-map.md docs/architecture/architecture.md frontend/.gitkeep backend/.gitkeep docs/verification/.gitkeep; do
    git -C "$STAGE" ls-files --error-unmatch "$PROJECT_NAME/$f" >/dev/null || die "项目文件被忽略：$f"
done
# Raw may contain only the three empty placeholders in the initial commit.
[[ $(git -C "$STAGE" ls-files Raw | wc -l) == 3 ]] || die 'Raw 存在非预期的 Git 跟踪文件'
git -C "$STAGE" commit -m "$COMMIT_MSG"
git -C "$STAGE" remote add origin "$REMOTE_URL"
# Archive remote history independently of local history; bundle is self-contained.
if [[ -n "$REMOTE_SHA" ]]; then
    BACKUP_REPO="$WORK/remote-backup.git"; git init --bare "$BACKUP_REPO" >/dev/null
    remote_git -C "$BACKUP_REPO" fetch --no-tags "$REMOTE_URL" "refs/heads/$BRANCH:refs/heads/$BRANCH"
    [[ $(git -C "$BACKUP_REPO" rev-parse "refs/heads/$BRANCH") == "$REMOTE_SHA" ]] || die '远程分支在检测后已变化，请重新检查'
    git -C "$BACKUP_REPO" bundle create "$WORK/remote.bundle" "refs/heads/$BRANCH"
    git -C "$BACKUP_REPO" bundle verify "$WORK/remote.bundle"
    git init --bare "$WORK/bundle-check.git" >/dev/null
    git -C "$WORK/bundle-check.git" fetch "$WORK/remote.bundle" "refs/heads/$BRANCH:refs/heads/$BRANCH"
    [[ $(git -C "$WORK/bundle-check.git" rev-parse "refs/heads/$BRANCH") == "$REMOTE_SHA" ]] || die '远程备份恢复验证失败'
    chmod 600 "$WORK/remote.bundle"; ln -T -- "$WORK/remote.bundle" "$BUNDLE_PATH"
    printf '远程历史备份已验证：%s\n' "$BUNDLE_PATH"
fi
check_local
if [[ "$MODE" == reset ]]; then
    tar --acls --xattrs -czf "$WORK/archive.tar.gz" -C "$PARENT" -- "$BASE"
    gzip -t "$WORK/archive.tar.gz"; tar -tzf "$WORK/archive.tar.gz" >/dev/null
    tar --acls --xattrs -dzf "$WORK/archive.tar.gz" -C "$PARENT"
    chmod 600 "$WORK/archive.tar.gz"; ln -T -- "$WORK/archive.tar.gz" "$ARCHIVE_PATH"
    printf '本地归档已验证：%s\n' "$ARCHIVE_PATH"
else
    [[ ! -d "$ROOT" || -z $(find "$ROOT" -mindepth 1 -maxdepth 1 -print -quit) ]] || die '工作区出现新内容，拒绝覆盖'
fi
# 404 may be inaccessible rather than nonexistent. Create before replacing local contents.
if [[ "$EXISTS" == false ]]; then gh repo create "$REPO" --private; REMOTE_CREATED=true; fi
check_local
if [[ "$MODE" == reset ]]; then
    tar --acls --xattrs -dzf "$ARCHIVE_PATH" -C "$PARENT" || die '归档后工作区发生变化，请停止写入程序'
else
    [[ ! -d "$ROOT" || -z $(find "$ROOT" -mindepth 1 -maxdepth 1 -print -quit) ]] || die '工作区出现新内容，拒绝覆盖'
fi
# Preserve existing workspace inode so the caller can remain cd'ed into it.
PHASE=old-moving
mkdir -p -- "$ROOT"
if [[ "$MODE" == reset ]]; then find "$ROOT" -mindepth 1 -maxdepth 1 -exec mv -t "$WORK/old" -- {} +; fi
PHASE=new-moving
find "$STAGE" -mindepth 1 -maxdepth 1 -exec mv -t "$ROOT" -- {} +
verify_layout "$ROOT"
[[ $(git -C "$ROOT" rev-parse --show-toplevel) == "$ROOT" ]] || die 'Git 根目录不匹配'
[[ -z $(git -C "$ROOT" status --porcelain) ]] || die '初始化后的 Git 工作区不干净'
PHASE=push
# An explicit expected SHA (or empty branch) protects concurrent remote changes.
remote_git -C "$ROOT" push -u --force-with-lease="refs/heads/$BRANCH:$REMOTE_SHA" origin "$BRANCH:refs/heads/$BRANCH"
LOCAL_SHA=$(git -C "$ROOT" rev-parse HEAD)
REFS=$(remote_git ls-remote --heads "$REMOTE_URL" "refs/heads/$BRANCH")
[[ $(awk 'NR==1 {print $1}' <<< "$REFS") == "$LOCAL_SHA" ]] || die '远程提交与本地不一致，请核实'
PHASE=done
printf '\n完成：%s\n工作区：%s\n开发项目：%s/%s\n本地归档：%s\n远程备份：%s\n远程：https://github.com/%s\n分支：%s\n提交：%s\n' "$MODE" "$ROOT" "$ROOT" "$PROJECT_NAME" "${ARCHIVE_PATH:-无}" "${BUNDLE_PATH:-无}" "$REPO" "$BRANCH" "$LOCAL_SHA"
git -C "$ROOT" status --short --branch

