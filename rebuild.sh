#!/usr/bin/env bash
# 一键重建静态 Wiki 并推送到 GitHub Pages。
# 用法（WSL）：
#   cd /mnt/d/DDD/xxx/code/pianfang
#   bash rebuild.sh
#
# 可选参数：
#   --no-push            只重建本地静态文件，不推送
#   -h | --help          显示帮助
#
# 可选环境变量：
#   GITHUB_TOKEN         GitHub Personal Access Token（需 repo 权限），避免每次输入密码
#   REPO_URL             覆盖默认远程仓库地址
#   BRANCH               覆盖默认分支（默认 main）
#   GIT_USER_NAME / GIT_USER_EMAIL  覆盖提交身份

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_OWNER="${REPO_OWNER:-ituserxxx}"
REPO_NAME="${REPO_NAME:-pianfang}"
REPO_URL="${REPO_URL:-https://github.com/${REPO_OWNER}/${REPO_NAME}.git}"
BRANCH="${BRANCH:-main}"
PUSH=1

for arg in "$@"; do
  case "$arg" in
    --no-push) PUSH=0 ;;
    -h|--help)
      sed -n '2,16p' "${BASH_SOURCE[0]}"
      exit 0
      ;;
    *) echo "未知参数: $arg（用 --help 查看用法）" >&2; exit 1 ;;
  esac
done

command -v python3 >/dev/null 2>&1 || { echo "错误：未找到 python3" >&2; exit 1; }
command -v git >/dev/null 2>&1 || { echo "错误：未找到 git" >&2; exit 1; }

echo "[1/4] 重建静态站点（数据源：archive/comments.json）..."
python3 "${ROOT}/tools/build_site.py"

echo "[2/4] 校验产物..."
for f in index.html .nojekyll rebuild.sh assets/style.css assets/site.js assets/search.js \
         assets/data.js wiki/search.html archive/all.html archive/comments.json; do
  [[ -f "${ROOT}/${f}" ]] || { echo "错误：缺少产物 ${f}" >&2; exit 1; }
done
echo "  产物齐全"

if [[ "${PUSH}" -eq 0 ]]; then
  echo "已按 --no-push 跳过推送，本地站点已更新：${ROOT}/index.html"
  exit 0
fi

echo "[3/4] 准备纯净发布目录（只含站点与脚本，不含 tools/cache 与 .workbuddy）..."
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
cp -a "${ROOT}/index.html" "${ROOT}/.nojekyll" "${ROOT}/rebuild.sh" \
      "${ROOT}/assets" "${ROOT}/wiki" "${ROOT}/archive" "${TMP_DIR}/"
mkdir -p "${TMP_DIR}/tools"
cp -a "${ROOT}/tools/"*.py "${TMP_DIR}/tools/"

cd "${TMP_DIR}"
git init -q
git checkout -q -b "${BRANCH}"
git config user.name "${GIT_USER_NAME:-pianfang-rebuild}"
git config user.email "${GIT_USER_EMAIL:-pianfang-rebuild@users.noreply.github.com}"
git add -A
git commit -q -m "rebuild wiki site $(date -u +%Y-%m-%dT%H:%M:%SZ)"

echo "[4/4] 推送到 ${REPO_URL} (${BRANCH})..."
if [[ -n "${GITHUB_TOKEN:-}" ]]; then
  AUTH_REMOTE="https://x-access-token:${GITHUB_TOKEN}@github.com/${REPO_OWNER}/${REPO_NAME}.git"
  if git push --force -q "${AUTH_REMOTE}" "${BRANCH}" 2>&1 \
      | sed -E "s/x-access-token:[^@]+@/x-access-token:***@/g"; then
    :
  else
    echo "推送失败：请检查 GITHUB_TOKEN 是否有效且具备 repo 权限" >&2
    exit 1
  fi
else
  if ! git push --force "${REPO_URL}" "${BRANCH}"; then
    echo "" >&2
    echo "推送失败，常见原因与解决办法：" >&2
    echo "  1) 未配置凭据：先在 GitHub 生成 PAT，再执行" >&2
    echo "     export GITHUB_TOKEN=\"ghp_你的Token\"; bash rebuild.sh" >&2
    echo "  2) 或配置凭据缓存：git config --global credential.helper store（下次输入用户名+PAT）" >&2
    echo "  3) 或改用 SSH：export REPO_URL=git@github.com:${REPO_OWNER}/${REPO_NAME}.git" >&2
    echo "  4) 若远端开启分支保护，需在仓库 Settings → Branches 临时关闭" >&2
    exit 1
  fi
fi

echo ""
echo "完成！站点地址：https://${REPO_OWNER}.github.io/${REPO_NAME}/"
echo "若页面仍是默认占位页，等待 GitHub Pages 构建 1-2 分钟后刷新。"
