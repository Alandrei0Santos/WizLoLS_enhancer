[English](README.md) | **日本語**

# Wizardry 囚われし魂の迷宮 — 機能拡張Mod＆ツールキット

`LoLS_mod.dll` を導入することで、ゲーム内の設定画面から **60 / 120 / 無制限FPS** を切り替えられるようになるほか、**最大8Kまでのワイドスクリーン解像度**（Steam Deck向けの `1280×800` から `7680×4320` / `7680×4800` まで、16:9・16:10対応）、2Dアートの比率維持拡大と**高DPIベクター文字描画**、**迷宮内設定のグラフィックタブ**、**即時ボーダレス切替**、**決定ボタンの日本式 / 欧米式切替**、**30 Hz メニュー操作速度の補正**、**戦闘・イベントボイスの音量バランス補正**を追加します。

既存のオリジナル解像度（フルスクリーン、720p、768p、900p、1080p）もすべて歪みなくそのまま動作します。

| 日本語 UI | English UI |
| :---: | :---: |
| ![Wizardry 囚われし魂の迷宮 拡張Modインストーラー（日本語）](docs/images/installer-ja.png) | ![Wizardry 囚われし魂の迷宮 拡張Modインストーラー（英語）](docs/images/installer-en.png) |

---

## 主な機能

- **ゲーム内FPS選択（`60 FPS` / `30 FPS` / `120 FPS` / `Uncapped`）** — ゲーム内の設定画面に **FPS** 項目を永続追加します。さらに `QueryPerformanceCounter` を使ったリアルタイム30 Hz入力リピート制御により、高FPSでもメニューのカーソル移動が高速になりすぎません。
- **最大8Kまでのワイドスクリーン対応（16:9 / 16:10）＆ビューポート補正** — 解像度一覧に `1280×800`、`1920×1200`、`2560×1440`、`2560×1600`、`3840×2160`（4K）、`3840×2400`、`5120×2880`（5K）、`5120×3200`、`7680×4320`（8K）、`7680×4800` を追加します。初回起動時にはデバイスのネイティブ解像度（または最も近い対応解像度）を自動選択し、3Dビューポートを `y=0` で全画面表示しつつカメラのアスペクト比を16:9 / 16:10で動的に切り替えます。
- **2Dアートの比率維持拡大＆高DPIベクター文字描画** — 背景・NPC立ち絵・ロード画面を引き伸ばすことなく滑らかに拡大し、16:10ディスプレイにも隙間なく表示します。さらにFreeTypeを使って `2048×2048` のOpenGLアトラスへネイティブ解像度倍率でフォントを描画し、1440p・4K・8Kでもくっきりした文字表示を実現します。
- **迷宮内グラフィック設定タブ** — 迷宮・キャンプ内の設定画面にローカライズされた **一般 / グラフィック** タブ（クリックおよび **L / R** ボタンで切替可能）を追加し、プレイ中でも **解像度**・**ボーダレス**・**垂直同期**・**FPS** を変更できます。
- **決定ボタン切替＆カーソル位置補正** — 設定画面に **Confirm Button**（`Western` / `Japanese`）を追加します。PlayStation系・Xbox系コントローラーの割り当てを同時に切り替え、シフトしたメニュー項目・当たり判定・選択カーソルの位置も正しく揃えます。
- **即時ボーダレス切替＆設定自動保存** — ボーダレス設定の変更がゲーム画面へ即座に反映され（キャンセル時は元に戻ります）、Mod固有の設定（FPS・決定ボタン）はゲームセーブディレクトリ内の `LoLS_mod.cfg` に自動保存されます。
- **戦闘・イベントボイスの音圧補正** — VorbisチャンネルのRMS計測とピーク余裕上限による双方向の音量補正に加え、32-bit floatマスターソフトリミッターで音量オーバーフローによる音割れを防止します。

---

## ゲーム内スクリーンショット

| 設定 (日本語 — `7680×4320` 8K, `60 FPS`, 日本式決定) | 設定 (英語 — `1280×800`, `60 FPS`, 日本式決定) |
| :---: | :---: |
| ![ゲーム内設定 日本語 8K](docs/images/settings-ja-8k.jpg) | ![ゲーム内設定 英語 1280x800](docs/images/settings-en-1280x800.jpg) |
| **16:10 比率維持拡大（背景＆NPC立ち絵）** | **16:10 中央配置HUD＆パーティー枠** |
| ![16:10 NPCシーン比率維持拡大](docs/images/ingame-aspect-fill-npc.jpg) | ![16:10 HUDおよびパーティー画面](docs/images/ingame-16-10-hud.jpg) |

---

## インストール手順

プログラミングの知識やPythonの導入、手動でのファイルコピーは一切不要です。インストーラーがSteamのゲームフォルダを自動で検出し、変更前に安全なバックアップ（`LoLS_win32.exe.bak`）を自動作成します。

> **始める前に:** Steamで **Wizardry: Labyrinth of Lost Souls**（Wizardry 囚われし魂の迷宮）がインストール済みであり、**現在ゲームが起動していないこと**を確認してください。

---

### ステップ 1：インストーラーをダウンロードする

1. GitHubの [**Releases**](../../releases) ページを開きます（リポジトリ右側のサイドバーにある **Releases** からも開けます）。
2. 最新リリースの **Assets** 一覧から、お使いの環境に合ったファイルを1つダウンロードします：
   - **Windows：** `WizLoLS-Installer-win64.exe`
   - **Steam Deck / Linux：** `WizLoLS-Installer-x86_64.AppImage`

---

### ステップ 2：インストーラーを起動する

お使いの環境の手順に沿って開いてください：

#### Windows の場合
1. **ダウンロード** フォルダを開き、`WizLoLS-Installer-win64.exe` をダブルクリックします。
2. **「Windows によって PC が保護されました」**（SmartScreen）の画面が出た場合：
   - **詳細情報** をクリックし、**実行** をクリックしてください。（*署名のない個人制作ツールで表示される警告です。すべてのソースコードと自動ビルド手順はこのリポジトリ内で公開されています。*）

#### Steam Deck の場合
1. **デスクトップモード** に切り替えます：**STEAMボタン** → **電源** → **デスクトップに切り替え**。
2. タスクバーの青いフォルダアイコン（**Dolphin** ファイルマネージャー）から **Downloads** フォルダを開きます。
3. 実行を許可します（初回のみの操作）：
   - `WizLoLS-Installer-x86_64.AppImage` を **右クリック** → **プロパティ** → **パーミッション** タブ → **実行可能** にチェック → **OK** をクリックします。
4. `WizLoLS-Installer-x86_64.AppImage` をダブルクリックします（確認が出たら **実行** をクリック）。

#### デスクトップ Linux の場合
1. 実行権限を付与します：`WizLoLS-Installer-x86_64.AppImage` を **右クリック** → **プロパティ** → **アクセス権 / パーミッション** → **プログラムとして実行可能** をオンにします（または端末で `chmod +x WizLoLS-Installer-x86_64.AppImage` を実行）。
2. `WizLoLS-Installer-x86_64.AppImage` をダブルクリックして起動します。

---

### ステップ 3：Modを導入する

1. **ゲームのパスを確認する：** インストーラーが起動すると、Steamを自動スキャンして **1. ゲーム実行ファイル** 欄にパスが自動入力されます（*日本語OSでは自動で日本語表示になりますが、右上の **English** / **日本語** ボタンでいつでも言語を切り替えられます*）。
   - 右側のバッジが **`有効なEXE`**（更新時は **`適用済み`**）になっていれば、そのまま次の手順へ進みます。
   - 自動検出されなかった場合は、**参照...** をクリックしてゲームフォルダ内の `LoLS_win32.exe` を選択してください：
     - *最も簡単な見つけ方：* **Steam** を開く → **Wizardry: Labyrinth of Lost Souls** を右クリック → **管理** → **ローカルファイルを閲覧**。
     - *よくある保存先：*
       - **Windows：** `C:\Program Files (x86)\Steam\steamapps\common\Wizardry Labyrinth of Lost Souls\LoLS_win32.exe`
       - **Steam Deck（microSDカード）：** `/run/media/deck/<SDカード名>/steamapps/common/Wizardry Labyrinth of Lost Souls/LoLS_win32.exe`
       - **Steam Deck / Linux（内蔵ストレージ）：** `~/.local/share/Steam/steamapps/common/Wizardry Labyrinth of Lost Souls/LoLS_win32.exe`
2. **Modを導入 / 更新** ボタンをクリックします。
3. しばらく待ち、**「処理が正常に完了しました！」** のダイアログが表示され（バッジが緑色の **`適用済み`** に変わります）、完了したらインストーラーを閉じます。

---

### ステップ 4：ゲームを起動して設定する

1. いつも通り Steam から **Wizardry: Labyrinth of Lost Souls** を起動します（*Steam Deck でゲームモードに戻りたい場合は、デスクトップ上の **Return to Gaming Mode** をダブルクリックしてください*）。
2. ゲーム内のメニューから **Settings（設定）** を開きます。
3. **Resolution**（Steam Deck なら `1280×800`、最大8Kまで）、**FPS**（`30 FPS` / `60 FPS` / `120 FPS` / `Uncapped`）、**Borderless**、**Confirm Button**（`Western` / `Japanese`）をお好みに合わせて変更します。
4. 設定画面内の **Save** を選択して保存します。

---

### アンインストール / 元の状態に戻す方法

1. ゲームが起動している場合は終了します。
2. もう一度インストーラーを開き、`LoLS_win32.exe` が選択されていることを確認して **オリジナルに戻す** をクリックします。
3. バックアップ（`LoLS_win32.exe.bak`）から元の実行ファイルが復元され、`LoLS_mod.dll` も削除されます。（*Steam側のゲームを右クリック → **プロパティ → インストール済みファイル → ゲームファイルの整合性を確認** でも元に戻せます。*）

<details>
<summary>上級者向け：ソースからの起動・コマンドライン（CLI）実行</summary>

- **ソースからGUI起動：** `python3 -m installer` または `python3 installer_ui.py`
- **CLIでインストール：** `./WizLoLS-Installer-x86_64.AppImage --exe "/path/to/LoLS_win32.exe"`
- **CLIで復元：** `./WizLoLS-Installer-x86_64.AppImage --exe "/path/to/LoLS_win32.exe" --restore`

</details>

---

## C++ Mod・AppImage の再ビルド（開発者向け）

- **`LoLS_mod.dll` の再ビルド**（`wizdecomp-mingw` distrobox 内）：
  ```bash
  distrobox enter wizdecomp-mingw -- cmake --build mod/build
  ```
- **AppImage の再ビルド**（Linux）：
  ```bash
  ./installer/packaging/build_appimage.sh
  ```
- **Windows EXE の再ビルド**（Windows、`pyinstaller` + `pillow` が必要）：
  ```powershell
  python installer/packaging/build_windows.py
  ```
- **CI＆リリース：** `v*` タグをプッシュすると [`.github/workflows/release.yml`](.github/workflows/release.yml) が実行され、`LoLS_mod.dll` のビルド、Linux/Windows のテスト実行、`WizLoLS-Installer-x86_64.AppImage` と `WizLoLS-Installer-win64.exe` の GitHub Release への添付を自動で行います。

---

## プロジェクト構成

| ファイル / フォルダ | 説明 |
|---------------------|------|
| `WizLoLS-Installer-x86_64.AppImage` | 単体動作する Linux 用 GUI インストーラー実行ファイル |
| `installer/` | インストーラー本体（`backend.py`, `cli.py`, `config.py`, `i18n.py`, `styles.py`, `ui/`, `assets/`, `packaging/`） |
| `installer_ui.py` | ルートから `installer` を呼び出す後方互換ランチャー |
| `mod/` | 32-bit C++ 拡張Modのソースコード（`LoLS_mod.dll`） |
| `enhancer/` | 単体 PE32 バイナリパッチモジュール |
| `REVERSE_ENGINEERING_AND_CHANGES.md` | リバースエンジニアリングの解析ログ、メモリアドレス、`LoLS_mod.dll` フックの技術記録（英語） |
| `tests/` | PEパッチ・Modオフセット・バックエンド・GTK UI の自動ユニットテスト |

---

## クレジット＆ライセンス

`LoLS_win32.exe`（Steam版 / App ID `948640`）の解析に基づいています。  
開発：株式会社アクワイア（ACQUIRE Corp.） / 販売：XSEED Games / Marvelous USA, Inc.  
「Wizardry」は株式会社ドリコムの登録商標です。

本リポジトリに含まれる Mod のソースコード・インストーラー・各種ツールは [MIT License](LICENSE) のもとで公開されています。ゲーム本体のバイナリおよびアセットの権利は各権利者に帰属します。
