"""取得并校验本机编译用 JDK21、JDBC；不执行系统安装。"""
import hashlib
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
from urllib.request import urlopen

from runtime import CODE_ROOT


def download(url, target, algorithm, expected):
    if target.exists() and hashlib.new(algorithm, target.read_bytes()).hexdigest() == expected:
        return
    temporary = target.with_suffix(target.suffix + ".part")
    with urlopen(url, timeout=45) as source, temporary.open("wb") as out:
        shutil.copyfileobj(source, out)
    if hashlib.new(algorithm, temporary.read_bytes()).hexdigest() != expected:
        raise RuntimeError("下载校验不符：" + target.name)
    temporary.replace(target)


def build(work):
    deps = work / "dependencies"
    deps.mkdir(parents=True, exist_ok=True)
    sources = []
    for filename, upstream, sha256 in [
        ("PasswdAuthenticationProvider.java", "service/src/java/org/apache/hive/service/auth/PasswdAuthenticationProvider.java", "f43c06289e9ed426426c021ab76b1e7725ac9b30fe365767ce81afc985965efe"),
        ("hive-conf-hive-site.xml", "packaging/src/docker/conf/hive-site.xml", "1a9c4d937fc9a6926a9c83a76f7e517697b517b92abd19fc16d47eb4a734bc30"),
    ]:
        local = deps / filename
        url = "https://api.github.com/repos/apache/hive/contents/" + upstream + "?ref=rel/release-4.2.1"
        if not local.exists():
            with urlopen(url, timeout=30) as response:
                value = json.load(response)
                local.write_bytes(base64.b64decode(value["content"]))
        if hashlib.sha256(local.read_bytes()).hexdigest() != sha256:
            raise RuntimeError("上游文件与锁定版本不符：" + filename)
        sources.append({"url": url, "sha256": sha256})
    packages = deps / "jdk-debs"
    packages.mkdir(exist_ok=True)
    sdk = deps / "jdk"
    sdk.mkdir(exist_ok=True)
    for package in ("openjdk-21-jdk-headless", "openjdk-21-jre-headless"):
        data = subprocess.run(["apt-cache", "show", package], capture_output=True, text=True, check=True).stdout.split("\n\n")[0]
        fields = dict(line.split(": ", 1) for line in data.splitlines() if ": " in line and not line.startswith(" "))
        filename = fields["Filename"]
        local = packages / Path(filename).name
        # apt-get download 的命名将 + 转义；已下载文件同样必须核对官方包摘要。
        cached = next((p for p in packages.glob(package + "_*.deb") if hashlib.sha256(p.read_bytes()).hexdigest() == fields["SHA256"]), None)
        if cached:
            local = cached
        else:
            download("https://security.ubuntu.com/ubuntu/" + filename, local, "sha256", fields["SHA256"])
        subprocess.run(["dpkg-deb", "-x", str(local), str(sdk)], check=True)
        sources.append({"package": package, "version": fields["Version"], "source": "https://security.ubuntu.com/ubuntu/" + filename, "sha256": fields["SHA256"], "size_bytes": local.stat().st_size})
    java = sdk / "usr/lib/jvm/java-21-openjdk-amd64"
    for link in java.rglob("*"):
        if link.is_symlink():
            target = os.readlink(link)
            internal = sdk / target.lstrip("/")
            if target.startswith("/etc/") and internal.exists():
                link.unlink()
                link.symlink_to(os.path.relpath(internal, link.parent))
    jdbc_url = "https://repo.maven.apache.org/maven2/org/postgresql/postgresql/42.7.8/postgresql-42.7.8.jar"
    sha1 = "81b840fbfe0a6c0b7aa14c6bd4856108d36ed780"
    download(jdbc_url, deps / "postgresql.jar", "sha256", "2a32a9dcbc42d67a50ad3a0de5efd102c8d2be46720045f2cbd6689f160ab7c7")
    sources.append({"url": jdbc_url, "upstream_sha1": sha1, "sha256": hashlib.sha256((deps / "postgresql.jar").read_bytes()).hexdigest()})
    classes = deps / "auth-classes"
    classes.mkdir(exist_ok=True)
    compiler = subprocess.run([str(java / "bin/javac"), "-version"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run([str(java / "bin/javac"), "--release", "21", "-d", str(classes), str(deps / "PasswdAuthenticationProvider.java"), str(CODE_ROOT / "hive/NoemaPasswordProvider.java")], check=True)
    # 仅打包实现类，接口由当前 Hive 4.2.1 提供。
    subprocess.run([str(java / "bin/jar"), "--create", "--file", str(deps / "noema-hive-auth.jar"), "-C", str(classes), "noema/prep/NoemaPasswordProvider.class"], check=True)
    report = {"status": "PASS", "compiler": compiler, "sources": sources, "auth_jar_sha256": hashlib.sha256((deps / "noema-hive-auth.jar").read_bytes()).hexdigest()}
    (deps / "versions.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
