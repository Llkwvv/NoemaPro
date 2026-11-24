"""本次准备专用 Compose 运行时；不访问项目已有凭证。"""
import base64
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import xml.etree.ElementTree as ET

CODE_ROOT = Path(__file__).resolve().parents[1]
SECRET_NAMES = ("sales-admin", "sales-loader", "sales-reader", "hr-admin", "hr-loader", "hr-reader", "meta-admin", "hive-admin", "hive-loader", "hive-reader")
IMAGES = {"POSTGRES_IMAGE": "mirror.gcr.io/library/postgres:17.7", "MYSQL_IMAGE": "mysql:8.4.13", "HIVE_IMAGE": "docker.m.daocloud.io/apache/hive:4.2.1"}


def private_write(path, text, mode=0o640):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    path.chmod(mode)


def xml_config(path, values):
    root = ET.Element("configuration")
    for name, value in values.items():
        prop = ET.SubElement(root, "property")
        ET.SubElement(prop, "name").text = name
        ET.SubElement(prop, "value").text = str(value)
    private_write(path, ET.tostring(root, encoding="unicode"))


def prepare(work, profile):
    """须由会话先取得本次新建凭证的使用授权，再调用此入口。"""
    directory = work / "profiles" / profile
    secret_dir = directory / "secrets"
    secret_dir.mkdir(parents=True, exist_ok=True, mode=0o750)
    passwords = {}
    for name in SECRET_NAMES:
        path = secret_dir / name
        if path.exists():
            passwords[name] = path.read_text().strip()
        else:
            passwords[name] = secrets.token_hex(24)
            private_write(path, passwords[name] + "\n")
    # 父目录限制访问；Hive 加入当前 gid，只能读取此准备环境的挂载文件。
    properties = []
    for user, key in [("prep_admin", "hive-admin"), ("prep_loader", "hive-loader"), ("dev_readonly", "hive-reader")]:
        salt = secrets.token_bytes(24)
        hashed = hashlib.pbkdf2_hmac("sha256", passwords[key].encode(), salt, 210000)
        properties.append(user + "=" + base64.b64encode(salt).decode() + ":" + base64.b64encode(hashed).decode())
    private_write(secret_dir / "hive-users.properties", "\n".join(properties) + "\n")
    warehouse = directory / "warehouse"
    warehouse.mkdir(exist_ok=True)
    warehouse.chmod(0o2770)
    meta = {
        "javax.jdo.option.ConnectionDriverName": "org.postgresql.Driver",
        "javax.jdo.option.ConnectionURL": "jdbc:postgresql://hive-meta-db:5432/hive_meta",
        "javax.jdo.option.ConnectionUserName": "hive_meta",
        "javax.jdo.option.ConnectionPassword": passwords["meta-admin"],
        "hive.metastore.warehouse.dir": "file:///opt/hive/data/warehouse",
        "hive.metastore.warehouse.external.dir": "file:///opt/hive/data/warehouse/external",
        "hive.metastore.schema.verification": "true",
        "datanucleus.schema.autoCreateAll": "false",
        "metastore.event.db.notification.api.auth": "false",
        "metastore.users.in.admin.role": "prep_admin",
        "fs.defaultFS": "file:///",
    }
    xml_config(directory / "hive/metastore/hive-site.xml", meta)
    upstream = ET.parse(work / "dependencies/hive-conf-hive-site.xml")
    defaults = {p.findtext("name"): p.findtext("value") for p in upstream.getroot().findall("property")}
    server = {**defaults,
        "hive.metastore.uris": "thrift://hive-metastore:9083",
        "hive.metastore.warehouse.dir": "file:///opt/hive/data/warehouse",
        "hive.metastore.warehouse.external.dir": "file:///opt/hive/data/warehouse/external",
        "hive.server2.authentication": "CUSTOM",
        "hive.server2.custom.authentication.class": "noema.prep.NoemaPasswordProvider",
        "hive.server2.enable.doAs": "false",
        "hive.server2.allow.user.substitution": "false",
        "hive.security.authorization.enabled": "true",
        "hive.security.authorization.manager": "org.apache.hadoop.hive.ql.security.authorization.plugin.sqlstd.SQLStdHiveAuthorizerFactory",
        "hive.security.authenticator.manager": "org.apache.hadoop.hive.ql.security.SessionStateUserAuthenticator",
        "hive.users.in.admin.role": "prep_admin",
        "hive.execution.engine": "tez",
        "tez.local.mode": "true",
        "tez.counters.max": "10000",
        "mapreduce.framework.name": "local",
        "fs.defaultFS": "file:///",
        "hive.exec.scratchdir": "/tmp/hive",
        "hive.exec.local.scratchdir": "/tmp/hive-local",
        "hive.support.concurrency": "false",
        "hive.txn.manager": "org.apache.hadoop.hive.ql.lockmgr.DummyTxnManager",
        "hive.server2.thrift.port": "10000",
        "hive.local.time.zone": "UTC",
        "hive.strict.managed.tables": "false",
    }
    xml_config(directory / "hive/server/hive-site.xml", server)
    for service in ("metastore", "server"):
        xml_config(directory / "hive" / service / "core-site.xml", {
            "fs.defaultFS": "file:///",
            "hadoop.user.group.static.mapping.overrides": f"prep_admin={os.getgid()};prep_loader={os.getgid()};dev_readonly=;",
        })
    ports = {"SALES_PORT": "25432", "HR_PORT": "23306", "HIVE_PORT": "21000"} if profile == "smoke" else {"SALES_PORT": "15432", "HR_PORT": "13306", "HIVE_PORT": "11000"}
    image_list = []
    pinned = {}
    for key, tag in IMAGES.items():
        raw = subprocess.run(["docker", "image", "inspect", tag, "--format", "{{json .RepoDigests}}"], capture_output=True, text=True, check=True)
        digests = json.loads(raw.stdout)
        if not digests:
            raise RuntimeError("镜像缺少可记录的仓库摘要：" + tag)
        pinned[key] = digests[0]
        image_list.append({"tag": tag, "pinned": digests[0]})
    env = {**pinned, **ports, "PROFILE_DIR": str(directory), "DEPS_DIR": str(work / "dependencies"), "HOST_UID": str(os.getuid()), "HOST_GID": str(os.getgid())}
    env_path = work / ".run" / profile / "compose.env"
    private_write(env_path, "\n".join(f"{k}={v}" for k, v in env.items()) + "\n")
    target = work / "reports" / profile
    target.mkdir(parents=True, exist_ok=True)
    (target / "images.json").write_text(json.dumps(image_list, indent=2) + "\n")
    (target / "connections.json").write_text(json.dumps({
        "sales": {"host": "127.0.0.1", "port": int(ports["SALES_PORT"]), "database": "sales_ops", "reader": "dev_readonly", "password_file": str(secret_dir / "sales-reader")},
        "hr": {"host": "127.0.0.1", "port": int(ports["HR_PORT"]), "database": "hr_ops", "reader": "dev_readonly", "password_file": str(secret_dir / "hr-reader")},
        "hive": {"host": "127.0.0.1", "port": int(ports["HIVE_PORT"]), "reader": "dev_readonly", "password_file": str(secret_dir / "hive-reader")},
        "metastore": "仅 Compose 网络内访问，无主机端口",
    }, ensure_ascii=False, indent=2) + "\n")
    return {"status": "ENV_PREPARED", "profile": profile, "images": image_list, "compose_env": str(env_path)}


class Runtime:
    def __init__(self, work, profile):
        self.work, self.profile = Path(work), profile
        self.directory = self.work / "profiles" / profile
        self.prefix = ["docker", "compose", "-p", "noema-prep-" + profile, "--env-file", str(self.work / ".run" / profile / "compose.env"), "-f", str(CODE_ROOT / "compose.yaml")]
        self._used_secrets = []

    def password(self, key):
        if key not in SECRET_NAMES:
            raise ValueError("不允许访问此凭证字段")
        value = (self.directory / "secrets" / key).read_text().strip()
        self._used_secrets.append(value)
        return value

    def redact(self, text):
        for secret in self._used_secrets:
            text = text.replace(secret, "[REDACTED]")
        return text

    def command(self, args, *, input=None, env=None, timeout=1200, check=True):
        p = subprocess.run(args, input=input, capture_output=True, text=True, env=env, timeout=timeout)
        if check and p.returncode:
            # SQL 含建账号语句时 stderr 也可能回显，所有已用字段均需清除。
            raise RuntimeError(self.redact(p.stderr[-12000:] + "\n" + p.stdout[-2000:]))
        return p

    def compose(self, *args, **kwargs):
        return self.command([*self.prefix, *args], **kwargs)

    def pg(self, sql, *, user="prep_admin", key="sales-admin", tuples=True, check=True):
        env = os.environ.copy()
        env["PGPASSWORD"] = self.password(key)
        args = [*self.prefix, "exec", "-T", "-e", "PGPASSWORD", "sales-db", "psql", "-X", "-h", "127.0.0.1", "-U", user, "-d", "sales_ops", "-v", "ON_ERROR_STOP=1"]
        if tuples:
            args += ["-A", "-t", "-F", "\t"]
        return self.command(args, input=sql, env=env, check=check)

    def mysql(self, sql, *, user="root", key="hr-admin", check=True):
        env = os.environ.copy()
        env["MYSQL_PWD"] = self.password(key)
        return self.command([*self.prefix, "exec", "-T", "-e", "MYSQL_PWD", "hr-db", "mysql", "--protocol=TCP", "-h127.0.0.1", "-u" + user, "-Dhr_ops", "--batch", "--raw", "--skip-column-names"], input=sql, env=env, check=check)

    def hive(self, hql, *, user="prep_admin", check=True):
        password_file = {"prep_admin": "admin", "prep_loader": "loader", "dev_readonly": "reader"}[user]
        if user == "prep_admin":
            hql = "SET ROLE admin; " + hql
        container = self.compose("ps", "-q", "hiveserver2").stdout.strip()
        # 此版 Beeline 的 JLine FFM 实现需要 JDK21 预览/本地访问和真实 PTY。
        return self.command(["docker", "exec", "--user", "hive", "-t", "-e", "JAVA_TOOL_OPTIONS=--enable-preview --enable-native-access=ALL-UNNAMED", container, "/opt/hive/bin/beeline", "-u", "jdbc:hive2://127.0.0.1:10000/default", "-n", user, "-w", "/prep-auth/" + password_file + "-password", "--silent=true", "--showHeader=false", "--outputformat=tsv2", "--force=false", "-e", hql], check=check)

    def bootstrap_accounts(self):
        loader, reader = self.password("sales-loader"), self.password("sales-reader")
        # 仅当前准备数据库内操作，不读取其他数据库账号。
        self.pg(f"DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='prep_loader') THEN CREATE ROLE prep_loader LOGIN PASSWORD '{loader}'; END IF; IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='dev_readonly') THEN CREATE ROLE dev_readonly LOGIN PASSWORD '{reader}'; END IF; END $$; GRANT CONNECT ON DATABASE sales_ops TO prep_loader,dev_readonly;")
        hr_reader = self.password("hr-reader")
        self.mysql(f"CREATE USER IF NOT EXISTS 'dev_readonly'@'%' IDENTIFIED BY '{hr_reader}'; GRANT SELECT ON hr_ops.* TO 'dev_readonly'@'%';")
        self.mysql("REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'prep_loader'@'%'; GRANT SELECT,INSERT,UPDATE,DELETE ON `hr_ops`.* TO 'prep_loader'@'%';")

    def grant_business(self):
        self.pg("GRANT USAGE ON SCHEMA core,inventory,sales,cost,prep TO prep_loader; GRANT USAGE ON SCHEMA core,inventory,sales,cost TO dev_readonly; GRANT SELECT,INSERT,UPDATE,DELETE,TRUNCATE ON ALL TABLES IN SCHEMA core,inventory,sales,cost,prep TO prep_loader; GRANT SELECT ON ALL TABLES IN SCHEMA core,inventory,sales,cost TO dev_readonly;")

    def up(self):
        self.compose("config", "--quiet")
        p = self.compose("up", "-d", "--pull", "never", "--wait", "--wait-timeout", "600")
        self.bootstrap_accounts()
        return {"status": "STARTED", "profile": self.profile, "output": p.stdout, "services": self.compose("ps", "--format", "json").stdout}
