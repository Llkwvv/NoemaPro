import json
import os
from pathlib import Path
import subprocess
from runtime import CODE_ROOT


def install(work):
    state = work / ".run/systemd-installed.json"
    directory = Path.home() / ".config/systemd/user"
    directory.mkdir(parents=True, exist_ok=True)
    replacements = {"@WORKSPACE@": str(CODE_ROOT.parent), "@PYTHON@": str(work / ".venv/bin/python"), "@WORKDIR@": str(work)}
    paths = []
    for name in ("noema-data-prep@.service", "noema-data-prep@.timer"):
        target = directory / name
        if target.exists() and not state.exists():
            raise FileExistsError("发现非本次创建的同名用户服务，不覆盖：" + str(target))
        text = (CODE_ROOT / "systemd" / (name + ".in")).read_text()
        for key, value in replacements.items():
            text = text.replace(key, value.replace("%", "%%").replace('"', '\\"'))
        target.write_text(text)
        paths.append(str(target))
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    result = {"status": "INSTALLED", "unit_files": paths, "source": str(CODE_ROOT / "systemd"), "retention": "保留至日批停止；先 disable --now 对应 timer 再删除用户 unit 文件"}
    state.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    (work / "reports/systemd.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def activate(work):
    """全量成功后独立调用，不能持有 prep 的配置锁，以便实际服务取得锁。"""
    base = json.loads((work / 'reports/full/sync/full-base.json').read_text())
    if base['status'] != 'SUCCESS':
        raise ValueError('全量尚未通过，不启用日批')
    subprocess.run(['systemctl', '--user', 'start', 'noema-data-prep@full.service'], check=True, timeout=600)
    subprocess.run(['systemctl', '--user', 'enable', '--now', 'noema-data-prep@full.timer'], check=True)
    status = subprocess.run(['systemctl', '--user', 'show', 'noema-data-prep@full.service', '-p', 'Result', '-p', 'ExecMainStatus'], capture_output=True, text=True, check=True).stdout
    active = subprocess.run(['systemctl', '--user', 'is-active', 'noema-data-prep@full.timer'], capture_output=True, text=True, check=True).stdout.strip()
    linger = subprocess.run(['loginctl', 'show-user', str(os.getuid()), '-p', 'Linger', '--value'], capture_output=True, text=True, check=True).stdout.strip()
    latest = max((work / 'reports/full/daily').glob('*.json'))
    daily = json.loads(latest.read_text())
    passed = 'Result=success' in status and 'ExecMainStatus=0' in status and active == 'active' and linger == 'yes' and daily['status'] == 'PASS'
    result = {'status': 'PASS' if passed else 'FAIL', 'service': status, 'timer': active, 'linger': linger, 'daily_report': str(latest), 'daily': daily, 'schedule': '每天02:00 Asia/Shanghai，Persistent=true；处理前一业务日及全部未消费已提交批次'}
    (work / 'reports/full/schedule.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    if not passed:
        raise ValueError('日批服务、timer或linger未达到交付条件')
    return result
