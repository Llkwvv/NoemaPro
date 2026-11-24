import csv
import datetime as dt
from decimal import Decimal
import gzip
import hashlib
import io
import json
import re

from model import build, contract, quote
from runtime import Runtime


class Clients:
    def __init__(self, work, profile):
        import psycopg
        import pymysql
        self.runtime = Runtime(work, profile)
        connections = json.loads((work / "reports" / profile / "connections.json").read_text())
        self.pg = psycopg.connect(host="127.0.0.1", port=connections["sales"]["port"], dbname="sales_ops", user="prep_loader", password=self.runtime.password("sales-loader"))
        self.my = pymysql.connect(host="127.0.0.1", port=connections["hr"]["port"], database="hr_ops", user="prep_loader", password=self.runtime.password("hr-loader"), charset="utf8mb4", autocommit=False)

    def close(self):
        self.pg.close()
        self.my.close()


def actual_model(work, profile):
    files = [work / path for path in ("sql/postgres/schema.sql", "sql/mysql/schema.sql", "sql/hive/schema.hql")]
    prior_schema = hashlib.sha256(b"\n".join(p.read_bytes() for p in files)).hexdigest() if all(p.exists() for p in files) else None
    model = build(work)
    schema_fingerprint = hashlib.sha256(b"\n".join(p.read_bytes() for p in files)).hexdigest()
    runtime = Runtime(work, profile)
    marker = work / ".run" / profile / "model.json"
    if marker.exists():
        previous = json.loads(marker.read_text())
        recorded_schema = previous.get("schema_fingerprint", prior_schema)
        if recorded_schema and recorded_schema != schema_fingerprint:
            raise ValueError("物理模型发生变化，必须明确迁移，不自动改写已建表结构")
        if previous["model_sha256"] != model["model_sha256"]:
            validate_schema(work, profile)
            previous["model_sha256"] = model["model_sha256"]
            previous["schema_fingerprint"] = schema_fingerprint
            marker.write_text(json.dumps(previous, indent=2) + "\n")
            (work / "reports" / profile / "model.json").write_text(json.dumps(previous, indent=2) + "\n")
        return previous
    for db, path in [("postgres", "sql/postgres/schema.sql"), ("mysql", "sql/mysql/schema.sql")]:
        query = "SELECT k.table_schema||'.'||k.table_name||'.'||k.column_name FROM information_schema.key_column_usage k JOIN information_schema.table_constraints t USING(constraint_catalog,constraint_schema,constraint_name) WHERE t.constraint_type='FOREIGN KEY' AND k.table_schema IN ('core','inventory','sales','cost');" if db == "postgres" else "SELECT CONCAT(table_name,'.',column_name) FROM information_schema.key_column_usage WHERE table_schema='hr_ops' AND referenced_table_name IS NOT NULL;"
        existing = set((runtime.pg(query) if db == "postgres" else runtime.mysql(query)).stdout.splitlines())
        statements = []
        for sql in (work / path).read_text().split(";"):
            sql = sql.strip()
            if not sql:
                continue
            sql = sql.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ")
            if sql.startswith("ALTER TABLE "):
                name = sql.split()[2].replace('"', '').replace('`', '')
                col = re.search(r'FOREIGN KEY \([`"]([^`"]+)[`"]\)', sql)[1]
                if name + "." + col in existing:
                    continue
            statements.append(sql + ";")
        ddl = "\n".join(statements)
        if db == "postgres":
            runtime.pg("BEGIN;\n" + ddl + "\nCOMMIT;")
        else:
            runtime.mysql(ddl)
    runtime.grant_business()
    hql = (work / "sql/hive/schema.hql").read_text().replace("CREATE EXTERNAL TABLE ", "CREATE EXTERNAL TABLE IF NOT EXISTS ").replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ")
    runtime.hive(hql)
    counts = {}
    for db in ("postgres", "mysql"):
        expected = sum(t["database"] == db for t in contract())
        query = "SELECT count(*) FROM information_schema.tables WHERE table_schema IN ('core','inventory','sales','cost');" if db == "postgres" else "SELECT count(*) FROM information_schema.tables WHERE table_schema='hr_ops' AND table_name NOT LIKE 'prep_%';"
        raw = runtime.pg(query).stdout if db == "postgres" else runtime.mysql(query).stdout
        actual = int(raw.strip())
        if expected != actual:
            raise ValueError(f"实际表数不符：{db} expected={expected} actual={actual}")
        counts[db] = actual
    result = {"status": "MODEL_APPLIED", "profile": profile, "model_sha256": model["model_sha256"], "schema_fingerprint": schema_fingerprint, "actual_source_tables": counts}
    validate_schema(work, profile)
    marker.write_text(json.dumps(result, indent=2) + "\n")
    (work / "reports" / profile / "model.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def validate_schema(work, profile):
    runtime = Runtime(work, profile)
    tables = contract()
    observations = []
    for db in ("postgres", "mysql"):
        selected = [t for t in tables if t["database"] == db]
        if db == "postgres":
            sql = "SELECT json_agg(json_build_object('table',table_schema||'.'||table_name,'column',column_name,'type',data_type,'nullable',is_nullable,'length',character_maximum_length,'precision',numeric_precision,'scale',numeric_scale,'time_precision',datetime_precision)) FROM information_schema.columns WHERE table_schema IN ('core','inventory','sales','cost');"
            rows = json.loads(runtime.pg(sql).stdout)
        else:
            names = ','.join("'" + t["name"] + "'" for t in selected)
            sql = "SELECT JSON_ARRAYAGG(JSON_OBJECT('table',table_name,'column',column_name,'type',data_type,'nullable',is_nullable,'length',character_maximum_length,'precision',numeric_precision,'scale',numeric_scale,'time_precision',datetime_precision)) FROM information_schema.columns WHERE table_schema='hr_ops' AND table_name IN (" + names + ");"
            rows = json.loads(runtime.mysql(sql).stdout)
        observed = {(r["table"], r["column"]): r for r in rows}
        expected_keys = {(t["name"], col["name"]) for t in selected for col in t["columns"]}
        if set(observed) != expected_keys:
            raise ValueError("实际字段清单与模型不同，需要明确迁移：" + db)
        for t in selected:
            for col in t["columns"]:
                actual, typ = observed[(t["name"], col["name"])], col["type"]
                expected = "character varying" if typ.startswith("varchar") and db == "postgres" else "varchar" if typ.startswith("varchar") else "numeric" if typ.startswith("decimal") and db == "postgres" else "decimal" if typ.startswith("decimal") else "timestamp with time zone" if typ == "timestamp" and db == "postgres" else "datetime" if typ == "timestamp" else "int" if typ == "integer" and db == "mysql" else "tinyint" if typ == "boolean" and db == "mysql" else typ
                if actual["type"] != expected or (actual["nullable"] == "YES") != col["nullable"]:
                    raise ValueError("实际类型或空值合同不符：" + db + "." + t["name"] + "." + col["name"])
                if typ.startswith("varchar") and actual["length"] != int(typ[typ.index('(') + 1:-1]):
                    raise ValueError("实际字符串长度不符")
                if typ.startswith("decimal"):
                    precision, scale = map(int, typ[typ.index('(') + 1:-1].split(','))
                    if (actual["precision"], actual["scale"]) != (precision, scale):
                        raise ValueError("实际金额/数量精度不符")
                if typ == "timestamp" and actual["time_precision"] != 6:
                    raise ValueError("实际时间精度不符")
        if db == "postgres":
            query = "SELECT tc.table_schema||'.'||tc.table_name,k.column_name,c.table_schema||'.'||c.table_name,c.column_name FROM information_schema.table_constraints tc JOIN information_schema.key_column_usage k USING(constraint_catalog,constraint_schema,constraint_name) JOIN information_schema.constraint_column_usage c USING(constraint_catalog,constraint_schema,constraint_name) WHERE tc.constraint_type='FOREIGN KEY' AND tc.table_schema IN ('core','inventory','sales','cost');"
        else:
            query = "SELECT table_name,column_name,referenced_table_name,referenced_column_name FROM information_schema.key_column_usage WHERE table_schema='hr_ops' AND referenced_table_name IS NOT NULL AND table_name NOT LIKE 'prep%';"
        observed_fk = {tuple(line.split('\t')) for line in (runtime.pg(query) if db == "postgres" else runtime.mysql(query)).stdout.splitlines()}
        expected_fk = {(t["name"], col["name"], *col["references"].rsplit('.', 1)) for t in selected for col in t["columns"] if col["references"]}
        if observed_fk != expected_fk:
            raise ValueError("实际外键与模型不同：" + db)
        schema = "tc.table_schema IN ('core','inventory','sales','cost')" if db == "postgres" else "tc.table_schema='hr_ops' AND tc.table_name IN (" + ','.join("'" + t["name"] + "'" for t in selected) + ")"
        table_expr = "tc.table_schema||'.'||tc.table_name" if db == "postgres" else "tc.table_name"
        query = f"SELECT {table_expr},tc.constraint_name,tc.constraint_type,k.column_name,k.ordinal_position FROM information_schema.table_constraints tc JOIN information_schema.key_column_usage k ON k.constraint_catalog=tc.constraint_catalog AND k.constraint_schema=tc.constraint_schema AND k.constraint_name=tc.constraint_name AND k.table_name=tc.table_name WHERE tc.constraint_type IN ('PRIMARY KEY','UNIQUE') AND {schema};"
        groups = {}
        for line in (runtime.pg(query) if db == "postgres" else runtime.mysql(query)).stdout.splitlines():
            table, constraint, kind, column, order = line.split('\t')
            groups.setdefault((table, constraint, kind), []).append((int(order), column))
        actual_keys = {(table, kind, tuple(col for _, col in sorted(cols))) for (table, constraint, kind), cols in groups.items()}
        expected_keys = {(t["name"], "PRIMARY KEY", ("id",)) for t in selected} | {(t["name"], "UNIQUE", tuple(u)) for t in selected for u in t["unique"]}
        if actual_keys != expected_keys:
            raise ValueError("实际主键/唯一约束与模型不同：" + db)
        observations.append({"database": db, "columns_checked": len(rows), "foreign_keys_checked": len(expected_fk), "primary_unique_constraints_checked": len(expected_keys), "status": "PASS"})
    report = {"status": "PASS", "profile": profile, "observations": observations}
    (work / "reports" / profile / "schema.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def ordered_tables():
    tables = contract()
    remaining = {t["database"] + ":" + t["name"]: t for t in tables}
    output, done = [], set()
    while remaining:
        ready = [k for k, t in remaining.items() if {t["database"] + ":" + c["references"].rsplit(".", 1)[0] for c in t["columns"] if c["references"]} <= done]
        if not ready:
            raise ValueError("源表装载依赖包含环")
        for key in ready:
            output.append(remaining.pop(key))
            done.add(key)
    return output


def parsed(value, col):
    if value == r"\N":
        return None
    kind = col["type"]
    if kind in ("bigint", "integer"):
        return int(value)
    if kind.startswith("decimal"):
        return Decimal(value)
    if kind == "boolean":
        return value == "true"
    if kind == "date":
        return dt.date.fromisoformat(value)
    if kind == "timestamp":
        result = dt.datetime.fromisoformat(value)
        if result.tzinfo is None:
            result = result.replace(tzinfo=dt.timezone.utc)
        return result.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return value


def load_chunk(work, profile, table, item):
    # 同表各月主键互不重叠；各连接独立事务，外键父表已由外层顺序装完。
    source = work / "work" / profile / "generated"
    clients = Clients(work, profile)
    db, name = table["database"], table["name"]
    key = db + ":" + name
    conn = clients.pg if db == "postgres" else clients.my
    control = "prep.load_chunk" if db == "postgres" else "prep_load_chunk"
    try:
        chunk = item["chunk"] + ":" + key
        path = source / item["chunk"] / item["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("装载分块 SHA256 不符：" + chunk)
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT sha256,row_count FROM {control} WHERE chunk_key=%s", (chunk,))
            existing = cursor.fetchone()
            if existing:
                if existing != (item["sha256"], item["rows"]):
                    raise ValueError("已提交块与重试输入不一致：" + chunk)
                conn.commit()
                return {"chunk": chunk, "status": "ALREADY_COMMITTED", "rows": item["rows"]}
            columns = [c["name"] for c in table["columns"]]
            if db == "postgres":
                command = "COPY " + quote(name, db) + " (" + ",".join(quote(c, db) for c in columns) + ") FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '\\N')"
                with gzip.open(path, "rb") as f, cursor.copy(command) as copy:
                    for block in iter(lambda: f.read(1024 * 1024), b""):
                        copy.write(block)
            else:
                command = "INSERT INTO " + quote(name, db) + " (" + ",".join(quote(c, db) for c in columns) + ") VALUES (" + ",".join(["%s"] * len(columns)) + ")"
                with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
                    reader = csv.reader(f)
                    if next(reader) != columns:
                        raise ValueError("MySQL 分块字段顺序不符")
                    batch = []
                    for row in reader:
                        batch.append(tuple(parsed(v, c) for v, c in zip(row, table["columns"])))
                        if len(batch) == 2000:
                            cursor.executemany(command, batch)
                            batch = []
                    if batch:
                        cursor.executemany(command, batch)
            cursor.execute(f"INSERT INTO {control}(chunk_key,sha256,row_count,committed_at) VALUES(%s,%s,%s,%s)", (chunk, item["sha256"], item["rows"], dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)))
        conn.commit()
        return {"chunk": chunk, "status": "COMMITTED", "rows": item["rows"]}
    except Exception:
        conn.rollback()
        raise
    finally:
        clients.close()


def load(work, profile):
    report = json.loads((work / "reports" / profile / "generation.json").read_text())
    clients = Clients(work, profile)
    evidence = []
    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4 if profile == "full" else 1) as executor:
            for table in ordered_tables():
                key = table["database"] + ":" + table["name"]
                futures = [executor.submit(load_chunk, work, profile, table, item)
                           for item in report["files"] if item["table"] == key]
                for future in futures:
                    evidence.append(future.result())
                print(json.dumps({"loaded_table": key}, ensure_ascii=False), flush=True)
        for db, conn, control in [("postgres", clients.pg, "prep.change_batch"), ("mysql", clients.my, "prep_change_batch")]:
            with conn.cursor() as cursor:
                cursor.execute(f"SELECT sealed_sha256 FROM {control} WHERE batch_id=%s", (profile + "-base",))
                previous = cursor.fetchone()
                if previous and previous[0] != report["fingerprint"]:
                    raise ValueError("初始源批次与生成版本不一致")
                if not previous:
                    cursor.execute(f"INSERT INTO {control} VALUES(%s,%s,%s)", (profile + "-base", dt.datetime.now(dt.timezone.utc).replace(tzinfo=None), report["fingerprint"]))
            conn.commit()
    except Exception:
        clients.pg.rollback()
        clients.my.rollback()
        raise
    finally:
        clients.close()
        target = work / "reports" / profile / "load-progress.json"
        target.write_text(json.dumps(evidence, indent=2) + "\n")
    result = {"status": "LOADED", "profile": profile, "rows": sum(i["rows"] for i in evidence), "chunks": len(evidence), "generation_fingerprint": report["fingerprint"]}
    (work / "reports" / profile / "load.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
