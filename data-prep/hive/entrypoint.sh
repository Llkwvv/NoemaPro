#!/bin/bash
set -euo pipefail
# 本机生成文件的数值身份需可由NSS解析，否则Hadoop NativeIO会为每个文件回退到Shell。
# 仅补缺失的禁用登录身份；随后恢复镜像原有hive用户和共享数据组运行服务。
if [ "$(id -u)" = 0 ]; then
  if ! getent passwd "$PREP_STORAGE_UID" >/dev/null; then
    printf '%s:*:%s:%s:Noema data file owner:/nonexistent:/sbin/nologin\n' "$PREP_STORAGE_UID" "$PREP_STORAGE_UID" "$PREP_STORAGE_GID" >> /etc/passwd
  fi
  if ! getent group "$PREP_STORAGE_GID" >/dev/null; then
    printf '%s:x:%s:\n' "$PREP_STORAGE_GID" "$PREP_STORAGE_GID" >> /etc/group
  fi
  exec setpriv --reuid="$(id -u hive)" --regid="$(id -g hive)" --groups="$PREP_STORAGE_GID" bash /prep-entrypoint.sh
fi
# 官方入口会先重写模板，再链接自定义配置。重启时先移除上次的链接，
# 避免模板写入只读挂载；配置源文件始终不改动。
for config in hive-site.xml core-site.xml; do
  if [ -L "$HIVE_HOME/conf/$config" ]; then
    rm "$HIVE_HOME/conf/$config"
  fi
done
# 一个容器中只有一个 HS2；重启后的 PID 1 属于新入口，旧 PID 文件无效。
if [ "${SERVICE_NAME:-}" = hiveserver2 ]; then
  rm -f "$HIVE_HOME/conf/hiveserver2.pid"
fi
exec bash /entrypoint.sh
