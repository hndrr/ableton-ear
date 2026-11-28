# ableton-ear

Ableton Live の再生音を WAV に録音する macOS 用 CLI です。Core Audio Process Tap を使うため、仮想オーディオドライバの導入や Live プロジェクトの変更は不要です。録音はローカルで解析でき、Antigravity や Gemini に音声を渡してミックスや音色の確認にも使えます。

## 動作環境

- macOS 14.2 以降
- Xcode Command Line Tools または Xcode（macOS 14.2 以降の SDK を含むもの）
- Ableton Live（Live の音を録音する場合）
- Python 3.11 以降（Python スクリプトを使う場合）

## 録音して解析する

このリポジトリをクローンし、そのフォルダでビルドします。開発ツールが未インストールの場合は、先に `xcode-select --install` を実行してください。

```sh
./build.sh
./build/ableton-ear --list
```

Live で録りたい箇所を再生し、次のコマンドを実行します。保存先には新しいファイル名を指定してください。録音中もスピーカーやヘッドホンから音が出ます。

```sh
./build/ableton-ear --duration 6 --output capture.wav
python3 ./scripts/analyze.py capture.wav
```

初回の録音時に macOS がシステムオーディオの録音許可を求めたら、実行元のアプリに許可を与えてください。無音の場合は、システム設定の「プライバシーとセキュリティ」にある録音権限と、Live が再生中かを確認してください。[Apple の Core Audio Tap ドキュメント](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps)

`--process` でバンドル ID の一部を指定すると別のアプリを、`--all` を指定するとシステムオーディオ全体を録音できます。`analyze.py` は 16-bit PCM WAV のピーク、RMS、クレストファクター、6 帯域の周波数バランスを表示します。

## Antigravity から使う

Producer Pal でトラックをソロにしたり再生位置を指定したりしながら、録音と試聴を繰り返すためのスキルです。リポジトリのフォルダで次を実行すると、Antigravity のグローバルスキルとしてインストールできます。[Antigravity のスキル配置ガイド](https://antigravity.google/docs/skills)

```sh
skill_dir="$HOME/.gemini/config/skills/ableton-ear"
mkdir -p "$skill_dir/src" "$skill_dir/scripts"
cp SKILL.md build.sh requirements.txt "$skill_dir/"
cp src/Info.plist src/main.swift "$skill_dir/src/"
cp scripts/analyze.py scripts/listen.py "$skill_dir/scripts/"
(cd "$skill_dir" && ./build.sh)
```

Antigravity で `/ableton-ear` を呼び出すか、Live の再生音を録って確認するように頼みます。Antigravity で音声を扱える環境では、Gemini API キーの設定は不要です。手順は [SKILL.md](SKILL.md) にあります。

## Gemini API から使う

`scripts/listen.py` は録音した音声や手元の音声ファイルを Gemini API に送信し、試聴結果を表示します。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export GEMINI_API_KEY="YOUR_API_KEY"
```

Live で再生しながら 6 秒録音して試聴します。

```sh
python3 ./scripts/listen.py --duration 6
```

質問やモデルを指定する場合は次のように実行します。録音ファイルは `--output` で保存できます。

```sh
python3 ./scripts/listen.py --duration 8 --model gemini-4-neon \
  --output chorus_check.wav \
  --prompt "ドラムとボーカルのタイミングや音量バランスを確認して"
```

既存の WAV や MP3 を使う場合は `--file` を指定します。この使い方では Swift のビルドは不要です。

```sh
python3 ./scripts/listen.py --file ./mix.wav --prompt "低域とボーカルのバランスを確認して"
```

既定のモデルは `gemini-4-hydrogen` です。利用できるモデルや音声形式は Google のドキュメントを参照してください。[Gemini API の音声入力ガイド](https://aistudio.google.com/docs/audio)

## ディレクトリ構成

- `src/` に録音 CLI の Swift ソースと録音許可の設定があります。
- `scripts/` にローカル解析用の `analyze.py` と Gemini API 用の `listen.py` があります。
- `build/` はビルド時に作られ、macOS 用の実行ファイル `ableton-ear` が入ります。
