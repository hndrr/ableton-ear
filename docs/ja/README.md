# ableton-ear

[English](../../README.md) · 日本語

Ableton Live を操作するエージェントが、編集した結果を実際の音で確かめるためのツールです。Producer Pal で再生位置やソロを操作し、ableton-ear で録ったトラックやマスターの音をエージェントに渡します。エージェントはその音を聴いて、音色、リズムの噛み合い、ミックスのバランスを判断できます。[Producer Pal 公式サイト](https://producer-pal.org/) · [Producer Pal の GitHub](https://github.com/adamjmurray/producer-pal)

## エージェントの作業の流れ

1. Producer Pal で確認したいトラックと区間を選び、Live を再生します。
2. ableton-ear で数秒間の音を WAV に録音し、変更したソロ設定を元に戻します。
3. 録音を聴き、必要に応じてピークや RMS、帯域ごとの DSP 計測値も参照します。
4. 編集を加えた場合は同じ区間を録り直し、狙った変化が実際の音に出たか確かめます。

録音には macOS の Core Audio Process Tap を使います。仮想オーディオドライバの導入や、録音のための Live プロジェクトの変更は不要です。[Apple の Core Audio Tap ドキュメント](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps)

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
- `scripts/` にローカル解析用の `analyze.py` と Gemini API 用の `listen.py` があります。
- `build/` はビルド時に作られ、macOS 用の実行ファイル `ableton-ear` が入ります。

## ライセンス

MIT ライセンスで提供します。[ライセンス本文](../../LICENSE)
