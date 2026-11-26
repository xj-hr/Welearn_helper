#!/usr/bin/env bash
# 用途：构建 Docker 镜像并做导入自检
# 用法：tools/build_docker.sh [tag]
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tag="${1:-welearn-helper:$(date +%Y%m%d)}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker CLI 不可用" >&2
  exit 1
fi

docker build -t "$tag" -t welearn-helper:latest "$root"
docker run --rm "$tag" python -c "import core.cli, core.platform; print('core-ok')"
echo "image: $tag"
