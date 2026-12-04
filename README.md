# ChainPad

[![Latest Release](https://img.shields.io/github/v/release/shimez/ChainPad?label=Latest%20Release)](https://github.com/shimez/ChainPad/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![GitHub Actions](https://github.com/shimez/ChainPad/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/shimez/ChainPad/actions/workflows/pages.yml)

**ひとつのキーで、アバターの演出から配信のシーン切り替えまで。**

ChainPadは、12個のキーと押し込み式ロータリーエンコーダーを備えたマクロキーパッドです。**専用の設定アプリも、PC上の専用常駐ソフトも不要です。** ブラウザで手順を登録すれば、あとはキーを押すだけで実行できます。

このリポジトリでは、ChainOSCPad PCBで動作するXIAO ESP32向けFirmwareを配布しています。

**[製品ポータル・紹介動画](https://shimez.github.io/ChainPad/)** ｜ **[Getting Started（初めて使う方）](https://shimez.github.io/ChainPad/getting-started/)** ｜ **[Web Installer（書き込み・更新）](https://shimez.github.io/ChainPad/installer/)**

<p align="center">
  <img src="docs/images/chainoscpad-device.jpg" width="440" alt="12個の透明なキーと押し込み式エンコーダーを備えた、XIAO ESP32C6搭載のChainPad製作例"><br>
  ChainPadのハードウェア製作例（XIAO ESP32C6搭載）
</p>

## ChainPadの特徴

### 専用アプリ不要 — ブラウザだけで設定

ブラウザで本体の設定画面を開き、キーに操作を割り当てます。登録した手順はChainPad本体が実行するので、設定画面を閉じても使えます。

### 複数のシステムを、ひとつのキーで

アプリを切り替えながらいくつものボタンを押す手間を、ひとつのキーにまとめられます。OSC・MIDI・HID・OBS WebSocketの操作を好きな順に並べた **Action Chain** が、複数のアプリや機器にまたがる手順を順番に実行します。

### 繰り返す操作も、共通の操作も、もっとシンプルに

同じ手順を何度も登録する必要はありません。**Loop** で一連の操作を繰り返し、**Call Chain** で別のキーに登録したAction Chainを呼び出せます。複数のキーで使う手順を変更するときも、呼び出し先を一度編集すれば済みます。

## Action Chainでできること

例えば、配信の「登場」キーを押したとき、**OBSで本番シーンに切り替える → OSCでVRChatのアバターの演出をオンにする → MIDIでジングルを鳴らす**、という手順を登録できます。キーを離したときには、演出をオフにして音を止める別の手順を割り当てられます。

| やりたいこと                         | 組み合わせの例                                                                          |
| ------------------------------------ | --------------------------------------------------------------------------------------- |
| 演奏と録画を一緒に始める             | OBS WebSocketで録画を開始 → Wait → Keyboard HIDで音楽ソフトの再生ショートカットを送る   |
| キーを押している間だけ音と演出を出す | PressにMIDI Note OnとOSCのオン、Releaseに同じノートのNote OffとOSCのオフを登録する      |
| つまみで複数の音量を調整する         | 回転量モードのAction Linkで、OBSの入力音量と音楽ソフトのMIDI CCを同じつまみに割り当てる |

OSC・MIDIの受信設定、OBS WebSocketの接続、ショートカットの割り当てなどは、操作するアプリやワールドに合わせて設定します。HIDはキーボード入力のほか、音量・ミュート・曲送りなどの[メディア操作](docs/consumer-control.md)にも対応します。

![ChainPadの実機デモ：キーを操作する手元とOBSのプレビュー画面](docs/images/chainpad-demo.gif)

[OBS WebSocketの紹介動画をポータルで見る](https://shimez.github.io/ChainPad/#possibilities)

### 手順を組み立てる：Wait・Loop・Call Chain

- **Wait**：前後のActionの間に待機時間を入れます。
- **[Loop](docs/action-chain-loop.md)**（v0.13.0以降）：囲んだ手順を1〜999回繰り返します。入れ子にでき、開始と終了で計2枠を使います。
- **[Call Chain](docs/action-chain-call.md)**（v0.14.0以降）：別の入力に登録した手順を呼び出し、終わると元の手順の続きへ戻ります。循環する呼び出しは保存できません。

キーとエンコーダー押し込みは、それぞれPress／Release合計で最大16 Actions。時計回り・反時計回りのChainは各8 Actionsです。Press／Releaseは独立しているため、単独のNote OnやKeyDownには、必要なNote OffやKeyUpも登録します。LoopやCall入り設定を旧版に戻す場合は、その機能の導入前に取得したバックアップを使ってください。

### つまみの値を連動させる：Action Link

回転方向ごとに手順を実行する代わりに、**Rotation Value（回転量モード）**では、つまみの現在値にOSC・MIDI CC・OBS音量を連動させられます。これが **Action Link** です。各出力に別々の範囲を設定でき、回したときの値をConfiguratorのPreviewで確認できます。

## Configurator：ブラウザで設定

Configuratorで編集したいキーやエンコーダーを選びます。Actionを並べて「保存・適用」すれば設定は本体に残ります。よく使う設定はキー単位または全体のPresetとして書き出し、再利用できます。

![Configuratorの画面例：キー配列から入力を選び、Action Chainを編集する設定画面](site/manual/images/chainpad-webui-overall.png)

<!-- 差し替え候補：v0.14.0で、1つのキーにOSCとOBSを並べた状態が読み取れる画面。 -->

接続から最初のキーの設定までは[Getting Started](https://shimez.github.io/ChainPad/getting-started/)、各ActionやPresetの操作は[マニュアル](https://shimez.github.io/ChainPad/manual/)を参照してください。

## 対応ハードウェアと導入方法

現行のChainOSCPad PCB（12キー・ロータリーエンコーダーとPush・LED）に対応します。

| 対応MCU（Web Installer配布対象） | OSC・OBS WebSocket | MIDI・HID         |
| -------------------------------- | ------------------ | ----------------- |
| XIAO ESP32S3                     | Wi-Fi              | USB／Bluetooth LE |
| XIAO ESP32C6                     | Wi-Fi              | Bluetooth LE      |
| XIAO ESP32C5                     | Wi-Fi              | Bluetooth LE      |

C6／C5のUSBは書き込み・コンソール用で、USB MIDI／HIDには対応しません。XIAO ESP32C3は動作上の問題により対応・Web Installer配布を一時停止しています。開発用ビルド・検査は継続していますが、OBSには非対応です。

1. **製作する**：[組み立てガイド](https://shimez.github.io/ChainPad/assembly-guide/)で部品と組み立て順を、[ChainOSCPadリポジトリの配線表](https://github.com/shimez/ChainOSCPad#配線)でボードごとの配線を確認します。独自に配線する場合は[Firmwareのピン定義](src/hardware.h)に合わせてください。
2. **書き込む**：PC版Chrome／Edgeで[Web Installer](https://shimez.github.io/ChainPad/installer/)を開き、データ通信対応USBケーブルで本体を接続します。
3. **最初のキーを試す**：[Getting Started](https://shimez.github.io/ChainPad/getting-started/)に沿って本体と利用先アプリを設定します。

## 詳細情報・開発

| 資料                                                          | 内容                                                                  |
| ------------------------------------------------------------- | --------------------------------------------------------------------- |
| [HIDキーの保持・解除仕様](docs/hid-key-state.md)              | 修飾キーの共有、同時押し、同じキーの重複割り当て                      |
| [OBS WebSocket統合](docs/obs-integration.md)                  | 対応機種と検証状況                                                    |
| [ChainPadReceiver](tools/ChainPadReceiver/README.md)          | OSC・MIDI・キーボード入力を確認するPC側検証ツール（通常利用には不要） |
| [OBS Media Tester](tools/ObsMediaTester/README.md)            | 本体なしでOBSのメディア操作を確認するPython GUI                       |
| [リソース診断](docs/resource-diagnostics.md)                  | シリアルからメモリや保存領域を確認する方法                            |
| [開発・検証資料](docs/)                                       | 設計資料と各段階の検証記録（過去の仕様を含みます）                    |
| [ビルド設定](platformio.ini)                                  | ソースからビルドする場合のPlatformIO環境と依存ライブラリ              |
| [不具合報告・相談](https://github.com/shimez/ChainPad/issues) | GitHub Issues                                                         |

## ライセンス

ChainPadは[MIT License](LICENSE)で公開しています。第三者のコード・依存ライブラリには、それぞれのライセンスが適用されます。詳細は[Third-Party Notices](THIRD_PARTY_NOTICES.md)を参照してください。
