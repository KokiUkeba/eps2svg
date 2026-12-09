# eps2svg

EPS ファイルを SVG に一括変換する Windows 向けツールです。

変換の流れ: EPS →（Ghostscript）→ PDF →（Inkscape）→ SVG

## 必要なもの

- Python 3（標準ライブラリのみ使用）
- [Ghostscript](https://www.ghostscript.com/)（TeX Live 同梱版でも可）
- [Inkscape](https://inkscape.org/) 1.x

Ghostscript と Inkscape は PATH または標準のインストール先から自動で探します。

## 使い方

- **GUI**: `eps2svg.bat` をダブルクリック → フォルダを選んで「変換開始」
- **ドラッグ＆ドロップ**: EPS ファイルやフォルダを `eps2svg.bat` に落とす
- **コマンドライン**:

  ```
  python eps2svg.py <フォルダ or EPSファイル> ... [-o 出力フォルダ] [--text-to-path]
  ```

出力先を指定しない場合、SVG は EPS と同じフォルダに保存されます。

## 文字の扱い

- 標準: 文字は編集可能な `<text>` として残します。PostScript のフォント名（`Times-Roman` など）は
  `Times New Roman` などの一般的なフォント名に置き換えます。
- `--text-to-path`（GUI ではチェックボックス）: 文字をパス（アウトライン）に変換します。
  フォントの有無に関係なく見た目が固定されます。
