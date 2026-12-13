# PUKEY GODDESS SHOT TRICK — 遊戲機制筆記

僅供個人單機使用。所有資料都以唯讀方式從遊戲資料包解出，遊戲本體與存檔都沒有修改。

## 專案結構
| 路徑 | 內容 |
|---|---|
| `tools/retoc/` | retoc v0.1.5（UE IoStore 解包工具，SHA256 已驗證） |
| `extracted/` | 轉成 legacy 格式的資產（Gameplay / Text / EventScript） |
| `data/text/*.tsv` | 所有文字表：鍵值、繁中、英文、日文 |
| `scripts/dump_text.py` | 把文字資產轉成 TSV |
| `list.txt` | 資料包完整檔案清單 |

存檔備份：`（暫存資料夾，已不存在）`

## 基本規則（出自遊戲內的「說明」文字）
- **俄羅斯輪盤拚酒**：桌上有 3 個酒杯，內容物看不到。雙方輪流選一杯喝，酒的濃度會加到自己的「醉意值」上。
- **勝負**：法姆的醉意值超過上限，她把靈魂吐出來，你就贏了；你的醉意值超過上限就輸了。
- **酒的組合**：每局開始前會先看到這局的酒（「地獄之酒」組合）。可以選「用這個對決」，或花硬幣「交換」。組合不同，能拿到的硬幣也不同。
- **醉酒把戲卡**：每張卡都有「所需醉意值」，自己醉到那個程度才能用，要在選杯之前使用。
- **法姆把戲**：法姆每喝 3 杯，就會隨機改寫一條規則（見下表），可以花硬幣交換。
- **陪我喝一杯**：下一場雙方都從醉意值 +1 開始。
- **等級**：喝下的醉意值會變成經驗值。
- **過度灌醉**：把法姆灌到超過上限 +10，有額外獎勵。

## 酒（DrinkID → 名稱）
| ID | 名稱 | 備註 |
|---|---|---|
| 10 | 地獄香艾酒 | 基本 |
| 20 | 地獄龍舌蘭 | 基本 |
| 30 | 水 | 濃度 -3，只在法姆規則下出現 |
| 40 | 地獄生命之水 | 濃度 9 |
| 50 | 路西法苦艾酒 | 傲慢，喝了會拿到「天堂地獄」 |
| 60 | 貝爾菲格蜜酒 | 怠惰，喝了會拿到「錯亂之鐘」 |
| 70 | 阿斯摩太杏酒 | 色慾，喝了會拿到「嘔吐之吻」 |
| 80 | 撒旦伏特加 | 憤怒，喝了會拿到「突破」 |
| 90 | 瑪門橙酒 | 貪婪，喝了會拿到「惡魔的祝福」 |
| 100 | 巨靈阿夸維特 | 嫉妒，喝了會拿到「重置槍擊」 |
| 110 | 別西卜波本 | 暴食，喝了會拿到「禁藥」 |
| 120 | 亞斯塔祿龍舌蘭 | 濃度等於法姆減半後的醉意值 |

TODO：各酒的實際濃度數值還在 `DA_Drink_*.uexp` 裡（無版本屬性格式），尚未解碼。

## 醉酒把戲卡（Lv1 → MAX）
| 卡 | 效果 |
|---|---|
| 檢查 | 確認 1 杯的內容；30／60／90% 機率再隨機確認 1 杯 |
| 雙手 | 一次選 2 杯喝；10／25／50% 機率醉意上升減半 |
| 醒酒 | 醉意 -8（MAX 為 -10），上限 -3／-2／-1／-1 |
| 惡魔的祝福 | 選 1 杯，濃度變為 2／3／4／5 倍 |
| 錯亂之鐘 | 法姆喝 2 杯；失敗率 50／30／10／0% |
| 突破 | 砸碎 1 杯、跳過選杯；Lv2 起抽牌時會送「檢查」 |
| 禁藥 | 抽到「惡魔肝臟」：每杯醉意上升 -1～-4，持續 2 回合 |
| 天堂地獄 | 擲硬幣，把 1 杯變成水或生命之水；等級越高硬幣轉得越慢（可以看準） |
| 嘔吐之吻 | 本回合醉意上升全部推給法姆，代價是下次抽牌後手牌清空（Lv2 起會留「檢查」） |
| 重置槍擊 | 手牌隨機重抽；機率送「檢查」 |
| 惡醉（負面） | 每杯醉意上升 +1～+4，持續 2 回合 |

## 法姆把戲（她改寫的規則）
雙倍／三倍、醒酒水、地獄生命之水、煉獄七杯（特殊酒機率 ×2）、亞斯塔祿龍舌蘭、混沌把戲、殊死戰（只剩濃度 ≥5 的酒）、腦霧（所需醉意 +20）、哈米吉多頓（只剩水和生命之水）、限制、惡魔諭令、終杯宣告（只能用過度灌醉打倒她）、宿醉、盲洗牌、法姆的祝福、禁止、把戲稅。

## 靈魂（探索時收集）
- 七宗罪靈魂 I：讓對應的酒加入輪盤。II～IV：強化對應的把戲卡。V：下一局該酒出現率提升。
- 美德之魂（慈愛、希望、信仰、深思、正義、勇氣、秩序）：醉意上限 +5。
- 寒冰之魂：醉意上限 +5／+8／+12，每回合免費交換 +1 次。
- 白銀之魂、黃金之魂：手牌上限 +1，可以引出特別的鑰匙。
- 某人之魂：強化檢查、雙手、醒酒。

## 結局（11 個）
沉淪、色慾、重見星辰、悲嘆之河、達令死了、自瀆、潘朵拉的盒子、看哪地獄就在你心中、女神再現、失樂園、為地獄乾杯。

已知線索（出自筆記）：
- 白銀鑰匙＋黃金鑰匙：開門到外面。
- 三把鑰匙（加上女神碎片）：封閉地獄。
- 女神碎片：只有「色慾」的力量能讓她吐出來。
- 過度灌醉法姆，而且你是「達令」：可以進入吧檯後方的房間。
- 喝太多再去廁所：可能摔死。

## 目前存檔狀態（GameData.sav）
- 已達成結局 ID：`[1, 10]`（ID 和結局的對應還沒確認）
- 已解鎖的酒：10 種（除了水和生命之水之外全部）
- 遊戲階段（GameLevel）：4
- 金幣：897
- 鑰匙：白銀、黃金、女神碎片都有

## 即時讀取工具（已實測，2026-12-09 對照遊戲畫面確認正確）
- 啟動：雙擊 `run_overlay.cmd`（遊戲要設成無邊框視窗）
- `scripts/mem.py`：唯讀的記憶體存取（只用 PROCESS_VM_READ）
- `scripts/ue.py`：UE 5.8 反射解析
- `scripts/board.py`：讀取桌面狀態（可以直接執行，印出文字）
- `scripts/overlay.py`：置頂小視窗

這個 UE 5.8 build 的重點：
- FNamePool 在模組偏移 `0x8848980`。
- 有兩張物件表：
  - 模組上的索引表（32 bytes 一筆，物件指標在 +8 或 +16）**才看得到新產生的物件**（例如桌上的酒杯）。
  - heap 上的 24 bytes 陣列比較完整，但不會更新。
  - 所以兩張表要合併讀取。
- UObject：class 在 0x10、name 在 0x18、outer 在 0x20。
- UStruct：super 在 0x40、ChildProperties 在 0x50。
- FField：next 在 0x18、name 在 0x20；FProperty 的 Offset 在 0x44。
- 關鍵欄位：
  - `BCS_Glass.DrinkData` → `BCS_DrinkDataAsset.Alcohol`／`DrinkID`
  - `BCS_Drinker.DrinkerStatus` → `AlcoholCurrent`／`AlcoholMax`
  - 酒杯的左中右：用 RootComponent 的 RelativeLocation.X 由小到大排序，就是畫面上的左→右。已在第 21 回合用「檢查」翻右杯驗證。三杯的 Y、Z 座標都相同（-140、141），所以不能用來排序。
  - 小視窗每 0.1 秒讀已知的酒杯，每 1 秒重掃物件表；讀取失敗只跳過那一次，不會重新連線。

還沒釐清的地方：
- `bIsKnownToPlayer` 三杯都讀到 true，意思不明。
- `MainGameSubsystem.DrinkDeck` 看起來是本輪抽出的酒，不是整副牌組。

## 原本的規劃
每局的牌組和杯子內容只存在記憶體裡，存檔不會記錄。要「看到牌底」，就得在遊戲執行時讀取記憶體。

相關的程式類別：
- `ABCS_Board`：桌面
- `ABCS_Glass`／`ABCS_Drink`：酒杯與酒
- `BCS_DeckData_Drink`：酒牌組
- `BCS_MainGameSubsystem`：主遊戲流程
- `BCS_DrinkerStatusComponent`：醉意值與上限

規劃：
1. 取得 UE 反射資訊（GObjects／GNames 位址和屬性偏移），用來產生 mappings。
2. 寫一支外部 Python 程式，以唯讀方式讀取遊戲程序的記憶體。
3. 用一個置頂的小視窗顯示三杯的內容、剩下的牌組、雙方醉意，以及建議的選擇。

## 手牌與卡片（2026-12-09 對決中實測）
- 手牌在 `BCS_PlayerProgressSubsystem.CurrentSkillItems`（0x300，TArray）。
  - 元素是執行期複製的 `BCS_SkillItemDataAsset`（名稱像 `BCS_SkillItemDataAsset_2147480031`，outer 是 progress subsystem）。
  - 卡片欄位：SkillItemID 0x34、RequiredAlcohol 0x84、bRequiredAlcoholIsPercentage 0x88、RankRequiredAlcohol 0x90（int 陣列，Lv1..MAX）、bRequiresUnopenedGlass 0xa2、bIsSealed 0x130、bIsFaceDown 0x131。
  - 這些物件不在兩張物件表裡，要從 subsystem 走指標。
- 卡片等級：`SkillItemRanks`（0x338，TMap<int,int>，每筆 16 bytes：key、value、hash）。實測 {1:1, 2:1, 3:1}。
- 其他：BaseHandLimit 0x234、CurrentCoins 0x238、CurrentAlcoholMax 0x23c、UnlockedSkillItems 0x2f0。
- 有兩個 progress subsystem 實例，要用 CurrentSkillItems 非空、MainGameRule 非空的那個。
- `BCS_DrinkerSkillComponent.ActiveSkills/BuffSkills` 在開局時是空的，可能是持續效果（惡魔肝臟、惡醉）。
- 卡片 ID：1 檢查、2 雙手、3 醒酒、4 惡魔的祝福、5 錯亂之鐘、6 突破、7 禁藥、8 天堂地獄、9 嘔吐之吻、10 重置槍擊；101–104 惡魔肝臟 Lv1–MAX；201–204 惡醉 Lv1–MAX。
- `BCS_MainGameSubsystem` 還有 `PendingNextFamSkill`（0x698）、`CurrentFamSkills`（0x2b8）、`FamRuleGauge`（0x630）、`bIsReverseGlassSelect`、`CoolOffAlcoholOverride`，可用來讀法姆規則與下一個把戲（開局時都是空的，待驗證）。
- 遊戲靜音：`launch_muted.ps1`（這台 Windows 的 session 不支援 ISimpleAudioVolume，改用 IChannelAudioVolume 把聲道音量設 0；`-Unmute` 還原）。

## 選杯建議（scripts/advisor.py，2026-12-09 離線完成，尚未實機驗證）
- 只用純函式計算，不讀記憶體；小視窗會顯示手牌、能不能用，以及前兩名的出牌順序。
- 直接進入選杯、只能最後用的卡：雙手、錯亂之鐘、突破、嘔吐之吻（說明文字已證實）。
- 待實機確認的假設：
  1. 玩家先選一杯喝，法姆再從剩下的杯子挑。使用者判斷法姆看不到內容，所以目前假設她隨機挑，用平均值計算。
  2. 雙手喝兩杯後，剩下那杯是不是給法姆喝。
  3. 錯亂之鐘：法姆是不是喝玩家沒選的另外兩杯。
  4. 突破：砸杯後玩家這回合是不是完全不喝。
  5. 嘔吐之吻的使用條件：已證實是「醉意上限 + 數值」（上限 30、Lv1 為 -4 → 需 26），會隨上限變動。
  6. SkillItemRanks 的值 1 是否就是 Lv1。

## 2026-12-13 實機對照（data/watch.log，回合 13～17，專案已搬到 D:\Dev\pukey-tools）
- 已證實：一般回合玩家喝 1 杯、法姆從剩下 2 杯喝 1 杯，第 3 杯作廢；雙手＝玩家喝 2 杯、法姆喝剩下那杯；
  水是 -3（會降低自己的醉意）；天堂地獄的結果是水 -3 或生命之水 9；醉意超過上限即倒（法姆 98/94）。
- SkillItemRanks 的值就是等級（實測 {1:1,2:1,3:1,4:1,8:2,6:2}，天堂地獄 Lv2 需醉意 14）。
- 抽牌階段手牌會先變多再被棄到剩 3 張（玩家自己選棄牌）。
- 尚未證實：法姆是否隨機選杯（這幾回合剩下的兩杯濃度都相同，看不出來）；錯亂之鐘、突破、嘔吐之吻的結算。
- 修正：建議現在會同時用多張同名卡（例如兩張天堂地獄把兩杯都變生命之水）；負數顯示；同分時選自己喝比較少的。
- scripts/watch_log.py：只讀的變化記錄器，用來對照建議。

## 法姆把戲的讀取（2026-12-13）
- `CurrentFamSkill` / `CurrentFamSkills` 在把戲生效期間仍是空的；畫面顯示「殊死戰」時只有
  `LastSuggestedFamSkill`（0x680）指向 DA_FamSkillItem_0008。目前把它（和 Partner）當成生效中的規則，尚未驗證
  規則結束或被「交換」後這個欄位會不會更新。
- `FamRuleGauge`（0x630）是觸發下一個把戲的進度；`PendingNextFamSkill` 目前都讀到空。
- 規則 ID 與 SYS_01RUL_xx 的編號相同（8 = 殊死戰）。advisor 已處理：腦霧（+20）、惡魔諭令、終杯宣告。
- 05:26 實測：進度到 3 時法姆提出新把戲。提出畫面出現後幾秒，`LastSuggestedFamSkill` 由 8 變 7（混沌把戲）；
  玩家花 100 硬幣交換後變成 [3, 19]（醒酒水＋把戲稅，Partner 欄位有值＝同時兩條規則），進度歸 1。
  `CurrentFamSkill`（0x2b0）只在發動的瞬間有值，之後又變空。所以用 LastSuggested 當作目前規則是可行的，
  但在「提出、還沒接受」的畫面上也會先顯示提案內容。
- 卡片等級修正（05:3x）：畫面顯示「天堂地獄 Lv. 2、所需 14」時，SkillItemRanks[8] = 3，但手牌那張卡的
  執行期副本在 bIsSealed+8（0x138，沒有反射資訊的 int）是 2；Lv1 的卡這裡是 0。現在用這個欄位當等級
  （1～4，否則 Lv1）。SkillItemRanks 的意義待查（可能是已解鎖的最高等級）。樣本還少，需再驗證。
- 小視窗：法姆把戲只顯示「距離下個把戲還差 N 杯」（3 − FamRuleGauge）；醉意不夠的手牌用紅字。
- 卡片等級再修正（取代上一條）：0x138 不是等級（重置槍擊 Lv1 那裡也是 2）。正確規則：
  SkillItemRanks = 已擁有的最高等級（沒有的 key = 1）；對決中卡片的實際等級 = 已擁有等級之內、
  目前醉意已達到 RankRequiredAlcohol 的最高一級。例：天堂地獄擁有 Lv3、醉意 23～24 → 顯示 Lv2（所需 14），
  醉意到 26 才是 Lv3。卡面上紅色玫瑰的數量就是等級。實作在 advisor.effective_rank / with_levels。
- 05:50 更正：`LastSuggestedFamSkill` 不能當成「生效中的規則」。它顯示 9（腦霧）時，遊戲裡卡片的所需醉意
  仍是原值（錯亂之鐘 10、檢查 1、天堂地獄 2）。可能是把戲被取消或沒生效（subsystem 有 TrickCancelSkillItem /
  TrickCancelButton）。因此小視窗和記錄程式都不再把規則套進計算（rules=()），只顯示距離下個把戲的杯數。
  advisor 裡腦霧／惡魔諭令／終杯宣告的程式碼保留，等找到可靠的「生效中規則」來源再接回去。
- 規則套用方式（使用者指定，06:0x）：只在「偵測到規則改變後的那一輪發牌」套用規則（腦霧、終杯宣告、惡魔諭令），
  那一輪的杯子清空後就不再套用，直到下次規則改變。實作：overlay.rules_for_this_deal 的小狀態機。
  記錄顯示：提案通常在回合 t 結束、桌面清空時出現，影響回合 t+1；雙倍時杯子的濃度已是加倍後的值（10、10、2）。
- 規則生效期間的第二個判斷（06:2x）：FamRuleGauge 在把戲發動後歸 0，要等法姆喝酒才會再增加，
  所以「進度 0、回合 ≥ 2、LastSuggested 有值」＝這一輪有規則生效。這個判斷不需要記憶，工具重開後也成立。
  實測：回合 14 選杯畫面顯示「法姆把戲：殊死戰、腦霧」，檢查所需 21、錯亂之鐘 30，當時進度 0。
- **生效中規則的可靠來源（06:24～06:26 記錄，取代前面幾條的推測）**：`CurrentFamSkill`（0x2b0）從玩家按「接受」
  開始有值，一直到那一輪的杯子清空才變空；提案畫面（還沒接受）和沒有規則的回合都是空的。
  三倍：杯子濃度直接是 ×3（3、15、15），法姆喝完後進度直接變 3，下一輪立刻提出新把戲（腦霧）。
  小視窗現在只用這個欄位（state["fam_active"]）決定要不要套用規則，不再用狀態機或進度推測。
- 被動卡（使用者回報）：手牌有惡醉（201–204）時，自己每喝一杯 +1～+4；惡魔肝臟（101–104）每杯 −1～−4。
  advisor.passive_delta 會加總後套到玩家喝的每一杯（雙手兩杯各算一次）。肝臟假設不會把正的濃度扣成負的（使用者也認為應該不會，但尚未實測）。
  使用者確認（2026-12-13）：惡醉對水也有效（−3 +1 = −2）；嘔吐之吻推給法姆的量包含惡醉加上去的部分。

## 從記憶體讀出的遊戲設定（2026-12-13，scripts/dump_assets.py、dump_effects.py）
輸出在 data/assets_dump.json（168 個資料資產）與 data/effects_dump.json（146 個效果物件）。反射補充：
FProperty 在這個 build 是 0x70 bytes；FStructProperty::Struct 在 +0x70；FArrayProperty::Inner 在 +0x78；
FMapProperty Key/Value 在 +0x70/+0x78；FBoolProperty ByteOffset/ByteMask 在 +0x71/+0x72；TSoftObjectPtr 的路徑在 +0x8/+0x10。
- DA_MainGameRule：InitialAlcoholMax 14、MaxAlcoholMax 99、FamRuleGaugeMax 3、OverkillAlcoholMargin 10、
  HandDiscardCoinPerCard 20、InitialCurrentSkillItemCount 3、SpecialDrinkRatePerKind 10、Weak/StrongSpecialDrinkWeight 50/50、
  BaseDrinkMinRate 60、HardModifiers.FamAlcoholMaxMultiplier 1.5。
- 發牌組合 DrinkDeckPatterns（強:弱:權重）＝ 1:2:45、2:1:45、0:3:5、3:0:5。
- DrinkTransformRules：DA_Drink_0010 → 水（Rate 30）、→ 生命之水（Rate 100），都要求目標已解鎖。
- 酒：10=1、20=5、30 水=-3（bIgnorePerGlassAlcoholEffects）、40=9、50/60/70=1（特殊）、80/90/100/110=5（特殊）、
  120 亞斯塔祿（bAlcoholFollowsBartender）。每種酒的 AdditionalSkills 權重：檢查 70、雙手 20、醒酒 10。
- 法姆選杯 DA_Fam_SelectGrassAlgorithm：AmarettoPickChance 1.0、CenterGlassLowDegreePickChance 0.5、
  CenterGlassDegreeThreshold 1、PlayerIntoxicationThreshold 3、FamLimitMargin 5、FamLimitPercentThreshold 0.2。
  只有參數，判斷邏輯在原生程式碼裡讀不到。記錄統計（52 回合）：兩杯濃度不同的 20 次裡她選較濃的 14 次、較淡的 6 次；
  中間杯可選的 32 次裡選了 17 次。
- 把戲能力參數：禁止 SealChance 1/3（檢查 1/4）、限制 CheckRerollChance 1/3、法姆的祝福 MaxDownPerTurn 10、
  終杯宣告 ResetBelowMax 6、雙倍 Multiplier 2、宿醉換成 DA_SkillItemV2_0201。
- 水的 bIgnorePerGlassAlcoholEffects：使用者確定水會被加倍成 −6，也會因惡醉變成 −2，所以這個標記不是指這兩種效果（意義未明，計算不使用它）。

## 法姆選杯邏輯（反組譯 BCS_BartenderSelectGlassAlgorithmDataAsset::SelectGlass，模組偏移 +0x4d9d270）
工具：capstone 5.0.9 裝在專案內 tools/pylibs（pip --target，不進系統 Python，快取照慣例在 D:\AI\cache\pip）；scripts/disasm.py。
反組譯輸出在 data/code/*.asm。UFunction 的原生函式指標在 UFunction+0xd8。
流程（只考慮沒被玩家選走的杯子）：
1. 桌上有 DrinkID==160 的酒（程式裡叫 Amaretto；目前載入的酒只到 120，160 是哪一種未知）→ 以 AmarettoPickChance(1.0) 選它。
2. 沒有任何一杯 bIsOpenedToPlayer → **完全隨機**。
3. 有公開的杯子時才看「中間杯」濃度 C（DrinkData.Alcohol，基礎值）：
   - C ≤ 1：50% 選中間；否則若玩家醉意 ≤ 3 選中間；否則若法姆快到上限（上限−醉意 < 5 或 醉意/上限 > 0.8）選中間。
   - 其餘：若有法姆自己放的杯子（PlacedBy==法姆）濃度 F，且 C < F、喝了中間不會超過上限 → 選中間。
   - 喝中間會超過上限 → 從另外兩杯隨機；否則全部隨機。
實測：一般回合三杯都沒有 opened 旗標，所以平常就是隨機（記錄 52 回合的統計也符合）。

## 錯亂之鐘
效果 SelectGlassTwice_Fam，RandomPercent：Lv1 50、Lv2 70、Lv3 90、Lv4 100（之前程式用的 BELL_FAIL 要對照）。
成功時啟動 GA_SkillEffect_SelectGlassTwice_Fam（標籤 Bacchus.SkillEffect.Drink.Twice.Fam）。
watch_log 現在記錄 bIsActive 的 GA_SkillEffect_* 實例（「能力[...]」）與杯子旗標 o/k/f，等使用者用一次鐘來確認判定時機。
注意：沒用牌時也看到 SelectGlassTwice（雙手）顯示為啟動中，旗標可能殘留，要看變化而不是絕對值。
其他機率：醒酒類 ReduceAlcoholResultRandom 10/25/50%、×0.5；OffsetAlcoholResult −4。
- 錯亂之鐘實測（2026-12-13，3 次）：打出後約 1 秒內判定。成功 2 次 → SelectGlassTwice_Fam 變 active 並維持到法姆選完第一杯；
  失敗 1 次 → 從未變 active，法姆只選一杯。overlay.bell_text 用這個訊號顯示「有效／失敗」。
- 天堂地獄變出來的杯子帶 bIsOpenedToPlayer（o）；發牌洗牌期間三杯也短暫帶 o。有 o 的杯子存在時法姆走「看中間杯」邏輯（建議尚未模擬這段）。
- advisor._fam_picks 已改用反組譯出的選杯邏輯（suggest(..., opened=)；方案含天堂地獄時也視為公開）。
  實測 PlacedBy 全為空，所以「比法姆自己放的杯子淡」那條分支不會觸發，未實作。
  假設：中間杯＝三杯時左右排序的第 2 杯；「避開中間」分支在程式裡是取陣列第 2、3 個元素，假設陣列第 1 個是中間杯（未驗證）。
  未驗證：檢查／惡魔的祝福是否會讓杯子帶 o；DrinkID 160 是哪種酒。
- 檢查：使用者確認有機率多打開幾杯（所以公開杯數會變）。
- 惡魔的祝福：倍率存在 BCS_Glass.EffectToDrink.Multiplier（杯子 +0x2e8，float），不在 DrinkData。board 現在輸出 base／mult，alcohol=base×mult。
  （2026-12-13 使用者截圖：中間杯祝福後遊戲顯示 15，小視窗原本仍顯示 5。）祝福也會讓該杯帶 o（公開）。
  法姆選杯看的是 DrinkData.Alcohol（基礎值），advisor 目前用乘過的值，祝福中間杯時「會不會超過上限」的判斷可能偏保守。
- advisor 的法姆選杯改用中間杯的基礎濃度（suggest(..., bases=)）。待驗證樣本：2026-12-13 T19 中間杯 5×9=45、法姆 105/132。
- 2026-12-13 T23 實測否定預測：中間杯＝公開的水(−3)、法姆 125/132（>80%）、玩家選杯3 → 法姆選了杯1(5)，沒拿中間。
  反組譯的參數順序已確認（GlassPlacementHandler, Player, Bartender），狀態欄位偏移也對（AlcoholCurrent 0x124、AlcoholMax 0x12c）。
  未解。假說：找中間杯的函式（+0x4dc6410/+0x4dc6630）要求杯子根元件世界座標與 handler 相差 < 1e-4，
  若找不到中間杯則函式回傳空指標，呼叫端另有後備（可能就是隨機）。也可能實際選杯根本不走這個函式。
  因此 advisor.SMART_FAM = False（回到隨機假設）；watch_log 新增 wx（杯子世界 X）供下次核對。
  T19（中間 45、法姆 105/132）她也選了旁邊。
- 深入分析（2026-12-13）：scripts/xrefs.py（找 call/jmp 目標）、scripts/bpxref.py（掃藍圖 bytecode，UStruct::Script 在 +0x60）。
  SelectGlass 的實作（+0x4d9d270）在原生碼裡只有它自己的 exec thunk 呼叫 → 只可能由藍圖呼叫。
  回合狀態（GA_MainGameState_*）是藍圖能力，只在對決中載入；探索階段掃不到任何藍圖引用 SelectGlass。
  scripts/wait_analyze.py 會等下一場對決開始，輸出 data/fam_select_analysis.txt（誰呼叫演算法、各狀態的呼叫順序、杯子世界座標）。
  GetGlassCenter = +0x4dc6410（BCS_GlassPlacementHandler）。原生函式位址表可用 UFunction+0xd8 取得（thunk）。

## 結論：法姆選杯是純隨機（2026-12-13，對決中掃藍圖 bytecode 確認）
- 回合狀態 GA_MainGameState_SelectGlassBartender 把能力 GA_Fam_SelectGlass_C 交給法姆執行。
- GA_Fam_SelectGlass 的腳本（1030 bytes，存於 data/code/GA_Fam_SelectGlass_ubergraph.bin）：走訪桌上杯子 → IsValid 檢查 →
  Array_Add 進 "Target Glasses" → KismetArrayLibrary::Array_Random → 呼叫 Select。沒有任何條件分支看濃度。
- 它有一個變數 "Select Algorithm"（指向 DA_Fam_SelectGrassAlgorithm），但整個記憶體 14,037 個函式的腳本裡，
  沒有任何一個以指標（EX_FinalFunction）或名稱（EX_VirtualFunction 0x1B / EX_LocalVirtualFunction 0x45）呼叫
  BCS_BartenderSelectGlassAlgorithmDataAsset 的任何函式；原生碼也只有它自己的 thunk 呼叫。→ 那套「看中間杯」演算法是沒接上的死碼。
- 順帶確認：GetGlassCenter 找得到中間杯（中間杯世界座標 x=0.0，與 handler 相同；GlassesOnBoard[0] 是中間杯），所以先前「找不到中間杯」的假說是錯的。
- 教訓：原生函式存在不代表有被用到，要先查呼叫者（xrefs.py + bpxref.py）。advisor.SMART_FAM 維持 False。

## 規則核對（2026-12-13，反組譯原生函式 + 讀卡片效果參數；data/effects_by_owner.json、data/rules_scripts.txt、data/code/*.asm）
喝酒計算（BCS_DrinkerStatusComponent::PreviewAlcoholDelta → +0x4daac00，每杯 +0x4da9ca0）：
- 每杯值 = trunc(DrinkData.Alcohol × 杯子倍率)，夾在 −99～99。
- 每杯的「加減型」效果（BCS_DrinkResultEffect_AddAlcohol；惡醉 +1～+4、惡魔肝臟 −1～−4）逐一套用：
  一般酒套用後若 < 0 → 歸 0（肝臟不會扣成負數）；
  水（bIgnorePerGlassAlcoholEffects）只接受「讓數值變大」的效果 → 惡醉 −3→−2 有效、肝臟無效（維持 −3）。使用者實測 −2 相符。
- 各杯加總後，再套用非加減型效果：雙手減半（BP_DrinkResultEffect_MultiplyAlco：總和 > 0 才乘 0.5 並無條件捨去）、反轉、僅過度灌醉、嘔吐之吻（GiveDeltaAlcohol 另外累加給對手）。
- 過度灌醉（IsFamOverkill, +0x4df27a0）：法姆「醉意 − 上限」≥ OverkillAlcoholMargin(10) 且玩家沒倒。是 ≥10，不是 >10。
- GetAlcoholOverflow = max(0, 醉意 − 上限)。
卡片參數（依等級 1→4）：檢查多開一杯 0/30/60/90%；雙手減半 0/10/25/50%；醒酒 醉意 −8/−8/−8/−10、上限 −3/−2/−1/−1；
祝福 ×2/3/4/5；鐘 50/70/90/100%；突破 抽檢查 0/50%/100%(1張)/100%(2張)；禁藥給 肝臟 −1/−2/−3/−4；
天堂地獄 硬幣轉速 100/50/25/10%（越高級越慢，可瞄準）；嘔吐之吻 用後清空手牌並補 0/1/2/3 張檢查；
重置槍擊 其他手牌全部隨機換，另 0/25/50/100% 抽檢查；被動卡（肝臟、惡醉）AutoRemoveRemainTurn=2（兩回合後消失）；檢查需要有未公開的杯子。
惡魔諭令：法姆喝的量反向（使用者確認：她喝到水會 +3）。
advisor 已修：過度灌醉 ≥10、終杯宣告需要量、水與肝臟、雙手減半對負數不生效、諭令時法姆數字顯示正確正負號；
overlay：剛提案、尚未接受的把戲也先套用（以 LastSuggested 在本回合內變動為準）。

## 模擬與壓力測試（scripts/sim.py，2026-12-13）
用法：py -3 -X utf8 scripts/sim.py <對決場數> <亂數種子>。先跑 4000 個隨機局面檢查 suggest()，再用記錄裡的真實發牌打完整對決。
抓到並修掉的問題：(1) 手上有多張相同終結牌（兩張鐘）時同一方案被重複計分、機率加總成 2；
(2) 擲硬幣的方案原本在擲之前就固定後續動作 → 新增「看結果再決定」方案（每個硬幣結果各自選最佳後續，方案 key=("adaptive", steps)，describe 會列出各分支）。
剩下 1 個誤報：檢查式沒把醒酒降醉意算進去。模擬的簡化之處寫在 sim.SIMPLIFIED；勝率數字只適合比較手牌組合，不代表真實勝率。
- 評分權重：使用者決定（2026-12-13）不要改成依剩餘酒量比例加權，維持「你 +1 與法姆 +1 同重」，理由是比例制不好驗證。

## 對局記錄與回報（2026-12-13）
- scripts/duellog.py：小視窗右上角「對局記錄」（預設關、設定鍵 duel_log），寫到 %LOCALAPPDATA%\PukeyOverlay\logs\duel_YYYYMMDD.log（format 2，保留 30 檔）。只含遊戲狀態。
- 「開啟」連結會開記錄資料夾。overlay_error.log 在上一層。
- scripts/log_stats.py <檔案或資料夾>：統計發牌組合、法姆選杯、鐘成敗；也吃舊的 data/watch.log（舊行沒有「生效／能力」欄位，鐘的成敗在舊行不可靠）。
- 目前合計：法姆兩杯不同時選濃的 20/39（51%）；位置 左29 中28 右25。
- share/PukeyOverlay.zip 已於此時更新為最新 exe 與說明。
- overlay 更新迴圈改為出錯不中斷，資料停住超過 3 秒會顯示並自動重連。
- 統計入口（2026-12-13）：stats\inbox 放收到的記錄 → 雙擊 stats\統計.cmd → 產生 stats\report.txt 並用記事本開啟。
  來源＝inbox + %LOCALAPPDATA%\PukeyOverlay\logs + data\watch.log；內容相同的檔案以雜湊去重。
  report 含：檔案／對決／回合數、烈酒杯數對照設定(45/45/5/5)、三杯組合、法姆選杯與位置、鐘、天堂地獄結果、把戲生效次數。
  已知限制：舊 watch.log 的行沒有「生效」欄位，雙倍／三倍回合會混進「無把戲發牌」；烈酒判定以 5 為烈、1/水/9 為淡（依 DrinkTransformRules 推測）。
- log_stats.py 改為兩欄（全部／僅新格式，以檔頭 '--- start … format N ---' 判定新格式）；發牌統計用祝福前的基礎值。

## 起手牌組與打法搜尋（scripts/strategy.py，2026-12-13，data/strategy_mine.txt）
每種起手 150 場、你上限 44、法姆上限 160、你目前的卡片等級；簡化同 sim.py（發牌取自記錄、抽牌與把戲為自訂模型），數字只適合互相比較。
- 建議程式是逐回合貪心，不會留牌。加了「攻擊牌留到能灌倒才用」的打法後勝率大幅提高：
  祝福×2＋嘔吐之吻＋醒酒 45% → 87%（留到 ≥50% 灌倒）→ 100%（留到確定灌倒）；祝福×2＋鐘＋嘔吐之吻 59 → 87 → 97%；
  祝福×2＋鐘 49 → 85 → 51%（鐘 Lv1 只有 50%，等「確定」反而等不到）；祝福×3＋鐘 68 → 85%，平均 17.6 回合結束。
- 沒有特殊牌 38%；單看卡片，醒酒最能提高勝率（60%），嘔吐之吻被貪心用掉時最差（45%）。
- overlay 新增「留牌：」一行（首選用了攻擊牌但灌倒機率 < 50% 時，顯示不用攻擊牌的最佳打法）；嘔吐之吻的步驟文字加註「手牌會清空」。（尚未重新打包）

## 發牌／抽牌／把戲機率（反組譯）
2026-12-13。來源：原生碼反組譯（data/code/*.asm）＋專案內 extracted/ 的藍圖 bytecode 離線解碼（data/code/bp_disk/*.txt，
腳本大小與對決中量到的記憶體大小完全相同：PlayDrinkToBoard 6412、DrawCard 4615、SuggestChangeRules 5925）。只列已確認的事實。
工具：scripts/kismet.py（記憶體中的藍圖解碼）、uasset_bp.py（extracted 套件的藍圖解碼，不需要對決）、uasset_data.py（無版本屬性資料資產）、
re_levels.py → data/levels.json、re_trick_table.py → data/trick_tables.txt、re_live.py（即時讀酒池）、re_dis.py、re_info.py。

發牌（每回合三杯）
- 沒有「整副牌組」：每回合 GA_MainGameState_PlayDrinkToBoard 呼叫 SetupDrinkDeck（+0x4df7780），先清空 DrinkDeck 再重新產生三瓶。
  ShuffleDrinkDeck 是空函式（只有 ret）。InitDrinkDeck／DrinkDeckTemplates／PlayPlayerDrinkToBoard 在這個流程裡沒有被用到。
- 記憶體裡 DrinkDeck 會多出幾筆：乾杯後 Cheer::Back to Deck 把雙方喝掉的酒用 AddDrinkToDeckRandom 插回去，下一回合 SetupDrinkDeck 又清空，不影響發牌。
- 組合：從 DrinkDeckPatterns 依權重抽一筆（RandRange(1,100)）→ 烈:淡 = 1:2 45%、2:1 45%、0:3 5%、3:0 5%。
- 酒池：開局 GA_MainGameState_Start::Init Drink Deck 用 GetUnlockedDrinks 建 DrinkDeckOptionMap，以 Alcohol ≥ 4 分成烈／淡兩組。
- 每一格各自獨立抽（可重複）：該組的基本酒 B、特殊酒 S（同 ID 只算一種）。
  基本酒比重 = max(100 − SpecialDrinkRatePerKind(10) × 特殊酒種數, BaseDrinkMinRate(60))；每種特殊酒比重 = 50（淡 WeakSpecialDrinkWeight／烈 StrongSpecialDrinkWeight）
  × DrinkDrawModifier.SpecialDrinkRateMultiplier × 靈魂的 SpecialDrinkRateMultipliers[酒ID] × 難度的 SpecialDrinkRateMultiplier。
  抽到基本酒的機率 = 基本比重 ÷（基本比重 + 特殊比重總和），基本酒之間均分；否則依比重抽特殊酒。
  目前存檔（已解鎖 10、20、50、60、70、80、90、100、110，倍率全為 1）：淡格 10=31.8%、50/60/70 各 22.7%；烈格 20=23.1%、80/90/100/110 各 19.2%。
- 抽出後依序套用 DrinkTransformRules（先 DrinkDrawModifier 的附加規則，再 DA_MainGameRule 的）：來源符合、目標沒被禁、
  目標「可用」（在酒池裡，或在 TemporarilyDrawableDrinks 裡）時，擲 0～99 < Rate 就換成目標，第一條成功就停。
  所以水(30)／生命之水(40) 只在把戲把它們設成暫時可抽時出現：地獄香艾酒(10) → 水 30%，否則 → 生命之水 100%（兩者都可用時＝水 30%／生命之水 70%）。
- DrinkDrawModifier.AllowedAlcohols 非空時（例如殊死戰），不分烈淡，酒池改成「濃度在清單內」的所有酒。
- 亞斯塔祿(120)：濃度 = 法姆目前醉意 × 2^祝福次數，夾在 −99～99。祝福（BlessDrinkByDrinkID）每次把該酒濃度 ×2。
- 產生後 DrinkDeck 依濃度由高到低、同濃度依 DrinkID 由小到大排序（只影響預覽板顯示順序）。
- **玩家可以重抽**：三瓶先顯示在預覽板（Drink Board），左鍵 Reroll＝付 RerollCost 再呼叫一次 SetupDrinkDeck，右鍵 Accept＝CalcDrinkDeckBonus 加硬幣後把三瓶放上桌。
  程式本身每次 SetupDrinkDeck 都是 45/45/5/5，程式裡找不到其他會改變烈淡比例的地方（沒有把戲生效時）。
  記錄裡「兩杯烈酒 57%／一杯 29%」唯一對得上的機制是玩家重抽後才接受（記錄只看得到接受後的三杯）；這一點是推論，尚未用記錄驗證。
  重抽費用（GetRerollCost，+0x4df0d20）= max(本回合已重抽次數 − 靈魂 FreeChangeCountBonus, 0) × 該回合的 RerollCostBase × 倍率；RerollCount 的初始值未查。

抽牌（GA_MainGameState_DrawCard）
- 玩家這回合喝的每一杯（DrinkerStatus.GetLastDrink().Drinks，雙手＝兩杯，沒喝＝零杯）：
  (1) 抽一張基本卡：GetAdditionalSkillRandom（+0x4dc3790），比重 = 該酒 AdditionalSkills 的 Weight × HandCountDrawDecay^(手上同 ID 張數)。
      所有酒都是 檢查 70、雙手 20×0.7^n、醒酒 10×0.7^n（檢查的衰減是 1.0，不衰減）。
  (2) 該酒有 AdditionalSpecialSkill 就必定再拿那一張（50→天堂地獄、60→錯亂之鐘、70→嘔吐之吻、80→突破、90→惡魔的祝福、100→重置槍擊、110→禁藥）。
- 再加上 DrinkerStatus.DrawCardEffects 裡每個效果指定的卡（突破／嘔吐之吻／重置槍擊的「抽檢查」等），然後清空 DrawCardEffects。
- ApplyReplaceHandOnDraw 回傳 true（有排隊的換手牌）時，跳過 (1)(2)，只拿效果指定的卡。
- 跟酒的 TP、濃度、杯數以外的東西無關；卡片上的 RandomDrawRate 在這個流程沒有被讀取。
- 卡先用 AddCurrentSkillItemAllowOverLimit 加進手牌，超過 GetHandLimit（BaseHandLimit + 靈魂 HandLimitBonus，目前 4+0）才進棄牌模式。
- 開局手牌（ResetCurrentSkillItemsToInitial，+0x4e10010）：min(5, InitialActiveTrickCount + Bonus) 張，同樣用 70/20/10 與衰減抽。

法姆把戲
- 進度：OnBartenderDrinkedForFamRuleGauge，法姆每喝一杯 +1（有倍率時 × 倍率），滿 FamRuleGaugeMax(3) 的溢出量保留到下一輪。
- GA_MainGameState_SuggestChangeRules：IsFamRuleGaugeFull（或 ForceSuggest）才提案 → SelectRandomFamSkillItem（+0x4df6c70／+0x4df6320）。
  接受 → ApplyFamSkill、ResetFamRuleGauge。付錢交換 → PayFamRuleChangeCost 重抽一次（目前是一對時，重抽強制還是一對）。
- 候選＝關卡表 FamSkillItems 中 Weight > 0、bIsEnabled、符合出現條件的項目；比重 = Weight × 縮放 × 難度的 FamSkillWeightMultipliers（目前為空＝1）。
  縮放 WeightScaling：0＝1；1＝法姆醉意比例；2＝法姆醉意 ≥ 上限一半時 ×2（只有終杯宣告 14 用到）。
  出現條件：RequiredUnlockedSpecialDrinkCount（已解鎖的特殊酒種數）、RequiredUnlockedDrinks、RequiredFamAlcoholPercent（醉意×100 ≥ 百分比×上限）。
  資料：混沌把戲(7) 需 2 種特殊酒；亞斯塔祿(6) 需解鎖酒 120 且法姆 ≥ 50%；煉獄七杯(5)、10、盲洗牌(16) 的 bIsEnabled 是 false。
- 一對：關卡表有 FamSkillCombos 時，機率 = FamSkillComboBaseChance × (法姆醉意 ÷ 上限)；成立就從組合表依比重抽
  （固定組合，或 bRandomPair＝從單張候選獨立抽兩張、最多試 32 次到兩張相容為止；隨機一對的交換費 = 兩張費用和 × RandomFamSkillPairCostPercent(70)%）。
- 各關卡表（data/levels.json；完整機率表在 data/trick_tables.txt）：FamSkillComboBaseChance 第 1～5 關 = 0、0.4、0.7、1.0、0。
  第 1 關：1(2.0) 3(0.5) 4(2.0) 5(1.0) 7(1.0)；第 2 關：1(1) 3(0.5) 8(1.5) 19(1.5) 9(1.5) 5 7；
  第 3 關：2 8 9 11(1.5) 12(1.5) 19(1.5) 13(1.5) 6(2.0) 14(縮放2) 5 7；第 4、5 關：2 8 9 11 12 19(1.5) 13(1.5) 14(縮放2) 15(1.5) 16(1.5) 6(2.0) 17(1.5) 5 7。
- 用哪一張表：GetFamTableGameLevel（+0x4e0ae40）。一般關卡＝目前關卡；最後一關（挑戰，99 回合）＝該回合 Rounds[勝場+1].FamTableLevel
  （第 1～26 回合 1、27～53 回合 2、54 回合起 3），「Level4 戰」（IsChallengeLevel4Battle）時用第 4 關的表。
- 法姆醉意上限 = floor(Rounds[勝場+1].FamAlcoholMax × 難度 FamAlcoholMaxMultiplier)；最後一關一律套 HardModifiers（×1.5）。
- 補充（主對話，2026-12-13）：上面「發牌／抽牌／把戲機率」一節中，把戲用哪張關卡表（挑戰模式第 47 回合對應表 2，但實際出現的把戲只符合表 3／4）仍未解；
  進度累積規則與 GetFamTableGameLevel 是「讀到程式但呼叫端未驗證」。「2 杯烈酒偏多是因為玩家會重抽」是推論。
- 「喝特殊酒得特殊牌」用記錄驗證：66 次中 62 次相符（50→天堂地獄、60→鐘、70→嘔吐之吻、80→突破、90→祝福、100→重置槍擊、110→禁藥）。
  overlay 的杯子下方新增「得 XX」。手牌上限 4（BaseHandLimit）。每喝一杯抽一張基本牌（檢查 70／雙手 20／醒酒 10，雙手與醒酒每多持有一張權重 ×0.7）。
- 使用者確認（2026-12-13）：會刻意重抽到 [1,5,5] 這類組合，所以記錄裡「2 杯烈酒」偏多是重抽造成的，不是遊戲機率偏離 45/45。
  記錄的是接受後的發牌，不能用來驗證原始發牌機率；模擬要另外加入重抽策略。
- 使用者確認：每回合第一次重抽通常免費，之後至少 60 硬幣起跳（與讀到的「挑戰第 11 回合起 RerollCostBase=60、免費次數 1」相符）。

## 用真實發牌／抽牌規則的模擬（scripts/strategy2.py，2026-12-13）
每種打法 800 場，你上限 44、法姆 160，目前卡片等級；把戲仍是自訂模型、不含硬幣與付費重抽、起手 2 張基本牌。
- 有牌就用＋免費重抽一次 100%（36.2 回合）；有牌就用、不重抽 94%；留牌＋重抽 68%；留牌、不重抽 20%；留牌＋為祝福／嘔吐之吻喝濃的 56%（29.1 回合）。
- 結論反轉：strategy.py 的「留牌勝率高」是「固定起手、每回合只補一張基本牌」假設造成的。實際上約七成的酒會給特殊牌，手牌上限 4，留牌等於浪費牌位。
- overlay 的「留牌：」一行依據已不成立，下次打包時移除。勝率絕對值偏樂觀（把戲模型簡化），只看相對差距。
- 4 次喝特殊酒沒拿到對應牌：使用者推測是手牌被重置槍擊（隨機換手牌）或法姆把戲整批換掉（未用記錄驗證）。
- overlay：移除「留牌：」，新增「同濃度的杯子喝哪杯可得較好的牌」提示（順序暫定 祝福>天堂地獄>鐘>突破>嘔吐之吻>禁藥>重置槍擊）。已安裝 GitHub CLI（winget，C:\Program Files\GitHub CLI）。
- 把戲表查證（2026-12-13，未進對決）：GetFamTableGameLevel 實作 +0x4e0ae40。進度 +0x1dc＝已判定的回合（勝場+1），+0x1e0＝「升級戰」旗標，
  由 +0x4e06aa0 設定：該回合 InternalLevel ≥2 且 > +0x1d8（已到過的最高 InternalLevel）時為 1 → 用第 4 張表。即每個新 InternalLevel 的第一回合（9、18、27、36、45、54…）。
  現值：勝場 47、+0x1d8=6、+0x1dc=48、旗標 0 → 第 48 回合照資料應用表 2。但記錄中第 47 回合出現的把戲（11、12、13、14）只在表 3／4。
  矛盾未解；可能是記憶體中的關卡資料與 extracted 的檔案不同（遊戲更新過？）。需在對決中讀 DA_GameLevel_05 的 Rounds 與 FamSkillItems 實際內容。
- 對決中再查（第 48 回合，旗標 0）：Select helper 確實是 GameLevelDatas[GetFamTableGameLevel()-1]，順序 01～05 無誤，沒有差一的問題。
  但關卡資產在我的物件列舉中找不到（列舉不完整：索引 5 萬多、計數只有 3.9 萬），無法直接讀記憶體中的表。改用實測：本場若出現表 2 以外的把戲（表 2＝1、3、8、19、9、7），則靜態讀法有誤。

## Rust 重寫（rust/，2026-12-13 開始）
- 環境：既有的 rustup（C:\Users\wesle\.cargo，stable-x86_64-pc-windows-msvc）＋ VS Build Tools 2022，沒有另外安裝東西。
- 建置：`cargo build --release`（在 rust\），輸出 rust\target\release\PukeyOverlay.exe。
- 階段 1 完成：advisor.rs（scripts/advisor.py 的移植，去掉已確認是死碼的 SMART_FAM）。
  驗證：`py -3 -X utf8 scripts/rs_compare.py 6000 7` 把隨機局面餵給兩版逐字比對，9000 個局面 0 個不一致。
  注意 Python 3.12+ 的 sum() 對浮點數用補償加總，Rust 端用 psum() 仿照，否則平均值顯示會差 0.1。
- 待做：mem（讀程序記憶體）→ ue（FName／物件表／反射）→ board（狀態快照）→ 視窗 → 靜音、對局記錄、設定。每階段都要與 Python 版對同一畫面比對。
- Rust 版完成（2026-12-13）：mem／ue／board／view／ui／audio／duellog 全部移植。實測（對決中）：連線 0.5～0.8 秒（Python 28 秒）、
  每次快照約 50 微秒、物件重掃 0.04 秒、exe 365 KB、記憶體 18 MB；狀態行與 Python 逐字相同；背景靜音實測音量降為 0；對局記錄沿用 format 2。
  未驗證：遊戲關閉再開的自動重連、鐘的提示、提案中把戲、其他電腦／其他 DPI。
- 專案整理：舊 Python 小視窗移到 legacy/；根目錄 PukeyOverlay.exe 是現役入口（build.ps1 重新建置並更新分享包）；分析腳本留在 scripts/。
- 圖示：scripts/make_icon.py 把本機遊戲 exe 的圖示加上板手徽章，build.rs 內嵌進 exe（素材與產生的 ico 不進版控）。exe 498 KB。
