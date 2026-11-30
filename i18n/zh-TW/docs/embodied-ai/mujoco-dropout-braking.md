---
title: "MuJoCo 位置觀測失聯後，滑塊真的停穩了嗎？"
description: "兩輪共 405 回合模擬，檢驗本地速度回授制動，並追蹤停穩後是否再次超過速度門檻。"
slug: "/embodied-ai/mujoco-dropout-braking"
status: "published"
published_at: "2026-11-29"
updated: 2026-11-30
reading_minutes: 7
domain: "embodied-ai"
article_kind: "case-study"
difficulty: "intermediate"
prerequisites: ["doc:embodied-ai/mujoco-stale-force"]
related: ["lab:planar-reliability", "project:hohoo-embodied-agent"]
---

[上一篇實驗](/docs/embodied-ai/mujoco-stale-force)中，位置觀測中斷後，無摩擦滑塊在零力下繼續滑行。這一篇讓控制器改用獨立的本地速度回授。第一輪永久失聯的三個回合，在理想回授下都確認停穩。第二輪加入較大的量測雜訊後，永久失聯的 12 個回合也曾確認停穩，但之後全都再次超過速度門檻。[實驗檔案](/labs/planar-reliability)

後續三輪繼續追蹤停穩後再次越過門檻與低速滑行，並以種子 2017 對照位置力限幅和近門檻衰減。[持續停穩續篇](/docs/embodied-ai/mujoco-sustained-stopping)

<span id="study-design"></span>

## 兩輪實驗如何設計

兩輪都使用同一個 1 kg 無摩擦平面滑塊，物理步長 2 ms，控制週期 20 ms。位置樣本在取樣後 40 ms 送達，每軸帶有標準差 3 mm 的高斯雜訊。最近一筆位置樣本的年齡超過 100 ms，控制器才切換策略。兩種失聯都在模擬時刻 0.40 秒停發位置樣本，控制器在 0.50 秒判定失聯。短暫失聯組於 1.00 秒恢復取樣，第一筆新位置資料在 1.04 秒送達。正常組全程持續接收位置資料。

失聯期間，每軸施力為 `-8 × 量得的速度`，限幅 ±5 N。本地速度感測由模擬器在控制步開始前取樣。控制器選用已到達的最新樣本，樣本年齡在上限內才採用。沒有符合條件的樣本時，控制器輸出零力。新的位置資料送達後，恢復原本的位置控制。

稽核以滑塊的**實際平面速度**判定。速度連續 0.30 秒不超過 0.04 m/s 才算停穩，而且整段低速窗必須在位置控制恢復前完成。確認用時從判定失聯算到低速窗終點，停止距離則是從判定失聯到低速窗起點的累積路徑長度。未確認時，兩項數值都記為 `null`。原本的到達目標判據另行核對，要求模擬最後 0.30 秒內同時滿足速度低於 0.04 m/s、與目標的距離小於 1.5 cm。

三張圖的橫軸從 0.500 秒判定失聯起算。正文描述個別事件時，使用模擬時鐘的絕對時刻。

<span id="ideal-feedback"></span>

## 理想速度回授的制動結果

第一輪在三種位置通訊條件、五種降級策略下使用相同的三個種子執行，共 45 回合。位置觀測過期後，控制器會繼續使用舊位置、輸出零力、逐步卸力、依理想本地速度制動，或在本地速度不可用時改為零力。

| 失聯時的策略 | 永久失聯確認停穩 | 判定失聯後前 0.50 秒移動距離 |
| --- | ---: | ---: |
| 繼續沿用最後一筆位置觀測 | 0/3 | 19.80–39.25 cm |
| 零力 | 0/3 | 42.70–46.04 cm |
| 施力衰減至零 | 0/3 | 36.77–41.96 cm |
| 以理想本地速度回授制動 | 3/3 | 10.37–11.44 cm |
| 本地速度不可用，改為零力 | 0/3 | 42.70–46.04 cm |

![永久失聯、種子 73。零力下滑塊持續滑行，理想速度回授則使速度下降，並於模擬時刻 1.162 秒確認停穩。](/img/research/mujoco-dropout-braking/baseline-speed.png)

永久失聯時，理想速度組從判定失聯到確認停穩耗時 0.662–0.674 秒，停止距離為 10.05–11.14 公分。短暫失聯時，滑塊在位置控制恢復前已減速至 0.0084–0.0094 m/s，但三個回合各自只維持了 0.166–0.178 秒低速。本地速度不可用的九條軌跡均與各自的零力對照相同。本輪 45 回合都未通過原本的到達目標判據。

<span id="feedback-impairments"></span>

## 延遲、雜訊與缺樣會怎麼改變結果

第二輪沿用位置控制器和失聯時程。十種本地速度條件搭配三種位置通訊條件，使用相同的 12 個種子，共 360 個四秒回合。抖動組循環使用 0、60、20、20 ms 的延遲，可能出現後送先到。缺樣組在判定失聯時起停發本地速度樣本 160 ms。組合條件同時加入抖動、缺樣和 0.02 m/s 雜訊。下表的雜訊數值為每軸標準差。

| 本地速度條件 | 永久失聯 | 短暫失聯，在恢復前 |
| --- | ---: | ---: |
| 理想回授 | 12/12 | 0/12 |
| 延遲 20 ms，年齡上限 40 ms | 12/12 | 0/12 |
| 延遲 40 ms，年齡上限 40 ms | 12/12 | 11/12 |
| 延遲 200 ms，年齡上限 40 ms | 0/12 | 0/12 |
| 延遲 200 ms，年齡上限 200 ms | 0/12 | 0/12 |
| 抖動，年齡上限 40 ms | 12/12 | 0/12 |
| 0.02 m/s 雜訊 | 12/12 | 0/12 |
| 0.08 m/s 雜訊 | 12/12 | 0/12 |
| 起始缺樣 160 ms | 12/12 | 0/12 |
| 抖動、雜訊與缺樣，年齡上限 40 ms | 12/12 | 0/12 |

表格統計各回合在失聯期間是否至少確認過一次停穩。

**在這個場景，40 ms 延遲組更早降到速度門檻。** 減速初期，較早取得的樣本速度較高，讓控制器維持較大的反向力。永久失聯組的每個回合也有兩次控制更新出現 `F·v` 大於 `1e-12 W`，`v` 取施力前的實際速度。延遲增加至 200 ms 後，40 ms 年齡上限會拒絕失聯期間所有到達的本地速度樣本。允許使用年齡達 200 ms 的樣本時，永久失聯的每個回合有 79–80 次控制更新出現正功率，沒有任何一回合確認停穩，結束速度仍為 0.112–0.282 m/s。

![短暫失聯，對照種子 73 和 107。兩者在 40 ms 延遲下都較早達到低速門檻，只有種子 73 在恢復前維持了至少 0.30 秒。](/img/research/mujoco-dropout-braking/delay-speed.png)

在 40 ms 延遲組，種子 73 在恢復前連續低速 0.318 秒，於模擬時刻 1.022 秒確認停穩。種子 107 只連續低速 0.296 秒，未達確認條件。起始缺樣組在永久失聯下的停止距離擴大至 20.99–27.43 公分，同種子的理想組為 8.67–12.03 公分。

**雜訊大時，停穩後仍可能重新移動。** 0.08 m/s 雜訊下，12 個永久失聯回合都確認過停穩，也都在位置觀測仍中斷時再次越過速度門檻。種子 97 於 1.110 秒確認停穩，1.436 秒再次超過 0.04 m/s。除了首次確認時間，也應一起記錄之後是否再次超過門檻。

![永久失聯、種子 97，速度雜訊為 0.08 m/s。滑塊於 1.110 秒確認停穩，1.436 秒再次超過速度門檻。](/img/research/mujoco-dropout-braking/noise-reexceed.png)

<span id="reproduce"></span>

## 重現兩輪實驗

在空白工作目錄中下載並解壓縮實驗套件，準備 Python 3.12。請使用尚未存在的輸出目錄。腳本會儲存兩輪的壓縮軌跡、清單與獨立稽核 JSON。[實驗套件](https://huhohoo.com/research/mujoco-dropout-braking/study.zip) · [固定版場景與控制器](https://github.com/VirtualSelect/hohoo-embodied-agent/tree/335e756bb7e86ded9128b7c9b978636a4069fa61/experiments/planar_reliability)

```sh
curl -fL https://huhohoo.com/research/mujoco-dropout-braking/study.zip -o study.zip
unzip study.zip -d study
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git hohoo-embodied-agent-study
git -C hohoo-embodied-agent-study checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61
python3.12 -m venv .venv
.venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
PYTHON="$PWD/.venv/bin/python" sh study/reproduce.sh hohoo-embodied-agent-study braking-replay
```

若要從兩組原始軌跡重畫圖表，請在同一個環境安裝 Matplotlib。

```sh
.venv/bin/python -m pip install 'matplotlib==3.10.8'
.venv/bin/python -B study/plot.py --baseline braking-replay/dropout \
  --robustness braking-replay/robustness --out braking-figures
```

本機重現環境為 macOS arm64、Python 3.12.14、MuJoCo 3.3.7 與 NumPy 2.2.6。兩輪各重跑一次，壓縮軌跡與稽核輸出逐位元組一致。兩份公開資料包含逐回合結果及檔案雜湊。[制動策略比較稽核](https://huhohoo.com/research/mujoco-dropout-braking/dropout-results.json) · [回授擾動稽核](https://huhohoo.com/research/mujoco-dropout-braking/robustness-results.json)

Codex 執行模擬及獨立稽核，並協助撰寫。這些量測適用於本實驗的無摩擦滑塊、固定控制器與模擬感測條件。真機制動和感測可靠度仍需另行驗證。
