# 第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战

> **导航**：← 上一册：[第 02 册：VPC 网络规划、子网 CIDR 与防火墙实战](./02-VPC网络规划_子网CIDR与防火墙实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 04 册：管理机 `k8s-mgr` 搭建与 Artifact Registry 镜像工程](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) →
>
> **KubeForge 全链路位置**：**第 3 站（双层权限安保）** · 上一站：[02 VPC 网络](./02-VPC网络规划_子网CIDR与防火墙实战.md) → 本站产出：最小权限 GSA、Workload Identity 与 K8s RBAC 矩阵 → 下一站：[04 管理机与镜像仓库](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md)
>
> **本册对应里程碑**：`G1`–`G6`（L1 安全基线与权限边界，V1→V2 演进核心依据） · **预计学习时长**：90–120 分钟 · **包含标注图**：**22 张**（含真实中文控制台实拍标注截图、界面分区导览与原理/排障图解）
> **本册学完你能独立做到**：用「大楼门禁卡 vs 办公室钥匙」彻底分清 **GCP IAM** 与 **Kubernetes RBAC**、独立复盘并修复 **2 个真实云上权限踩坑（拉镜像 `403` & `up_gke.sh` 缺少 `iam.serviceAccountUser` 报 `400`）**、逐行读懂 `deploy/rbac/` 三份生产清单、用 `kubectl auth can-i --as=...` 验权与签发受限临时 `kubeconfig`、把 RBAC 打通到 **Kuboard v3 双身份（`kuboard-admin` vs 只读 `kuboard-viewer`）**，并掌握免 JSON 私钥的 **Workload Identity Federation**。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册所有 K8s RBAC 与 Workload Identity 清单均位于 `deploy/rbac/`。

| 类别 | 仓库路径 / 组件 | 用途 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **K8s ServiceAccounts** | `deploy/rbac/01-serviceaccounts.yaml` | `kubeforge-app-sa` 等账号 | [01-serviceaccounts.yaml](../deploy/rbac/01-serviceaccounts.yaml) |
| **Roles & Bindings** | `deploy/rbac/02-roles-and-bindings.yaml` | 最小权限 Role/ClusterRole | [02-roles-and-bindings.yaml](../deploy/rbac/02-roles-and-bindings.yaml) |
| **Workload Identity** | `deploy/rbac/03-workload-identity.yaml` | KSA ↔ GSA 免密钥联邦 | [03-workload-identity.yaml](../deploy/rbac/03-workload-identity.yaml) |
| **Kuboard 双身份 SA** | `deploy/kuboard/kuboard-sa.yaml` | `admin` vs 只读 `viewer` | [kuboard-sa.yaml](../deploy/kuboard/kuboard-sa.yaml) |
| **GCP IAM 实测证据** | `evidence/32-wi-and-canary-live.txt` | WI 令牌换取实证 | [32-wi-and-canary-live.txt](../evidence/32-wi-and-canary-live.txt) |
| **Workload Identity 文档** | Google Cloud Docs | 无 JSON 密钥最佳实践 | [GKE Workload Identity 文档](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity) |

---

## 一、零基础大白话导读：双层权限全景心智模型

### 1.1 生活类比：「写字楼大楼门禁卡」 vs 「楼层办公室钥匙」

几乎所有 K8s 初学者都会卡在同一个困惑上：「我都已经是项目管理员了，为什么 Pod 拉镜像还是报 `403`？」「我给了 RBAC `Role`，为什么还是建不了云盘？」——答案只有一句话：**你走过了两扇完全不同的门！**

- **第一层：GCP IAM = 「写字楼一楼的大楼门禁卡」**
  - 由 **Google Cloud** 的保安（IAM 网关）刷卡校验；
  - 决定谁能进大楼、开关虚拟机、从云端仓库（Artifact Registry）搬镜像、建/删整个 GKE 集群。
  - **典型身份**：你的 Google 账号（`<YOUR_GCP_EMAIL>`）、或机器用的 **GSA（Google Service Account）**，后缀是 `.iam.gserviceaccount.com` 或 `@developer.gserviceaccount.com`。
- **第二层：Kubernetes RBAC = 「楼层里每间办公室的钥匙」**
  - 由集群里的前台主管 **`kube-apiserver`** 校验；
  - 决定进了集群之后，谁能看 Pod 日志、谁能重启 Deployment、谁**绝对不准**偷看装着数据库密码的 `Secret` 或删掉整个命名空间。
  - **典型身份**：`User`、`Group`、或集群内建的 **KSA（Kubernetes Service Account）**，如 `kubeforge-app-sa`、`kuboard-viewer`。

![双层零信任权限体系：GCP IAM + Workload Identity + K8s RBAC](../docs/images/03d_iam_wi_rbac_dual_plane.png)

> **图解速读**：所有请求在云上必须先过 **第一层 GCP IAM（大楼门禁）**，进集群后还要再过 **第二层 K8s RBAC（楼层钥匙）**；中间的绿色箭头展示了 **Workload Identity Federation** 如何让 Pod 里的 `wi-sa` 免 `.json` 私钥直接向 Metadata Server 换取短期 `kubeforge-app-gsa` 令牌！

```mermaid
flowchart TB
    subgraph L1["第一层：GCP IAM（大楼门禁卡 · 管云资源）"]
      U1["人：<YOUR_GCP_EMAIL>"] --> IAM["GCP IAM 策略校验器"]
      GSA1["管理机 GSA：k8s-mgr-sa<br/>(推镜像 / 管 GKE / actAs 节点 SA)"] --> IAM
      GSA2["GKE 节点 GSA：<PROJECT_NUMBER>-compute@...<br/>(只给 AR Reader + 日志/监控写入!)"] --> IAM
      IAM --> RES1["VPC / GCE VM / GKE 集群 / Artifact Registry"]
    end

    subgraph L2["第二层：Kubernetes RBAC（楼层办公室钥匙 · 管集群对象）"]
      KSA1["kubeforge-app-sa<br/>(业务 Pod · 禁挂 Token)"] --> RBAC["kube-apiserver RBAC 校验器"]
      KSA2["jenkins-deployer-sa<br/>(V1 CI 部署 · 限 kubeforge ns)"] --> RBAC
      KSA3["ops-readonly-sa<br/>(SRE 全集群只读 · 禁读 Secret)"] --> RBAC
      KSA4["kuboard-admin / kuboard-viewer<br/>(可视化面板 双身份隔离 → 见第 12 册)"] --> RBAC
      RBAC --> RES2["Pods / Deployments / Services / Secrets / Logs"]
    end

    GSA1 -. "生成/管理集群 (需 iam.serviceAccountUser)" .-> GSA2
    KSA_WI["kubeforge-wi-sa<br/>(带 iam.gke.io 注解)"] -. "Workload Identity 联邦映射<br/>（零 JSON 私钥文件！）" .-> GSA3["kubeforge-app-gsa"]
```

| 对比维度 | 第一层：GCP IAM | 第二层：Kubernetes RBAC |
| --- | --- | --- |
| **比喻** | 大楼门禁卡 | 楼层办公室钥匙 |
| **认证主体** | Google 账号 / GSA（`*@*.gserviceaccount.com`） | User / Group / KSA（`ServiceAccount`） |
| **执法官** | Google Cloud API 网关 | `kube-apiserver` |
| **典型权限粒度** | `roles/artifactregistry.reader`、`roles/container.admin` | `verbs: [get, list, patch]` on `deployments` |
| **阿里云对应概念** | RAM（访问控制） | Kubernetes RBAC |
| **最常见翻车** | 节点没 `artifactregistry.reader` → 拉镜像 `403` | 业务 Pod 乱挂默认 SA Token → 容器沦陷后横向渗透 |

---

## 二、第一层实战：GCP IAM 控制台导航与最小权限 `k8s-mgr-sa`

### 2.1 手把手导航：在 GCP 控制台看懂 `IAM` 主体权限表

**执行环境**：`[GCP 网页控制台点击路径]`
`左上角 ≡ 导航菜单 → IAM 和管理 → IAM`
（直达：`https://console.cloud.google.com/iam-admin/iam?project=k8s-learn-shy&hl=zh-cn`）

![IAM 主体权限标注图](../docs/images/03a_iam_principals_annotated.png)

请按截图上的 **红框 ① → ② → ③** 逐项判读：

1. **红框 ①（`+ 授予访问权限` 按钮）**：
   - 点击后会滑出右侧面板：填「新的主账号」（邮箱或 SA 地址）→ 在「选择角色」里搜索最小必要角色（比如 `Artifact Registry Reader`）→ 保存。
   - **界面防呆开关**：表格上方有个开关 **`包括 Google 提供的授权`**（截图里是关闭状态），打开后会多出一堆 Google 内部托管机器人账号（如 GKE 控制面自己的服务代理），平时排查业务权限保持关闭更清爽！
2. **红框 ②（GKE 默认节点 SA：`<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`）**：
   - **界面文字**：名称 `Compute Engine default service account`，右侧角色明确显示 **`Artifact Registry Reader`**（界面缩略为 `Artifact Registry R...`）、**`Logs Writer`**、**`Monitoring Metric...`**。
   - **牢记**：**没有给它挂 `Editor` 或 `Owner` 大权！** 只给了拉镜像和写日志/监控的最小 3 件套（这就是修复「真实踩坑 #1」的最终状态！）。
3. **红框 ③（管理机专用 SA：`k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com`）**：
   - **界面文字**：名称 `KubeForge Management VM SA`，右侧角色显示 `Artifact Registry W...`（Writer）、`Kubernetes Engin...`（container.admin）、`Logs Writer`、`Monitoring Metric...`、`Storage Object V...`。
   - **注意**：它**没有**结算管理权（`billing.admin`），也**没有**项目权限管理权（`projectIamAdmin`）。就算管理机被黑客攻破，黑客也偷不走你的信用卡配置！
   - 最底部还可以顺眼看到人类账号 `<YOUR_GCP_EMAIL>` 拥有组织/项目级管理权限。

![【云端实拍标注】IAM 主体权限清单（已脱敏邮箱与组织名）](../docs/images/03h_real_iam_principals.png)

**实拍核验与点击要点**：
- **① 核对 `k8s-mgr-sa` 最小权限集合**：列表清楚显示 `k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com` 仅授予 `Artifact Registry Writer`、`Kubernetes Engine Admin`、`Logs Writer`、`Monitoring Metric Writer` 等必需角色，无 `Owner`/`Editor`。
- **② 核对 GKE 默认节点 SA**：顶部 `<PROJ>-compute@developer.gserviceaccount.com` 仅保留 `Artifact Registry Reader`、`Logs Writer` 与 `Monitoring Metric Writer`，满足拉镜像与上报指标最小闭环。
- **③ 敏感主体严格脱敏**：人类管理员邮箱与组织名均以 `<OWNER_EMAIL>`、`<USER_EMAIL>`、`<ORG>` 遮罩，对外分享零隐私泄露。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 IAM 主账号列表字段与授权按钮布局，与上方云端实拍相互对照。

![GCP IAM 主账号与角色绑定列表导览](../docs/images/03h_iam_principals_webui.png)

**看图导览与操作要点**：
- **先关无关代理**：保持列表上方「包括 Google 提供的授权」为关闭状态，一眼就能聚焦人类主账号（脱敏显示为 `<YOUR_EMAIL>`）与业务/运维专用 SA。
- **严查高危角色**：逐行核对 `<PROJECT_NUMBER>-compute@...`（仅保留拉镜像 + 日志/监控最小 3 件套）与 `k8s-mgr-sa`（无账单与项目 IAM 管理权），确保没有任何 SA 被误授 `roles/owner` 或 `roles/editor`。
- **统一授权入口**：新增绑定一律点击表头 **`+ 授予访问权限`**，切勿把个人邮箱写进业务脚本或容器环境变量。

### 2.2 手把手导航：在 GCP 控制台核对 `服务账号` 列表

**执行环境**：`[GCP 网页控制台点击路径]`
`IAM 和管理 → 左侧菜单「服务账号」`
（直达：`https://console.cloud.google.com/iam-admin/serviceaccounts?project=k8s-learn-shy&hl=zh-cn`）

![服务账号列表标注图](../docs/images/03b_iam_service_accounts_annotated.png)

请按截图上的 **红框 ① → ② → ③** 逐项判读：

1. **红框 ①（顶部 `+ 创建服务账号` 按钮）**：
   - 点击即可图形化新建隔离的服务账号（左侧勾选某一行后，旁边的 `删除` 和 `管理访问权限` 按钮才会亮起来——**`管理访问权限` 就是待会儿修复「真实踩坑 #1b」要点的精准入口！**）。
2. **红框 ②（默认计算 SA：`<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`）**：
   - 状态 **`已启用`**。**安全铁律**：严禁为了“图省事不报错”给它直接赋 **`Owner` 或 `Editor`**！因为它同时被节点上的工作负载底层共享。
3. **红框 ③（专用 SA：`k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com`）**：
   - 状态 **`已启用`**，直接通过 GCE 实例元数据挂载给 `k8s-mgr` 虚拟机——**管理机硬盘上零 `.json` 私钥文件**，令牌由 Google 元数据服务自动轮换！

![【云端实拍标注】创建最小权限服务账号表单](../docs/images/03i_real_sa_create_form.png)

**实拍核验与点击要点**：
- **① 语义化填写服务账号 ID 与用途**：自动生成 `<id>@k8s-learn-shy.iam.gserviceaccount.com` 邮箱，便于区分管理机 SA 与业务 Workload Identity GSA。
- **② 分步按需授予最小角色**：第二步「权限（可选）」与第三步「具有访问权限的主体（可选）」按需收敛，绝不顺手勾选宽泛项目级角色。
- **③ 坚持零 JSON 私钥**：创建后直接点击「完成」，切勿进入密钥页签下载长期 `.json` 私钥文件。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解服务账号列表页字段与 SA 级管理入口，与上方云端实拍相互对照。

![创建最小权限 GKE Node SA / CI SA 服务账号界面导览](../docs/images/03i_service_accounts_webui.png)

**看图导览与操作要点**：
- **按职责拆分命名**：分别为管理机、GKE Node、CI 流水线或业务运行时创建语义化 SA（如 `k8s-mgr-sa`、`kubeforge-app-gsa`），绝不让所有任务共用一张默认身份证。
- **跳过 JSON 密钥下载**：点击「创建并继续」并按需授予最小角色后直接点「完成」，确保列表中「密钥数」始终为 `0`。
- **记牢 SA 级入口**：勾选某一行节点 SA 后点击顶部 **`管理访问权限`**，这正是给 `k8s-mgr-sa` 精准绑定 `roles/iam.serviceAccountUser`（`actAs`）的正确页面。

### 2.3 CLI 一键创建 `k8s-mgr-sa` 并授予最小必要角色

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 定义变量（PowerShell 语法）
$PROJECT = "k8s-learn-shy"
$MGR_SA  = "k8s-mgr-sa@$PROJECT.iam.gserviceaccount.com"

# 2. 创建管理机专用服务账号（已存在则跳过）
gcloud iam service-accounts create k8s-mgr-sa `
  --project=$PROJECT `
  --display-name="KubeForge Management VM SA"

# 3. 逐项授予最小必要角色（拒绝粗暴授予 roles/owner！）
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$MGR_SA" --role="roles/artifactregistry.writer"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$MGR_SA" --role="roles/container.admin"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$MGR_SA" --role="roles/logging.logWriter"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$MGR_SA" --role="roles/monitoring.metricWriter"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$MGR_SA" --role="roles/storage.objectViewer"

# 4. 核验 k8s-mgr-sa 当前在项目层拥有的全部角色
gcloud projects get-iam-policy $PROJECT `
  --flatten="bindings[].members" `
  --format="table(bindings.role)" `
  --filter="bindings.members:$MGR_SA"
```

#### 预期标准输出判读

```text
ROLE
roles/artifactregistry.writer
roles/container.admin
roles/logging.logWriter
roles/monitoring.metricWriter
roles/storage.objectViewer
```

- **角色含义**：`artifactregistry.writer` 负责 `docker push` 推送镜像；`container.admin` 负责执行 `get-credentials` 并管理 GKE 集群；`logWriter` / `metricWriter` 负责上报日志与指标；`storage.objectViewer` 允许只读读取必要的存储对象。**干净利落，无任何多余高危权限！**
- **实测爆炸半径验证**：在云上真实以 `k8s-mgr-sa` 身份测试越权调用，`iam.serviceAccounts.setIamPolicy` 与 `compute.disks.create` 均被 GCP IAM **正确拒绝**，证明管理机即使被攻破也无法擅自提权改策略或绕过脚本无限开盘烧钱。

---

> [!IMPORTANT]
> **实操时机说明**：本册第 2 节创建 `k8s-mgr-sa` 可现在直接完成；而第 3 节中执行 `gcloud container node-pools describe` / `kubectl describe pod` 排障、以及第 4–6 节中 `kubectl apply -f deploy/rbac/` 与 `kubectl auth can-i` 命令，**需依赖第 04 册创建的 `k8s-mgr` 与第 05 册拉起的 `k8s-learn-gke` 集群**——首次按顺序读时先理解原理并配好 `k8s-mgr-sa`，建好集群后回来实操验证！

## 三、真实踩坑实录：GCP IAM 的 3 个经典「血泪大坑」

### 3.1 真实踩坑 #1：GKE 节点拉取同项目镜像报 `403 Forbidden`

**真实故障现象**（部署 V1 Nginx 到新建的 `k8s-learn-gke` 时发生）：
Pod 一直卡在 **`0/1 ImagePullBackOff`**，执行 `kubectl -n kubeforge describe pod` 看到下面这段真报错：

```text
Warning  Failed  pod/kubeforge-web-6788777884-vqm9z
  Failed to pull image "us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.0":
  failed to authorize: failed to fetch oauth token:
  unexpected status from GET request to
  https://us-central1-docker.pkg.dev/v2/token?scope=repository%3Ak8s-learn-shy%2Fkube-forge%2Fkubeforge-nginx%3Apull&service=us-central1-docker.pkg.dev:
  403 Forbidden
```

> **新手排障神对照：一眼区分「`403` 权限错」vs「`404` 标签写错」！**
> 对比本仓库 [`evidence/08-fault-imagepull.txt`](../evidence/08-fault-imagepull.txt) 里的真实故障注入输出：
> - 报错里出现 **`403 Forbidden` / `failed to authorize`** → **IAM 权限问题**（节点 SA 没权限拉镜像！）；
> - 报错里出现 **`code = NotFound` / `not found`** → **镜像地址或 Tag 拼写错了**（比如 `nonexistent-tag-999`）！

**根因定位步骤**：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 查 GKE 节点池实际绑定的服务账号到底是谁
gcloud container node-pools describe default-pool `
  --cluster=k8s-learn-gke `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="value(config.serviceAccount)"
```
输出是 **`default`**——在 GCP 里，`default` 代表项目自动创建的默认 Compute 服务账号 **`<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`**！
我们只给管理机 `k8s-mgr-sa` 赋了推镜像权限，忘了给真正干活拉镜像的 GKE 节点 SA 赋**只读权**（现代收紧安全策略的组织新建项目不再自动给默认 SA 塞 `roles/editor`！）。

**修复命令（最小权限：只给 `reader`，不给 `writer`！）**：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$PROJECT  = "k8s-learn-shy"
$PROJ_NUM = gcloud projects describe $PROJECT --format="value(projectNumber)"
$NODE_SA  = "${PROJ_NUM}-compute@developer.gserviceaccount.com"

# 方式一（项目级授权，适合项目内多个仓库共享）
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$NODE_SA" --role="roles/artifactregistry.reader"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$NODE_SA" --role="roles/logging.logWriter"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$NODE_SA" --role="roles/monitoring.metricWriter"

# 方式二（更严格的仓库级授权 · 生产推荐！只放开 kube-forge 这 1 个仓库）
gcloud artifacts repositories add-iam-policy-binding kube-forge `
  --location=us-central1 `
  --project=$PROJECT `
  --member="serviceAccount:$NODE_SA" `
  --role="roles/artifactregistry.reader"
```

**验收**：在管理机执行 `kubectl -n kubeforge delete pods --all` 触发重建，数秒内变成 **`1/1 Running`**！

![【云端实拍标注】服务账号列表实拍（全部零长期 JSON 私钥）](../docs/images/03j_real_iam_grant_drawer.png)

**实拍核验与点击要点**：
- **① 三类服务账号职责清晰**：实拍同屏展示默认 Compute SA（已脱敏）、`k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com` 与 `kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com`，状态均为「已启用」。
- **② 密钥列全部为「没有密钥」**：三行「密钥 ID」列均明确显示 **`没有密钥`**，证明管理机、GKE 节点与 Workload Identity 全程零 `.json` 长期静态私钥。
- **③ 搭配下方授权表单拆解图**：需补授 `roles/artifactregistry.reader` 或 SA 级 `actAs` 角色时，可勾选目标行后按下方结构拆解图填写右侧抽屉表单。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解给 Node SA 授予 `roles/artifactregistry.reader` 的抽屉表单字段，补充说明上方已完成零密钥核验的服务账号列表。

![给 Node SA 绑定 roles/artifactregistry.reader 消除 403 表单导览](../docs/images/03j_iam_grant_role_form_webui.png)

**看图导览与操作要点**：
- **先查实际节点身份**：确认「新的主账号」填入的是节点池绑定的 `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`，而不是你自己的个人邮箱。
- **只给 Reader 不给 Writer**：GKE 工作节点只需拉取镜像，选定 **`roles/artifactregistry.reader`** 并配套日志/监控写入角色即可，绝不图省事绑 `Editor`。
- **优先仓库级并删 Pod 验收**：生产环境推荐改去 `kube-forge` 仓库「权限」页做单仓库授权；保存后重建报错 Pod，状态从 `ImagePullBackOff` 转为 `1/1 Running`。

### 3.2 真实踩坑 #1b：`up_gke.sh` 建集群失败报 `400`（`k8s-mgr-sa` 缺 `roles/iam.serviceAccountUser`！）

**真实故障现象**：当我们在管理机 `k8s-mgr` 上用挂着 `k8s-mgr-sa` 身份的终端跑 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 重建 GKE 集群时，明明已经给了 `k8s-mgr-sa` 至高无上的 `roles/container.admin`，命令依然在创建阶段直接失败并报 **`400` 错误**：

```text
ERROR: (gcloud.container.clusters.create) ResponseError: code=400, message=...
does not have permission iam.serviceAccounts.actAs on service account
<PROJECT_NUMBER>-compute@developer.gserviceaccount.com
(or it may not exist). Missing role: roles/iam.serviceAccountUser
```

**大白话解释根因（面试常考 `PassRole` / `actAs` 提权防护！）**：
- `k8s-mgr-sa`（管理机）想叫 GKE 帮它造 2 台工作节点；
- 但因为 `up_gke.sh` 没有指定别的节点 SA，GKE 默认要把 **`<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`** 挂到新节点上；
- Google 安全机制会立刻拦下它：**「你虽然有建集群的权，但你怎么证明你有资格把别人的身份证（默认 Compute SA）发给新机器用？万一那张身份证权限比你大，你不就间接提权了吗！」**
- 这就是云安全的经典概念：**`iam.serviceAccounts.actAs`（AWS 里叫 `iam:PassRole`）**！

**正确修复：精细化的「SA 级」绑定（千万别图省事绑在项目层！）**：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# [通过] 正确最小权限写法：只允许 k8s-mgr-sa 扮演（actAs）<PROJECT_NUMBER>-compute@... 这一张身份！
$PROJECT  = "k8s-learn-shy"
$PROJ_NUM = gcloud projects describe $PROJECT --format="value(projectNumber)"
$NODE_SA  = "${PROJ_NUM}-compute@developer.gserviceaccount.com"
$MGR_SA  = "k8s-mgr-sa@$PROJECT.iam.gserviceaccount.com"

gcloud iam service-accounts add-iam-policy-binding $NODE_SA `
  --project=$PROJECT `
  --member="serviceAccount:$MGR_SA" `
  --role="roles/iam.serviceAccountUser"

# 核验该 SA 级别上的授权清单
gcloud iam service-accounts get-iam-policy $NODE_SA --project=$PROJECT
```

> **为什么强调「SA 级绑定」而不是 `gcloud projects add-iam-policy-binding`？**
> - 如果你绑在**项目级**，`k8s-mgr-sa` 以后就能随意扮演项目里的**任何**高权限服务账号（包括未来的财务/核心数据库 SA）！
> - 绑在**具体某一个 SA 上**（网页路径：`IAM 和管理 → 服务账号 → 勾选 <PROJECT_NUMBER>-compute@... → 管理访问权限 → 授予访问权限`），它的扮演范围被死死锁在这一张最小权限的节点 SA 上，**爆炸半径最小！**

### 3.3 补充踩坑：外部邮箱无法直接授予 `roles/owner`（`ORG_MUST_INVITE_EXTERNAL_OWNERS`）

在尝试给外部 Gmail 账号 `<YOUR_GCP_EMAIL>` 直接赋 `k8s-learn-shy` 的 `roles/owner` 时，API 返回：
**`ORG_MUST_INVITE_EXTERNAL_OWNERS`**。
**原因**：GCP 组织策略强制要求给组织外邮箱发 `roles/owner` 必须先走邮件邀请确认流程。
**优雅替代方案**：直接组合授予 `roles/editor` + `roles/resourcemanager.projectIamAdmin` + `roles/container.admin` + `roles/compute.admin` + `roles/artifactregistry.admin` —— 无需等邮件确认，权限覆盖本项目全部操作！

### 3.4 一图看懂三大权限报错与 `--as` 验权审计

![三大真实权限故障对比 (403 vs 404 vs 400 actAs) 与验权矩阵](../docs/images/03e_403_rbac_debug_terminal_annotated.png)

> **图解速读**：**红框 ①** 一秒分辨 `403 Forbidden`（IAM 缺 AR Reader）和 `NotFound`（摘自真实 `evidence/08-fault-imagepull.txt`，镜像标签写错）；**红框 ②** `code=400` 缺 `iam.serviceAccounts.actAs` 需做 **SA 级绑定**；**红框 ③–④** 用 `kubectl auth can-i --as=...` 和临时 `ci.kubeconfig` 亲眼确认 `Forbidden` 拦截生效！

![【云端实拍标注】IAM 政策问题排查工具（排查 403 拒绝根因）](../docs/images/03l_real_policy_troubleshooter.png)

**实拍核验与点击要点**：
- **① 填入主体邮箱或 SA**：在「手动」模式下输入发生拒绝的主体（如 `k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com`），也可切换「错误 ID」模式直接粘贴报错 ID。
- **② 填入目标资源与缺失权限**：每个查询最多支持 5 对「资源 + 权限」（例如验证 `iam.serviceAccounts.setIamPolicy` 或 `compute.disks.create` 被最小权限正确拦截的原因）。
- **③ 只读检查零副作用**：点击「检查访问权限」不会改动任何策略绑定，快速定位缺少哪一层 Allow 或命中了哪条 Deny。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解策略排查器输出表格与 403 根因字段结构，与上方云端实拍相互对照。

![Cloud IAM 策略排查器定位 403 Forbidden 缺失权限导览](../docs/images/03l_iam_policy_troubleshooter_webui.png)

**看图导览与操作要点**：
- **填准报错三要素**：在 `IAM 和管理 → 策略排查器` 里依次输入实际报错的调用方 SA、目标完整资源路径（如 `//artifactregistry.googleapis.com/.../kube-forge`）以及报错里点名的精确权限名。
- **只读模拟零副作用**：点击「运行检查」不会修改任何权限，结果表会直接标出缺失的最小层级（仓库级 / SA 级 / 项目级），同时帮你确认有没有命中组织级 `Deny` 策略。
- **告别盲给 Editor**：哪里亮红就在哪一层补齐最小 Allow 角色，而不是扩大到项目级乱试。

---

> [!TIP] **本地 `kubeadm` ↔ 公有云 `GKE` 迁移速查（身份与凭据）**
> - 本地 `kubeadm` 通常依赖静态 `/etc/kubernetes/admin.conf`（内嵌长期管理员客户端证书，泄露即沦陷）；
> - GKE 使用 **GCP IAM × K8s RBAC 双层权限**：`kubectl` 通过 `gke-gcloud-auth-plugin` 实时换取短期令牌，Pod 访问云 API 用 **Workload Identity** 替代永久 `.json` 私钥（对应 AWS IRSA / 阿里云 RRSA）。

## 四、第二层实战：Kubernetes RBAC 零信任与 `deploy/rbac/` 逐行拆解

本仓库已在 [`deploy/rbac/`](../deploy/rbac/) 备好 3 份规范级 YAML：
1. [`01-serviceaccounts.yaml`](../deploy/rbac/01-serviceaccounts.yaml) —— 定义 3 个职责彻底隔离的 `ServiceAccount`
2. [`02-roles-and-bindings.yaml`](../deploy/rbac/02-roles-and-bindings.yaml) —— 定义对应的 `Role` / `RoleBinding` / `ClusterRole` / `ClusterRoleBinding`
3. [`03-workload-identity.yaml`](../deploy/rbac/03-workload-identity.yaml) —— GKE Workload Identity 联邦绑定示例

### 4.1 逐行精讲 `01-serviceaccounts.yaml`（为什么业务 Pod 必须禁挂 Token？）

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kubeforge-app-sa                       # 给业务 Pod（Nginx / Go / Redis）专用
  namespace: kubeforge
  labels:
    app.kubernetes.io/part-of: kube-forge-lab
# 安全重点！业务 Pod 根本不需要调用 K8s API，显式关闭自动挂载 Token，防止容器被黑后偷凭证！
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jenkins-deployer-sa                    # 仅用于 V1 阶段 Jenkins 直连发版
  namespace: kubeforge
automountServiceAccountToken: true
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: ops-readonly-sa                        # 值班 SRE 全集群只读巡检身份
  namespace: kubeforge
automountServiceAccountToken: true
```

> **如果不写 `automountServiceAccountToken: false` 会怎样？**
> Kubernetes 会默认往**每一个容器**的 `/var/run/secrets/kubernetes.io/serviceaccount/token` 里塞进一张 JWT 通行证！一旦你的业务出现远程代码执行漏洞（RCE），黑客第一步就是偷出这张通行证去横向扫描整个集群。
> **验证方式**（在 `[Pod 容器内调试终端]` 敲）：
> ```sh
> ls /var/run/secrets/kubernetes.io/serviceaccount
> # 预期：No such file or directory（没挂载才是加固成功！）
> ```

### 4.2 `Role` vs `ClusterRole`、`RoleBinding` vs `ClusterRoleBinding` 怎么选？

| 组合 | 生效范围 | 典型用例 |
| --- | --- | --- |
| `Role` + `RoleBinding` | **仅限单个 Namespace**（如 `kubeforge`） | `jenkins-deployer-sa` 只能发版自己的命名空间，碰不到 `argocd` |
| `ClusterRole` + `ClusterRoleBinding` | **全集群所有 Namespace + 集群级资源**（`nodes` / `namespaces`） | `ops-readonly-sa` 全局巡检、Prometheus 抓节点指标 |
| **`ClusterRole` + `RoleBinding`**（架构师神技！） | **复用 1 份通用模板，但仅授权进单个 Namespace** | 公司有 50 个业务团队时，只维护 1 份 `ClusterRole`，给各团队 `Namespace` 分别绑 `RoleBinding` 即可，杜绝复制粘贴 50 份 YAML！ |

![Kubernetes RBAC 四大核心对象关系全景图](../docs/images/03m_k8s_rbac_4objects_flow.png)

**看图导览与操作要点**：
- **按一条链读懂授权**：`ServiceAccount`（是谁）被 `RoleBinding`（连接器）绑定到 `Role`（规则集），最终由 `kube-apiserver` 按白名单放行指定 API 资源与动词。
- **牢记无 Deny 原则**：K8s RBAC 只有累加 Allow 没有显式 Deny，想排除 `secrets` 就必须显式列出允许的资源名，绝不能写 `resources: ["*"]`。
- **善用 `ClusterRole + RoleBinding`**：维护 1 份通用 `ClusterRole` 模板，通过各业务命名空间自己的 `RoleBinding` 复用，既防策略漂移又锁死隔离边界。

### 4.3 逐行精讲 `02-roles-and-bindings.yaml`

![RBAC 核心清单逐行解剖：deploy/rbac/02-roles-and-bindings.yaml](../docs/images/03f_role_vs_clusterrole_anatomy.png)

> **图解速读**：重点记住图中 4 个设计铁律——**①** `Role` 锁死在单个 `kubeforge` 命名空间；**②** `apiGroups: [""]` 代表核心组，故意排除 `secrets`/`delete`/`roles` 防泄密与提权；**③** `roleRef` 创建后**不可原地修改**（只能删了重建）；**④** `ClusterRole + RoleBinding` 组合是企业多团队权限复用的标准答案！

```yaml
apiVersion: rbac.authorization.k8s.io/v1       # RBAC 正式稳定 API 组
kind: Role                                     # 命名空间级角色（锁在 kubeforge 内）
metadata:
  name: jenkins-deployer-role
  namespace: kubeforge
rules:
  - apiGroups: [""]                            # 空字符串 "" 代表核心组 core/v1
    resources: ["pods", "services", "configmaps", "events", "endpoints"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
    # 故意不含 "delete"（防误删）和 "secrets"（防偷读 Redis 密码）！
  - apiGroups: ["apps"]                        # apps/v1 组（Deployment 住这里）
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["networking.k8s.io"]           # Ingress 所在 API 组
    resources: ["ingresses"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["discovery.k8s.io"]            # K8s 1.21+ EndpointSlice 所在组
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]            # 排查 Service 链路只读即可
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: jenkins-deployer-binding
  namespace: kubeforge
subjects:
  - kind: ServiceAccount                       # 授权对象（也可以是 User / Group）
    name: jenkins-deployer-sa
    namespace: kubeforge
roleRef:
  kind: Role                                   # [注意] 创建后不可原地修改 roleRef，要改只能删了重建！
  name: jenkins-deployer-role
  apiGroup: rbac.authorization.k8s.io
```

同时文件下半部分还定义了 **`ClusterRole: ops-readonly-clusterrole`**（加 `ClusterRoleBinding: ops-readonly-binding`），覆盖 `nodes / namespaces / pods / pods/log / services / events / endpointslices / deployments / statefulsets / daemonsets / ingresses / networkpolicies / gateways / httproutes / hpa / pdb / metrics.k8s.io`，但**明确把 `secrets` 排除在外**！

### 4.4 一键应用 RBAC 并用 `kubectl auth can-i --as` 做完整权限矩阵审计

**执行环境**：`[管理机 k8s-mgr 终端 B]`（需先启动 GKE 并拉取 `kubeconfig`）

```bash
cd ~/k8s-learn-gcp

# 1. 确保命名空间存在并下发 RBAC 清单
kubectl create namespace kubeforge --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deploy/rbac/01-serviceaccounts.yaml
kubectl apply -f deploy/rbac/02-roles-and-bindings.yaml

# 2. 查看创建出来的 RBAC 对象
kubectl -n kubeforge get sa,role,rolebinding
kubectl get clusterrole ops-readonly-clusterrole
kubectl get clusterrolebinding ops-readonly-binding

# 3. 模拟 jenkins-deployer-sa 验权矩阵（--as 是用户模拟，无需真造 Token！）
echo "--- jenkins-deployer-sa 权限审计 ---"
kubectl auth can-i create deployments -n kubeforge --as=system:serviceaccount:kubeforge:jenkins-deployer-sa
kubectl auth can-i get secrets -n kubeforge        --as=system:serviceaccount:kubeforge:jenkins-deployer-sa
kubectl auth can-i delete pods -n kubeforge        --as=system:serviceaccount:kubeforge:jenkins-deployer-sa
kubectl auth can-i create deployments -n argocd    --as=system:serviceaccount:kubeforge:jenkins-deployer-sa
kubectl auth can-i create roles -n kubeforge       --as=system:serviceaccount:kubeforge:jenkins-deployer-sa

# 4. 模拟 ops-readonly-sa 验权矩阵
echo "--- ops-readonly-sa 权限审计 ---"
kubectl auth can-i list pods --all-namespaces --as=system:serviceaccount:kubeforge:ops-readonly-sa
kubectl auth can-i get nodes                  --as=system:serviceaccount:kubeforge:ops-readonly-sa
kubectl auth can-i get secrets -n kubeforge   --as=system:serviceaccount:kubeforge:ops-readonly-sa
kubectl auth can-i delete deployments -n kubeforge --as=system:serviceaccount:kubeforge:ops-readonly-sa

# 5. 查看该 SA 在某命名空间的完整权限清单
kubectl auth can-i --list -n kubeforge --as=system:serviceaccount:kubeforge:jenkins-deployer-sa
```

#### 预期标准输出判读矩阵

| 测试主体 | 目标操作与命名空间 | 预期结果 | 安全意义 |
| --- | --- | --- | --- |
| `jenkins-deployer-sa` | `create deployments -n kubeforge` | **`yes`** | 能在自己命名空间正常发版 |
| `jenkins-deployer-sa` | `get secrets -n kubeforge` | **`no`** | 不能偷读数据库/Redis 密码 |
| `jenkins-deployer-sa` | `delete pods -n kubeforge` | **`no`** | 最小权限防误删 |
| `jenkins-deployer-sa` | `create deployments -n argocd` | **`no`** | 跨命名空间彻底隔离 |
| `jenkins-deployer-sa` | `create roles -n kubeforge` | **`no`** | **防提权**：不能给自己建高权限 Role |
| `ops-readonly-sa` | `list pods --all-namespaces` | **`yes`** | 值班 SRE 可全局巡检 |
| `ops-readonly-sa` | `get nodes` | **`yes`** | 可查看节点状态 |
| `ops-readonly-sa` | `get secrets -n kubeforge` | **`no`** | 只读巡检不等于明文看密码 |
| `ops-readonly-sa` | `delete deployments -n kubeforge` | **`no`** | 任何写操作全部拦截 |

![用 kubectl auth can-i --as=... 验权与模拟 403 越权拦截 4 步 SOP](../docs/images/03o_rbac_verify_step_guide.png)

**看图导览与操作要点**：
- **先测 `yes` 再测 `no`**：先验证 `jenkins-deployer-sa` 能正常 `create deployments -n kubeforge`（返回 `yes`），再逐项验证 `get secrets`、`delete pods`、跨命名空间 `-n argocd` 与 `create roles` 全都返回 `no`。
- **免造令牌也能审计**：`kubectl auth can-i --as=system:serviceaccount:<ns>:<sa>` 直接在服务端模拟目标身份做 Dry-Run 判权，配合 `--list` 还能打印完整能力清单。
- **真实令牌验完即删**：第 4 步签发 1 小时短期 JWT 写入权限 `600` 的 `/tmp/ci.kubeconfig` 亲眼看到 `Forbidden`，验证完立刻执行 `rm -f`。

### 4.5 进阶实操：用短期 JWT 生成受限 `kubeconfig` 亲眼看 `Forbidden`

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 1. 提取集群 API Server 地址与 CA 证书（不含你的个人管理员身份！）
SERVER=$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')
CA_DATA=$(kubectl config view --minify --raw -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')

# 2. K8s 1.24+ 推荐签发 1 小时有效的短期令牌（切勿打印或提交到 Git！）
TOKEN=$(kubectl -n kubeforge create token jenkins-deployer-sa --duration=1h)

# 3. 写入权限 600 的临时受限 kubeconfig
umask 077
cat <<EOF > /tmp/ci.kubeconfig
apiVersion: v1
kind: Config
clusters:
  - name: k8s-learn-gke
    cluster:
      server: ${SERVER}
      certificate-authority-data: ${CA_DATA}
users:
  - name: jenkins-deployer-sa
    user:
      token: ${TOKEN}
contexts:
  - name: ci-context
    context:
      cluster: k8s-learn-gke
      namespace: kubeforge
      user: jenkins-deployer-sa
current-context: ci-context
EOF

# 4. 真实敲命令验证：看 Pod 成功，偷看 Secret 与跨 ns 全部报 Forbidden！
kubectl --kubeconfig=/tmp/ci.kubeconfig get pods
kubectl --kubeconfig=/tmp/ci.kubeconfig get secrets || true
kubectl --kubeconfig=/tmp/ci.kubeconfig get pods -n argocd || true

# 5. 验证完立刻销毁临时凭据文件
rm -f /tmp/ci.kubeconfig
```

预期被拒输出（**亲眼看到 `Forbidden` 才叫最小权限真正生效！**）：

```text
Error from server (Forbidden): secrets is forbidden:
  User "system:serviceaccount:kubeforge:jenkins-deployer-sa" cannot list resource "secrets" in API group "" in the namespace "kubeforge"
```

> **衔接 V2 GitOps 的架构故事**：在 V2（第 08 册）里，我们干脆把 `jenkins-deployer-sa` 这张部署权限也彻底收回——Jenkins **连集群 API Server 地址都不用知道**，只负责推镜像并修改 Git 仓库里的 Tag，由集群内的 Argo CD 主动拉取收敛！

---

## 五、RBAC 实战落地：无缝接入 Kuboard v3 双身份可视化运维

> **跨册联动**：完整 Kuboard v3 部署、SSH `10088` 隧道建立、GKE `:443` 坑避雷与 8 张中文界面实操图，请同步打开 -> **[第 12 册：Kuboard 可视化面板部署、GKE 接入与图形化运维实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)**！

### 5.1 为什么要把 RBAC 概念带进 Kuboard？

很多新手部署可视化面板时，直接拿超级管理员证书塞进去给全组共用——新人排查个日志不小心点到「删除命名空间」，直接全站宕机！
本课程在 [`deploy/kuboard/kuboard-sa.yaml`](../deploy/kuboard/kuboard-sa.yaml) 中用**纯原生 K8s RBAC** 一口气声明了**两套身份**（顺便解决了「GKE 默认 `kubeconfig` 依赖 `gke-gcloud-auth-plugin` 而 Kuboard 容器里没有这个插件」的经典难题！）：

| Kuboard 身份 (`ServiceAccount`) | 绑定的内置 `ClusterRole` | 对应长效 Token Secret | 适用人群与权限边界 |
| --- | --- | --- | --- |
| **`kuboard-admin`** | `cluster-admin`（超级管理员） | `kubeforge` 外的独立 `kuboard/kuboard-admin-token` | **你自己学习与全功能排障**：可看/改/扩缩/进终端 |
| **`kuboard-viewer`** | `view`（内置全集群只读） | `kuboard/kuboard-viewer-token` | **新人 / 测试 / 面试官演示**：能看拓扑和日志，**删不了任何资源、看不了 Secret 明文！** |

![集群管理员 SA vs 只读 Viewer SA vs 命名空间 Dev/CI SA 权限边界对照表](../docs/images/03n_admin_vs_viewer_matrix.png)

**看图导览与操作要点**：
- **三档身份各司其职**：日常个人全功能排障才用 `kuboard-admin`（`cluster-admin`）；新人排查与面试演示一律切换 `kuboard-viewer` / `ops-readonly-sa`（排除 `secrets` 与所有写操作）。
- **CI 身份锁死单命名空间**：`jenkins-deployer-sa` 仅拥有 `kubeforge` 内的发布权限，不含 `delete`、`secrets` 与 `create roles`；切到 V2 GitOps（第 08 册）后连直连权都可以收回。
- **业务 Pod 默认禁挂令牌**：普通业务 Pod（`kubeforge-app-sa`）不调用 K8s API，一律设 `automountServiceAccountToken: false` 防止 RCE 后横向渗透。

### 5.2 关键知识点：K8s 1.24+ 必须显式创建 Token Secret

在 Kubernetes 1.24 之前，建一个 `ServiceAccount` 会自动附赠一个永不过期的 Secret Token；但 1.24+ 为了安全默认取消了自动生成。所以我们在 [`deploy/kuboard/kuboard-sa.yaml`](../deploy/kuboard/kuboard-sa.yaml) 里显式声明了 `type: kubernetes.io/service-account-token` 并用注解指明归属：

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: kuboard-viewer-token
  namespace: kuboard
  annotations:
    kubernetes.io/service-account.name: kuboard-viewer   # 控制面看见这行，就会自动签发并填入 JWT Token 与 ca.crt！
type: kubernetes.io/service-account-token
```

**执行环境**：`[管理机 k8s-mgr 终端 B]`（一行命令生成双身份 kubeconfig 并自动验权！）

```bash
# 运行仓库内置脚本（安全写入 /tmp，chmod 600，绝不提交进 Git！）
bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh

# 对比验证两个身份的真实 RBAC 边界
kubectl --kubeconfig=/tmp/kuboard-gke.kubeconfig auth can-i delete deployments -n kubeforge
kubectl --kubeconfig=/tmp/kuboard-gke-viewer.kubeconfig auth can-i get pods -n kubeforge
kubectl --kubeconfig=/tmp/kuboard-gke-viewer.kubeconfig auth can-i delete deployments -n kubeforge
kubectl --kubeconfig=/tmp/kuboard-gke-viewer.kubeconfig auth can-i get secrets -n kubeforge
```

#### 预期标准输出判读

- `kuboard-admin` `delete deployments` → **`yes`**
- `kuboard-viewer` `get pods` → **`yes`**
- `kuboard-viewer` `delete deployments` → **`no`**
- `kuboard-viewer` `get secrets` → **`no`**

### 5.3 手把手导航：在 Kuboard v3 中文界面里看懂 RBAC 与访问控制

**执行环境**：`[网页控制台点击路径]` → Chrome 打开 `http://127.0.0.1:10088`（需先按第 02 册第 5.2 节保持 SSH `-L 10088:127.0.0.1:10088` 隧道！）

![Kuboard v3 RBAC 访问控制与 kubeforge 视图标注图](../docs/images/03c_kuboard_rbac_view_annotated.png)

请按截图上的 **红框 ① → ② → ③** 逐项看懂界面含义：

1. **红框 ①（左侧菜单 `访问控制`）**：
   - 包含 **`第一阶段授权`**（管理哪些人/用户组能登录这个 Kuboard 面板，以及绑定外部 LDAP/GitHub）、**`第二阶段授权`**（决定某个用户组进了面板后，能操作哪个集群、哪个命名空间、拥有管理员还是只读权限！）以及 **`可访问时段`**（例如限制实习生只能在工作日 `09:00–18:00` 操作集群！）。
   - 下方还有 **`操作审计`**，记录谁在几点几分点击了重启或改了 YAML，满足团队协作留痕需求。
2. **红框 ②（右上角当前身份徽章：`K kuboard-admin`）**：
   - 清楚标明你当前浏览 `k8s-learn-gke` 会话底层所采用的 K8s `ServiceAccount` 身份！如果切换成 **`kuboard-viewer`** 身份导入的集群视图，界面上所有「删除」「编辑」「伸缩」操作都会被 K8s RBAC 直接拒绝（详见[第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)）。
3. **红框 ③（`kubeforge` 命名空间工作负载卡片）**：
   - 面包屑显示 `首页 > k8s-learn-gke [切换] > kubeforge [切换] > 命名空间首页`。授权通过后，你可以一眼看全整个命名空间的 5 张微服务卡片：
     - **`fault-bad-image`**：红虚线框 + 右下角红色 **`E`** 标记，`当前副本: 0 / 计划副本: 1`（这是我们故意注入的第 10 册故障 Pod，马上就能一眼揪出来！）；
     - **`kubeforge-frontend`**：`当前副本: 2 / 计划副本: 2`（蓝实线健康）；
     - **`kubeforge-go`**：`当前副本: 2 / 计划副本: 2`；
     - **`kubeforge-go-canary`**：`当前副本: 1 / 计划副本: 1`（第 07 册金丝雀版本）；
     - **`kubeforge-redis`**：`当前副本: 1 / 计划副本: 1`（右侧图标标明它是带磁盘的 StatefulSet）。
   - 右上角还贴心写着 **`隐藏了 6 个分层`**，避免画面拥挤。

---

## 六、进阶安全：GKE Workload Identity Federation（彻底消灭 `.json` 私钥！）


![Workload Identity 三步免密钥握手](../docs/images/03g_workload_identity_3step_handshake.png)

> **图解导读**：记住双向绑定公式——**K8s 侧 KSA 注解绑定 GSA + GCP 侧授予 `roles/iam.workloadIdentityUser`**，缺任意一边都会 `403`；运行时 Pod 挂载 1 小时自动续期的 OIDC JWT，彻底告别高危永久 `.json` 私钥！

如果未来你的 Go 微服务需要读写 **Cloud Storage (GCS)** 或 **Cloud SQL**，千万不要去 GCP 控制台导出一条永不过期的 `.json` 服务账号私钥塞进 Kubernetes Secret！一旦私钥被误提交到 GitHub 或被日志打印出来，就是灾难级泄密事故。

**GCP 最佳实践 = Workload Identity Federation for GKE**：在创建 GKE 时带上 **`--workload-pool=k8s-learn-shy.svc.id.goog`**（我们的 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 已经默认加上了！），让集群内的 KSA（`kubeforge-wi-sa`）直接向本机 Metadata Server 换取短期 GSA 令牌，**硬盘上零私钥文件！**

### 6.1 完整打通步骤

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 创建业务专用的目标 GCP 服务账号（GSA）
gcloud iam service-accounts create kubeforge-app-gsa `
  --project=k8s-learn-shy `
  --display-name="KubeForge Pod Runtime GSA"

# 2. 只授予业务真正需要的最小云权限（例如仅写入监控指标）
gcloud projects add-iam-policy-binding k8s-learn-shy `
  --member="serviceAccount:kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com" `
  --role="roles/monitoring.metricWriter"

# 3. 建立双向联邦信任（格式严格固定：serviceAccount:<PROJECT_ID>.svc.id.goog[<K8S_NS>/<KSA_NAME>]）
gcloud iam service-accounts add-iam-policy-binding `
  kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com `
  --project=k8s-learn-shy `
  --role="roles/iam.workloadIdentityUser" `
  --member="serviceAccount:k8s-learn-shy.svc.id.goog[kubeforge/kubeforge-wi-sa]"
```

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 4. 在 K8s 里创建带 iam.gke.io/gcp-service-account 注解的 KSA
#    文件 deploy/rbac/03-workload-identity.yaml 已预置好：
#      annotations:
#        iam.gke.io/gcp-service-account: kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com
kubectl apply -f ~/k8s-learn-gcp/deploy/rbac/03-workload-identity.yaml
kubectl -n kubeforge describe sa kubeforge-wi-sa
```

> **提示**：注意 `--workload-pool` 必须等于 **`k8s-learn-shy.svc.id.goog`**（中间用点 `.` 连接），而 `--member` 中括号里的 **`[kubeforge/kubeforge-wi-sa]`** 必须严格对应「`命名空间/KSA名`」，差一个字母 Pod 换 Token 都会失败！

![【云端实拍标注】Workload Identity GSA 权限页（零 JSON 密钥）](../docs/images/03k_real_wi_sa_permissions.png)

**实拍核验与点击要点**：
- **① 切换「详情 / 权限 / 密钥 / 指标」页签**：在 `KubeForge Workload Identity Demo GSA`（`kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com`）页面核验「密钥」保持 **`0`** 把 JSON 私钥。
- **② 仅允许联邦主体模拟扮演**：底部「有权访问此服务账号的主体」栏仅放行 `kubeforge/kubeforge-wi-sa` 经 `roles/iam.workloadIdentityUser` 模拟扮演，无任何长期凭据落地。
- **③ 实测元数据 OIDC 换票通过（`evidence/32-wi-and-canary-live.txt`）**：`2026-12-23T09:57:35Z` 在 GKE 集群 `kubeforge` 命名空间拉起临时 `wi-check` Pod，成功通过 OIDC 元数据交换拿到 `kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com` 身份并随即清理 Pod。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 KSA 与 GSA 双向绑定注解及权限字段结构，与上方云端实拍相互对照。

![Workload Identity 绑定 KSA <-> GSA 权限页与注解配置导览](../docs/images/03k_workload_identity_binding_webui.png)

**看图导览与操作要点**：
- **GCP 侧查主账号格式**：打开 `服务账号 → kubeforge-app-gsa → 权限`，确认绑定的成员严格写成 `k8s-learn-shy.svc.id.goog[kubeforge/kubeforge-wi-sa]` 并拥有 **`roles/iam.workloadIdentityUser`**。
- **K8s 侧核对注解拼写**：确认 `deploy/rbac/03-workload-identity.yaml` 里 `iam.gke.io/gcp-service-account` 精确指向目标 GSA 邮箱，双向绑定少配任意一边都会返回 `403`。
- **保持零私钥状态**：确认 GSA 的「密钥」页签始终为 `0` 把 `.json` 私钥文件，Pod 通过本机 Metadata Server 自动换取短期令牌。

---

## 七、GUI ↔ CLI 双视角对照表

| 你想做的事 | `[GCP / Kuboard 网页路径]` | 终端等价命令 |
| --- | --- | --- |
| 给项目账号授 IAM 角色 | `IAM 和管理 → IAM → + 授予访问权限` | `gcloud projects add-iam-policy-binding k8s-learn-shy ...` |
| 给单个 SA 授 `actAs` | `服务账号 → 勾选 SA → 管理访问权限` | `gcloud iam service-accounts add-iam-policy-binding <目标SA> --role="roles/iam.serviceAccountUser" ...` |
| 查看 GKE 节点挂载的 SA | `GKE → 集群 → 节点 → 节点池详情` | `gcloud container node-pools describe default-pool --format="value(config.serviceAccount)"` |
| 查看面板登录者权限边界 | Kuboard → 右上角身份徽章 / `访问控制` | `kubectl auth can-i --list -n kubeforge --as=system:serviceaccount:...` |
| 生成 Kuboard 双身份配置 | `集群导入 → KubeConfig / Token` | `bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh` |

---

## 八、新手急救箱 & 一键撤销回滚命令

### 8.1 常见权限报错速查表

| 报错关键词 | 真正属于哪一层？ | 根因与修复命令 |
| --- | --- | --- |
| `ImagePullBackOff` + **`403 Forbidden`** | **GCP IAM 层** | 节点 SA `<PROJECT_NUMBER>-compute@...` 缺 `roles/artifactregistry.reader` → 执行第 3.1 节授权命令 |
| `ImagePullBackOff` + **`code = NotFound`** | 镜像地址/Tag | 不是权限问题！检查 YAML 里的镜像名和 Tag（如 `evidence/08-fault-imagepull.txt`） |
| `up_gke.sh` 报 **`400`** + **`iam.serviceAccounts.actAs`** | **GCP IAM 层** | `k8s-mgr-sa` 在目标节点 SA 上缺 `roles/iam.serviceAccountUser` → 执行第 3.2 节 **SA 级**绑定 |
| `ORG_MUST_INVITE_EXTERNAL_OWNERS` | **GCP 组织策略** | 不能直授外部 Gmail `roles/owner` → 改授 `editor + projectIamAdmin + container.admin + compute.admin + artifactregistry.admin` |
| `Error from server (Forbidden): ... cannot list resource "secrets"` | **K8s RBAC 层** | `Role` / `ClusterRole` 故意没给 `secrets` 权限——对只读和 CI 账号这是**正确防御**；确需查看请切回管理员身份 |
| `gke-gcloud-auth-plugin` 缺失导致 Kuboard 连不上 GKE | 面板认证机制 | 不要粘贴 `~/.kube/config`！用第 5 节的 `gen_kuboard_kubeconfig.sh` 生成静态 SA Token（详见[第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)） |

![新手高频四大权限报错速查排障卡片](../docs/images/03q_dual_auth_403_vs_400_flow.png)

**看图导览与操作要点**：
- **先按状态码分流**：`401 Unauthorized` 查令牌过期与插件；`403` 再分是 GCP IAM（拉镜像 `failed to authorize`）还是 K8s RBAC（`cannot list "secrets"`）；`400` 查 `actAs` 与 Workload Identity 联邦格式。
- **避免混淆 `403` 与 `NotFound`**：拉镜像时若报错为 `code = NotFound`，属于镜像地址或 Tag 拼写错误，不要去乱改 IAM 角色。
- **最小范围修复**：无论是 `roles/artifactregistry.reader` 还是 `roles/iam.serviceAccountUser`，修复时都坚持绑定在单仓库或单个目标 SA 上。

#### 越权追溯导览：Cloud Logging 查询 K8s Audit Log

![Cloud Logging 查询 K8s Audit Log 定位越权操作界面导览](../docs/images/03p_audit_logs_explorer_webui.png)

**看图导览与操作要点**：
- **用错误码 `7` 定位越权**：在 `Logging → 日志浏览器` 输入 `resource.type="k8s_cluster" AND protoPayload.status.code=7`，快速筛出全部 `PERMISSION_DENIED`（HTTP `403`）调用。
- **读取三项溯源证据**：展开异常时间柱的 JSON 日志，核对 `authenticationInfo.principalEmail`（是谁）、`authorizationInfo.granted: false`（被拦截结果）及来源 IP / 操作动词。
- **先止血再溯源**：一旦怀疑 `kuboard-viewer` 等令牌泄露，先执行 `kubectl -n kuboard delete secret kuboard-viewer-token` 秒级吊销，再回到日志浏览器拉取泄露时间窗内的完整操作记录。

### 8.2 一键撤销 / 回滚命令

**执行环境**：`[本机 Windows PowerShell]`（撤销 GCP IAM 绑定）

```powershell
# 1. 撤销错误授予的 SA 级或项目级角色（把 add 改成 remove 即可！）
# [注意] 注意：撤销后 k8s-mgr-sa 将无法再运行 up_gke.sh 创建 GKE 节点，仅作练习回滚演示！
$PROJECT  = "k8s-learn-shy"
$PROJ_NUM = gcloud projects describe $PROJECT --format="value(projectNumber)"
$NODE_SA  = "${PROJ_NUM}-compute@developer.gserviceaccount.com"
gcloud iam service-accounts remove-iam-policy-binding $NODE_SA `
  --project=$PROJECT `
  --member="serviceAccount:k8s-mgr-sa@$PROJECT.iam.gserviceaccount.com" `
  --role="roles/iam.serviceAccountUser"

# 2. 如果你演示建了 kubeforge-app-gsa 不想要了，可安全删除
# gcloud iam service-accounts delete kubeforge-app-gsa@k8s-learn-shy.iam.gserviceaccount.com --project=k8s-learn-shy --quiet
```

**执行环境**：`[管理机 k8s-mgr 终端 B]`（撤销 K8s RBAC 与临时凭证）

```bash
# 1. 删除本册演示下发的 RBAC 资源（注意不要在业务运行中误删 kubeforge-app-sa）
kubectl delete -f ~/k8s-learn-gcp/deploy/rbac/03-workload-identity.yaml --ignore-not-found
kubectl delete -f ~/k8s-learn-gcp/deploy/rbac/02-roles-and-bindings.yaml --ignore-not-found

# 2. 吊销 Kuboard 的只读 Token（若不再需要给访客演示，删掉 Secret 即刻失效！）
# kubectl -n kuboard delete secret kuboard-viewer-token --ignore-not-found

# 3. 清理 /tmp 下的临时明文 kubeconfig 文件（用完即删好习惯！）
rm -f /tmp/ci.kubeconfig /tmp/kuboard-gke.kubeconfig /tmp/kuboard-gke-viewer.kubeconfig
```

---

## 本章高频面试真题与深挖追问

### Q1. 请用 3 句话讲清 GCP IAM 与 Kubernetes RBAC 的本质区别，以及一次操作要过几道门？

GCP IAM 是**云基础设施层**的“大楼门禁卡”，由 Google Cloud API 网关校验，控制谁能创建虚拟机、GKE 集群、拉取 Artifact Registry 镜像（主体是 Google 账号或 GSA）；Kubernetes RBAC 是**集群对象层**的“楼层办公室钥匙”，由 `kube-apiserver` 校验，控制谁能读写 Pod、Deployment、Secret（主体是 User、Group 或 KSA）。两者独立不互通：节点想从 AR 拉镜像先过 IAM；用户想在集群里重启 Deployment 必须先过云端身份认证再过 RBAC。

> **面试官连环追问**：如果我已经是 GCP 项目的 `Owner`，是不是就能自动在 K8s 集群里做任何事？如果是生产集群该怎么收紧？
> 答：在默认未开启精细控制时，GKE IAM 会把项目 Owner/Editor 映射成偏大的集群权限，这正是安全隐患所在！生产上会开启 **GKE IAM RBAC 最小化（如仅给 `container.clusterViewer`）+ 纯 K8s RBAC 组授权**，普通研发只有 `view` 权限且不含 `secrets`，变更一律走 GitOps PR 审批。

### Q2. 复盘一次真实的云上权限事故：节点拉镜像报 `403 Forbidden` 和 `NotFound` 怎么一秒区分？

拉取同项目 Artifact Registry 镜像时，若 `describe pod` 看到 **`403 Forbidden` / `failed to authorize`**，说明是 **GCP IAM 层问题**——GKE 节点池挂载的 `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com` 缺少 `roles/artifactregistry.reader`（安全收紧的组织不再默认给它挂 `Editor`）。而若看到 **`code = NotFound` / `not found`**（如 `evidence/08-fault-imagepull.txt`），则是镜像地址或 Tag 拼写错误，根本不是权限问题。

> **面试官连环追问**：给节点 SA 修复拉镜像权限时，为什么生产更推荐「仓库级授权」而不是「项目级授权」？
> 答：项目级绑定 `roles/artifactregistry.reader` 会允许该节点拉取本项目下**所有**私有仓库的镜像；改成 `gcloud artifacts repositories add-iam-policy-binding kube-forge --role="roles/artifactregistry.reader"` 仓库级授权后，即使节点被入侵，也只能读 `kube-forge` 这一座仓库，爆炸半径大幅收敛。

### Q3. 为什么 `k8s-mgr-sa` 明明有了 `roles/container.admin`，跑 `up_gke.sh` 建集群还是报 `400` 缺 `iam.serviceAccounts.actAs`？

因为 GKE 创建新节点时默认会把 `<PROJECT_NUMBER>-compute@...` 这张身份证挂载给新 VM。Google 的防间接提权机制（类似 AWS 的 **`iam:PassRole`**）要求调用者必须拥有目标 SA 上的 **`iam.serviceAccounts.actAs`** 权限（即 `roles/iam.serviceAccountUser`），防止低权限账号通过新建机器绑定高权限 SA 来完成提权。

> **面试官连环追问**：修复 `actAs` 报错时，为什么强烈反对直接跑 `gcloud projects add-iam-policy-binding --role="roles/iam.serviceAccountUser"`？
> 答：项目级授予 `serviceAccountUser` 意味着 `k8s-mgr-sa` 可以扮演项目里的**任意**服务账号（包括未来权限更高的财务/数据库 SA），完全丧失隔离意义！正确做法是在目标节点 SA 上做**资源级（SA 级）绑定**：`gcloud iam service-accounts add-iam-policy-binding $NODE_SA --member="serviceAccount:$MGR_SA" --role="roles/iam.serviceAccountUser"`。

### Q4. 为什么业务 Pod 必须显式设置 `automountServiceAccountToken: false`？

Kubernetes 默认会向每个容器的 `/var/run/secrets/kubernetes.io/serviceaccount/token` 挂载一张 JWT 令牌。普通业务微服务（Nginx / Go API / Redis）根本不需要调用 `kube-apiserver`，一旦发生 RCE 漏洞，黑客就能直接偷走这张令牌横向探测集群资源。关闭自动挂载后该目录为空，直接掐断容器内调用 K8s API 的横向路径。

> **面试官连环追问**：如果某业务 Pod 确实需要通过 K8s API 读取 ConfigMap 或做自定义健康检查（如第 16 册 Operator），那应该怎么安全授权？
> 答：专门为该工作负载建独立 KSA（如 `kubeforge-operator-sa`）并设为 `automountServiceAccountToken: true`，同时配合精确的最小 `Role`/`ClusterRole`（仅放行目标资源和动词，排除 `secrets`），并利用 K8s 1.22+ 的 **Projected ServiceAccount Token（带过期时间与 Audience 绑定）**替代永不过期的旧版静态 Secret。

### Q5. `Role`、`ClusterRole`、`RoleBinding`、`ClusterRoleBinding` 四者组合中最推荐的多团队复用技巧是什么？

**`ClusterRole` + `RoleBinding`**！因为 `ClusterRole` 只是一份不含命名空间的通用权限模板（例如“只读开发权限”），在 50 个业务团队的集群里，平台只需维护 **1 份** `ClusterRole`，然后分别在各团队 Namespace 创建指向它的 `RoleBinding`，权限就会自动被限制在各自命名空间内，既避免复制粘贴 50 份 `Role` YAML 导致策略漂移，又保证了严格的租户隔离。

> **面试官连环追问**：为什么 Kubernetes RBAC 没有 `Deny`（拒绝）规则？如果想“允许访问某命名空间全部资源但禁止读 `Secret`”，该怎么写？
> 答：K8s RBAC 设计为纯粹的**白名单累加模型（Additive Allow-Only）**，没有任何显式 Deny 规则，避免多条 Binding 冲突时难以审计。因此想要排除 `secrets`，绝不能写 `resources: ["*"]`——必须显式枚举所有允许的资源名（如 `pods`, `services`, `configmaps`, `deployments` 等），故意把 `secrets` 和 `delete` 排除在外即可。

### Q6. Workload Identity Federation for GKE 是怎么做到「零 `.json` 私钥」访问云 API 的？

开启 `--workload-pool=k8s-learn-shy.svc.id.goog` 后，先在 GCP 给业务 GSA（`kubeforge-app-gsa`）授予目标最小 IAM 权限，再把 `roles/iam.workloadIdentityUser` 绑定给固定格式成员 `serviceAccount:<PROJECT_ID>.svc.id.goog[<NS>/<KSA>]`，最后在 K8s 的 KSA 上加注解 `iam.gke.io/gcp-service-account: <GSA>`。Pod 运行时直接向本机 GKE Metadata Server 换取自动轮换的短期 OAuth Token，磁盘、ConfigMap、Secret 和 Git 仓库中均无任何长期 `.json` 私钥。

> **面试官连环追问**：同样是“无私钥访问云服务”，GCP 的 Workload Identity 在阿里云 ACK 和 AWS EKS 上分别叫什么？
> 答：阿里云 ACK 上叫 **RRSA（RAM Roles for Service Accounts）**；AWS EKS 上叫 **IRSA（IAM Roles for Service Accounts）** 或更新的 **EKS Pod Identity**。底层核心思想完全一致：用 K8s OIDC 身份联邦换取云厂商短期 STS/OAuth 令牌，彻底消灭静态 AccessKey。

### Q7. K8s 1.24+ 以后创建 `ServiceAccount` 为什么不再自动生成长效 Token Secret？Kuboard 双身份怎么解决的？

K8s 1.24 出于安全加固移除了 `LegacyServiceAccountTokenNoAutoGeneration` 默认自动签发永不过期 Secret 的行为，推荐平时用 `kubectl create token <sa> --duration=1h` 签发短期 JWT（例如第 4.5 节验证 `ci.kubeconfig`）。而对于 Kuboard 这类需要接入远端集群的长期运维面板（且容器内无 `gke-gcloud-auth-plugin`），我们在独立 `kuboard` 命名空间里显式创建 `type: kubernetes.io/service-account-token` 的 Secret 并加上注解 `kubernetes.io/service-account.name`，拆分为管理员 **`kuboard-admin`** 与只读 **`kuboard-viewer`**（`view` ClusterRole，禁读 Secret/禁删资源），不用了直接 `delete secret` 即可秒级吊销。

> **面试官连环追问**：如果怀疑 `kuboard-viewer` 的长效 `kubeconfig` 被实习生不小心发到了群里，最快的止血和审计动作是什么？
> 答：第一秒立刻执行 `kubectl -n kuboard delete secret kuboard-viewer-token`，该 JWT 会立即从集群失效（apiserver 校验时找不到对应 Secret）；第二步查 **GKE Audit Log / `kube-apiserver` 审计日志**，按 `user.username=system:serviceaccount:kuboard:kuboard-viewer` 检索泄露时间窗内的所有 API 调用记录，确认无异常后再按需重建新 Secret。

---

## 九、本册自检清单

- [ ] 能用 3 句话向面试官讲清 **GCP IAM（大楼门禁卡）** 与 **Kubernetes RBAC（办公室钥匙）** 的本质区别。
- [ ] 能完整复盘 **真实踩坑 #1（拉镜像 `403`）** 和 **真实踩坑 #1b（`up_gke.sh` 报 `400` 缺 `roles/iam.serviceAccountUser`）**，并解释为什么后者必须做 **SA 级绑定** 而非项目级绑定。
- [ ] 知道为什么业务 Pod 要设 **`automountServiceAccountToken: false`**，并会在容器内验证文件不存在。
- [ ] 会用 **`kubectl auth can-i <verb> <resource> -n <ns> --as=system:serviceaccount:<ns>:<sa>`** 快速验权。
- [ ] 理解 **`kuboard-admin` vs `kuboard-viewer`** 双身份 Token（K8s 1.24+ 显式 Secret）的设计原理，并知道配套实操在[第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)。
- [ ] 能解释 **`ClusterRole + RoleBinding`** 的多团队复用技巧，以及 **Workload Identity（`--workload-pool=k8s-learn-shy.svc.id.goog`）** 为什么彻底替代了 JSON 私钥文件。

---

> **导航**：← 上一册：[第 02 册：VPC 网络规划、子网 CIDR 与防火墙实战](./02-VPC网络规划_子网CIDR与防火墙实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 04 册：管理机 `k8s-mgr` 搭建与 Artifact Registry 镜像工程](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) →
>
> **KubeForge 全链路位置**：**第 3 站（双层权限安保）** · 上一站：[02 VPC 网络](./02-VPC网络规划_子网CIDR与防火墙实战.md) → 本站产出：最小权限 GSA、Workload Identity 与 K8s RBAC 矩阵 → 下一站：[04 管理机与镜像仓库](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md)
