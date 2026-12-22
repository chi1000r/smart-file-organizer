# Smart File Organizer

PC の中のファイルを、名前（拡張子）と内容から理解して、AI で自動分類・整理するためのオープンソースソフトウェアです。Windows 10 / 11 での利用を想定しています。

このプロジェクトは **プライバシー重視** です。ファイルの中身を外部のサービスに送りません。AI モデルは初回だけダウンロードし、その後はこの PC の中（ローカル）で動きます。

> **今の段階（第2段階）でできること**
> 指定したフォルダの中のファイルを一覧にし、拡張子で分類して、整理したら「どのフォルダに入るか」を画面に表示します。**ファイルの移動はまだ行いません（ドライラン）**。安心して試せます。

---

## 1. はじめに知っておくこと

- このソフトは「コマンド（文字で命令する道具）」で操作します。黒い画面（PowerShell）を使いますが、下の手順をコピー＆ペーストすれば動きます。
- 最初は **ファイルを一切移動しません**。表示された結果を見て「こんなふうに分類されるのか」を確認する段階です。
- ファイルの移動機能は次の段階（第3段階）で追加します。そのときも、必ずあなたが確認してから移動し、元のファイルは削除しません。

## 2. 必要なもの

| 必要なもの | 説明 |
| --- | --- |
| Windows 10 または 11 | 想定環境です（Linux や macOS でも動きます） |
| Python 3.12 | プログラムを動かす土台です |
| PowerShell | Windows に最初から入っている黒い画面のアプリです |
| インターネット接続 | 初回のライブラリ導入だけに必要です |

VS Code は必須ではありません。メモ帳でもテキストは見られますが、コードを見やすく表示したい場合は VS Code を入れると便利です。

### Python が入っているか確認する

スタートメニューで「PowerShell」と入力して開き、次のコマンドを入力して Enter を押します。

```powershell
py -3.12 --version
```

`Python 3.12.x` のように表示されれば準備完了です。

表示されないときは、[Python 公式サイト](https://www.python.org/downloads/) から Python 3.12 をインストールしてください。インストール画面の **「Add python.exe to PATH」にチェックを入れる** のを忘れないでください。インストール後、PowerShell を一度閉じて開き直してから確認します。

## 3. セットアップ（最初の1回だけ）

### 手順 1: プロジェクトのフォルダを用意する

このプロジェクトのフォルダ（`smart-file-organizer`）を、たとえば `C:\Users\<ユーザー名>\Documents\smart-file-organizer` に置きます。

- 配布された zip ファイルを受け取った場合は、右クリック →「すべて展開」で展開し、中身の `smart-file-organizer` フォルダを上の場所へ移動してください。
- 今後 GitHub で公開したあとは、`git clone` で同じことができます（第6段階で対応）。

`<ユーザー名>` は自分の PC のユーザー名に読み替えてください。PowerShell では `$HOME` が `C:\Users\<ユーザー名>` の代わりになります。

### 手順 2: プロジェクトのフォルダへ移動する

```powershell
cd "$HOME\Documents\smart-file-organizer"
```

`ls` と入力して、`README.md` や `pyproject.toml` などのファイルが表示されれば正しい場所にいます。

### 手順 3: 仮想環境（このプロジェクト専用の Python の箱）を作る

```powershell
py -3.12 -m venv .venv
```

次に、作った仮想環境を有効にします。

```powershell
.\.venv\Scripts\Activate.ps1
```

プロンプトの行の先頭に `(.venv)` と表示されれば成功です。

> **エラー「このシステムではスクリプトの実行が無効になっているため、...」が出たとき**
> 次のコマンドを1回だけ実行してから、もう一度 `Activate.ps1` を実行してください。
>
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```

### 手順 4: 必要なライブラリをインストールする

```powershell
python -m pip install --upgrade pip
pip install -e .
```

`-e` は「このフォルダのプログラムを、どこからでも `smart-file-organizer` コマンドで呼べるようにする」という意味です。

テストやコード品質チェックに使う道具（pytest と Ruff）も入れる場合は、こちらを実行します。

```powershell
pip install -e ".[dev]"
```

`.[dev]` は PowerShell では引用符 `"` で囲んでください。

## 4. 使い方（ドライラン）

整理したいフォルダを指定して、分類結果を表示します。たとえばデスクトップを調べたいときは次のように入力します。

```powershell
smart-file-organizer classify "$HOME\Desktop"
```

または、コマンドを登録せずに動かす場合はこちらでも同じです。

```powershell
python -m smart_file_organizer classify "$HOME\Desktop"
```

### 出力の見方（例）

```text
=== Smart File Organizer（ドライラン） ===
対象フォルダ: C:\Users\sato\Desktop
サブフォルダも検索: はい
見つかったファイル: 3 件

※ この画面は整理の「計画」です。ファイルはまだ移動されません。

[文書] 1 件
  report.pdf (1.2 KB, 2026-12-01 10:00) → 移動先(予定): 文書/ | 確信度 1.00 | 拡張子「.pdf」は「文書」に該当します

[画像] 1 件
  photo.jpg (245.3 KB, 2026-12-02 09:30) → 移動先(予定): 画像/ | 確信度 1.00 | 拡張子「.jpg」は「画像」に該当します

[未分類] 1 件
  memo.xyz (0.1 KB, 2026-12-03 14:00) → 移動先(予定): 保留 | 確信度 0.00 | 拡張子「.xyz」に対応する分類ルールがありません

--- まとめ ---
  文書: 1 件 → 移動先(予定): 文書/ フォルダ
  画像: 1 件 → 移動先(予定): 画像/ フォルダ
  未分類: 1 件 → 移動先(予定): なし（手動で確認してください）
  合計: 3 件（移動予定: 2 件 / 保留: 1 件）
```

- **移動先(予定)** … 第3段階で移動機能を付けたときに、どこへ入るかを表す予定地です。
- **保留** … 拡張子から判断できなかったファイルです。無理に分類しません。
- **確信度** … その分類にどれだけ自信があるか（0.0〜1.0）。将来の AI 分類では、ここが低いファイルを保留にします。

### オプション

| オプション | 説明 |
| --- | --- |
| `--no-recursive` | サブフォルダの中は調べません（指定フォルダの直下だけ） |
| `--json` | 結果を JSON 形式で表示します（他のプログラムと連携するときに便利） |
| `--version` | バージョンを表示します |

例:

```powershell
smart-file-organizer classify "$HOME\Downloads" --no-recursive
smart-file-organizer classify "$HOME\Downloads" --json
```

### 文字化けするとき

PowerShell の画面で日本語が文字化けする場合は、次の2行を実行してからコマンドを実行してください。

```powershell
chcp 65001
$env:PYTHONUTF8 = "1"
```

## 5. 分類されるカテゴリ

拡張子（大文字・小文字は区別しません）で分類します。

| カテゴリ | 主な拡張子 |
| --- | --- |
| 文書 | `.txt` `.md` `.pdf` `.doc` `.docx` `.xls` `.xlsx` `.ppt` `.pptx` `.odt` `.ods` `.odp` `.rtf` `.csv` `.epub` |
| 画像 | `.jpg` `.jpeg` `.png` `.gif` `.bmp` `.webp` `.tif` `.tiff` `.svg` `.heic` `.psd` `.raw` |
| 動画 | `.mp4` `.mov` `.avi` `.mkv` `.wmv` `.webm` `.flv` `.m4v` `.mpg` `.mpeg` |
| 音声 | `.mp3` `.wav` `.flac` `.aac` `.ogg` `.m4a` `.wma` `.mid` `.midi` |
| 圧縮ファイル | `.zip` `.rar` `.7z` `.tar` `.gz` `.bz2` `.xz` `.lzh` |
| プログラム | `.py` `.js` `.ts` `.java` `.c` `.h` `.cpp` `.cs` `.go` `.rs` `.rb` `.php` `.swift` `.kt` `.html` `.css` `.json` `.xml` `.yaml` `.yml` `.toml` `.ini` `.sql` `.sh` `.ps1` `.bat` `.cmd` など |
| 実行ファイル | `.exe` `.msi` `.dll` `.com` `.apk` `.appimage` `.deb` `.rpm` |
| 未分類 | 上の表にない拡張子、または拡張子のないファイル |

分類のルールは `src/smart_file_organizer/core/classifier.py` の `CATEGORY_EXTENSIONS` にまとめてあります。対応する拡張子を増やしたいときは、ここに1行追加します。

## 6. テストとコード品質チェック

開発用の道具を入れたあと（`pip install -e ".[dev]"`）、次のコマンドで動作確認ができます。

```powershell
pytest
```

すべてのテストが通ると、最後に `6 passed` のように表示されます。

コードの書き方に問題がないかチェックするには、Ruff を使います。

```powershell
ruff check .
ruff format --check .
```

何も表示されずに終われば問題ありません。

## 7. 安全ルール（このプロジェクトで必ず守ること）

- 最初はファイルを移動せず、分類結果の表示だけ（ドライラン）。
- ファイルを移動するのは、ユーザーが確認したあとだけ。元のファイルは削除しない。
- 移動先に同じ名前のファイルがあるときは上書きしない。
- 行った移動は履歴として保存する。
- AI が自信を持って分類できないファイルは、無理に分類せず「保留」にする。
- ファイルの中身や個人情報を外部に送らない。AI モデルや個人データを GitHub に載せない。

## 8. フォルダ構成と各ファイルの役割

```text
smart-file-organizer/
├─ README.md                 この説明書
├─ LICENSE                   ライセンス（MIT）
├─ pyproject.toml            プロジェクトの設定（名前・必要な部品・ツール設定）
├─ data/                     履歴や設定を保存する場所（中身は公開しない）
├─ src/smart_file_organizer/
│  ├─ main.py                アプリの起動口
│  ├─ cli/commands.py        コマンドの画面表示と引数の受け取り
│  ├─ core/
│  │  ├─ scanner.py          フォルダの中のファイル一覧を作る
│  │  ├─ classifier.py       拡張子からカテゴリを判定する
│  │  ├─ organizer.py        分類結果から移動の計画を作る
│  │  └─ file_analyzer.py    ファイルの内容から文章を取り出す（第4段階で実装）
│  ├─ ai/                    ローカル AI モデルの処理（第4段階で実装）
│  ├─ database/db.py         履歴と設定の保存（第3段階で実装）
│  └─ gui/window.py          画面（GUI）（第5段階で実装）
└─ tests/                    自動テスト（pytest）
```

### 初心者向け: 処理の流れ

1. `scanner.py` が、指定フォルダの中を探してファイルの一覧を作ります。
2. `classifier.py` が、それぞれのファイルの拡張子を見てカテゴリを決めます。
3. `organizer.py` が、カテゴリから「移動するならこのフォルダ」という計画を作ります（まだ動かしません）。
4. `cli/commands.py` が、その計画を読みやすい形で画面に表示します。

## 9. 困ったとき

| 表示・症状 | 対処 |
| --- | --- |
| `smart-file-organizer` は認識されません | 仮想環境が有効か（先頭に `(.venv)` が出ているか）確認し、`pip install -e .` をやり直します。代わりに `python -m smart_file_organizer classify ...` でも動きます。 |
| `Activate.ps1` を実行できない | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` を1回実行してから再試行します。 |
| `py` が見つからない | `python --version` で 3.12 が出るか確認します。出なければ Python をインストールし直し、「Add python.exe to PATH」にチェックします。 |
| 日本語が文字化けする | `chcp 65001` と `$env:PYTHONUTF8 = "1"` を実行してから、もう一度コマンドを実行します。 |
| 「フォルダが見つかりません」と出る | パスを `"` で囲み、スペルを確認します。`$HOME\Desktop` のように PowerShell の変数を使うと確実です。 |
| 「アクセスが拒否されました」と出る | 権限のないフォルダです。自分の書類フォルダなど、権限のあるフォルダを指定してください。 |

## 10. 今後の開発予定

| 段階 | 内容 | 状態 |
| --- | --- | --- |
| 第1〜2段階 | 環境構築、ファイル一覧、拡張子分類、ドライラン表示、テスト、README | 完了（このファイルの内容） |
| 第3段階 | 安全な整理実行（フォルダ作成、移動、エラー処理、SQLite への履歴保存） | これから |
| 第4段階 | ローカル AI による内容分析・分類、信頼度表示、分類の修正 | これから |
| 第5段階 | GUI（PySide6）での操作 | これから |
| 第6段階 | GitHub での公開、ライセンス・テスト整備 | これから |

## 11. ライセンス

MIT ライセンスです。詳しくは [LICENSE](LICENSE) を読んでください。誰でも無料で使え、改良して公開できます。
