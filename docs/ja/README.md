# ableton-ear

[English](../../README.md) · 日本語

ableton-ear は、エージェントに Ableton Live の再生音や手元の WAV を聴かせて、ミックス、音色、グルーヴ、アレンジについて相談できるツールです。Codex では GPT-6.3 Astra が直接音を聴けるので、追加の API キーは要りません。[Producer Pal](https://producer-pal.org/) を接続すると、Live で設定を変えて音の違いを確かめることもできます。[Producer Pal の GitHub](https://github.com/adamjmurray/producer-pal)

## Codex で GPT-6.3 Astra に聴かせる

リポジトリのルートで次のコマンドを実行し、[Codex のスキル用フォルダ](https://developers.openai.com/codex/skills)にシンボリックリンクを作ります。スキルを使う間は、このリポジトリを同じ場所に置いてください。

```sh
(
  skill_dir="$HOME/.agents/skills/ableton-ear"
  if [ ! -f SKILL.md ] || [ ! -f scripts/codex.mjs ]; then
    echo "最新版の ableton-ear のルートで実行してください。" >&2
    exit 1
  elif [ "$skill_dir" -ef "$PWD" ]; then
    echo "このフォルダはすでに登録されています。"
  elif [ -L "$skill_dir" ] || [ -e "$skill_dir" ]; then
    ls -ld "$skill_dir" >&2
    echo "既存の設置先を退避してから再実行してください。" >&2
    exit 1
  else
    mkdir -p "$HOME/.agents/skills" && ln -s "$PWD" "$skill_dir"
  fi
)
```

古いフォルダへのリンクやリンク切れが表示されたら、リンク自体をスキル用フォルダの外に移してから、上のコマンドをもう一度実行します。通常のファイルやフォルダがある場合は、手元の変更を確認し、バックアップを取ってから移動してください。

Codex で GPT-6.3 Astra を選び、たとえば次のように頼みます。試聴には `node_repl` の音声入力が使えるセッションが必要です。

- 「`mix.wav` を聴いて。ベースでキックが埋もれてるところはある？」
- 「今 Live で流してる曲を聴いて。シンセが入るとグルーヴはどう変わる？」
- 「`before.wav` と `after.wav` を聴き比べて。後のほうが歌詞を聴き取りやすい？」
- 「Live でベースを少し下げてみて。低音の厚みを保ったままキックが際立つようなら、そのままにして」

**手元の WAV** はファイルのパスを指定するだけで聴かせられます。Live、Producer Pal、Swift のビルド、Python パッケージは不要です。[スキル](skill.md#codex-の-gpt-63-astra-で聴く)が `nodeRepl.emitAudio` で今のセッションに音声を渡します。音声入力が使えない場合はその旨を伝えます。録音が自動で Gemini に送られることはありません。

長い録音は、聴きたい区間を切り出してください。[Astra の音声入力仕様](https://developers.openai.com/api/docs/guides/audio-understanding)をもとに、送信前に PCM 音声の長さは 1 本 20 分、エンコード後の音声 URL は 1 本 50 MiB、WAV の合計は 1 回 64 MiB を上限として確認します。同じセッションですでに音声を扱っている場合は、この範囲でも送れないことがあります。

**Live の再生音**を聴かせるには、macOS 14.2 以降で Xcode Command Line Tools または Xcode を用意し、`./build.sh` を実行します。初回録音時にシステムオーディオの録音許可を求められたら許可してください。自分で再生することも、[Producer Pal を Codex に接続](https://producer-pal.org/installation/chatgpt-app)して再生位置の指定、ソロやミックスの操作を任せることもできます。

## 編集を頼んだときの流れ

同じフレーズを編集前（A）と編集後（B）に聴き比べることを A/B 比較と呼びます。感想を聞くだけならミックスは変更しません。

1. Producer Pal で確認したいトラックと区間を選び、Live を再生します。
2. 変更前の音を WAV に録音し、試す設定の元の値を控えます。
3. 元の値が変わっていないことを確認してから、Producer Pal で一つだけ変更を試します。変更が反映されたことを確認し、同じ区間を録り直します。
4. 前後を聴き比べ、明確に改善した変更を残します。採用しない場合は、自分が設定した値が残っていることを確認してから元に戻します。競合があれば現在値を保ち、その旨を報告します。採否にかかわらず、試聴のために変更した再生、ループ、ソロの設定は元に戻します。[エージェントの手順](skill.md#編集前後を聴き比べるab-比較)

録音には macOS の Core Audio Process Tap を使います。仮想オーディオドライバの導入や、録音のための Live プロジェクトの変更は不要です。[Apple の Core Audio Tap ドキュメント](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps)

## Producer Pal 公式の音声スキルとの違い

Producer Pal には音声を扱う補助スキルが2つあります。`ableton-export-audio` は Live から音声を書き出し、`ableton-analyze-audio` は既存の音声ファイルを Gemini に送って評価を返します。[公式の書き出しスキル](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-export-audio/SKILL.md) · [公式の解析スキル](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-analyze-audio/SKILL.md)

| 観点 | `ableton-ear` | Producer Pal 公式の書き出し・解析スキル |
| --- | --- | --- |
| 音の取り出し方 | Core Audio Process Tap で Live のステレオ出力をリアルタイムに録音し、16-bit PCM WAV に保存します。 | AppleScript で Live 12 の「オーディオ／ビデオをエクスポート」ダイアログを操作し、MP3 に書き出します。 |
| 範囲と所要時間 | Live で再生している音を指定秒数分録ります。6 秒分なら約 6 秒の再生時間がかかります。 | 個別トラックや Session クリップでも、アレンジメント全体の長さで書き出すため、無音を含む場合があります。オフライン書き出しは再生より短時間で終わることがあります。 |
| 画面と権限 | macOS のシステムオーディオ録音権限を使います。録音はバックグラウンドで行い、Live の UI 言語やショートカットに依存しません。 | macOS のアクセシビリティ権限を使い、Live を最前面にして実行します。英語 UI と既定のショートカットが前提です。 |
| 試聴と計測 | Codex の GPT-6.3 Astra や、`read_file` が音声を扱える Antigravity で直接聴けます。ピーク、RMS、クレストファクター、6 帯域のエネルギーはローカルで計測します。`listen.py` で Gemini API 経由の試聴もできます。 | 書き出し自体に API キーは不要です。解析スキルは Gemini API キーを使って音声を送り、音色やミックスの評価を返します。 |

- **制作中の音色やミックスの確認**には `ableton-ear` を使います。ソロにしたトラックやマスターを数秒ずつ録り、編集後に同じ箇所を聴き直せます。
- **アレンジメント全体を確認用の MP3 にする**場合は `ableton-export-audio` を使います。書き出した音を Gemini で評価するなら `ableton-analyze-audio` を組み合わせます。
- **小節範囲を指定した WAV や、24-bit などの納品用ファイル**には Live の手動エクスポートを使います。ダイアログで開始位置、長さ、PCM 形式を指定できます。所要時間はセットによって異なり、外部機器を経由する場合はリアルタイムで処理されることがあります。[Ableton Live の書き出しマニュアル](https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#exporting-audio-and-video)

公式の音声スキルは `producer-pal-all-skills.zip` に含まれ、`ableton-ear` と併用できます。[補助スキルの導入手順とダウンロード](https://producer-pal.org/guide/skills#companion-skills)

## Antigravity に組み込む

録音には macOS 14.2 以降と Ableton Live、ビルドには Xcode Command Line Tools または Xcode（macOS 14.2 以降の SDK）が必要です。Python スクリプトを使う場合は Python 3.11 以降を用意します。

先に Producer Pal を Antigravity に接続します。Ableton Live 側の要件と接続手順は Producer Pal の公式ガイドにあります。[Producer Pal の Antigravity 導入ガイド](https://producer-pal.org/installation/antigravity)

リポジトリのフォルダで次を実行すると、Producer Pal と併用できるグローバルスキルとして配置されます。[Antigravity のスキル配置ガイド](https://antigravity.google/docs/skills)

```sh
skill_dir="$HOME/.gemini/config/skills/ableton-ear"
mkdir -p "$skill_dir/src" "$skill_dir/scripts"
cp SKILL.md build.sh requirements.txt LICENSE "$skill_dir/"
cp src/Info.plist src/main.swift "$skill_dir/src/"
cp scripts/analyze.py scripts/listen.py "$skill_dir/scripts/"
(cd "$skill_dir" && ./build.sh)
```

Antigravity で `/ableton-ear` を呼び出すか、Producer Pal を使った編集とあわせて実音の確認を頼みます。Antigravity で WAV を直接聴ける環境なら、スキルはその音声入力を使います。エージェントが実行する手順は、英語版の `SKILL.md` とその日本語訳で確認できます。[スキル原文](../../SKILL.md) · [日本語訳](skill.md)

## Gemini API を経由して試聴する

Gemini API を使う構成では、`scripts/listen.py` が WAV などを API に送り、評価を標準出力でエージェントに返します。エージェントの実行環境で Python の依存関係を入れ、API キーを環境変数に設定します。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export GEMINI_API_KEY="YOUR_API_KEY"
```

エージェントが Live を再生中なら、録音と試聴を一度に実行できます。

```sh
python3 ./scripts/listen.py --duration 6
```

既に録った WAV や MP3 を評価する場合は `--file` で渡します。この使い方では Swift のビルドは不要です。既定の評価は英語です。確認したい点や別の回答言語を指定するには `--prompt` で指示を渡します。

```sh
python3 ./scripts/listen.py --file ./capture.wav --prompt "ドラムとボーカルのタイミングや音量バランスを確認して"
```

既定のモデルは `gemini-4-hydrogen` で、`--model` で切り替えられます。録音と試聴を一度に行う場合は `--output` で WAV を保存できます。[Gemini API の音声入力ガイド](https://aistudio.google.com/docs/audio)

録音用のオプション（`--duration`、`--output`、`--process`、`--all`）は、`--file` や `--compare` と併用できません。1 本だけ試聴する場合は、Gemini に評価を依頼する前に、取得できた DSP の計測値を表示します。評価に失敗しても計測値は確認できます。

A/B 比較では、同じ区間の録音を 2 本と、音で確認したい狙いを渡します。比較結果は JSON です。エージェントは[スキルの比較手順](skill.md#編集前後を聴き比べるab-比較)で競合がないか確認したうえで、`keep` なら変更を残し、`revert`、`inconclusive`、または比較に失敗した場合は元の値に戻します。

```sh
python3 ./scripts/listen.py --compare ./before.wav ./after.wav \
  --goal "Make the kick more defined without losing bass weight."
```

単体試聴でも A/B 比較でも、Gemini のやり取りを履歴に保存しないよう [`store=False`](https://aistudio.google.com/docs/interactions-overview#data-storage-retention) を指定します。評価リクエストのタイムアウトは 180 秒です。

大きな録音は Gemini Files API にアップロードし、ファイルごとに最大 60 秒間、状態が `ACTIVE` になったかを確認します。一時的な HTTP エラーが起きた場合は、期限内に再試行します。期限内に開始した最後の問い合わせは、応答が期限を過ぎても結果を使います。処理に失敗した場合や時間切れになった場合は、評価を依頼せずに終了します。

成否にかかわらず、アップロードした全ファイルの削除をリクエストします。HTTP リクエストごとのタイムアウトは、アップロードが 120 秒、削除が 15 秒です。削除できなかった場合は、標準エラー出力の警告にファイル名が表示されます。

## 自動テスト

Python 3.11 以降と Node.js 22 以降を用意し、リポジトリのルートで次のコマンドを実行します。テスト用に一時ファイルを作り、外部サービスの応答を再現するので、Live や API キーは不要です。

```sh
python3 -m unittest
node --test
```

## 録音と解析の動作確認

エージェントへの組み込み前に、クローンしたフォルダで録音と解析を確認できます。開発ツールが未インストールの場合は `xcode-select --install` を実行してください。

```sh
./build.sh
./build/ableton-ear --list
# Live で再生しながら実行
./build/ableton-ear --duration 6 --output capture.wav
python3 ./scripts/analyze.py capture.wav
```

録音の保存先には新しいファイル名を指定します。初回に macOS がシステムオーディオの録音許可を求めたら、実行元のアプリに許可を与えてください。無音の場合は録音権限と Live の再生状態を確認します。録音中もスピーカーやヘッドホンから音が出ます。

`--process` でバンドル ID の一部を指定すると別のアプリを、`--all` を指定するとシステムオーディオ全体を録音できます。`analyze.py` は 16-bit PCM WAV のピーク、RMS、クレストファクター、6 帯域の周波数バランスを表示します。

## ディレクトリ構成

- `src/` に録音 CLI の Swift ソースと録音許可の設定があります。
- `scripts/` に Codex 試聴用の `codex.mjs`、ローカル解析用の `analyze.py`、Gemini API 用の `listen.py` があります。
- `build/` はビルド時に作られ、macOS 用の実行ファイル `ableton-ear` が入ります。

## ライセンス

MIT ライセンスで提供します。[ライセンス本文](../../LICENSE)
