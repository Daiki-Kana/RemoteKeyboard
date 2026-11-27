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
- `start_windows.bat`: Windows側でダブルクリック起動するためのバッチファイル
- `install_linux.sh`: Linux側で `remotekeyboard` コマンドを登録するセットアップスクリプト
- `keymap.py`: Linux `evdev` キーコードから Windows 仮想キーコードへの変換表（JIS配列キー対応）
- `protocol.py`: 4バイト固定長のTCPバイナリプロトコルとUDP自動検出定義
- `requirements.txt`: Linux側の依存ライブラリ（`evdev`）

---

## かんたんセットアップ（初回のみ）

### 1. Windows側（受信側）

1. Python 3.x をインストールします（追加ライブラリのインストールは不要です）。
2. このリポジトリをクローンまたはダウンロードして配置します。
   ※ 初回起動時に Windows Defender ファイアウォールの許可ダイアログが出た場合は「プライベートネットワーク」を許可してください。

### 2. Linux側（送信側）

1. `evdev` が未インストールの場合はインストールします（Fedora等は既に入っていることがあります）:
   ```bash
   sudo dnf install python3-evdev   # Fedoraの場合
   # または sudo apt install python3-evdev (Ubuntu/Debianの場合)
   ```
2. `remotekeyboard` コマンドを登録し、入力デバイスへの権限を付与します:
   ```bash
   cd ~/.gemini/antigravity/scratch/RemoteKeyboard
   bash install_linux.sh
   sudo usermod -aG input $USER
   ```
   ※ `usermod` 実行後は一度再ログインしてください。

---

## 使い方（毎回はこれだけ）

1. **Windows側**: `start_windows.bat` を**ダブルクリック**して起動します。
2. **Linux側**: どのフォルダからでもターミナルで以下を実行します（IPアドレスの指定は不要です）:
   ```bash
   remotekeyboard
   ```
3. **`Ctrl + Alt + K`** を押して離すと、Windows操作モード（ON）とLinux操作モード（OFF）が切り替わります。
   - 終了するときは Linux 側のターミナルで `Ctrl + C` を押します（終了時に自動でキーボード制御をLinuxに戻します）。

### オプション例（必要な場合のみ）

- **IPアドレスを直接指定する**（自動検出が効かない別ネットワーク等の場合）:
  ```bash
  remotekeyboard 192.168.1.50
  ```
- **切り替えキーを変更する**（例: `ScrollLock` や `右Ctrl + K` にする）:
  ```bash
  remotekeyboard --hotkey scrolllock
  remotekeyboard --hotkey rctrl+k
  ```
- **検出されるキーボード一覧を確認する**:
  ```bash
  remotekeyboard --list-devices
  ```
- **特定のキーボードデバイスだけを対象にする**:
  ```bash
  remotekeyboard --device /dev/input/event3
  ```
- **ポート番号を変更する**（Windows側・Linux側ともに指定）:
  ```powershell
  python windows_receiver.py --port 5555
  ```
  ```bash
  remotekeyboard --port 5555
  ```
