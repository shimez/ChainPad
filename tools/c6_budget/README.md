# C6 静的予約試験（実験ブランチ専用）

Phase 1 はビルド・オフライン検査まで。以下のデバイス操作は次段階の承認後に限る。予約量は機能や製品上限ではない。

## ビルド・識別

基点 `8227229708d455db2f222efabcc7d11285ba97bf`。`pio run -e xiao_esp32c6 -e c6_budget_0 -e c6_budget_a -e c6_budget_b -e c6_budget_c`（uploadターゲットを指定しない）。`.pio/build/<env>/firmware.bin` はアプリ単体。**アドレス0向け統合イメージではない**。ELF/map/binをセットで非公開作業領域に保存し、binのSHA-256と基点だけでなく未コミットの差分・PlatformIO依存版・ビルド条件も保管する。

ビルド後、PlatformIOのPython（`pyelftools`を含む）で `tools/c6_budget/inspect_builds.py` を実行。ELF・mapのセクションサイズ、シンボル、通常版からの隔離、GDBの型サイズ、binハッシュを照合してJSONを出力する。予約量との差が出たときはリンク時の配置を調べてから進む。

## FixtureとPC側測定

リポジトリ直下で `python tools/c6_budget/probe.py generate <private-dir> --host <受信PCのIPv4> --port 9000`。毎回同じ内容で生成され、ファイルごとのSHA-256が出る。生成先に同名のファイルがあれば置換する。既定の文書用IP `192.0.2.1` の検証用ハッシュ：

| preset | Actions | SHA-256 |
|---|---:|---|
| X.json | 224 | `99515562188277e2be25bc02cb4e192471f53a3a98f66cf9fe707496383dde93` |
| Y.json | 224 | `580fe2cf7edfc4d39c93e5d8dca31f2c31c115b58c10a3af5f842242732690ff` |
| osc.json | 224 | `38bdab7d32d6ed0753e946e99a7ccad20737d1f4efaaeeefea84b18347ce398b` |
| runtime.json | 10 | `24e9f0e08652f31f45e49662b2c81069b7a7ab592c97efc4e2d06094c1be7160` |

各fixtureはConfiguratorのFull Import用。X/Yは192-byte OSCアドレスと128-byte引用符・逆斜線文字列。0–25はPress側のみ16件、回転は方向別8件。保存のみで入力は実行しない。ネットワーク宛先以外の期待値は配布するfixture自身から得る。初期の公開`GET /api/config`を`original.json`として非公開保管し、SSID/passwordConfiguredも含めて照合する。実PC向けに生成したハッシュは試験開始時に全条件で固定する。

`python tools/c6_budget/probe.py measure <get|osc|overlap> <preset.json> <original.json> --url http://<C6> --source <C6のIPv4> --output <新規の記録.json>`。このツールは設定を送信せず、GETとローカルUDP受信のみ。受信窓は既定30秒。操作が収まる長さを事前に決め各条件で統一する。PC側の単調時計で受信順、生パケット、GET時間、最大間隔を記録し、不一致・並行不成立で非ゼロ終了。PCに実際にバインドできるIPを指定する。

* `osc` / `overlap`：受信待機表示後、KEY1～12、最後につまみ押下を順に各1回。期待は`/budget/seq ,i`の0～207。回転は操作しない。`overlap`は先頭受信後に別スレッドでGETする。出力・単独GET・並行は各3試行、前試行のパケットを持ち越さない。
* `runtime`：KEY1 Press（ID 0）→子ID 2（Loop×2＋Wait）→親へ戻り、期待列は`1,1,2,3`。別試行でID 4を`POST /api/trigger`のJSON `{"input":4}`で32回、子ID 6の60秒Wait中にstatus `runningChains=32`。33回目は409かつ拒否+1。ID 8のStopで32→0・取消+32。別試行で32枠を埋めPanicで同様に解放。意図した拒否以外は許容しない。満枠前後のboot・uptimeを照合する。

次段階の満枠準備の例（PowerShell）。`$base`は照合済み個体のURL。実行前に `probe.py measure get runtime.json ...` で設定一致を確認し、statusは区間前後で原文を保存する。UnexpectedなHTTP/状態では例外を握りつぶして続行しない。

```powershell
$before = Invoke-RestMethod "$base/api/status" -ErrorAction Stop
if ($before.runningChains -ne 0) { throw 'Expected idle' }
1..32 | ForEach-Object {
    Invoke-RestMethod "$base/api/trigger" -Method Post -ContentType application/json -Body '{"input":4}' -ErrorAction Stop | Out-Null
}
$full = Invoke-RestMethod "$base/api/status" -ErrorAction Stop
if ($full.runningChains -ne 32 -or $full.uptimeMs -lt $before.uptimeMs) { throw 'Full pool not observed in same boot' }
```

## 実機手順と記録

1. USB物理位置、チップ種別・識別子、実Flashサイズ、パーティション表、現行Firmware、電源・boot状態、Wi-Fi・BLE購読・OBS状態を照合する。個体不一致、復元情報不足なら書込み禁止。専用OBSコレクション／プロファイルと管理下UDP宛先を使用。共有APを変更しない。
2. ROMから同一個体の全Flashを外部非公開領域へ読取り、独立した再読取り・ハッシュ照合。現物の表に従い元アプリとLittleFSを切り出し、offset・全長・digestを記録する。公開設定、capabilities、OBS設定、PCの元の状態を別途保存。GETは資格情報の完全バックアップではない。
3. 通常版対照→診断0→A→B→C。アプリ書込みは確認済みアプリ領域のみ。通常版は主要負荷の比較対照。各診断条件は独立3起動、起動ごとに設定読込・起動理由・uptime・予約属性と保持を照合。Disabled/Ready（実OBS）、Wi-Fi STA、BLE MIDI/HID実購読を記録。シリアルは115200、DTR/RTSリセットを避け、同一boot中は開いたままにする。
4. `m`＝内部RAM/PSRAM/DMA/OBS/カウンタ、`h`＝割当失敗とスタック。初回と各負荷前後に保存。通常版と全診断で周期出力OFF。診断のみ：開始直後に`V`で予約サイズ・両端属性・保持を確認（0 Bは領域なし）。`v`で直前の集計を消して詳細採取ON、1区間後`V`でOFFにして固定表を読む。時間試行は`V`でOFFの状態で行い、割当失敗フックは常時有効。`V`はOFFでも最後の表を再表示するので新試行と取り違えない。診断行欠損は再取得し、復元不能ならHOLD。
5. X→Y→X等、事前状態と異なる構成で各起動3回の保存と直後GET全件比較。保存用詳細採取とGET用採取は区間を識別する。`stage-decoded/encoded`、`validate/apply-chain`は各28件、GET事前検査30件、chain送信境界各28件が目安。`free`と`largest`の最小レコードは別。`intLow/dmaLow`は起動以来で区間最小ではない。`DMA boundary`は読出し時点である。OFFの時間試行とONのメモリ試行を混ぜない。
6. GET単独・OSC単独・GET並行、Call／Loop、32稼働とStop／Panicを上記手順で実施。OBSだけ切断→Ready復帰→シーン問い合わせ・OSC出力を検証。保存設定で再起動してGET全件一致と代表出力を照合。**同一bootの意図的なSTA再接続は環境HOLD**。これのみが進行ゲートの例外であり、予期しないWi-Fi切断は異常。再接続時のSTAのメモリ余裕は保証しない。
7. 各実行にcondition・boot ID・fixture hash・OBS/BLE状態・採取ON/OFF・順序・PC単調時計・失敗/overflow差分・生記録への参照を付ける。成功、失敗、無効試行すべて保存。各条件で0 Bの同一条件との静的差、内部/DMAの別々の低水位・採取点最小、stack、GET時間と出力、復元、HOLDをまとめる。生の識別子・設定・Flash・パケット・ログは非公開、共有は匿名化した数値・ハッシュのみ。
8. 原状復帰は元アプリ・LittleFSを同一個体に戻し、初回通常起動**前**に各領域全長の読戻しdigestを照合する。NVSを一律に戻さない。不明な差分が出たら中断。元Firmware、GET、capabilities、storage/input ready、代表出力、接続状態、OBS/PC環境の復帰を確認する。

### 段階ゲート（事前合意値）

全有効試行で割当失敗、予期しないreset/WDT・切断、設定不一致、出力欠落・重複・順序違反、意図しない拒否・overflowが0。内部累積min ≥16 KiB、保存/GET採取点の内部largest ≥12 KiB、DMA採取点free ≥12 KiBかつlargest ≥8 KiB。loopTask ≥2 KiB、OBS worker ≥1.5 KiB。反復で同一静止点の余裕が持続的に悪化しないこと。各起動の反復中央値を比較し3起動中2起動以上でGET時間または並行時最大間隔が0 Bの1.5倍超ならHOLD。単発で基準最悪値の2倍超なら対照再測定。メモリ不足・完全性異常は初回で停止・保全、FAIL/HOLDのまま上位へ進まない。0 Bが不成立ならAに進まない。STA項目以外の未確認を合格にしない。実機合格でも設定量増大時のJSON・Flash・通信・グラフ・遅延は別評価とする。
