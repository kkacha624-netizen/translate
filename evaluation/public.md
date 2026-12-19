# 公開論文の英日翻訳評価

[ParaNatCom](https://www2.nict.go.jp/astrec-att/member/mutiyama/paranatcom/) の Nature Communications 抄録181件で、従来の M2M100 と高品質モードを比較した。平均 COMET は **0.8390 → 0.8989**。高品質モードが上回ったのは158件、下回ったのは20件、同点は3件だった。

| 自動評価 | M2M100 | 高品質モード | 差（高品質 − 従来） | 差の95%区間 |
|---|---:|---:|---:|---:|
| COMET ↑ | 0.8390 | 0.8989 | +0.0599 | +0.0491 〜 +0.0708 |
| 日本語 BPC ↓ | 3.8115 | 3.0197 | −0.7918 | −0.8746 〜 −0.7117 |
| corpus chrF2 ↑ | 35.87 | 43.76 | +7.88 | 算出対象外 |

[集計 JSON](public-results.json) に丸め前に近い値を掲載した。各指標で baseline は M2M100、high は高品質モード。配列は従来、高品質の順。文字数には最後に人手訳を追加した。

## 比較条件

- [事前に固定した仕様](../docs/requirements.md)はコミット ff2a1e8。自作24文の評価後に実施した外部評価であり、今回の比較のために辞書やプロンプトは変更していない。
- ParaNatCom 20201127 版。原文と翻訳会社1の日本語訳からタイトルを除外した。英語は文末記号と空白の後に大文字が続く位置で、日本語は句点・疑問符・感嘆符で分割した。文数がそろう181件を全211件から選び、1論文につき冒頭1文を採用した。抄録単位の対訳を機械的に対応付けたため誤対応の可能性がある。
- WSL、RTX 5070 Ti、M2M100 418M int8、Ollama の TranslateGemma 12B Q4_K_M（c2f9a9ca1ec7）。高品質モードは TranslateGemma を優先し、構造検証が不合格のときに M2M100 も使う。両構成に同じ英文と用語集を与え、参照訳は推論に渡さない。従来版で原文のまま残った1件も含めた。高品質モードの未置換は0件。
- 文スコアを小数6桁の固定小数点に変換。Lean で予定 PMID と両構成の対応、差の合計、増減・同点数を検証した。論文単位で対応のある差を復元抽出し、平均差の2.5・97.5百分位を算出した（NumPy、乱数シード2026、1万回）。この区間は標本内の変動を表し、モデルの再実行差や人間の採点誤差は含まない。

## 指標の読み方

[COMET-22](https://huggingface.co/Unbabel/wmt22-comet-da) は原文・機械訳・人手参照訳を入力して訳質を推定する。意味の保持を含む総合的な品質の目安であり、値は正答率ではない。chrF2 は空白を除いた文字列の重なりを測る。

[rinna の日本語 GPT-2 small](https://huggingface.co/rinna/japanese-gpt2-small) では、文頭記号から文末記号までの負対数尤度をビットに換算し、元の文字数で割った BPC を文ごとに平均した。低いほどモデルが続きを予測しやすい。166件で低下、12件で上昇、3件で同点。人手訳は3.6561で、高品質モードより高かった。平均文字数は従来62.38、高品質68.41、人手57.22。定型表現、長さ、表記、専門語の頻度も影響するので、人間が感じる自然さの優劣をこの数値だけで断定できない。

両指標が改善したのは148件。18件では BPC が下がっても COMET は低下した。例えば PMID 29162810 は専門語の訳し分けに問題が残った。化学式の HTML タグや下付き文字の表現差もあり、個別の低下は訳文と原文の対読が必要。冒頭文だけを対象とした結果から、段落間の一貫性や数式を含む論文全体の精度は判断できない。学習データとの重複も不明。

## 追加検証として参照訳を変更

主評価の後に、同じ判定で3社の訳がそろった108論文を抽出した。機械訳は変更せず、各社の訳を単独の参照訳として採点した。3条件とも平均差の区間は正だった。同一の英文と出力を使った感度分析であり、独立した324件の評価としては扱わない。

| 参照訳 | M2M100 | 高品質モード | COMET 差 | 95%区間 |
|---|---:|---:|---:|---:|
| 会社1 | 0.8384 | 0.8930 | +0.0546 | +0.0409 〜 +0.0691 |
| 会社2 | 0.8294 | 0.8903 | +0.0609 | +0.0471 〜 +0.0758 |
| 会社3 | 0.8295 | 0.8919 | +0.0624 | +0.0484 〜 +0.0779 |

## 再現手順

README の翻訳環境と両モデルを準備してから、リポジトリ直下で実行する。評価用の依存関係を別の仮想環境に入れる。初回は重みとライブラリの取得に数 GB 必要。

```bash
uv run python scripts/fetch_public.py
uv run python -m translate.public_eval .model/para.zip .model/public
uv venv --python 3.12 ~/.cache/translate-eval
uv pip install --python ~/.cache/translate-eval/bin/python -r evaluation/public-requirements.txt
HF_HUB_OFFLINE=1 PYTHONPATH=src ~/.cache/translate-eval/bin/python scripts/score_public.py --out .model/reproduction.json
```

取得物は [マニフェスト](public-files.json) の SHA-256 で確認する。COMET の回帰モデルに配布チェックポイントを読み込み、バッチ8の評価モードで実行する。個別訳と文単位のスコアは .model/public 以下にだけ保存する。通常の CI は数学的な集計と公開値の整合を検査する。実モデルの再推論は上記手順で行う。

## 出典

Masao Utiyama (2019), [ParaNatCom — Parallel English-Japanese abstract corpus made from Nature Communications articles](https://www2.nict.go.jp/astrec-att/member/mutiyama/paranatcom/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。原資料は米国国立医学図書館（NLM）の PubMed。NLM による推奨を意味しない。本文の文分割・選択、機械翻訳、集計は本プロジェクトによる。
