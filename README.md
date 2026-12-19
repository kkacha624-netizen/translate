# latextranslate | arXiv 論文を日本語 PDF で読む

英語の LaTeX 論文をローカルで翻訳する CLI です。用語集で訳語を指定でき、数式・図・引用キーを保持した日本語 PDF と編集可能な TeX 一式を出力します。訳語の選択と保存の可否を Lean 4 で判定します。

## 翻訳前後の PDF

| 英語の原文 | 日本語版（標準モード） |
| --- | --- |
| ![原文の図と損失関数](examples/proof-original.png) | ![本文を日本語に翻訳し、図と式番号を保持した結果](examples/proof-translation.png) |

[サンプル原稿](examples/paper/main.tex) に [用語集](examples/terms.tsv) を適用した実行例です。図のキャプションは原文を残し、本文から図 1 と式 (1) を参照できます。[照合スクリプト](scripts/audit.py) で、図環境 1 件、数式 1 件、ラベルと参照計 4 件の一致を確認しました。

## 翻訳品質

[公開データ ParaNatCom を使った評価](evaluation/public.md)で、Nature Communications の181論文から抄録の冒頭文を1文ずつ抽出しました。高品質モードでは従来の M2M100 に比べて平均 COMET が **0.8390 → 0.8989** に上がりました。論文ごとに対応付けた平均差の95%区間は +0.0491 〜 +0.0708 です。

| 指標 | M2M100 | 高品質モード |
|---|---:|---:|
| COMET ↑ | 0.8390 | 0.8989 |
| 日本語 GPT-2 の bits/character ↓ | 3.8115 | 3.0197 |
| chrF2 ↑ | 35.87 | 43.76 |

日本語モデルの予測しやすさを流暢さの補助指標にしました。3社の参照訳を切り替えた108論文の追加検証、訳質が下がった例、評価の限界と再現手順をレポートにまとめています。

[同じ24文を用いた比較](evaluation/README.md)で、高品質モードは従来の M2M100 と比べて chrF2 が 34.45 から 43.66 に、専門語の一致が 8 件から 21 件に、助詞や述語などの表現一致が 10 件から 19 件に改善しました。表現一致は自然さを評価するための補助指標です。

## 使い方

Linux / WSL で Python 3.12、uv、elan を用意します。PDF を作る場合は bubblewrap でユーザー名前空間を利用できる環境と、LuaLaTeX、和文フォント、Poppler が必要です。Ubuntu のパッケージ例です。

```bash
sudo apt install bubblewrap poppler-utils texlive-luatex texlive-lang-japanese texlive-latex-extra texlive-fonts-recommended
uv sync --locked
lean --version
uv run python scripts/fetch_model.py
ollama pull translategemma:12b
uv run latextranslate --arxiv 1706.03762 --glossary examples/terms.tsv --high-quality --pdf --output out-ja
```

高品質モードにはローカルで動作する Ollama と TranslateGemma 12B（今回の重みは約 8.1 GB）が必要です。文の検証に失敗したときは M2M100 で補完します。CPU のみで軽く試す場合は ollama pull と --high-quality を省けます。

生成物は **out-ja/translated.pdf** と原本と同じ相対パスの TeX、画像、スタイル等です。PDF が不要なら `--pdf` を外せます。出力先は原本の外にある未作成のパスにします。

初回は [M2M100 418M int8](https://huggingface.co/jncraton/m2m100_418M-ct2-int8) 約 496 MB を取得し、4 ファイルの SHA-256 を照合します。以後は手元のフォルダをオフラインで翻訳できます。付属の例で試す場合は次のように実行します。

```bash
uv run latextranslate --source examples/paper --glossary examples/terms.tsv --pdf --output demo-ja
uv run python scripts/audit.py examples/paper demo-ja
```

- `--arxiv` は新形式の ID と版指定を受け取り、arXiv から tar ソースを取得します。PDF 単体には対応しません。
- `--main sub/main.tex` で複数の主文書から選択できます。組版時に参照するファイルは主文書のディレクトリ以下に置いてください。
- `--model DIR` で同形式の重みを指定できます。ローカル Ollama は `--ollama モデル名` で選択できます。接続先は 127.0.0.1 の 11434 番です。サーバー側でもローカル推論を選択してください。

## 専門用語を登録する

[用語集](examples/terms.tsv) をコピーし、英語と日本語をタブ 1 個で区切って UTF-8 で保存します。先頭が # の行はコメントです。

```tsv
encoder	エンコーダ
encoder-decoder	エンコーダ・デコーダ
encoder-decoder architectures	エンコーダ・デコーダ構造
```

本文内で英字の大小を区別せず、左から単語境界を探し、同じ開始位置では最長の語句を採用します。訳語にはかな・漢字などが必要です。重複や TeX 特殊文字を含む訳語は拒否します。図はキャプションごと原文を維持します。

## 文脈を保つ仕組み

用語・数式・引用を番号付きの記号に置き換え、前後の英文を同じ入力にします。例えば The encoder uses $x$. は The ZX101Z uses ZX102Z. としてモデルに渡します。Lean が番号と訳文を検査し、エンコーダと $x$ を元の順に戻します。

記号が消えたり入れ替わったりした場合、別の記号で再試行し、長い文は節単位でも試します。最後の手段として検証済みの片単位処理を使います。未置換片の冒頭を標準エラーに出すため、非公開文書のログの共有には注意してください。

## 実論文での検証

[Attention Is All You Need](https://arxiv.org/abs/1706.03762) を取得して 高品質モードで **16 ページの PDF** を生成しました。以前「暗号化解除アーキテクチャ」と誤訳された箇所は「エンコーダ・デコーダ構造」に変わりました。TeX 10 ファイルを処理し、以前の未置換 6 箇所をすべて文脈付きで翻訳しました。

| 原本と翻訳後のソースの照合 | 一致件数 |
| --- | ---: |
| 図環境 | 6 |
| 画像の読み込み指定 | 9 |
| 数式 | 308 |
| 参照・引用・ラベル・文献項目 | 174 |
| 非 TeX ファイル | 13 |

件数は独立した照合スクリプトの検出範囲です。保護記号を含む 164 文のうち 155 文は文単位で採用しました。残り 9 文のうち 7 文で節ごとの再翻訳を行い、最終的に 6 区間で片単位の処理を使いました。今回の 686 対象片に未置換はありませんでした。用語集の変更で以前とは母数が異なります。語順や係り受けの誤りは残り得ます。

## 設計と検査

[受け入れ仕様](docs/requirements.md) → [Lean 実装と証明](src/translate/Contract.lean) → [回帰試験](docs/testing.md) の順に追えます。[設計判断](docs/architecture.md)と[今後の課題](docs/roadmap.md)も記録しています。

Lean は分割後の固定片保持、登録訳の優先、保護記号の順序と個数、検証器と仕様の一致、PDF 検査結果に対する公開判定を証明します。TeX の解析、辞書の検索、翻訳の意味、コンパイラやログ解析の正しさは証明範囲外です。LuaLaTeX と互換性のないテンプレート、追加パッケージが必要な論文、文献データの再生成が必要な論文では組版できない場合があります。
