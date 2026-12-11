#!/usr/bin/env python3
"""Validate and synchronize the single authoritative initialization source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

REPOSITORY = 'Llkwvv/FDE-SKILLS'
URL = 'https://github.com/' + REPOSITORY + '.git'
EXCLUDED = {'.git', '.venv', 'node_modules', '__pycache__'}


def run(*args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=45, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
    if result.returncode:
        raise ValueError('命令失败（网络、认证或 Git 状态异常）：' + ' '.join(args[:3]))
    return result.stdout.strip()


def inventory(root):
    result = {}
    for current, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED)
        for name in dirs + sorted(files):
            p = Path(current) / name
            if name in EXCLUDED or (name.startswith('.env') and name != '.env.example'):
                continue
            if p.is_symlink() or not (p.is_file() or p.is_dir()):
                raise ValueError('Skills 含链接或特殊文件：' + str(p))
            if p.is_file():
                if name in {'credentials.json'} or p.suffix.lower() in {'.pem', '.key', '.p12', '.pfx'}:
                    raise ValueError('Skills 含敏感文件名：' + str(p))
                result[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def prepare(source, local=False, dry=False):
    root = Path(source).expanduser().resolve(strict=True)
    def git(*args):
        return run('git', '-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential', '-C', str(root), *args)
    if git('rev-parse', '--show-toplevel') != str(root) or git('rev-parse', '--is-bare-repository') != 'false':
        raise ValueError('Skills 必须为指定目录下的普通 Git 开发仓库')
    origin = git('config', '--get', 'remote.origin.url')
    dirty = bool(git('status', '--porcelain', '--untracked-files=all'))
    head = git('rev-parse', 'HEAD')
    branch = git('symbolic-ref', '--short', 'HEAD')
    if not local:
        if origin.lower() not in {URL.lower(), URL[:-4].lower(), 'git@github.com:llkwvv/fde-skills.git', 'ssh://git@github.com/llkwvv/fde-skills.git'}:
            raise ValueError('Skills origin 必须指向 ' + URL)
        if dirty:
            raise ValueError('Skills 存在未提交修改；请自行处理或使用 --local-skills')
        run('gh', 'auth', 'status', '--hostname', 'github.com')
        default = run('gh', 'api', '--hostname', 'github.com', 'repos/' + REPOSITORY, '--jq', '.default_branch')
        if not default or default == 'null':
            raise ValueError('无法确定 Skills 远程默认分支')
        git('check-ref-format', '--branch', default)
        if branch != default:
            raise ValueError('正式模式必须检出远程默认分支：' + default)
        remote = git('ls-remote', '--exit-code', 'origin', 'refs/heads/' + default).split()[0]
        if dry:
            if head != remote:
                raise ValueError('dry-run：远程版本与本地不同；未修改本地仓库，请先正常同步后重试')
        else:
            git('fetch', '--no-tags', 'origin', 'refs/heads/' + default)
            fetched = git('rev-parse', 'FETCH_HEAD')
            if fetched != remote:
                raise ValueError('Skills 远程版本在检查期间变化，请重试')
            if subprocess.run(['git', '-C', str(root), 'merge-base', '--is-ancestor', head, fetched], capture_output=True).returncode:
                raise ValueError('Skills 存在未推送 commit、分支分叉或浅历史不足；拒绝覆盖')
            git('merge', '--ff-only', fetched)
            head = git('rev-parse', 'HEAD')
            if head != remote or git('status', '--porcelain', '--untracked-files=all'):
                raise ValueError('Skills 同步后状态不一致')
        branch = default
    skills = root / 'skills'
    if not skills.is_dir() or skills.is_symlink():
        raise ValueError('仓库缺少唯一分发目录 skills/')
    files = inventory(skills)
    for name in ('build-fde-project', 'product-prd', 'product-spec', 'feature-spec-planning', 'project-evals'):
        if name + '/SKILL.md' not in files:
            raise ValueError('缺少 Skill：' + name)
    for child in skills.iterdir():
        if child.is_dir() and child.name not in EXCLUDED and not (child / 'SKILL.md').is_file():
            raise ValueError('Skill 缺少 SKILL.md：' + str(child))
    for rel in ('build-fde-project/assets/README.template.md', 'build-fde-project/assets/AGENTS.template.md', 'build-fde-project/assets/architecture.template.md', 'product-prd/assets/PRD.template.md', 'product-spec/assets/product-spec.template.md', 'feature-spec-planning/assets/feature-map.template.md'):
        if rel not in files:
            raise ValueError('缺少模板：' + rel)
        (skills / rel).read_text(encoding='utf-8')
    return {'repository': origin, 'branch': branch, 'commit': head, 'mode': 'local-development' if local else 'official', 'dirty': dirty, 'source': str(root), 'skills': str(skills), 'files': files}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source')
    p.add_argument('--local-skills', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    try:
        print(json.dumps(prepare(args.source, args.local_skills, args.dry_run), ensure_ascii=False))
    except (ValueError, OSError, IndexError, subprocess.TimeoutExpired) as exc:
        sys.exit('错误：' + str(exc))


if __name__ == '__main__':
    main()
