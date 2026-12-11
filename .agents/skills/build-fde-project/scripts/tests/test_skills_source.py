import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('source', SCRIPT / 'skills_source.py')
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


class SourceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / 'repo'
        self.repo.mkdir()
        shutil.copytree(SCRIPT.parents[1], self.repo / 'skills')
        self.remote = self.base / 'remote.git'
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('add', '.');self.git('commit', '-m', 'fixture')
        subprocess.run(['git', 'clone', '--bare', str(self.repo), str(self.remote)], check=True, capture_output=True)
        self.git('remote', 'add', 'origin', source.URL)
        config = self.base / 'gitconfig'
        config.write_text(f'[url "{self.remote}"]\n insteadOf = {source.URL}\n')
        bin_dir = self.base / 'bin';bin_dir.mkdir()
        gh = bin_dir / 'gh';gh.write_text('#!/bin/sh\ncase "$1" in auth) exit 0;; api) echo main;; *) exit 99;; esac\n');gh.chmod(0o755)
        self.old = dict(os.environ)
        os.environ.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM='1', PATH=str(bin_dir)+':'+os.environ['PATH'])
        self.addCleanup(self.restore)

    def restore(self):
        os.environ.clear();os.environ.update(self.old)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], stderr=subprocess.DEVNULL).decode().strip()

    def test_official_equal_and_dry_no_writes(self):
        before = {str(p.relative_to(self.repo)):p.read_bytes() for p in self.repo.rglob('*') if p.is_file()}
        d = source.prepare(self.repo, dry=True)
        after = {str(p.relative_to(self.repo)):p.read_bytes() for p in self.repo.rglob('*') if p.is_file()}
        self.assertEqual(before, after);self.assertEqual(d['commit'], self.git('rev-parse', 'HEAD'))
        self.assertEqual(source.prepare(self.repo)['mode'], 'official')

    def test_dirty_official_rejected_local_accepted(self):
        (self.repo / 'skills/product-prd/SKILL.md').write_text('development')
        with self.assertRaisesRegex(ValueError, '未提交'):source.prepare(self.repo)
        d=source.prepare(self.repo,local=True);self.assertTrue(d['dirty']);self.assertEqual(d['mode'],'local-development')

    def test_ahead_preserved(self):
        (self.repo/'note').write_text('local');self.git('add','.');self.git('commit','-m','ahead')
        before=self.git('rev-parse','HEAD')
        with self.assertRaisesRegex(ValueError,'未推送'):source.prepare(self.repo)
        self.assertEqual(before,self.git('rev-parse','HEAD'))
        self.assertEqual(source.prepare(self.repo,local=True)['commit'],before)

    def advance_remote(self):
        other=self.base/'other';subprocess.run(['git','clone',str(self.remote),str(other)],check=True,capture_output=True)
        def g(*a):subprocess.run(['git','-C',str(other),*a],check=True,capture_output=True)
        g('config','user.name','Fixture');g('config','user.email','fixture@example.invalid')
        (other/'remote-note').write_text('remote');g('add','.');g('commit','-m','remote');g('push','origin','main')

    def test_fast_forward(self):
        self.advance_remote();before=self.git('rev-parse','HEAD')
        with self.assertRaisesRegex(ValueError,'dry-run'):source.prepare(self.repo,dry=True)
        self.assertEqual(before,self.git('rev-parse','HEAD'))
        self.assertNotEqual(before,source.prepare(self.repo)['commit'])

    def test_divergence_preserved(self):
        self.advance_remote();(self.repo/'local-note').write_text('local');self.git('add','.');self.git('commit','-m','local')
        before=self.git('rev-parse','HEAD')
        with self.assertRaisesRegex(ValueError,'分叉'):source.prepare(self.repo)
        self.assertEqual(before,self.git('rev-parse','HEAD'))

    def test_missing_template_and_symlink(self):
        target=self.repo/'skills/product-prd/assets/PRD.template.md';target.unlink()
        with self.assertRaisesRegex(ValueError,'缺少模板'):source.prepare(self.repo,local=True)
        target.symlink_to('/etc/hosts')
        with self.assertRaisesRegex(ValueError,'链接'):source.prepare(self.repo,local=True)

    def test_network_error_and_wrong_origin(self):
        (self.base/'bin/gh').write_text('#!/bin/sh\nexit 1\n')
        with self.assertRaisesRegex(ValueError,'命令失败'):source.prepare(self.repo)
        self.git('remote','set-url','origin','https://github.com/other/repo.git')
        with self.assertRaisesRegex(ValueError,'origin'):source.prepare(self.repo)

    def test_failure_preserves_existing_workspace(self):
        workspace=self.base/'ExistingPro';workspace.mkdir();(workspace/'owned').write_text('preserve')
        (self.repo/'uncommitted').write_text('dirty')
        env={**os.environ,'HOME':str(self.base),'FDE_SKILLS_SOURCE':str(self.repo)}
        result=subprocess.run(['bash',str(SCRIPT/'fde-project.sh'),str(workspace)],env=env,capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0);self.assertIn('未提交',result.stderr)
        self.assertEqual(list(workspace.iterdir()),[workspace/'owned']);self.assertEqual((workspace/'owned').read_text(),'preserve')

    def test_local_only_and_single_template_source(self):
        (self.repo/'skills/build-fde-project/assets/README.template.md').write_text('# Local {{PUBLIC_NAME}}\n')
        target=self.base/'Project'
        args=['bash',str(SCRIPT/'fde-project.sh'),'--local-skills','--local-only',str(target),'--public-name','Product','--summary','Purpose']
        env={**os.environ,'FDE_SKILLS_SOURCE':str(self.repo)}
        result=subprocess.run(args+['--dry-run'],env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertFalse(target.exists())
        result=subprocess.run(args,env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertEqual((target/'README.md').read_text(),'# Local Product\n')

    def test_full_workspace_dry_create_and_reset(self):
        workspace=self.base/'ExamplePro';remote=self.base/'project.git'
        subprocess.run(['git','init','--bare','-b','main',str(remote)],check=True,capture_output=True)
        config=self.base/'gitconfig'
        with config.open('a') as f:
            f.write(f'\n[user]\n name = Fixture\n email = fixture@example.invalid\n[url "{remote}"]\n insteadOf = https://github.com/fixture/ExamplePro.git\n')
        gh=self.base/'bin/gh'
        gh.write_text('''#!/usr/bin/env bash
case "$*" in
 "auth status --hostname github.com") exit 0;;
 "api --hostname github.com user --jq .login") echo fixture;;
 "api --hostname github.com --include repos/fixture/ExamplePro")
   if [[ -f "$FIXTURE_EXISTS" ]]; then echo 'HTTP/2.0 200'; else echo 'HTTP/2.0 404' >&2; exit 1; fi;;
 "api --hostname github.com repos/fixture/ExamplePro --jq .default_branch") echo main;;
 "repo create fixture/ExamplePro --private") touch "$FIXTURE_EXISTS";;
 *) echo "Unexpected gh call: $*" >&2; exit 99;;
esac
''')
        env={**os.environ,'HOME':str(self.base),'FDE_SKILLS_SOURCE':str(self.repo), 'FIXTURE_EXISTS':str(self.base/'exists')}
        args=['bash',str(SCRIPT/'fde-project.sh'),str(workspace),'--local-skills','--public-name','Product','--summary','Purpose']
        before=sorted(str(p.relative_to(self.base)) for p in self.base.rglob('*'))
        result=subprocess.run(args+['--dry-run'],env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(before, sorted(str(p.relative_to(self.base)) for p in self.base.rglob('*')))
        result=subprocess.run(args,env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        manifest=json.loads((workspace/'.agents/skills-source.json').read_text())
        self.assertEqual(manifest['commit'],self.git('rev-parse','HEAD'))
        self.assertEqual(manifest['mode'],'local-development')
        self.assertEqual(len(list((workspace/'Raw').rglob('.gitkeep'))),3)
        self.assertTrue((workspace/'Example/docs/specs/product-spec.md').is_file())
        self.assertFalse((workspace/'.agents/skills/.agents').exists())
        (workspace/'owned').write_text('preserve in archive')
        result=subprocess.run(args,input='RESET fixture/ExamplePro\n',env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(len(list(self.base.glob('ExamplePro-archive-*.tar.gz'))),1)
        self.assertEqual(len(list(self.base.glob('ExamplePro-remote-*.bundle'))),1)
        # Fail the staged-to-live move once, then let rollback use the real mv.
        import time
        time.sleep(1.1)  # Archive names have one-second precision.
        (workspace/'owned').write_text('rollback must restore')
        before={str(p.relative_to(workspace)):p.read_bytes() for p in workspace.rglob('*') if p.is_file()}
        mv=self.base/'bin/mv'
        mv.write_text('''#!/usr/bin/env bash
for arg in "$@"; do
 case "$arg" in */new/*)
  if [[ ! -f "$FIXTURE_FAIL_MARKER" ]]; then touch "$FIXTURE_FAIL_MARKER"; exit 1; fi;;
 esac
done
exec /usr/bin/mv "$@"
''');mv.chmod(0o755)
        env['FIXTURE_FAIL_MARKER']=str(self.base/'failed-once')
        result=subprocess.run(args,input='RESET fixture/ExamplePro\n',env=env,capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('已恢复原工作区',result.stderr)
        self.assertEqual(before,{str(p.relative_to(workspace)):p.read_bytes() for p in workspace.rglob('*') if p.is_file()})



if __name__=='__main__':unittest.main()
