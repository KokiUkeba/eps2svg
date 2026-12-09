"""EPS → SVG 一括変換ツール

変換の流れ: EPS --(Ghostscript)--> PDF --(Inkscape)--> SVG
  - Ghostscript で BoundingBox どおりに切り抜いた PDF を作る
  - Inkscape で PDF を SVG に書き出す（文字はテキストのまま残す）

使い方:
  GUI     : python eps2svg.py                 （引数なし。フォルダを選んで変換）
  CLI     : python eps2svg.py <フォルダ or EPSファイル> ... [-o 出力フォルダ] [--text-to-path]
"""

import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

# Windows でコンソールウィンドウを出さないためのフラグ
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def find_ghostscript():
    """Ghostscript の実行ファイルを探す"""
    for name in ("gswin64c", "gswin32c", "gs"):
        path = shutil.which(name)
        if path:
            return path
    # 標準インストール先（C:\Program Files\gs\gs*\bin）と TeX Live 同梱版
    candidates = glob.glob(r"C:\Program Files\gs\gs*\bin\gswin64c.exe")
    candidates += glob.glob(r"C:\texlive\*\tlpkg\tlgs\bin\gswin64c.exe")
    candidates.sort(reverse=True)  # 新しいバージョンを優先
    return candidates[0] if candidates else None


def find_inkscape():
    """Inkscape の実行ファイルを探す"""
    path = shutil.which("inkscape")
    if path:
        return path
    for p in (r"C:\Program Files\Inkscape\bin\inkscape.com",
              r"C:\Program Files\Inkscape\bin\inkscape.exe",
              r"C:\Program Files (x86)\Inkscape\bin\inkscape.exe"):
        if os.path.isfile(p):
            return p
    return None


def gs_env(gs):
    """TeX Live 同梱の Ghostscript は初期化ファイルの場所(GS_LIB)を指定しないと動かない"""
    env = os.environ.copy()
    root = os.path.dirname(os.path.dirname(gs))  # ...\tlgs
    init = os.path.join(root, "Resource", "Init")
    if os.path.isdir(init) and "GS_LIB" not in env:
        dirs = [init, os.path.join(root, "lib"), os.path.join(root, "Resource", "Font"),
                os.path.join(root, "kanji")]
        env["GS_LIB"] = ";".join(d for d in dirs if os.path.isdir(d))
    return env


def run(cmd, env=None):
    """外部コマンドを実行し、失敗したら例外を投げる"""
    result = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            creationflags=CREATE_NO_WINDOW, env=env)
    if result.returncode != 0:
        msg = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"{os.path.basename(cmd[0])} が失敗しました:\n{msg}")
    return result


# PostScript 標準フォント名 → (SVG の font-family, 太字, 斜体)
PS_FONTS = {
    "Times": "'Times New Roman',Times,serif",
    "Helvetica": "Arial,Helvetica,sans-serif",
    "Courier": "'Courier New',Courier,monospace",
    "Symbol": "Symbol",
}


def fix_font_names(svg_path):
    """font-family:Times-Roman のような PostScript 名を、どの環境でも表示できる名前に置き換える"""
    with open(svg_path, encoding="utf-8") as f:
        text = f.read()

    def repl(m):
        name = m.group(1).strip("'\"")
        base, _, style = name.partition("-")
        family = PS_FONTS.get(base)
        if family is None:
            return m.group(0)
        style = style.lower()
        out = f"font-family:{family}"
        if "bold" in style:
            out += ";font-weight:bold"
        if "italic" in style or "oblique" in style:
            out += ";font-style:italic"
        return out

    text = re.sub(r"font-family:([^;\"]+)", repl, text)
    # 太字指定が後から font-weight:normal で上書きされないよう、元の normal 指定は削除
    text = re.sub(r"font-weight:normal;(?=[^\"]*font-weight:bold)", "", text)
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(text)


def convert(eps_path, svg_path, gs, inkscape, text_to_path=False):
    """EPS ファイル1つを SVG に変換する"""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = os.path.join(tmp, "tmp.pdf")
        # 1) EPS → PDF（-dEPSCrop で BoundingBox に合わせて切り抜く）
        run([gs, "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER",
             "-sDEVICE=pdfwrite", "-dEPSCrop",
             f"-sOutputFile={pdf_path}", eps_path], env=gs_env(gs))
        # 2) PDF → SVG
        #    keep: 文字を <text> として残す / draw-missing: 文字をパス（アウトライン）にする
        strategy = "draw-missing" if text_to_path else "keep"
        cmd = [inkscape, pdf_path, "--pages=1", f"--pdf-font-strategy={strategy}",
               "--export-type=svg", "--export-plain-svg",
               f"--export-filename={svg_path}"]
        if text_to_path:
            cmd.append("--export-text-to-path")
        run(cmd)
    if not os.path.isfile(svg_path):
        raise RuntimeError("SVG ファイルが作成されませんでした")
    if not text_to_path:
        fix_font_names(svg_path)


def collect_eps(inputs):
    """引数（フォルダ or ファイル）から EPS ファイルの一覧を作る"""
    files = []
    for p in inputs:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.eps")))
        elif os.path.isfile(p):
            files.append(p)
        else:
            print(f"[スキップ] 見つかりません: {p}", file=sys.stderr)
    return files


def convert_all(eps_files, out_dir, text_to_path, log):
    """複数ファイルを変換し、(成功数, 失敗数) を返す"""
    gs, inkscape = find_ghostscript(), find_inkscape()
    if not gs:
        log("エラー: Ghostscript が見つかりません。インストールしてください。")
        return 0, len(eps_files)
    if not inkscape:
        log("エラー: Inkscape が見つかりません。インストールしてください。")
        return 0, len(eps_files)

    ok = ng = 0
    for eps in eps_files:
        dst_dir = out_dir or os.path.dirname(os.path.abspath(eps))
        os.makedirs(dst_dir, exist_ok=True)
        svg = os.path.join(dst_dir, os.path.splitext(os.path.basename(eps))[0] + ".svg")
        try:
            convert(eps, svg, gs, inkscape, text_to_path)
            log(f"[OK] {os.path.basename(eps)} → {svg}")
            ok += 1
        except Exception as e:
            log(f"[NG] {os.path.basename(eps)}: {e}")
            ng += 1
    log(f"完了: 成功 {ok} 件 / 失敗 {ng} 件")
    return ok, ng


# ---------------------------------------------------------------- GUI
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, scrolledtext

    root = tk.Tk()
    root.title("EPS → SVG 変換")
    root.geometry("680x420")

    default_dir = os.path.dirname(os.path.abspath(__file__))
    in_var = tk.StringVar(value=default_dir)
    out_var = tk.StringVar(value="")
    t2p_var = tk.BooleanVar(value=False)

    frm = tk.Frame(root, padx=10, pady=10)
    frm.pack(fill="x")

    tk.Label(frm, text="EPS フォルダ:").grid(row=0, column=0, sticky="w")
    tk.Entry(frm, textvariable=in_var, width=60).grid(row=0, column=1, padx=5)
    tk.Button(frm, text="参照...",
              command=lambda: in_var.set(filedialog.askdirectory(initialdir=in_var.get()) or in_var.get())
              ).grid(row=0, column=2)

    tk.Label(frm, text="出力フォルダ:").grid(row=1, column=0, sticky="w")
    tk.Entry(frm, textvariable=out_var, width=60).grid(row=1, column=1, padx=5)
    tk.Button(frm, text="参照...",
              command=lambda: out_var.set(filedialog.askdirectory() or out_var.get())
              ).grid(row=1, column=2)
    tk.Label(frm, text="（空欄なら EPS と同じフォルダに出力）", fg="gray").grid(row=2, column=1, sticky="w")

    tk.Checkbutton(frm, text="文字をパス（アウトライン）に変換する", variable=t2p_var
                   ).grid(row=3, column=1, sticky="w")

    log_box = scrolledtext.ScrolledText(root, height=14)
    log_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def log(msg):
        # 別スレッドから呼ばれるので after で GUI スレッドに渡す
        root.after(0, lambda: (log_box.insert("end", msg + "\n"), log_box.see("end")))

    def start():
        files = collect_eps([in_var.get()])
        if not files:
            log("EPS ファイルが見つかりません。")
            return
        btn.config(state="disabled")
        log(f"{len(files)} 件の EPS を変換します...")

        def worker():
            convert_all(files, out_var.get() or None, t2p_var.get(), log)
            root.after(0, lambda: btn.config(state="normal"))
        threading.Thread(target=worker, daemon=True).start()

    btn = tk.Button(frm, text="変換開始", width=12, command=start)
    btn.grid(row=4, column=1, pady=8)

    root.mainloop()


def main():
    if len(sys.argv) == 1:
        run_gui()
        return
    ap = argparse.ArgumentParser(description="EPS → SVG 一括変換")
    ap.add_argument("inputs", nargs="+", help="EPS ファイルまたはフォルダ")
    ap.add_argument("-o", "--out", help="出力フォルダ（省略時は EPS と同じ場所）")
    ap.add_argument("--text-to-path", action="store_true", help="文字をパスに変換する")
    args = ap.parse_args()
    files = collect_eps(args.inputs)
    if not files:
        print("EPS ファイルが見つかりません。", file=sys.stderr)
        sys.exit(1)
    _, ng = convert_all(files, args.out, args.text_to_path, print)
    sys.exit(1 if ng else 0)


if __name__ == "__main__":
    main()
