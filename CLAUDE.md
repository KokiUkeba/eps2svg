# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 概要

EPS を SVG に一括変換する Windows 向けツール。本体は `eps2svg.py` 1 ファイルで、Python 標準ライブラリのみを使う。
外部プログラムとして Ghostscript（TeX Live 同梱版でも可）と Inkscape 1.x が必要。

## コマンド

ビルド・lint・自動テストはない。

```
python eps2svg.py                                                          # GUI
python eps2svg.py <フォルダ or EPSファイル> ... [-o 出力フォルダ] [--text-to-path]   # CLI
```

動作確認は、サンプル EPS を実際に変換して行う。文字の扱いはモードで処理が分かれるので、標準と `--text-to-path` の両方を試す。
`-o` を省略すると SVG は EPS と同じ場所に書かれ、同名のファイルは上書きされる。
CLI の終了コードは、全件成功なら 0、1 件でも失敗するか EPS が見つからなければ 1。

`.gitignore` で `*.eps` / `*.svg` / `*.pdf` を除外しているため、サンプルを置いても `git status` には出ない。

## 構成

変換の流れ: EPS →（Ghostscript、`-dEPSCrop` で切り抜き）→ 一時 PDF →（Inkscape）→ SVG →（標準モードのみ `fix_font_names`）

- 入口は GUI（引数なし）、CLI、`eps2svg.bat`（ダブルクリックで GUI、ドラッグ＆ドロップで CLI）の 3 つ。GUI と CLI はどちらも `collect_eps` → `convert_all` → `convert` を通る。
- `convert_all` は進捗を `log` コールバックに渡す（CLI は `print`、GUI はログ欄）。1 件失敗しても残りの変換は続ける。
- GUI の変換は別スレッドで動く。ワーカーから tkinter を触るときは `root.after` を経由する。

## 変更時の注意

- **文字の扱い**: 標準モードは Inkscape の `--pdf-font-strategy=keep` で `<text>` を残し、PostScript フォント名を `PS_FONTS` で一般的なフォント名に置き換える。`--text-to-path` は `draw-missing` と `--export-text-to-path` でアウトライン化し、フォント名の置換は行わない。
- **`gs_env`**: TeX Live 同梱の Ghostscript は `GS_LIB` を設定しないと動かない。Ghostscript は必ずこの環境変数付きで呼ぶ。
- **外部コマンド**は `run()` 経由で実行する。コンソールウィンドウの抑止と、失敗時の例外化をここで行っている。
- フォルダ指定時は直下の `*.eps` だけが対象で、サブフォルダは見ない。
- オプションや使い方を変えたら、`README.md` と `eps2svg.py` 冒頭の docstring も合わせて更新する。
