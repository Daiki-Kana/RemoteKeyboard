# RemoteKeyboard

Linux PCのキーボードを使いながら、ホットキー1つでWi-Fi（LAN）経由でWindows PCのキーボード操作に切り替えられる軽量ツールです。
マウスやトラックパッドには干渉せず、**キーボード入力のみ**を転送します。

## 特徴

- **Wayland / X11 両対応**: Linux側は `evdev` で直接入力を監視・ブロックするため、デスクトップ環境に依存せず動作します。
- **Windows側は標準Pythonのみで動作**: 追加パッケージ不要で、`ctypes` 経由で Win32 API（`SendInput`）を呼び出します。
- **低遅延バイナリ通信**: `TCP_NODELAY` を有効にした4バイト固定長プロトコルで即座にキーを送信します。
- **押しっぱなし防止**: 切り替え時および通信切断時に、押下中の全キーを自動的に強制リリースします。

## 構成ファイル

- `linux_sender.py`: Linux側でキーボード入力を監視し、Windows側へ送信するアプリ
- `windows_receiver.py`: Windows側で待機し、受信したキーを `SendInput` で再現するアプリ
- `keymap.py`: Linux `evdev` キーコードから Windows 仮想キーコードへの変換表（JIS配列キー対応）
- `protocol.py`: 4バイト固定長のTCPバイナリプロトコル定義
- `requirements.txt`: Linux側の依存ライブラリ（`evdev`）

---

## セットアップ

### 1. Windows側（受信側）

1. Python 3.x をインストールします（追加ライブラリのインストールは不要です）。
2. このリポジトリのファイル（`windows_receiver.py` と `protocol.py`）をWindows PCに配置します。
3. 受信サーバーを起動します（デフォルトポート: `5000`）:
   ```powershell
   python windows_receiver.py
   ```
   ※ 初回起動時に Windows Defender ファイアウォールの許可ダイアログが出た場合は「プライベートネットワーク」を許可してください。

### 2. Linux側（送信側）

1. 依存ライブラリをインストールします:
   ```bash
   pip install -r requirements.txt
   ```
   （ディストリビューションのパッケージを使う場合は Fedora なら `sudo dnf install python3-evdev`、Ubuntu/Debian なら `sudo apt install python3-evdev` でも可）

2. `/dev/input/event*` へのアクセス権限を設定します（いずれか一方）:
   - **方法A（推奨）**: 現在のユーザーを `input` グループに追加して再ログインする
     ```bash
     sudo usermod -aG input $USER
     ```
   - **方法B**: 実行時に `sudo` を付ける

---

## 使い方

1. Windows側で IP アドレスを確認し（`ipconfig` など）、`windows_receiver.py` を起動しておきます。
2. Linux側で Windows PC の IP アドレスを指定して起動します:
   ```bash
   python3 linux_sender.py <WindowsのIPアドレス>
   ```
3. デフォルトの切り替えキー **`Ctrl + Alt + K`** を押して離すと、Windows操作モード（ON）とLinux操作モード（OFF）が切り替わります。
   - 終了するときは Linux 側のターミナルで `Ctrl + C` を押します（終了時に自動でキーボード制御をLinuxに戻します）。

### オプション例

- **切り替えキーを変更する**（例: `ScrollLock` や `右Ctrl + K` にする）:
  ```bash
  python3 linux_sender.py 192.168.1.50 --hotkey scrolllock
  python3 linux_sender.py 192.168.1.50 --hotkey rctrl+k
  ```
- **検出されるキーボード一覧を確認する**:
  ```bash
  python3 linux_sender.py --list-devices
  ```
- **特定のキーボードデバイスだけを対象にする**:
  ```bash
  python3 linux_sender.py 192.168.1.50 --device /dev/input/event3
  ```
- **ポート番号を変更する**（Windows側・Linux側ともに指定）:
  ```powershell
  python windows_receiver.py --port 5555
  ```
  ```bash
  python3 linux_sender.py 192.168.1.50 --port 5555
  ```
