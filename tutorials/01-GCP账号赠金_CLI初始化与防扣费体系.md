# 第 01 册：GCP 账号赠金、CLI 初始化与防扣费体系

> **导航**：← 上一册：[第 00 册：企业级云原生全栈项目总架构设计、技术全景与演进蓝图](./00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 02 册：VPC 网络规划、子网 CIDR 与防火墙实战](./02-VPC网络规划_子网CIDR与防火墙实战.md) →
>
> **KubeForge 全链路位置**：**第 1 站（起跑线：资金安全与项目底座）** → 完成后你将拥有一个绑定了赠金、开启了 8 大 API 与 200 HKD 预算护栏的隔离项目 `k8s-learn-shy` → 下一站：[第 02 册：VPC 网络规划](./02-VPC网络规划_子网CIDR与防火墙实战.md)
>
> **本册对应里程碑**：`G0`（L1 环境初始化与成本护栏） · **预计学习时长**：60–90 分钟 · **包含标注图**：**24 张**（含真实中文控制台实拍标注截图与防扣费/初始化/验收图解）
> **本册学完你能独立做到**：**从 0 领取 Google Cloud 免费试用 `$300`（约 `HK$2,351`）迎新赠金及 Developer Program 赠金**、用大白话讲清 GCP「组织 → 项目 → 结算账号」三层关系、在网页控制台核验真实赠金余额并理解为什么 API 查不到它、在 Windows 本机配通 `gcloud` CLI 与 Clash 代理及多配置隔离、用网页与 CLI 双通道建好项目并启用全部 8 大 API、建立 `200 HKD/月` 预算护栏、避开负载均衡/静态 IP/云盘/镜像仓库等隐性扣费陷阱，并在出错时 1 分钟内定位与回滚。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册属于底座初始化阶段，主要用到 CLI 安装包与成本护栏脚本（无业务镜像拉取）。

| 类别 | 仓库路径 / 工具 | 版本 / 用途 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **克隆教学仓库** | `k8s-learn-gcp/` | 全部脚本与教程源码 | [github.com/shiranzby/KubeForge](https://github.com/shiranzby/KubeForge) |
| **本机休眠与恢复脚本** | `scripts/pause_lab.sh` / `resume_lab.sh` | 本机 Git Bash / WSL 专用 | [pause_lab.sh](../scripts/pause_lab.sh) · [resume_lab.sh](../scripts/resume_lab.sh) |
| **API 清理巡检脚本** | `scripts/cleanup_gcp_api.py` | 默认只读巡检（零写入）；执行清理须显式加 `--apply --project <ID> --yes` | [cleanup_gcp_api.py](../scripts/cleanup_gcp_api.py) |
| **基线与销毁台账** | `docs/g0-env-check.md` · `docs/cost-and-destroy.md` | 环境与零残留核验 | [g0-env-check.md](../docs/g0-env-check.md) · [cost-and-destroy.md](../docs/cost-and-destroy.md) |
| **Google Cloud 免费试用** | `$300` 迎新赠金（90 天） | 身份验证后开通 | [cloud.google.com/free](https://cloud.google.com/free) |
| **Google Cloud SDK (`gcloud`)** | Windows / Linux CLI | 推荐 `winget` 或官方安装包 | [gcloud CLI 官方安装文档](https://cloud.google.com/sdk/docs/install) |
| **本机 SSH 隧道脚本** | `scripts/tunnel_helper.ps1` | PowerShell 一键映射 8+12 端口 | [tunnel_helper.ps1](../scripts/tunnel_helper.ps1) |

---

## 第 0 步：纯零基础注册谷歌云账号并领取免费赠金（全流程）


![GCP 注册领赠金与防扣费安全闭环](../docs/images/01f_gcp_signup_credit_safety_flow.png)

> **图解导读**：绑卡仅做身份验证，未手动点升级前免费试用不会自动扣真钱；切记 Budget Alert（预算告警）**只发邮件不会自动停机**，真正的 `$0.00` 防线靠每晚下课在本机跑 `pause_lab.sh`，跨周用 `python scripts/cleanup_gcp_api.py --project=<ID>` **先只读巡检**、确认无误后再显式加 `--apply --project <ID> --yes` 执行清理。
>
> **真实账单避坑提醒（基于两日 4 轮实测脱敏样本）**：
> - `Live costs by SKU` 页面**不含迎新赠金抵扣**（仅反映 Free Tier 免除后的净额）；`HK$23.69` 实为 `HK$48` 毛额减免 Free Tier 后由 `$300` 迎新赠金全额覆盖（信用卡实付 `HK$0.00`）。
> - 抓出两项默认隐性开销：**托管 Prometheus（GMP `HK$2.63`）** 与 **Network Intelligence Center（`HK$4.20`）**。`scripts/up_gke.sh` 现已默认传 **`--no-enable-managed-prometheus`**，直接省去双写采样费。
> - 停机留盘边界：`k8s-mgr` 30GB 盘在账号首块免费 30GB 被其他项目占用时，停机仍计约 `HK$0.31/天`（72 天仅 `~HK$22.5`）；只有删盘删集群才是彻底归 `$0.00`。

如果你现在连 Google Cloud 账号都还没有，先花 5 分钟完成以下 4 步；已经领完赠金的同学可直接跳到第一节「1.1 生活类比」：

1. **准备材料**：一个正常使用的 **Google 账号（Gmail）** + 一张支持外币（Visa / MasterCard）的实体信用卡或借记卡（**仅供身份验证防滥用，免费试用期满不会自动扣真钱，除非你手动点「升级为完整结算账号」**）。
2. **激活 `$300`（约 `HK$2,351`）迎新赠金（90 天有效）**：
   - 浏览器访问 `https://cloud.google.com/free`，点击「免费开始使用（Get started for free）」；
   - 选择国家/地区（如香港则以 `HKD` 结算，美国则以 `USD` 结算——**币种一旦创建不可修改**）、填写身份验证卡片完成 `$0/$1` 预授权验证（会原路退回）；
   - 成功后自动创建你的第一个结算账号（`My Billing Account`，形如 `0197E4-XXXXXX-XXXXXX`）。
3. **（可选加分）领取 Google Developer Program 月度赠金**：
   - 访问 `https://developers.google.com/program`，符合条件的开发者订阅（Premium / 活动权益）可额外获得每月 **`HK$783.73`（约 `$100`）** 抵扣额度；在结算控制台「奖励（Credits）」页会与迎新赠金并排显示并自动优先抵扣符合条件的 SKU。
4. **防踩坑安全承诺（新手必读）**：
   - 看到顶部黄色横幅提示「免费试用版状态」时，**不要慌也不要随便乱升级**；
   - 本课程 **全部 24 册实验（含 GKE 企业级 `n2-standard-4` Spot、Rook-Ceph、Kafka、Istio、ELFK、SkyWalking、Pinpoint、Ollama）均设计为单次开机 2–4 小时、学完立即销毁**，每次消耗约 `$0.30–$1.50` 赠金，真实银行卡扣款始终为 **`$0.00`**！

---

## 一、零基础大白话导读：GCP 的层级结构与钱从哪里扣？

### 1.1 生活类比：集团公司 → 部门沙箱 → 财务报销卡

很多初学者刚打开 Google Cloud（GCP）就被满屏的「组织」「项目」「结算账号」「项目 ID / 项目编号 / 显示名」搞晕。其实只要记住下面这个**公司报销类比**，10 秒就能通透：

- **组织（Organization，`<YOUR_ORG_ID>`）**：相当于**集团总部**，定最高安全规矩（比如「外部门的人不能直接当大老板」）。
- **项目（Project，`k8s-learn`）**：相当于**集团里单独隔离的一间实验室/部门**。我们建的所有 VPC、虚拟机、GKE 集群、镜像仓库都锁在这间屋子里——**拆实验室时绝对不会误拆隔壁 Oregon / Iowa / SC 的旧机器！**
- **结算账号（Billing Account，`0197E4-XXXXXX-XXXXXX`）**：相当于**财务部发的一张报销卡**（里面先存着「迎新赠金」和「开发者月度赠金」，用完才会刷你绑定的信用卡）。一个结算账号可以同时给多个项目买单，所以必须在预算里单独盯住 `k8s-learn` 这个项目！

```mermaid
flowchart TB
    ORG["组织 Organization<br/>ID: <YOUR_ORG_ID><br/>（集团总部：安全边界）"]
    BILL["结算账号 Billing Account<br/>0197E4-XXXXXX-XXXXXX · 币种 HKD<br/>（财务报销卡：赠金优先抵扣）"]
    CRED1["迎新赠金 Free Trial<br/>HK$2,351.09 / $2,351.17"]
    CRED2["开发者月度赠金<br/>HK$783.73 / $783.73"]
    BUD["预算护栏 k8s-learn-budget-guard<br/>200 HKD/月 · 50% / 80% / 100% 提醒"]

    P1["项目：k8s-learn（本课程隔离实验室）<br/>项目 ID: k8s-learn-shy<br/>项目编号: <PROJECT_NUMBER>"]
    P2["其他旧项目（Oregon / Iowa / SC）<br/>严禁在本课程中混用或误删！"]

    RES["项目内 8 大 API 与实验资源<br/>VPC / k8s-mgr / GKE Spot / AR / Loki"]

    ORG --> P1
    ORG --> P2
    BILL --> P1
    BILL --> P2
    CRED1 -.->|"自动抵扣"| BILL
    CRED2 -.->|"自动抵扣"| BILL
    BILL --> BUD
    BUD -.->|"仅监控 projects/<PROJECT_NUMBER>"| P1
    P1 --> RES
```

> **初学者最容易混淆的「项目三兄弟」（务必收藏！）**：
> 1. **显示名称（Project Name）**：`k8s-learn` —— 仅给你肉眼看，可重名、可改（显示在控制台顶栏左上角）。
> 2. **项目 ID（Project ID）**：`k8s-learn-shy` —— **全球所有人类里唯一**，不可修改！敲 `gcloud --project=...`、拼 Artifact Registry 镜像地址时一律用它。
> 3. **项目编号（Project Number）**：`<PROJECT_NUMBER>` —— 系统自动生成的纯数字身份证。**建预算护栏 `--filter-projects`** 和 **GKE 默认计算服务账号前缀（`<PROJECT_NUMBER>-compute@...`）** 用的就是它！

![【云端实拍标注】GCP 控制台项目信息中心（k8s-learn-shy 隔离环境）](../docs/images/01g_real_console_home.png)

**实拍核验与点击要点**：
- **① 顶部确认当前项目**：每次执行创建或删除操作前，先盯左上角胶囊确认处于 `k8s-learn`。
- **② 核对项目 ID 与编号**：信息中心显示项目名称 `k8s-learn`、项目 ID `k8s-learn-shy`（纯数字项目编号已在实拍中遮罩脱敏）。
- **③ 估算结算周期费用**：右侧「结算」卡片实时展示周期 `2026/12/1–2026/12/23` 的估算费用 `HKD $0.39`，可一键跳转详细费用。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解首页导航分区与项目选择器字段含义，与上方云端实拍相互对照。

![GCP 控制台首页与项目选择器 k8s-learn-shy 导览](../docs/images/01g_gcp_console_home_webui.png)

**看图导览与操作要点**（首次进入控制台按 ① → ④ 认路）：
- **① 顶部项目选择器胶囊**：点任何「创建」「启用」「删除」按钮前，先核对顶栏显示 **`k8s-learn`**，防止误把资源建进其他旧项目。
- **② 核对「项目三兄弟」**：在信息中心卡片同时确认显示名 `k8s-learn`、全球唯一 ID `k8s-learn-shy` 与纯数字编号 `<PROJECT_NUMBER>`。
- **③ 左侧导航菜单**：本册高频入口只有「结算」「API 和服务」「IAM 和管理」三项，后续 VPC 与 GKE 才展开下方服务。
- **④ 地址栏直达参数**：网址末尾保留 `?project=k8s-learn-shy&hl=zh-cn`，既能锁定项目又能强制中文界面。

### 1.2 手把手导航：在 GCP 网页控制台核验结算概览

**执行环境**：`[GCP 网页控制台点击路径]`
`左上角 ≡ 导航菜单 → 结算 → 选择结算账号 <YOUR_GCP_EMAIL>（ID：0197E4-XXXXXX-XXXXXX） → 费用管理 / 概览`
（直达地址：`https://console.cloud.google.com/billing/0197E4-XXXXXX-XXXXXX?project=k8s-learn-shy&hl=zh-cn`）

![结算概览标注图](../docs/images/01_billing_overview_annotated.png)

请按截图上的 **红框 ① → ② → ③** 顺序逐项核对（**切记先看不要乱点**）：

1. **红框 ①（顶部账号状态：`付费账号` / `管理结算账号`）**：
   - **界面上写的文字**：蓝底提示徽章 **`付费账号`**，右侧齿轮按钮 **`管理结算账号`**。
   - **代表什么**：说明你已经完成了银行卡验证并处于「可正常用赠金自动抵扣」的正式结算状态，不是被冻结的受限试用态。
   - **不要乱点**：不要点「关闭结算账号」或随意解绑项目，否则运行中的资源会被瞬间停服甚至回收。
2. **红框 ②（本月费用汇总大字卡片：`费用 − 节省 = 总费用`）**：
   - **界面上写的文字**：右上角时间按钮选中了 **`本月`**（也可切 `过去 7 天`）；中间大字实测显示 **`费用 $5.21 — 节省 $5.21 = 总费用 $0.00`**，下方还有 **`预测的总费用 $0.00`** 与 **`0% 对比 十一月`**。
   - **怎么看懂**：`费用` 是资源按标价算出来的原始消耗，`节省` 包含 Free Tier 抵扣 + 赠金抵扣，最后的 `总费用 $0.00` 才是真正要从信用卡扣的现金（注意当前结算账号币种是 **`HKD` 港币**，界面简写为 `$`！）。
   - **新人防踩坑**：GCP 账单统计有**最长 24 小时延迟**。今天刚开机跑了 GKE，立刻刷这个页面大概率还显示 `$0.00`——**绝对不能靠「看一眼今天是 0」就以为没烧钱！** 必须靠预算告警 + 每次学完主动关机/删集群来兜底。
3. **红框 ③（左侧三大核心入口）**：
   - **`报告`**：按 **SKU**（具体到某一台磁盘、某一条转发规则）查到底是哪项资源在花钱。
   - **`费用表` / `费用明细`**：查每月汇总与细粒度账单，适合对账。
   - **`奖励`**：**唯一能看到剩余赠金金额和百分比的地方**（立刻进入下一步）。
   - **`账单导出`**：企业里会导到 BigQuery 做 FinOps 报表（个人学习不用开）。
   - **`预算和上限`**：在 **`费用控制`** 分类下，用来设月度 `200 HKD` 提醒护栏。

![【云端实拍标注】项目关联结算账号核验页（已脱敏）](../docs/images/01h_real_billing_linked.png)

**实拍核验与点击要点**：
- **① 确认主结算账号已绑定**：进入 `结算 → 关联的账号`，卡片提示项目已绑定主结算账号（结算账号邮箱/标识已脱敏为 `<EMAIL>`）。
- **② 双入口跳转复核**：点击「前往关联的结算账号」可查赠金与账单，点击「管理结算账号」可核对绑定项目清单。
- **③ 与 CLI 交叉印证**：网页确认后回到 PowerShell 跑 `gcloud billing projects describe k8s-learn-shy`，确保返回 `billingEnabled: true`。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解结算绑定页操作区域与敏感信息遮罩规范，与上方云端实拍相互对照。

![结算账号与项目绑定核验界面导览](../docs/images/01h_billing_account_link_webui.png)

**看图导览与操作要点**（切到左侧「账号管理」核验绑定关系）：
- **① 确认目标项目在列**：确保 **`k8s-learn-shy`** 已挂接在有赠金的 `HKD` 结算账号下，未绑定前连 VPC 都无法创建。
- **② 严防泄露个人敏感 ID**：对外截图、写笔记或提 PR 时，务必把真实结算账号 ID 和邮箱替换为 `0197E4-XXXXXX-XXXXXX` 与 `<YOUR_EMAIL>`。
- **③ 切勿误点停用按钮**：确认状态正常后不要点击「停用结算」或「关闭结算账号」，并用 CLI `gcloud billing projects describe k8s-learn-shy` 复核 `billingEnabled: true`。

### 1.3 手把手导航：核验真实赠金余额（`奖励` 页）

**执行环境**：`[GCP 网页控制台点击路径]`
`结算左侧菜单 → 费用管理 → 奖励`（页面标题显示「赠金 – 结算 – k8s-learn」，直达：`https://console.cloud.google.com/billing/0197E4-XXXXXX-XXXXXX/credits/all?project=k8s-learn-shy&hl=zh-cn`）

![赠金明细标注图](../docs/images/01b_billing_credits_annotated.png)

请按截图上的 **红框 ① → ② → ③** 逐项核对：

1. **红框 ①（顶部项目选择器：`k8s-learn`）**：
   - **养成终身肌肉记忆**：以后在 GCP 控制台**点任何「创建」「启用」「删除」按钮之前，眼睛先往左上角瞥 0.5 秒**，确认小胶囊里写着 **`k8s-learn`**！否则你很可能不小心把资源建进了别的项目里。
2. **红框 ②（第 1 行：`迎新赠金`）**：
   - **实测列值逐列判读**：`赠金名称 = 迎新赠金` | `状态 = 可用`（绿勾）| `剩余百分比 = 100%` | 早期快照 `剩余金额 = $2,351.09 / $2,351.17`，全栈实测最新实拍为 **`$2,343.97 / $2,351.17`**（币种 `HKD`，约合 **`$300 USD`**）。
   - **说明**：这笔赠金在 90 天迎新有效期内（实拍为 `2026年12月7日–2027年3月6日`）自动抵扣，过期清零；从 `$2,351.09` 变为 `$2,343.97` 说明全栈实验已真实触发赠金抵扣而非信用卡扣费。
3. **红框 ③（第 2 行：`Google Developer Program premium benefit - CREDIT_TYPE_MONTHLY`）**：
   - **实测列值逐列判读**：`状态 = 可用` | `剩余百分比 = 100%` | `剩余金额 = $783.73` | `原始值 = $783.73`（币种 `HKD`，约合 **`$100 USD/月`**，实拍有效期 `2026年12月7日–2027年12月7日`）。
   - **加分提示**：表格右上角有 **`下载 CSV 文件`** 按钮，月底复盘可以直接留档。

> **面试与排障冷知识：为什么 `gcloud` 和 Billing API 查不到赠金余额？**
> Google Cloud Billing REST API（`cloudbilling.googleapis.com/v1`）**出于产品设计边界，不对外暴露促销/迎新赠金的剩余余额和到期日**。所以不要费劲写脚本去调 API 查余额了——**查余额进网页「奖励」页；查绑定状态与配预算才用 `gcloud` CLI！**

![【云端实拍标注】迎新赠金与开发者月度赠金余额明细](../docs/images/01i_real_credits_detail.png)

**实拍核验与点击要点**：
- **① 迎新赠金 `$2,343.97 / $2,351.17`**：状态「可用」、剩余比例接近 `100%`，类型「一次性」、申请类型「净价」，有效期 `2026年12月7日–2027年3月6日`。
- **② 开发者月度赠金 `$783.73 / $783.73`**：`Google Developer Program premium benefit - CREDIT_TYPE_MONTHLY` 全额可用，赠金 ID 与结算账号已脱敏。
- **③ 月底留档对账**：点击右上角「下载 CSV 文件」留存快照，避免依赖无法查询赠金余额的 Billing API。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解赠金面板各字段含义与扣抵顺序，与上方云端实拍相互对照。

![赠金余额与有效期检查页导览](../docs/images/01i_credits_promo_panel_webui.png)

**看图导览与操作要点**（定期核对两笔赠金状态与扣抵顺序）：
- **① 左侧入口「奖励」**：这是唯一能同时看到剩余赠金金额、百分比和有效期的页面，CLI 无法查询这些字段。
- **② 区分两笔赠金优先级**：迎新赠金（`HK$2,351.09`，约 90 天有效）与 Developer Program 月度赠金（`HK$783.73`/月）均显示「可用」后，系统会按有效期与适用 SKU 自动优先抵扣。
- **③ 下载 CSV 月底对账**：点击右上角 **`下载 CSV`** 留档，配合 CLI 核验 `billingEnabled: true` 形成完整账务闭环。

### 1.4 免费额度（Always Free）vs 付费 SKU 隐性扣费陷阱全景表

先用一张状态图记住「**运行态 / `pause_lab` 休眠态 / `down_gke` 销毁态**」三种模式到底哪些计费开关是开着的：

```mermaid
flowchart LR
    RUN["运行态 standard/fullstack<br/>VM + Spot 节点 + 临时 IP + LB<br/>~$0.04-$0.08/h（赠金抵扣）"] -->|"pause_lab.sh --detach-lb<br/>隔夜停学小于 3 天"| PAUSE["pause_lab 休眠态<br/>节点 0 / k8s-mgr 已停 / LB 已删<br/>仅留 etcd 免费 + 30G 盘 ~$1.2/月"]
    PAUSE -->|"resume_lab.sh --chapter XX<br/>约 2 分钟恢复"| RUN
    RUN -->|"down_gke.sh + cleanup_gcp_api.py<br/>跨周不用/结课"| DOWN["down_gke 销毁态<br/>GKE/LB/PVC/OSD 全删<br/>仅留 30G 管理机盘 ~$1.2/月"]
    PAUSE -->|"彻底结课"| DOWN
```

很多人以为「我有 `$300` 赠金就可以随便乱建」，结果一个周末忘关负载均衡或开了 Regional 集群，白白烧掉几十刀。下面这张表把新手最容易中招的 **8 大计费陷阱**一次讲透：

| 资源类别 | Always Free 永久免费额度（账期清零） | 本项目省钱配置（只耗极少赠金 / 几乎 $0） | 隐性扣费陷阱（忘关就持续烧钱！） |
| --- | --- | --- | --- |
| **GKE 控制面** | 每结算账号每月 **1 个 Zonal 或 Autopilot 集群**（抵扣 `$74.40/月` 管理费） | 单可用区 `us-central1-a` **Zonal** 集群，管理费 **`$0.00`** | 误建 **Regional 多区集群**，控制面费超出抵扣额 |
| **GKE Worker 节点** | **无永久免费额度！**（一定按秒计费） | 2 台 `e2-standard-2` **Spot 抢占式**（约 `$0.02/h`/台）；**学完立刻删集群** | **只把副本缩容到 0 不删集群节点**，或忘删连跑 24h |
| **Compute Engine VM** | 仅限 `us-west1`/`us-central1`/`us-east1` 下 **1 台 `e2-micro`** + 30GB `pd-standard` | `k8s-mgr` 用 `e2-medium`（2C/4G）跑构建与 Jenkins，**学完立刻 `stop`** | 运行中 `e2-medium` 约 `$0.033/h`；**Stop 后 CPU/内存费 `$0.00`**，只留 30GB 系统盘约 `$1.20/月` |
| **公网 IPv4 地址** | 无独立免费额度 | 只用**临时（ephemeral）IPv4**，`k8s-mgr` 停机自动释放 | **运行中临时 IPv4** 与 **保留但未绑定静态 IPv4** 均收 **`$0.005/小时`**（约 `$3.6/月`/个） |
| **L7 负载均衡（Ingress / Gateway）** | **无永久免费额度！** | 只在实验期间创建；**删集群前必须先删 Gateway/Ingress** | 每条 **Forwarding Rule** 约 **`$0.025/小时`（约 `$18/月`）**！直接删集群容易留下**孤儿规则**偷扣钱 |
| **持久化云盘（PVC）** | 仅并入上述 30GB `pd-standard` 额度 | Loki 仅挂 `5Gi standard-rwo`，销毁前连 StatefulSet + PVC 一并删 | 只删 Pod / StatefulSet **不删 PVC** → 变成孤儿磁盘每月按 `$0.04/GiB·月` 持续扣费 |
| **Artifact Registry** | 每结算账号每月 **前 `0.5 GiB` 存储免费** | 只存精简 Alpine 镜像（V1 Nginx + V2 Go 合计 < 150 MB），**`$0.00`** | 不断 `docker push` 不设清理策略、镜像总容量 **> 0.5 GiB** 后按 `$0.10/GiB·月` 计费 |
| **网络出站流量层级** | Standard Tier 每账号每月有免费出站配额（按项目/账号合并计算） | `k8s-mgr` 显式选 **`--network-tier=STANDARD`**；GKE 与 AR 同区 `us-central1` | 默认可能选成昂贵的 `PREMIUM` 层级，或**跨区域拉镜像**（如 `us-east1` 拉 `us-central1`）产生流量费 |

> **关键认知：赠金 ≠ 免费！** 就算现在不扣信用卡，也必须从第 01 册就练出「用完即停、零孤儿残留」的 SRE FinOps 肌肉记忆——这既是保护钱包，也是面试加分项！

---

## 二、Windows 本机安装 `gcloud` CLI、配置 Clash 代理与多配置隔离

### 2.1 为什么要配代理？为什么要建「命名配置（Named Configuration）」？

![Windows 本机 gcloud 初始化、代理隔离与双凭证流转图](../docs/images/01d_gcloud_adc_init_flow.png)

> **图解速读（顺着箭头 ① → ⑥ 一次配通不踩坑）**：
> - **① Clash 本地代理探活（`:7890`）**：先确认 `TcpTestSucceeded : True`，再记住 `proxy/type` 固定填 **`http`**（不是 `https`）。
> - **② 命名配置物理隔离**：新建 `k8s-learn` 并设为 `IS_ACTIVE = True`，把旧项目彻底留在 `default` 里避免误删。
> - **③ 双凭证各管各的**：`gcloud auth login` 写 CLI 交互态（`credentials.db`）；`application-default login` 写 ADC JSON，专门喂给 Terraform 和 Python 脚本（如 `cleanup_gcp_api.py`）。
> - **④–⑥ 项目、API 与护栏**：锁定项目编号 `<PROJECT_NUMBER>`，打开 8 大 API，设 `200 HKD` 邮件提醒——牢记它**不会自动关机**！

你可以把 `gcloud` 想象成你电脑上的一把**云端万能遥控器**：
1. **为什么要配 `127.0.0.1:7890` 代理？** 因为 Windows 上的 `gcloud` 底层是自己打包的 Python 程序（`httplib2/requests`），**它常常不自动读取 Windows 系统代理或 Clash 的系统开关**！如果不显式告诉它代理端口，你在校园网/国内网络里敲 `gcloud auth login` 只会无限转圈然后超时。
2. **为什么要建专属配置集 `k8s-learn`？** 如果你电脑以后同时管公司的生产账号、自己的旧项目和现在的学习项目，混在一个 `default` 配置里，某天手滑敲一条 `delete` 就可能酿成删库事故！命名配置就像**浏览器多开独立 Profile**，切换只需 1 秒，彻底物理隔离。

```mermaid
flowchart LR
    PS["Windows PowerShell 5.1<br/>你的学习终端"] --> CFG{"gcloud 配置集<br/>(Named Configuration)"}
    CFG -- "default（旧项目隔离）" --> OLD["其他 GCP 项目<br/>Oregon / Iowa / SC"]
    CFG -- "k8s-learn（当前激活 ✓）" --> PROXY["本机 Clash HTTP 代理<br/>127.0.0.1:7890"]
    PROXY --> GCP["Google Cloud API 网关<br/>project = k8s-learn-shy<br/>region = us-central1"]
```

### 2.2 第 0 步：克隆教学仓库并在 Windows 本机安装 `gcloud` CLI

**先拉取仓库到本机**（后续所有 `scripts/*.sh`、`scripts/*.ps1` 与 `deploy/` 清单都在此目录内）：

```powershell
git clone https://github.com/shiranzby/KubeForge.git k8s-learn-gcp
cd k8s-learn-gcp
```

然后检查或安装 `gcloud` CLI（未安装才需执行）：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 方式一（推荐）：先检查是否已经安装 gcloud
gcloud --version

# 如果提示 "无法将 'gcloud' 项识别为 cmdlet..."，可用 winget 一键安装官方 Google Cloud SDK
# winget install --id Google.CloudSDK -e

# 安装完成后必须关掉当前 PowerShell 重开一个新窗口，让环境变量 PATH 生效！
# 若不想用 winget，也可从官网下载 GoogleCloudSDKInstaller.exe，勾选 "Add to PATH"
```

> **Windows 避坑提醒**：安装完 `Google Cloud SDK` 后，**老 PowerShell 窗口不会自动感知新 PATH**，必须关掉重开；若公司网络下载安装包慢，可先在 Clash 中开启系统代理后再跑 `winget`。

#### 代理排障小决策图（99% 的 Windows 新手第一次都卡在这里！）

```mermaid
flowchart TD
    S["敲 gcloud auth login 卡住或报 ConnectTimeout"] --> C1{"Test-NetConnection 127.0.0.1 -Port 7890<br/>显示 TcpTestSucceeded : True 吗？"}
    C1 -- "False" --> F1["Clash 没启动，或你的代理端口改成了 7897 / 10809<br/>→ 打开 Clash 查『混合端口』并同步改 gcloud proxy/port"]
    C1 -- "True" --> C2{"gcloud config list 的 [proxy] 段<br/>type 是否为 http（不是 https）？"}
    C2 -- "不是或为空" --> F2["补敲：gcloud config set proxy/type http<br/>并确认 address=127.0.0.1, port=7890"]
    C2 -- "已配正确" --> F3["检查 Clash 节点本身是否能打开 console.cloud.google.com<br/>或临时加环境变量 $env:HTTPS_PROXY 测试"]
```

### 2.3 第 1 步：配通 Clash 代理 + 创建 `k8s-learn` 隔离配置 + 登录

![Windows 本机安装与初始化 gcloud CLI 四步 SOP](../docs/images/01m_gcloud_auth_step_guide.png)

**看图导览与操作要点**（照着卡片 ① → ④ 顺序在 PowerShell 执行）：
- **① 安装与刷新窗口**：未安装 `gcloud` 时先用 `winget` 安装，完成后务必重开 PowerShell 让 `PATH` 生效。
- **② 隔离配置 + HTTP 代理**：先新建 `k8s-learn` 避免写脏 `default`；测通 Clash `7890` 端口后设置 `proxy/type=http`（不是 `https`）。
- **③ 双凭证 + 锁定项目**：依次完成 `auth login`（CLI 用）与 `application-default login`（Terraform/Python ADC 用），最后写入 `k8s-learn-shy` 与 `us-central1-a` 并验收 `IS_ACTIVE=True`。

**执行环境**：`[本机 Windows PowerShell]`（PowerShell 5.1 续行用反引号 `` ` ``，多条命令用 `;`，**不要用 `&&`**！）

```powershell
# 1. 先确认本机 Clash 代理端口 7890 确实在监听（看到 TcpTestSucceeded : True 才继续！）
Test-NetConnection -ComputerName 127.0.0.1 -Port 7890

# 2. 创建并激活专属配置集 k8s-learn（放在最前面，避免把代理和项目写脏到 default！）
gcloud config configurations create k8s-learn
gcloud config configurations activate k8s-learn

# 3. 为 k8s-learn 配置集写入本机 Clash HTTP 代理
gcloud config set proxy/type http
gcloud config set proxy/address 127.0.0.1
gcloud config set proxy/port 7890

# 4. 浏览器授权登录（会自动弹窗，请选有赠金的 <YOUR_GCP_EMAIL>）
gcloud auth login

# 5. 生成本地应用默认凭据 ADC（供 Terraform、Python 脚本如 cleanup_gcp_api.py 复用）
gcloud auth application-default login

# 6. 写入本课程专属默认项目、区域和可用区
gcloud config set project k8s-learn-shy
gcloud config set compute/region us-central1
gcloud config set compute/zone us-central1-a

# 7. 一次性核验配置集、登录账号与当前生效参数
gcloud config configurations list; gcloud auth list; gcloud config list
```

> **补充技巧：只想让「当前这一个终端」临时走代理（不改 `gcloud` 配置文件）**：
> ```powershell
> $env:HTTP_PROXY  = "http://127.0.0.1:7890"
> $env:HTTPS_PROXY = "http://127.0.0.1:7890"
> $env:NO_PROXY    = "localhost,127.0.0.1,10.0.0.0/8"
> ```
> 注意：当你日后关掉 Clash 或换到海外直连网络时，如果发现 `gcloud` 反而连不上了，记得取消代理设置：`gcloud config unset proxy/type; gcloud config unset proxy/address; gcloud config unset proxy/port`。

### 2.4 参数逐行掰开讲（为什么每一项不能省？）

| 命令 / 参数 | 大白话作用 | 底层保存位置 / 默认值 | 漏配或配错会怎样？ |
| --- | --- | --- | --- |
| `Test-NetConnection ... -Port 7890` | 先测本地 Clash 到底有没有打开混合/HTTP 端口 | Windows 内置 cmdlet | 若 Clash 没开或端口改成 `7897`，后面 `gcloud` 必然报连接拒绝 |
| `gcloud config configurations create k8s-learn` | 新建一套完全独立的配置档 | `%APPDATA%\gcloud\configurations\config_k8s-learn` | 所有配置全挤在 `default`，切换项目极易删错线上资源 |
| `gcloud config set proxy/type http` | 告诉 `gcloud` 用 HTTP 协议走本地代理（即使走 HTTPS 请求也是 HTTP CONNECT 隧道） | 默认无代理；**注意填 `http` 不是 `https`** | 误填 `https` 会报 SSL 握手失败；不配则报 `ConnectTimeout` |
| `gcloud auth login` | 给 `gcloud` CLI 本身签发交互式 OAuth 凭证 | 存放在 `%APPDATA%\gcloud\credentials.db` | 敲任何云端命令都会报 `You do not currently have an active account selected` |
| `gcloud auth application-default login` | 给 **Terraform / Go / Python SDK** 生成独立凭证文件 | `%APPDATA%\gcloud\application_default_credentials.json` | 以后跑 `cleanup_gcp_api.py` 或 `terraform plan` 时报 `DefaultCredentialsError` |
| `gcloud config set compute/region us-central1` | 设默认区域为爱荷华 `us-central1`（Always Free 友好、Spot 库存足） | 默认空（每次必须手传） | 每次命令都得手敲 `--region`，万一漏传可能报错或误建高价区 |
| `gcloud config set compute/zone us-central1-a` | 设默认可用区（单区 GKE 控制面免 `$74.40/月` 管理费） | 默认空 | 建 GKE 漏写 `--zone` 会默认试着建昂贵的 Regional 多区集群 |

### 2.5 预期标准输出逐列判读

执行 `gcloud config configurations list` 后你会看到类似下面的输出：

```text
NAME       IS_ACTIVE  ACCOUNT                PROJECT        COMPUTE_DEFAULT_ZONE  COMPUTE_DEFAULT_REGION
default    False      ...                    ...
k8s-learn  True       <YOUR_GCP_EMAIL>  k8s-learn-shy  us-central1-a         us-central1
```

| 列名 | 含义 | 验收合格标准 |
| --- | --- | --- |
| `NAME` | 配置集名字 | 必须能看到 `k8s-learn` |
| `IS_ACTIVE` | 当前终端默认用哪一套 | `k8s-learn` 行必须为 **`True`**，`default` 为 `False` |
| `ACCOUNT` | 当前登录的 Google 账号 | `<YOUR_GCP_EMAIL>`（拥有结算账号与项目权限） |
| `PROJECT` | 默认项目 ID（注意是 ID 不是显示名！） | **`k8s-learn-shy`**（不是 `k8s-learn`！） |
| `COMPUTE_DEFAULT_ZONE` | 默认可用区 | `us-central1-a` |
| `COMPUTE_DEFAULT_REGION` | 默认区域 | `us-central1` |

执行 `gcloud config list` 会进一步打印 `[proxy]` 段确认代理生效：

```text
[compute]
region = us-central1
zone = us-central1-a
[core]
account = <YOUR_GCP_EMAIL>
disable_usage_reporting = True
project = k8s-learn-shy
[proxy]
address = 127.0.0.1
port = 7890
type = http

Your active configuration is: [k8s-learn]
```

> **Windows PowerShell 5.1 与 Linux Bash 语法避坑表**（全 12 册通用！）：
> | 写法 | `[本机 Windows PowerShell]` | `[管理机 k8s-mgr 终端]` (Bash) |
> | --- | --- | --- |
> | **命令续行符** | 反引号 `` ` ``（**后面不能有空格！**） | 反斜杠 `\`（**后面不能有空格！**） |
> | **多命令串联** | 分号 `;`（PowerShell 5.1 **不支持 `&&` / `||`**） | `&&`（前成才跑后）/ `||`（前败才跑后） |
> | **环境变量赋值** | `$PROJ = "k8s-learn-shy"` | `PROJ="k8s-learn-shy"` |
> | **读取变量** | `$PROJ` 或 `"$PROJ"` | `"$PROJ"` 或 `${PROJ}` |
> | **含括号的 `--format`** | 外层用**双引号** `"table(name,status)"` | 单双引号均可，推荐单引号 `'table(name,status)'` |

![本机终端 vs GCP Cloud Shell vs k8s-mgr 三种命令行入口对比](../docs/images/01o_local_vs_cloudshell_matrix.png)

**看图导览与操作要点**（粘贴任何命令前先认准窗口）：
- **本机 Git Bash / WSL**：零云端 VM 费用，专跑 `pause_lab.sh` / `resume_lab.sh`、`cleanup_gcp_api.py` 与 PowerShell `tunnel_helper.ps1`；需配 Clash 代理。
- **GCP Cloud Shell**：浏览器即开免代理，内置 `gcloud`/`kubectl`/`helm` 和 5 GB 家目录，适合临时救急查配额或只读巡检，但闲置约 20 分钟自动休眠。
- **`k8s-mgr` 管理机**：走 GCP 内网高速构建并推拉 AR 镜像，运行 Kuboard/Jenkins/Harbor；**严禁在机内执行停掉自己的脚本**，下课必须关停。

---

## 三、创建隔离项目 `k8s-learn-shy`、绑定结算与启用 8 大核心 API

> **说明**：本项目已由我们在真实环境中创建完成（显示名 `k8s-learn` / 项目 ID `k8s-learn-shy` / 项目编号 `<PROJECT_NUMBER>`）。以下给出**从零复现的完整 CLI + 网页双通道步骤**——如果你已建好，**直接跳过 `projects create` 命令**，从核验和查看 API 开始！

### 3.1 为什么新建 GCP 项目还要手动「启用 API」？

你可以把一个新建的 GCP 项目想象成**刚交房的毛坯房**，而 Compute Engine、GKE、Artifact Registry 等 8 项服务就像**水、电、燃气、宽带**。Google 为了防止账号被盗后乱开昂贵服务、也为了让审计界面干净，默认把绝大多数 API 开关都设为**关闭**！你用哪一项，就得亲手拉开哪一项的总闸。

### 3.2 通道 A：CLI 一键创建项目、绑定结算并启用全部 8 大 API

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 查询当前账号可见的组织 ID 与状态为 OPEN 的结算账号 ID
gcloud organizations list
gcloud billing accounts list

# 2. （从零复现参考；已存在 k8s-learn-shy 则跳过！）创建独立项目
#    注意：--name 是显示名（可重名），位置参数 k8s-learn-shy 是全球唯一项目 ID！
gcloud projects create k8s-learn-shy `
  --name="k8s-learn" `
  --organization=<YOUR_ORG_ID>

# 3. 把项目绑定到有赠金的结算账号 0197E4-XXXXXX-XXXXXX（不绑结算连 VPC 都建不了！）
gcloud billing projects link k8s-learn-shy `
  --billing-account=0197E4-XXXXXX-XXXXXX

# 4. 校验项目身份信息与结算开启状态（billingEnabled 必须为 True）
gcloud projects describe k8s-learn-shy `
  --format="table(name,projectId,projectNumber,lifecycleState)"
gcloud billing projects describe k8s-learn-shy

# 5. 一次性批量启用本实战课程所需的全部 8 个核心 API（约耗时 20–40 秒）
gcloud services enable `
  compute.googleapis.com `
  container.googleapis.com `
  artifactregistry.googleapis.com `
  cloudbilling.googleapis.com `
  billingbudgets.googleapis.com `
  iam.googleapis.com `
  monitoring.googleapis.com `
  logging.googleapis.com `
  --project=k8s-learn-shy

# 6. 核验这 8 个 API 全部出现在已启用清单中
gcloud services list --enabled `
  --project=k8s-learn-shy `
  --format="table(config.name,config.title)"
```

#### 参数逐项精讲

| 命令 / 参数 | 作用 | 如果省略或写错会怎样？ |
| --- | --- | --- |
| `--name="k8s-learn"` | 人类友好显示名，出现在控制台顶栏胶囊里 | 若省略，显示名默认等于项目 ID |
| `--organization=<YOUR_ORG_ID>` | 把项目挂进指定组织下统一治理 | 若个人账号无组织可省略此参数 |
| `gcloud billing projects link` | 给项目挂接付款结算账号 | **漏绑后**，几乎所有创建动作都会报 `Billing must be enabled for activation of service` |
| `gcloud services enable ... --project=k8s-learn-shy` | 显式传入 `--project` 防止误启到别的项目 | 若漏开某 API，运行对应脚本时报 `403 SERVICE_DISABLED` |

#### 实测标准输出逐列判读

`gcloud projects describe k8s-learn-shy --format="table(...)"` 预期输出：

```text
NAME       PROJECT_ID     PROJECT_NUMBER  LIFECYCLE_STATE
k8s-learn  k8s-learn-shy  <PROJECT_NUMBER>    ACTIVE
```

`gcloud billing projects describe k8s-learn-shy` 预期输出：

```yaml
billingAccountName: billingAccounts/0197E4-XXXXXX-XXXXXX
billingEnabled: true
name: projects/k8s-learn-shy/billingInfo
projectId: k8s-learn-shy
```

- **核心验收字段**：`LIFECYCLE_STATE` 必须是 **`ACTIVE`**；`billingEnabled` 必须是 **`true`**；`billingAccountName` 必须精确指向 `0197E4-XXXXXX-XXXXXX`。

`gcloud services list --enabled --project=k8s-learn-shy --format="table(config.name,config.title)"` 预期包含下面全部 8 行（顺序按字母排，可能还夹杂 GCP 自动关联启用的依赖 API，属正常现象！）：

```text
NAME                             TITLE
artifactregistry.googleapis.com  Artifact Registry API
billingbudgets.googleapis.com    Cloud Billing Budget API
cloudbilling.googleapis.com      Cloud Billing API
compute.googleapis.com           Compute Engine API
container.googleapis.com         Kubernetes Engine API
iam.googleapis.com               Identity and Access Management (IAM) API
logging.googleapis.com           Cloud Logging API
monitoring.googleapis.com        Cloud Monitoring API
```

> **新手小贴士**：如果你发现列表里比 8 个多出了 `oslogin.googleapis.com` 或 `containerregistry.googleapis.com` 等服务，**不要紧张去关掉它**——它们是开启 `container` / `compute` 时 Google 自动一起打开的依赖项。只要上面这 **8 行全齐**，就算 `G0`（环境初始化与成本护栏里程碑）API 检查通关！

#### 这 8 个 API 分别管什么？（缺一不可！）

| API 服务名 | 通俗职责 | 忘了启用时的典型报错关键词 |
| --- | --- | --- |
| `compute.googleapis.com` | 管 VPC、子网、防火墙、`k8s-mgr` 虚拟机与云盘 | `Compute Engine API has not been used in project ... or it is disabled` |
| `container.googleapis.com` | 管 GKE 托管 Kubernetes 集群与节点池 | `Kubernetes Engine API has not been used ...` |
| `artifactregistry.googleapis.com` | 管 Docker 私有镜像仓库 `kube-forge` 推拉镜像 | `docker push` 返回 `403 SERVICE_DISABLED` |
| `cloudbilling.googleapis.com` | 查询/绑定项目结算账号状态 | `gcloud billing projects describe` 报错 |
| `billingbudgets.googleapis.com` | 通过 CLI/API 创建与查询预算告警 | `gcloud billing budgets create` 返回 `403` |
| `iam.googleapis.com` | 创建 `k8s-mgr-sa` 等服务账号并绑最小权限 | `gcloud iam service-accounts create` 失败 |
| `monitoring.googleapis.com` | 接收 GKE 节点/容器指标上报 | Cloud Monitoring 图表空白 |
| `logging.googleapis.com` | 接收 GKE 与系统日志上报 | Cloud Logging 日志浏览器无数据 |

> **真实踩坑记录：为什么项目 ID 不直接叫 `k8s-learn`？**
> GCP 项目 ID 在**全球所有 Google Cloud 用户里共享同一个命名空间**。我们尝试 `gcloud projects create k8s-learn` 时直接被 API 拒绝，返回 **`409 ALREADY_EXISTS`**（全球早有人抢注了！）。因此我们把全局 ID 定为 **`k8s-learn-shy`**，同时把显示名 `--name` 设为 **`k8s-learn`**——你在网页顶栏看到的依然是清爽的 `k8s-learn`！

### 3.3 通道 B：手把手导航——在 GCP 网页控制台查看/启用 API

**执行环境**：`[GCP 网页控制台点击路径]`
`左上角 ≡ 导航菜单 → API 和服务 → 已启用的 API 和服务`（直达：`https://console.cloud.google.com/apis/dashboard?project=k8s-learn-shy&hl=zh-cn`）

![已启用的 API 和服务标注图](../docs/images/01c_apis_enabled_annotated.png)

请按截图上的 **红框 ① → ② → ③ → ④** 逐项操作与判读：

1. **红框 ①（顶部 `+ 启用 API 和服务` 按钮）**：
   - **怎么操作**：点击后会跳进 **`库`**（API Library），在搜索框里输入比如 `Kubernetes Engine API` 或 `Artifact Registry API`，点进去再点蓝底「启用」即可（与 CLI 的 `gcloud services enable` 效果 100% 等价！）。
   - **小贴士**：点按钮前再瞟一眼左上角胶囊是不是 **`k8s-learn`**！
2. **红框 ②（左侧 `已启用的 API 和服务` 菜单）**：
   - **怎么核对**：你当前所在的正是这个总览页，向下滚动就能看到已经开启的全部 API 表格清单，点击任意一项还能看它的配额（Quotas）和调用明细。
   - **不要乱点**：左侧的 `凭证` 和 `OAuth 权限请求页面` 是给自研网页应用接 Google 登录用的，**本课程完全不需要动**，不要手痒创建多余的 OAuth 密钥！
3. **红框 ③（`流量` 实时趋势图）**：
   - **怎么读图**：横轴是时间（可点上方 `1 小时 / 6 小时 / 12 小时 / ✓ 1 天 / 2 天 / 4 天 / 7 天 / 14 天 / 30 天` 切换），纵轴是每秒 API 请求数（图里 `12月23日` 出现约 **`2/s`** 的彩色尖峰，正是我们批量执行建 VPC / 建 GKE / 截图巡检脚本时的真实调用痕迹！）。
4. **红框 ④（`错误` 率与配额监控图）**：
   - **怎么读图**：纵轴是请求错误百分比。初学者**千万别被图里偶尔飙到 `50%` 或 `100%` 的一根细线吓到**！在低流量期（1 秒只有 1–2 个请求），只要撞到一次 **`409 ALREADY_EXISTS`**（项目重名）或 **`403`**（拉镜像少权限），错误率立刻就是 50%–100%。关键看**它事后是否回归 `0%`**，以及是否持续大面积报错！
   - 下方还露出 **`延迟时间`** 图表，可以直观看到 API 响应是否在几百毫秒内完成。

![【云端实拍标注】API 库检索 Kubernetes Engine API](../docs/images/01k_real_api_library.png)

**实拍核验与点击要点**：
- **① 搜索核心 API 名称**：进入 `API 和服务 → API 库` 输入 `kubernetes`，实拍返回 11 条匹配结果。
- **② 锁定 Kubernetes Engine API**：确认卡片标记为 `Google Enterprise API`（对应 `container.googleapis.com`），不要误点其他第三方或未用到服务。
- **③ 避免误启付费附加 API**：不要顺手开启 `Container Security` / 自动漏洞扫描等收费 API（保持 AR 免费策略，改用本地 Trivy）。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 API 库启用状态与 8 大核心 API 清单结构，与上方云端实拍相互对照。

![API 与服务库启用 8 大核心 API 控制台导览](../docs/images/01k_api_library_enable_webui.png)

**看图导览与操作要点**（点击顶部 `+ 启用 API 和服务` 后进入「库」页面）：
- **① 确认位置与项目**：左侧高亮 **`库`**，顶部胶囊保持 **`k8s-learn`**；「凭证」和「OAuth 权限请求页」本课程全程不要动。
- **② 搜索并逐个开启**：搜 `Kubernetes Engine API`、`Artifact Registry API` 等服务名并点蓝底「启用」；若已按 3.2 节跑完 CLI `gcloud services enable`，这里 8 张卡片会直接显示已启用。
- **③ 忽略自动依赖项**：开启后若列表多出 `oslogin` 等系统依赖服务属正常现象，切勿手动禁用。

---

## 四、双通道配置预算护栏（`200 HKD / 月`）

### 4.1 重要认知：默认「预算提醒」不会自动帮你关机！

很多新手设完预算就安心去睡觉，以为到 `200 HKD` 云端会自动断电。**大错特错！**
- **普通预算告警（Budget Alert，本项目使用）**：像**汽车油表报警灯**——到达 `50%`（100 HKD）、`80%`（160 HKD）、`100%`（200 HKD）时往你的邮箱发告警邮件提醒你起床检查，**不会主动停掉任何 VM 或 GKE 集群！**
- **强制支出上限（Enforced Spend Cap）**：虽然控制台顶部横幅已经支持实验性支出上限（注意截图里的提示：「强制执行的支出上限现在会在每月月初自动重置，同时恢复所有已暂停的服务」），但强制停服容易在演示途中直接把集群掐断，因此学习实验最稳妥的组合依然是：**「200 HKD 预算告警 + 每次学完跑 `down_gke.sh` + 停机 `k8s-mgr`」**。

![赠金耗尽防意外扣费三层护栏机制图](../docs/images/01n_billing_protection_flow.png)

**看图导览与操作要点**（三层护栏协同才算真正防扣费）：
- **第 1 层 · 预算告警**：`200 HKD/月`（50% / 80% / 100%）只发邮件提醒，**不会自动关停集群或负载均衡**。
- **第 2 层 · 0 节点休眠**：真正的止损主力——下课在本机跑 `pause_lab.sh --detach-lb`，先删收费 LB/PVC，再将 GKE 缩到 0 节点并停掉 `k8s-mgr`。
- **第 3 层 · 结算报告检查**：当晚用 CLI 核对 5 项资源返回 `Listed 0 items.`，次日账单延迟结束后再到报告页按 SKU 复查曲线走平。

### 4.2 方式 A：CLI 一键创建预算（可复现、可写进自动化脚本）

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 先查看结算账号下是否已有预算，避免重复创建
gcloud billing budgets list --billing-account=0197E4-XXXXXX-XXXXXX

# 2. 查出项目编号（关键！预算过滤器必须传纯数字 projectNumber，不能传项目 ID！）
$PROJ_NUM = gcloud projects describe k8s-learn-shy --format="value(projectNumber)"
echo "Project Number = $PROJ_NUM"

# 3. （从零复现参考；本环境已存在 k8s-learn-budget-guard 则跳过！）
gcloud billing budgets create `
  --billing-account=0197E4-XXXXXX-XXXXXX `
  --display-name="k8s-learn-budget-guard" `
  --budget-amount=200HKD `
  --filter-projects="projects/$PROJ_NUM" `
  --threshold-rule=percent=0.5,basis=current-spend `
  --threshold-rule=percent=0.8,basis=current-spend `
  --threshold-rule=percent=1.0,basis=current-spend
```

#### 参数逐行掰开讲

| 参数 | 含义与作用 | 常见错误 / 遗漏后果 |
| --- | --- | --- |
| `--billing-account=0197E4-XXXXXX-XXXXXX` | 指定预算挂在哪张财务结算卡上 | 不填会报错提示缺少必需参数 |
| `--display-name="k8s-learn-budget-guard"` | 告警邮件标题里显示的名字，见名知意 | 叫 `Budget 1` 收到邮件根本不知道是哪个项目超支 |
| `--budget-amount=200HKD` | 预算上限与币种（**必须与结算账号币种 `HKD` 一致！**） | 若误写 `200USD`，API 会报货币不匹配错 |
| `--filter-projects="projects/<PROJECT_NUMBER>"` | 只统计 `k8s-learn` 项目的消耗（不混入其他旧项目） | **最常踩坑**：写成 `projects/k8s-learn-shy` 会直接报错！必须用纯数字编号 `<PROJECT_NUMBER>` |
| `--threshold-rule=percent=0.5,basis=current-spend` | 基于「当前已产生实际花费」在 50% / 80% / 100% 触发邮件 | 若删掉所有 `--threshold-rule`，预算只显示进度条，不会发告警邮件 |

### 4.3 方式 B：手把手导航——GCP 网页控制台核验预算护栏

**执行环境**：`[GCP 网页控制台点击路径]`
`结算 → 左侧「费用控制」 → 预算和上限`（直达：`https://console.cloud.google.com/billing/0197E4-XXXXXX-XXXXXX/budgets?project=k8s-learn-shy&hl=zh-cn`）

![预算护栏标注图](../docs/images/02_billing_budgets_annotated.png)

请按截图上的 **红框 ① → ② → ③** 逐项核对：

1. **红框 ①（`+ 新建` 按钮）**：
   - **手动创建路径**（效果等同 CLI）：点击 **`+ 新建`** → 第 1 步「范围」选「每月」、项目只勾 `k8s-learn` → 第 2 步「金额」选「指定金额」填 `200.00` → 第 3 步「操作」保留 `50%`、`80%`、`100%` 并勾选向结算管理员发送邮件提醒 → 保存。
   - **注意下方蓝色信息横幅**：写着「强制执行的支出上限现在会在每月月初自动重置，同时恢复所有已暂停的服务」——说明 GCP 把纯提醒预算和强制上限放在同一个入口里管理，初学者新建时看清自己点的是「提醒」即可。
2. **红框 ②（已生效的 `k8s-learn-budget-guard` 行）**：
   - **逐列判读**：`预算名称 = k8s-learn-budget-guard` | `预算期限 = 每月` | `预算类型 = 指定金额` | `应用对象 = 项目...`（展开即 `k8s-learn`）| `提醒触发阈值 = 50%、80%和 100%` | `支出和预算金额 = $0.00/$200.00 没有使用赠金`。
   - **特别注意小字「没有使用赠金」**：它表示当前口径看的是**未扣赠金前的原始花费（或排除赠金抵扣影响）**！这对新手其实是**好事**——即使你还在 `$300` 赠金期里，只要原始消耗逼近 `200 HKD`，告警灯就会亮起，提醒你「可能有个负载均衡或集群忘关了！」
3. **红框 ③（左侧 `预算和上限` 入口）**：
   - **日常习惯**：每次开始新实验前花 3 秒点开瞄一眼进度条是不是还在 `0%` 附近，心里特别踏实。

![【云端实拍标注】k8s-learn-budget-guard 200 HKD 月度预算护栏与三级阈值](../docs/images/01j_real_budget_guard_detail.png)

**实拍核验与点击要点**：
- **① 核对三级告警阈值**：实拍条目 `k8s-learn-budget-guard` 周期为「每月」、类型「指定金额」、应用对象「项目="k8s-learn"」，触发阈值为 **`50%、80% 和 100%`**。
- **② 判读支出与节省金额**：当前实拍显示 **`$0.39/$200.00`（包含 `-$8.21` 的节省金额）**，说明赠金已自动抵扣绝大部分原始开销。
- **③ 牢记提醒非熔断**：右侧「支出上限状态」为「不适用」，即预算告警只发邮件提醒，不会主动关停 VM 或 GKE 节点池。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解新建月度预算表单的各项必填字段与提醒开关，与上方云端实拍相互对照。

![创建 HKD 200 月度预算护栏与邮件告警表单导览](../docs/images/01j_budget_alert_create_webui.png)

**看图导览与操作要点**（点击 `+ 新建` 后的表单填写重点）：
- **① 锁定范围与纯数字项目号**：周期选「每月」，项目仅勾 `k8s-learn`（CLI 对应 `--filter-projects="projects/<PROJECT_NUMBER>"`，切勿传项目 ID）。
- **② 取消赠金抵扣口径**：保持显示「没有使用赠金」，让原始消耗一逼近 `200 HKD` 就触发预警，及时揪出忘关的负载均衡。
- **③ 三档邮件阈值**：保留 `50% / 80% / 100%`（基于实际花费）并勾选向结算管理员发邮件；保存后牢记它仅发提醒、不会自动停机。

---

## 五、在 SKU 报告中精准审计费用与 `gcloud` 巡检神技（SRE FinOps 习惯）

### 5.1 网页端查 5 类危险 SKU

**执行环境**：`[GCP 网页控制台点击路径]`
`结算 → 费用管理 → 报告 → 右侧过滤器「项目」只勾 k8s-learn →「分组依据」选择 SKU`

每次做完实验的**第二天**（等账单延迟过去），打开报告页重点盯这 5 类关键词：

| SKU 关键词 | 所属服务 | 停机/销毁后正常值 | 如果持续上涨说明漏删了什么？ |
| --- | --- | --- | --- |
| `Forwarding Rule` / `Load Balancing` | Compute Engine / Networking | **`$0.00`** | **GKE Ingress 或 Gateway API 忘了删！（`$18/月` 头号元凶）** |
| `External IP Charge on a Standard VM` | Compute Engine | **`$0.00`** | `k8s-mgr` 还在开机，或留了未绑定静态 IPv4 |
| `E2 Instance Core / Ram running` | Compute Engine | **`$0.00`** | GKE Spot 节点池或 `k8s-mgr` 忘了关停 |
| `Storage PD Capacity` | Compute Engine | 仅 `30 GiB·月`（`k8s-mgr` 系统盘） | Loki 的 `5Gi` PVC 没删，变成了孤儿磁盘 |
| `Network Data Transfer Out via Carrier Peering` | Compute Engine | 极低或无 | 出现跨区域或非预期的公网大流量出站 |

#### 算一笔明白账：按我们这套 SOP 学一整月，到底要花多少钱？

以每天学 **2 小时**、一个月学 **20 天**（共 `40` 小时集群运行时间）估算，让你心里彻底有底（以下为按量单价近似值，实际按秒计费）：

| 资源项 | 单价近似（USD） | 每月运行量 | 预估月消耗（USD） | 折合港币约（HKD） | 扣完额度后实付 |
| --- | --- | --- | --- | --- | --- |
| GKE Zonal 控制面（`us-central1-a`） | `$0.10/h` | 40h（Free Tier 全额抵扣） | **`$0.00`** | `HK$0` | **`$0.00`** |
| 2 × `e2-standard-2` Spot 节点 | `~$0.02/h`/台 | `40h × 2 台` | `~$1.60` | `~HK$12.5` | 赠金抵扣 **`$0.00`** |
| `k8s-mgr`（`e2-medium` 仅开机期） | `~$0.033/h` | `40h` | `~$1.32` | `~HK$10.3` | 赠金抵扣 **`$0.00`** |
| `k8s-mgr` 30GB `pd-standard` 系统盘 | `~$0.04/GiB·月` | 常驻 `30 GiB` | `~$1.20` | `~HK$9.4` | 赠金抵扣 **`$0.00`** |
| L7 LB Forwarding Rule（做第 07 册） | `~$0.025/h` | 仅实验 `8h`（完即删！） | `~$0.20` | `~HK$1.6` | 赠金抵扣 **`$0.00`** |
| 临时公网 IPv4（运行期间） | `$0.005/h`/个 | `40h × 3 个`（节点+管理机） | `~$0.60` | `~HK$4.7` | 赠金抵扣 **`$0.00`** |
| Artifact Registry（< 0.5 GiB） | 前 0.5 GiB 免费 | `< 0.15 GiB` | **`$0.00`** | `HK$0` | **`$0.00`** |
| **合计** | — | — | **`~$4.92/月`** | **`~HK$38/月`** | **现金实付 `$0.00`！** |

> **震撼对比**：如果不按第 11 册关停、让集群 + LB + 管理机 24×7 连跑一个月（`730h`），光 Spot 节点 + 管理机 + LB + IP 就会烧掉 **`$80+ USD`（`> HK$620`，立刻爆掉 200 HKD 预算警戒线！）**。养成「学完跑 `down_gke.sh` + `stop k8s-mgr`」的习惯，你的迎新赠金（`HK$2,351`）+ 月度赠金（`HK$783`）能稳稳撑完整个求职冲刺周期！

#### 网页端查报告的 4 个精准点击步骤

**执行环境**：`[GCP 网页控制台点击路径]`

1. 左侧点击 **`费用管理 → 报告`**，等页面加载完折线图。
2. 右侧过滤器 **`时间范围`** 选 **`本月`**（如果刚删完资源第二天复查，选 **`过去 3 天`** 最敏锐）。
3. **`分组依据`** 下拉框改成 **`SKU`**（不要留在默认的「服务」，不然只看到大字「Compute Engine」不知道是磁盘、CPU 还是 IP 在扣钱！）。
4. **`项目`** 过滤器只勾选 **`k8s-learn`**，然后重点扫一眼费用排名前 5 的 SKU 是否命中上方「危险 SKU」表格。

![【云端实拍标注】按 SKU 账单明细（Spot N2 与 E2 全额抵扣至 HK$0.00）](../docs/images/01p_real_billing_sku_zero.png)

**实拍核验与点击要点**：
- **① 核对实测 E2 与 Spot N2 SKU**：FinOps 摘要明确拆出 `E2 Instance Core running in Americas`（`$15.68`）、`E2 Instance Ram running in Americas`（`$8.40`）与 `Spot Preemptible N2 Instance Ram running in Americas`（`$0.07`）。
- **② 核验净付 `HK$0.00`**：周期 `2026/12/1–2026/12/23` 显示 **`HK$0.00`（包含 `-HK$13.81` 的节省金额）**，对应概览页 `$13.81 − $13.81 = $0.00`，本月预测同样为 `HK$0.00`（含 `-HK$5.19` 节省）。
- **③ 保持按 SKU 分组**：筛选栏保持「分组依据：SKU」，才能第一时间识别闲置 `Forwarding Rule` 或孤儿磁盘增量。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解结算报告按 SKU 筛选与归零核账字段结构，与上方云端实拍相互对照。

![结算报告按 SKU 筛选确认小计减赠金等于 0.00 核账导览](../docs/images/01p_cost_report_zero_check_webui.png)

**看图导览与操作要点**（实验第二天回访核账必看 4 处）：
- **① 核对顶部三栏公式**：确认 **`标价小计 − 赠金抵扣 = 应付总额 HK$0.00`**，这代表信用卡实付为零。
- **② 分组依据必须选 `SKU`**：默认的「服务」只会合并成大块 `Compute Engine`，切到 `SKU` 才能分清是 CPU、公网 IP 还是孤儿磁盘。
- **③ 重点盯住 `Forwarding Rule`**：停机销毁后若该 SKU 仍有增量，立刻回终端查残留的 Gateway/Ingress 并清理，同时牢记账单有最长 24 小时延迟。

### 5.2 CLI 端 7 条「忘关机 / 孤儿资源」审计神技

靠肉眼点网页既慢又容易看漏。学会 `--filter` + `--format` + `--sort-by`，3 秒扫完整个项目的隐性扣费点！

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 只列出「仍在运行中」的虚拟机及其公网 IP（睡前必敲！）
gcloud compute instances list `
  --project=k8s-learn-shy `
  --filter="status=RUNNING" `
  --format="table(name,zone.basename(),machineType.basename(),networkInterfaces[0].accessConfigs[0].natIP:label=EXT_IP,status)"

# 2. 查找「没有挂载到任何虚拟机」的孤儿磁盘（-users:* 表示取反，即 users 为空！）
gcloud compute disks list `
  --project=k8s-learn-shy `
  --filter="-users:*" `
  --format="table(name,zone.basename(),sizeGb,type.basename(),status)"

# 3. 查找「已保留但未绑定」的静态公网 IPv4（比绑着还烧钱！）
gcloud compute addresses list `
  --project=k8s-learn-shy `
  --filter="status=RESERVED" `
  --format="table(name,region.basename(),address,addressType,status)"

# 4. 查找残留的负载均衡转发规则（有 1 条就意味着每小时烧 $0.025！）
gcloud compute forwarding-rules list --project=k8s-learn-shy

# 5. 检查当前是否还挂着 GKE 集群
gcloud container clusters list --project=k8s-learn-shy

# 6. 导出预算配置为 JSON（方便留档审计或写脚本核对）
gcloud billing budgets list `
  --billing-account=0197E4-XXXXXX-XXXXXX `
  --format="json(displayName,amount.specifiedAmount,thresholdRules,budgetFilter.projects)"

# 7. 一键巡检你账号下所有项目的结算绑定状态（防误把测试项目绑错大卡）
gcloud projects list --format="value(projectId)" | ForEach-Object {
  $b = gcloud billing projects describe $_ --format="value(billingAccountName,billingEnabled)" 2>$null
  "$_  =>  $b"
}
```

#### 实测标准输出判读（环境处于「已停机清理态」时）

第 1、2、3、4、5 条全部应当返回：

```text
Listed 0 items.
```

看到 **`Listed 0 items.`** 才是真正安全的零燃烧状态！如果第 2 条列出了类似 `pvc-xxxx-xxxx` 的磁盘，或者第 4 条列出了 `gkegw1-...`，说明有残留资源还在偷偷扣钱——立刻按第 11 册的清理脚本删掉！

### 5.3 一眼对照：G0（环境与成本护栏）初始化与零燃烧巡检验收终端图

![gcloud 隔离配置、8 大 API 与零燃烧巡检标准输出](../docs/images/01e_cli_auth_terminal_annotated.png)

> **验收自查口诀（对照图中红框 ① → ④）**：
> 1. **红框 ①**：`k8s-learn` 必须 `IS_ACTIVE=True`，锁定 `k8s-learn-shy` 与 `us-central1-a`。
> 2. **红框 ②**：`billingEnabled` 必须为 `true`；查剩余赠金余额只能进网页「奖励」页。
> 3. **红框 ③**：8 大核心 API 全齐（缺一个后续就会报 `403 SERVICE_DISABLED`）。
> 4. **红框 ④**：睡前检查运行中 VM、LB 转发规则（`$0.025/h`）和孤儿磁盘（`-users:*`），全部看到 **`Listed 0 items.`** 才是真正安全的零燃烧态！

### 5.4 手把手导航：核验 `us-central1` 区域配额（防 `429` 报错）

**执行环境**：`[GCP 网页控制台点击路径]`
`左上角 ≡ 导航菜单 → IAM 和管理 → 配额与系统限制 → 筛选 region:us-central1`

![【云端实拍标注】us-central1 区域配额实测（N2 CPUs=32 / 磁盘 2,048 GB / 实例 8）](../docs/images/01l_real_quotas_us_central1.png)

**实拍核验与点击要点**：
- **① 实拍可见关键配额行**：表格直接显示 `VM instances = 8`（已用 25%）、`N2 CPUs = 32`（独立于 E2 家族，截图时已用 4 / `12.5%`）、`Firewall rules = 100`、`Persistent Disk Standard = 2,048 GB`（已用 `30 GB` / `1.46%`）。
- **② 必背 GCP 免费试用家族配额算式**：项目实测上限为 `E2_CPUS=8`、`N2_CPUS=32`、`CPUS_ALL_REGIONS=12`、`IN_USE_ADDRESSES=4`、`PREEMPTIBLE_CPUS=0`（**Spot 共享基础家族配额**）。因管理机 `k8s-mgr`（`e2-medium`）占 `2 E2_CPUS`，`fullstack 8C/32G` **必须选 `2 × n2-standard-4` Spot**（占 `8/32 N2_CPUS`、`10/12 CPUS_ALL_REGIONS`），不能强开 `e2-standard-4` 双节点。
- **③ 盯紧公网 IPv4 上限 `4`**：`k8s-mgr` + 2 台 GKE 节点 + 1 个外部 LB 正好 `4/4` 满额；后续所有后台面板必须继续走 SSH `-L` 隧道。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解配额页筛选方式与超额排查字段位置，与上方云端实拍相互对照。

![配额页面筛选 us-central1 外部 IP 4/4 与 CPUS_ALL_REGIONS=12 导览](../docs/images/01l_quota_page_us_central1_webui.png)

**看图导览与操作要点**（建集群或报 `Quota exceeded / 429` 时必查）：
- **① 先按地区过滤**：在筛选框输入 `region:us-central1`，排除其他大区干扰，直接定位爱荷华真实配额。
- **② 盯紧外部 IP `4 / 4` 上限**：`k8s-mgr` 占 1 个 + 2 台 GKE 节点占 2 个 + `ingress-nginx` LB 占 1 个 = **`4/4` 满额**；后台面板请走 SSH `-L` 隧道，切勿再额外开公网 `LoadBalancer`。
- **③ 核对 CPU 配额边界**：`CPUS_ALL_REGIONS = 12` vCPU、`E2_CPUS = 8` vCPU，恰好稳妥覆盖 `standard`（`4C/16G`）与 `fullstack`（`8C/32G`）双节点档位。
- **④ CLI 等价复查命令**：在本机 PowerShell 执行 `gcloud compute regions describe us-central1 --project=k8s-learn-shy --format="table(quotas.metric,quotas.usage,quotas.limit)"` 即可秒查最新用量。

---

## 六、GUI ↔ CLI 双视角对照表（学完一册通吃两头）

| 你想做的事 | `[GCP 网页控制台点击路径]` | `[本机 Windows PowerShell]` 等价命令 |
| --- | --- | --- |
| 切换当前操作项目 | 顶部项目选择器 → 选 `k8s-learn` | `gcloud config set project k8s-learn-shy` |
| 查看剩余赠金金额 | `结算 → 奖励` | **无公开 API，仅限网页查看** |
| 核对项目绑定的结算账号 | `结算 → 概览 / 账号管理` | `gcloud billing projects describe k8s-learn-shy` |
| 启用单个 API 服务 | `API 和服务 → + 启用 API 和服务 → 库` | `gcloud services enable <api> --project=k8s-learn-shy` |
| 核对已启用的 API 清单 | `API 和服务 → 已启用的 API 和服务` | `gcloud services list --enabled --project=k8s-learn-shy` |
| 创建 200 HKD 预算护栏 | `结算 → 预算和上限 → + 新建` | `gcloud billing budgets create --budget-amount=200HKD ...` |
| 查看是否在烧计算费 | `Compute Engine → VM 实例` + `结算 → 报告` | `gcloud compute instances list --filter="status=RUNNING"` |

---

## 七、新手急救箱 & 一键撤销回滚命令

### 7.1 新手最常踩的 6 个报错（照着报错关键词查！）

| 你看到的真实报错 / 现象 | 真正原因 | 1 分钟修复方法 |
| --- | --- | --- |
| `ConnectTimeout` / `Unable to find the server`（敲 `gcloud` 一直卡死） | Clash 没开，或没给 `gcloud` 配 `proxy/type=http` | 先跑 `Test-NetConnection 127.0.0.1 -Port 7890`；再跑 `gcloud config set proxy/type http; gcloud config set proxy/address 127.0.0.1; gcloud config set proxy/port 7890` |
| `标记“&&”不是此版本中的有效语句分隔符` | 把 Linux bash 的 `&&` 贴进了 Windows PowerShell 5.1 | 把 `&&` 改成 `;` 或直接换行逐条运行 |
| `ERROR: (gcloud.projects.create) Project creation failed: ALREADY_EXISTS`（`409`） | 项目 ID 全球重名（比如直接用 `k8s-learn`） | 换一个带个人后缀的全球唯一 ID（如 `k8s-learn-shy`），显示名仍可叫 `--name="k8s-learn"` |
| `403 SERVICE_DISABLED: ... has not been used in project ... before` | 对应 API 总闸还没打开（或敲错成别的项目） | 先 `gcloud config list` 确认是 `k8s-learn-shy`，再 `gcloud services enable <对应API>` |
| `INVALID_ARGUMENT: budget_filter.projects` | 给 `--filter-projects` 传了项目 ID 而不是纯数字项目编号 | 先用 `gcloud projects describe k8s-learn-shy --format="value(projectNumber)"` 取到 `<PROJECT_NUMBER>`，传 `projects/<PROJECT_NUMBER>` |
| 控制台页面点进去啥资源也没有，但 CLI 查得到 | 顶部项目选择器切到了别的项目，或处于 `default` 配置集 | 网页左上角切回 **`k8s-learn`**；终端执行 `gcloud config configurations activate k8s-learn` |

### 7.2 一键撤销 / 回滚操作（防手抖后悔药）

> **[注意] 安全提示**：以下命令仅供你自己新建练习测试项后撤销使用，**不要误删正在使用的 `k8s-learn-shy` 项目！**

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 取消 gcloud 代理配置（切回海外网络直连时用）
gcloud config unset proxy/type; gcloud config unset proxy/address; gcloud config unset proxy/port

# 2. 临时切回你原来的 default 配置集（保留 k8s-learn 不删）
gcloud config configurations activate default

# 3. 如果你新建了多余的测试预算，查出 BUDGET_ID 后删除
gcloud billing budgets list --billing-account=0197E4-XXXXXX-XXXXXX `
  --format="table(name.basename(),displayName)"
# gcloud billing budgets delete <BUDGET_ID> --billing-account=0197E4-XXXXXX-XXXXXX

# 4. 如果误启了不需要的 API（例如演示用的 test api），可以安全禁用
# gcloud services disable <api-name>.googleapis.com --project=k8s-learn-shy

# 5. 如果你自己建了一个用完想销毁的临时沙箱项目（[注意] 不可逆，会进入 30 天宽限期删除！）
# gcloud projects delete <YOUR_TEMP_SANDBOX_PROJECT_ID>
```

---

## 八、本册自检清单（`G0` 环境与成本护栏验收卡）

完成下面 6 项打勾，即可放心进入第 02 册：

- [ ] 能用自己的话向朋友解释清楚 **组织 / 项目（显示名 vs ID vs 编号）/ 结算账号 / 赠金** 的关系。
- [ ] `gcloud config configurations list` 显示 **`k8s-learn`** 为 `IS_ACTIVE = True`，`PROJECT = k8s-learn-shy`。
- [ ] `gcloud billing projects describe k8s-learn-shy` 返回 `billingEnabled: true`，且绑定 `0197E4-XXXXXX-XXXXXX`。
- [ ] `gcloud services list --enabled --project=k8s-learn-shy` 包含全部 8 个核心 API。
- [ ] 网页「奖励」页确认迎新赠金 **`HK$2,351.09`** 与月度赠金 **`HK$783.73`** 均可用，且理解为什么 API 查不到它们。
- [ ] 网页「预算和上限」页确认 **`k8s-learn-budget-guard`**（200 HKD / 50%·80%·100%）已生效，并记住**预算告警不会自动关机**。

---

## 本章高频面试真题与深挖追问

### Q1. 你们公司或个人云上实验怎么做成本治理（FinOps）？

先讲三层防线：第一层是**项目与配置隔离**，单独建 Project `k8s-learn-shy` 并用 `gcloud` 命名配置避免混入生产/旧项目；第二层是**架构选型降本**，用单可用区 GKE Zonal 免 `$74.40/月` 控制面管理费、Spot 节点（Default `4C/16G`）、同区 Artifact Registry 免跨区流量费且控制在 `0.5 GiB` 免费存储线内；第三层是**生命周期护栏**，配 `200 HKD/月` 50%/80%/100% 预算邮件告警，并固化「先删 Gateway/Ingress/PVC 再删集群」的 `pause_lab.sh` / `down_gke.sh` SOP，睡前跑 `Listed 0 items.` 审计脚本。

> **面试官连环追问**：预算告警设成 `200 HKD` 之后，如果我忘关负载均衡烧到 `250 HKD`，GCP 会自动停机吗？不能的话企业里怎么做硬熔断？
> 答：默认普通 Budget Alert **只会发邮件/Pub/Sub 通知，不会自动停服**！企业里常见做法是把 Budget Alert 接到 **Cloud Pub/Sub → Cloud Run/Functions**，在触发 `100%` 阈值后按白名单自动解绑非核心测试项目结算账号或缩容非生产节点池；而生产核心项目绝不能盲目自动断电，只能触发值班电话告警和人工审核（或使用 GCP 新推出的预算强制上限并做好重启预案）。

### Q2. 为什么 `gcloud` 和 Cloud Billing API 查不到迎新赠金余额？

`cloudbilling.googleapis.com/v1` 的产品边界只暴露结算账号元数据、项目绑定关系（`billingEnabled`）与预算规则（`billingbudgets`），出于设计考虑不对外返回促销/迎新赠金的剩余余额与过期日。因此自动化验收脚本用 CLI 校验 `billingEnabled: true` 与预算配置，余额核验则必须进网页控制台「结算 → 奖励」页（或导出 CSV 对账）。

> **面试官连环追问**：如果财务想统计过去 30 天到底是哪个 Pod 或微服务烧钱最多，光看 Billing 报告按 SKU 分组够吗？
> 答：不够。SKU 报告只能细到「E2 Core running」「Forwarding Rule」等基础设施维度；要归因到命名空间/微服务（Chargeback/Showback），需要开启 **Billing Export 到 BigQuery + GKE Cost Allocation**，把账单费用和集群内各 Namespace 的 `requests`/实际用量标签打通，配合 Grafana/OpenCost 呈现。

### Q3. GCP 的显示名、项目 ID、项目编号三者有什么区别，各自在哪里使用？

显示名（`k8s-learn`）面向人类阅读，可修改可重复；项目 ID（`k8s-learn-shy`）全球唯一不可修改，所有 `gcloud --project`、`--workload-pool` 与 Artifact Registry 域名都依赖它；项目编号（`<PROJECT_NUMBER>`）是系统生成的纯数字身份证，预算过滤器 `--filter-projects="projects/<PROJECT_NUMBER>"` 与默认 Compute 服务账号（`<PROJECT_NUMBER>-compute@...`）必须使用它。

> **面试官连环追问**：如果新建预算时不小心把项目 ID 传进了 `--filter-projects`，报错会是什么方向？另外删掉一个项目后能不能立刻重新注册同名项目 ID？
> 答：会报 `INVALID_ARGUMENT: budget_filter.projects`，要求纯数字编号。删除 GCP 项目后会先进入 **30 天待删除宽限期**，期间既不能立刻复用同一项目 ID，也可在误删后恢复；彻底清理后原 ID 通常也不会立即释放给他人抢注。

### Q4. `gcloud auth login` 和 `gcloud auth application-default login`（ADC）有什么本质区别？

`auth login` 签发的是给 **`gcloud` CLI 自身**用的交互凭证（存 `credentials.db`）；`application-default login` 签发的是 **ADC（Application Default Credentials）** JSON 文件（存 `application_default_credentials.json`），给 Terraform、Python SDK（如 `cleanup_gcp_api.py`）、Go 客户端库自动按固定查找链读取。只跑前者不跑后者，Terraform/Python 会报 `DefaultCredentialsError`。

> **面试官连环追问**：生产服务器或 CI/CD 机器上能不能也跑 `application-default login`？正确做法是什么？
> 答：绝不能！个人交互凭证绑定自然人权限且含刷新令牌，离职或泄密风险极大。在 GCP VM 上直接挂载最小权限 GSA（通过 Metadata Server 自动换短期令牌）；在外部 CI（如 GitHub Actions）用 **Workload Identity Federation（OIDC）**；在 GKE Pod 内用 GKE Workload Identity，全程零长期 `.json` 私钥。

### Q5. 为什么在 GCP 上配了 `gcloud` 代理仍经常超时，应该把 `proxy/type` 设成 `https` 还是 `http`？

Windows 打包的 `gcloud` 底层 Python HTTP 库经常忽略系统代理开关，必须显式设置 `proxy/type=http`、`proxy/address=127.0.0.1`、`proxy/port=7890`。即使目标 API 是 HTTPS，本地 Clash 代理接受的仍是 **HTTP CONNECT 隧道**，因此 `proxy/type` 必须填 **`http`**，误填 `https` 会导致 TLS 握手失败。

> **面试官连环追问**：换到海外直连机房或 `k8s-mgr` 云上虚拟机后，如果忘记取消 `gcloud` 的 `proxy/*` 配置会发生什么？
> 答：所有 `gcloud` 命令都会试图连接并不存在的 `127.0.0.1:7890` 并报连接拒绝/超时。而且 `k8s-learn` 命名配置把代理隔离在本地 `config_k8s-learn` 里，切到直连环境只需 `gcloud config unset proxy/type; gcloud config unset proxy/address; gcloud config unset proxy/port` 即可秒恢复。

### Q6. 为什么删掉 GKE 集群前一定要查 Forwarding Rules 和孤儿 PVC 磁盘？

GKE 控制面虽有 Free Tier，但暴露 L7 流量生成的 **Forwarding Rule** 约 `$0.025/h`（`~$18/月`）、未绑定静态 IPv4 约 `$0.005/h`、PVC 对应的 `pd-standard` 磁盘约 `$0.04/GiB·月`。直接强删集群或只删 StatefulSet，控制器可能来不及回收底层云资源，留下持续计费的孤儿资产。因此必须先删 Gateway/Ingress/LoadBalancer Service 和 PVC，再删集群，并用 `forwarding-rules list` 和 `disks list --filter="-users:*"` 复检到 `Listed 0 items.`。

> **面试官连环追问**：为什么刚删完所有资源后马上去看「结算概览」，本月费用可能还是显示的旧数字？那怎么第一时间验证没有资源还在偷烧钱？
> 答：GCP 结算账单数据存在**最长约 24 小时的延迟**，不能拿当天的账单 `$0.00` 当停机证据！第一时间必须靠 **资源清单 API 实测**（Running VM、Clusters、Forwarding Rules、Reserved Addresses、Unattached Disks 全部 `Listed 0 items.`），第二天再打开「报告 → 分组依据 SKU」二次核对曲线是否彻底走平。

---

> **导航**：← 上一册：[第 00 册：企业级云原生全栈项目总架构设计、技术全景与演进蓝图](./00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 02 册：VPC 网络规划、子网 CIDR 与防火墙实战](./02-VPC网络规划_子网CIDR与防火墙实战.md) →
