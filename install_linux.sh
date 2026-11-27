#!/usr/bin/env bash
set -euo pipefail

# RemoteKeyboard のワンコマンド起動ランチャー (~/.local/bin/remotekeyboard) を登録するスクリプト
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
TARGET="${BIN_DIR}/remotekeyboard"

mkdir -p "${BIN_DIR}"

cat <<EOF > "${TARGET}"
#!/usr/bin/env bash
exec python3 "${REPO_DIR}/linux_sender.py" "\$@"
EOF

chmod +x "${TARGET}"

echo "[RemoteKeyboard] インストール完了: ${TARGET}"
if ! echo ":${PATH}:" | grep -q ":${BIN_DIR}:"; then
    echo "[注意] ${BIN_DIR} に PATH が通っていない可能性があります。"
    echo "必要に応じて ~/.bashrc 等に以下を追記してください:"
    echo "  export PATH=\"\${HOME}/.local/bin:\${PATH}\""
fi
echo ""
echo "今後はどのフォルダからでも 'remotekeyboard' だけで起動できます。"
