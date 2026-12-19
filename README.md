# latextranslate | 英語論文を日本語で読む

arXiv の LaTeX ソースをローカル CPU で翻訳する CLI です。図や数式、引用キーをモデルに書き直させず、訳文を採用する処理を Lean 4 で実装・証明しています。出力は元のファイル構成を保った UTF-8 の LaTeX プロジェクトです。

## 最小例

[サンプル](examples/paper/main.tex)を M2M100 で処理した結果の一部です。

```diff
-\section{Results}
-The model learns from examples.
+\section{結果}
+モデルは例から学びます。
 \begin{figure}[h]
 \centering
 \fbox{\rule{0pt}{12mm}\rule{20mm}{3mm}}
 \caption{Training data}\label{fig:data}
 \end{figure}
```

図環境はキャプションごと保存します。式番号や引用番号は元の LaTeX コマンドに委ねます。

## 実行方法

WSL Linux、Python 3.12、uv、Lean 4.19.0 で確認しました。uv と elan を導入し、リポジトリ直下で実行してください。

```bash
uv sync --locked
lean --version
uv run python scripts/fetch_model.py
uv run latextranslate --source examples/paper --output out-ja
uv run python scripts/audit.py examples/paper out-ja
```

初回に [M2M100 418M の int8 版](https://huggingface.co/jncraton/m2m100_418M-ct2-int8) 約 496 MB を取得し、4 ファイルの SHA-256 を照合します。モデルの保存先は `.model/m2m` です。準備後はローカルフォルダをオフラインで翻訳できます。

```bash
uv run latextranslate --arxiv 1706.03762 --output attention-ja
uv run latextranslate --source ./paper --output paper-ja
```

- 出力先には原本の外にある未作成のパスを指定します。
- `--arxiv` は arXiv に ID を送り、ソースを取得します。新形式 ID とバージョン指定に対応します。
- `--model DIR` で同形式の M2M100 を指定できます。任意のローカル Ollama モデルは `--ollama モデル名` で指定します。こちらは利用者がローカル推論の設定を確認してください。接続先は 127.0.0.1 の 11434 番です。
- 出力の `unchanged` は採用できず原文を残した本文片の数です。全件が原文のままなら書き出しを中止します。

## 検証結果

[Attention Is All You Need](https://arxiv.org/abs/1706.03762) のソースで、TeX 10 ファイルの本文 265 片を処理しました。独立した照合スクリプトで次の一致を確認しました。

| 照合対象 | 一致件数 |
| --- | ---: |
| 図環境 | 6 |
| 画像の読み込み指定 | 9 |
| 数式 | 308 |
| 参照・引用・ラベル・文献項目 | 174 |
| 画像やスタイル等の非 TeX ファイル | 13 |

件数は正規表現で検出した範囲です。翻訳精度は別途確認が必要です。例えば encoder-decoder の誤訳を観察しました。数式や引用で文が分かれるため、前後の係り受けも崩れることがあります。

## 設計と保証範囲

[仕様](docs/requirements.md) → [Lean の実装と証明](src/translate/Contract.lean) → [テスト](docs/testing.md) の順に追えます。[設計判断](docs/architecture.md)と[今後の課題](docs/roadmap.md)も記録しています。

Lean は分割済みの片について、固定片の保存と、生成結果・検証器・仕様の一致を証明します。Python の分割処理、モデルの意味理解、論文中の数式の正しさ、PDF の組版は証明範囲外です。

入力は UTF-8 の .tex を含むフォルダまたは tar 形式の arXiv ソースです。PDF 単体、独自の TeX 構文全般、任意のマクロ展開には対応していません。PDF 生成は行いません。原本によっては日本語フォントや LuaLaTeX 向けの設定が必要です。
