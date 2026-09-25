# 第 17 册：企业级镜像仓库与多集群治理——Harbor 私有仓与 Rancher 管理平台实战

> **导航**：← 上一册：[第 16 册：Kubernetes 扩展机制——Operator 架构原理与自定义控制器实战](./16-Kubernetes扩展机制_Operator架构原理与自定义控制器实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 18 册：云原生 CI/CD 流水线引擎——Tekton 架构与声明式持续集成实战](./18-云原生CICD流水线引擎_Tekton架构与声明式持续集成实战.md) →
>
> **KubeForge 全链路位置**：**第 17 站（V4 企业级全栈进阶 · 供应链安全与多集群治理）** → 关联前置：[第 04 册：Artifact Registry 镜像工程](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) · [第 12 册：Kuboard v3 可视化运维](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) → 本站产出：Harbor 企业镜像仓（Trivy 扫描 + `kubeforge` 项目）+ Rancher 多集群控制平面（`rancher-latest` 在 GKE `1.36` 上实际部署 **`v2.13+/v2.16+`**，清单兼容 `v2.9+` 通用架构）
>
> **云端推荐环境**：**`standard`（`2 × e2-standard-2 Spot`，4 vCPU / 16 GiB RAM，`UBUNTU_CONTAINERD`，`Ubuntu 24.04.5 LTS` / 内核 `6.8.0-1066-gke`）**（*注：早期初版验证曾用 `fullstack` `2 × n2-standard-4` 8C/32G 环境；Harbor 实占 `~1.8 GiB`、Rancher+cert-manager 实占 `~1.8 GiB`，合计 `~3.6 GiB`，`standard` 可按需单开或双开！*）
> **对应真实仓库资产**：[`labs/04-harbor-rancher/harbor-values.yaml`](../labs/04-harbor-rancher/harbor-values.yaml) · [`labs/04-harbor-rancher/rancher-values.yaml`](../labs/04-harbor-rancher/rancher-values.yaml) · [`labs/04-harbor-rancher/harbor-persistent-values.yaml`](../labs/04-harbor-rancher/harbor-persistent-values.yaml) · [`labs/04-harbor-rancher/harbor-rancher-ingress-tls.yaml`](../labs/04-harbor-rancher/harbor-rancher-ingress-tls.yaml) · [`evidence/25-harbor-rancher.txt`](../evidence/25-harbor-rancher.txt)
> **预计学习时长**：100–130 分钟 · **本册包含**：**24 张高清图解、实拍标注与字段结构拆解图**（含真实 Harbor / Rancher Community `v2.16` UI 红框图 + Harbor 8 组件架构 + Robot 鉴权门禁 + Rancher 多集群隧道 + Pods 证据标注 + 面板定位矩阵 + 字段拆解与选型 SOP 图）+ Harbor vs Artifact Registry 选型表 + **Rancher vs 第 12 册 Kuboard v3 深度对照表** + `harbor-jobservice` 实测冷启动踩坑分析 + 清理 SOP 与 6 道高频面试真题与追问。
>
> ### 本章最低配置与断档恢复卡
>
> | 项目 | 本章推荐 | 说明 |
> | --- | --- | --- |
> | **最低集群档位** | **`standard`（`2×e2-standard-2 Spot`，4C/16G，`UBUNTU_CONTAINERD`）** | Harbor（`~1.8 GiB`）+ Rancher/cert-manager（`~1.8 GiB`）合计约 **`~3.6 GiB`**；若叠加了前面实验导致内存吃紧，先 `lab_profile.sh down middleware/storage` 释放即可。 |
> | **断档一键恢复** | `bash scripts/resume_lab.sh --chapter 17` | 自动启动 `k8s-mgr` 并唤醒/创建 `standard` 集群（约 `$0.04/h`）。 |
> | **独立启停命令** | `bash scripts/lab_profile.sh up harbor` / `up rancher` | 按需分步验证，互不干扰。 |
>
> > **安全与版本兼容声明**：① 本册所有配置文件与命令示例中的口令（如 `harborAdminPassword`、`bootstrapPassword`）均为 **「仅实验占位值，生产必改」**，生产环境请通过 `--set`、ExternalSecrets 或 GCP Secret Manager 动态注入强口令。② **Rancher 版本兼容性说明**：使用 `rancher-latest` Chart 在 **GKE `1.36`** 上默认部署 **`v2.13+ / v2.16+`**（与本册实拍图 `17m`/`17n` 显示的 `v2.16` 一致）；旧版 **`Rancher v2.9` 官方认证仅支持 K8s `1.27–1.31`**，切勿在 GKE `1.36` 生产环境强行锁死 `v2.9`！

### 本章清单、脚本与上游版本速查表

| 类别 | 名称 / 仓库路径 | 固定版本 / 作用 | 官方链接 / 仓库跳转 |
| --- | --- | --- | --- |
| **实验 Helm Values** | `harbor-values.yaml` | 轻量 `ClusterIP` + Trivy（关 Notary/ChartMuseum） | [labs/04-harbor-rancher/harbor-values.yaml](../labs/04-harbor-rancher/harbor-values.yaml) |
| **实验 Helm Values** | `rancher-values.yaml` | 单副本 + 外部 TLS + `1Gi–3Gi` 规格 | [labs/04-harbor-rancher/rancher-values.yaml](../labs/04-harbor-rancher/rancher-values.yaml) |
| **生产持久化 / TLS** | `harbor-persistent-values.yaml` | Harbor 持久化存储（PVC / 对象存储）参考 | [labs/04-harbor-rancher/harbor-persistent-values.yaml](../labs/04-harbor-rancher/harbor-persistent-values.yaml) |
| **生产持久化 / TLS** | `harbor-rancher-ingress-tls.yaml` | `cert-manager` 自动签发 TLS 与 Ingress 参考 | [labs/04-harbor-rancher/harbor-rancher-ingress-tls.yaml](../labs/04-harbor-rancher/harbor-rancher-ingress-tls.yaml) |
| **脚本与证据** | `lab_profile.sh` / `evidence/25` | `up/down harbor`、`up/down rancher` 与实测回显 | [scripts/lab_profile.sh](../scripts/lab_profile.sh) · [evidence/25-harbor-rancher.txt](../evidence/25-harbor-rancher.txt) |
| **上游 Helm Chart** | `harbor/harbor` | Harbor v2.x（内置 Trivy 扫描器） | [Harbor Helm & Releases](https://github.com/goharbor/harbor/releases) · [helm.goharbor.io](https://helm.goharbor.io) |
| **上游 Helm Chart** | `jetstack/cert-manager` | 前置 Webhook TLS 证书自动签发与 CA 注入 | [cert-manager Releases](https://github.com/cert-manager/cert-manager/releases) · [charts.jetstack.io](https://charts.jetstack.io) |
| **上游 Helm Chart** | `rancher-latest/rancher` | GKE `1.36` 推荐 **`v2.13+/v2.16+`**（`v2.9` 仅支持 K8s `1.27–1.31`） | [Rancher Releases](https://github.com/rancher/rancher/releases) · [releases.rancher.com](https://releases.rancher.com/server-charts/latest) |

---

## 一、零基础大白话导读：为什么企业还需要 Harbor 和 Rancher？

### 1.1 生活类比：「云端快递中转仓」vs「自有金库安检仓」与「单店监控屏」vs「连锁集团总部」

我们在第 04 册已经用过 GCP 官方托管的 **Artifact Registry**，在第 12 册已经用过超级好用的中文可视化面板 **Kuboard v3**。新手最常问：“**都有好用的了，为什么大厂面试还天天问 Harbor 和 Rancher？**”

用两个生活场景一秒秒懂：

1. **Artifact Registry vs Harbor = 外包顺丰云仓 vs 自建带安检门的私有金库**
   - 如果你的全部业务只跑在 GCP 上，Artifact Registry 省心、免运维、原生 IAM 集成；
   - 一旦公司是 **混合云 / 私有化机房 / 政企内网离线环境 / AWS+GCP+本地 k3s 多云并行**，你不能依赖公有云托管仓！**Harbor**（CNCF 毕业项目）就是企业自建的“带安检门金库”：支持 **项目租户隔离、Robot 机器人账号、Trivy 自动漏洞扫描与阻断策略、P2P 镜像预热分发、跨机房主从复制、Webhook 事件通知与全量审计日志**。
2. **Kuboard v3 vs Rancher v2.9 = 单门店店长监控屏 vs 连锁集团总部运营中台**
   - **Kuboard v3**（第 12 册）：极轻（~376 MiB 内存）、全中文、零学习成本，非常适合**开发/SRE 单人或小团队盯 1～3 个集群日常排障**；
   - **Rancher v2.9**：定位是**企业级多集群治理平台**——统一纳管 GKE / EKS / AKS / 自建 kubeadm / 边缘 k3s 数十上百个集群，内置 **SSO 企业单点登录（AD/LDAP/OIDC/Keycloak）**、**Project（多命名空间联邦项目）RBAC**、**Fleet 多集群 GitOps**、**CIS 安全合规基线扫描**与集群生命周期编排。

---

## 二、Harbor 企业级架构深度拆解

### 2.1 Harbor 七大核心组件 + Nginx 反向代理全景图

很多同学第一次部署 Harbor 会被瞬间弹出的 **8 个 Pod** 吓一跳（对照 [`evidence/25-harbor-rancher.txt`](../evidence/25-harbor-rancher.txt)）。其实分工极其清晰：

```mermaid
flowchart TB
    CLIENT["Docker / containerd / 浏览器"] --> NGINX["harbor-nginx<br/>(统一入口路由 :80 / :443)"]
    NGINX -- "/ (静态前端 UI)" --> PORTAL["harbor-portal<br/>(Web 管理界面)"]
    NGINX -- "/api/v2.0/*" --> CORE["harbor-core<br/>(控制大脑: 项目/RBAC/审计/策略/Token 签发)"]
    NGINX -- "/v2/*" --> REG["harbor-registry<br/>(OCI 镜像 Blob/Manifest 存储 · 2 容器: registry + registryctl)"]
    CORE --> DB[("harbor-database-0<br/>PostgreSQL (元数据/用户/策略/审计)")]
    CORE --> REDIS[("harbor-redis-0<br/>Redis (会话缓存/异步任务队列)")]
    CORE -- "下发异步扫描/复制/GC任务" --> JOB["harbor-jobservice<br/>(异步任务执行器)"]
    JOB --> REDIS
    JOB -- "调用 CVE 扫描" --> TRIVY["harbor-trivy-0<br/>(漏洞扫描引擎 + CVE 规则库)"]
    TRIVY -- "拉取镜像层分析" --> REG
    REG -- "鉴权校验 Bearer Token" --> CORE
```

| 组件 Pod | 角色定位（大白话） | 依赖顺序 / 常见状态 | 对应 `evidence/25` 服务端口 |
| --- | --- | --- | --- |
| **`harbor-nginx`** | **大楼前台总机**：把 UI 请求转给 Portal，API 转给 Core，`/v2` 拉推转给 Registry | 极快 `Running` | `harbor` `80/TCP` |
| **`harbor-portal`** | **纯前端 Web 网页**：你看到的中文 Harbor 界面 | 极快 `Running` | `harbor-portal` `80/TCP` |
| **`harbor-core`** | **控制中枢大脑**：校验权限、管理项目、签发 Registry JWT、记录审计日志 | 依赖 DB + Redis | `harbor-core` `80/TCP` |
| **`harbor-registry`** | **真正装镜像的货仓**：Pod 内含 `2/2` 容器（`registry` + `registryctl` 运维接口） | 依赖存储后端（PVC 或对象存储） | `harbor-registry` `5000/TCP, 8080/TCP` |
| **`harbor-database-0`** | **账本数据库（PostgreSQL StatefulSet）**：存项目、成员、标签、扫描报告、审计 | 建议生产外置云托管 RDS | `harbor-database` `5432/TCP` |
| **`harbor-redis-0`** | **高速备忘录（Redis StatefulSet）**：缓存 Session、充当 `jobservice` 队列 | 建议生产外置高可用 Redis | `harbor-redis` `6379/TCP` |
| **`harbor-jobservice`** | **后台勤杂工**：异步跑镜像扫描、跨仓复制、垃圾回收（GC）、Webhook 重试 | **强依赖 Core + Redis 就绪！冷启动偶发瞬态重启** | `harbor-jobservice` `80/TCP` |
| **`harbor-trivy-0`** | **安检 X 光机**：扫描 OS 包（Alpine/Ubuntu/Debian）与语言依赖的 CVE 漏洞 | 首次启动会同步漏洞库 | `harbor-trivy` `8080/TCP` |

![Harbor 八组件企业级架构与端口映射全景](../docs/images/17c_harbor_core_trivy_architecture.png)

> **红框 ①②③ 导读**：① **前台总机 `harbor-nginx`**：按路径把 UI、API 和 `/v2/*` 镜像推拉分流给三路后端；② **控制大脑 `harbor-core`**：负责 RBAC、审计与签发 JWT Token；③ **货仓 `harbor-registry (2/2)`**：内含 `registry + registryctl`，关闭旧版 `notary` 与 `chartmuseum` 省约 `1 GiB` 内存；④ **`harbor-trivy-0`**：与 `jobservice` / Redis 异步联动扫 CVE。

### 2.2 Harbor vs GCP Artifact Registry 选型对照表（面试高频！）

| 选型维度 | **Harbor（自建 CNCF 毕业项目）** | **GCP Artifact Registry（云托管）** |
| --- | --- | --- |
| **部署与运维成本** | 高（需自管 8 个组件 + PostgreSQL + Redis + 备份 + 升级） | **极低**（Serverless 全托管，零集群资源占用） |
| **计费模式** | 免费开源，付底层算力（GKE 节点 + 持久盘/对象存储） | 按存储 GB/月 + 跨区出网流量计费 |
| **适用云环境** | **私有云 / 离线内网 / 混合多云统一仓** | 深度绑定 GCP（GKE 节点零密钥直拉） |
| **权限模型** | 自带 UI 用户/项目/角色/**Robot 机器人账号** | 原生复用 GCP IAM / Workload Identity |
| **漏洞扫描** | **内置 Trivy**（免费开源，支持配置**阻断高危镜像拉取**策略） | GCP Container Analysis（按扫描镜像数收费） |
| **跨地域复制与 P2P** | **原生支持跨 Harbor/DockerHub/ACR 复制 + Dragonfly P2P 预热** | 支持多区域仓库与远程上游缓存 |
| **GC 垃圾回收** | 需配置定时清理策略 + **GC 任务**（防磁盘爆满！） | 托管自动管理（配合 Cleanup Policy） |
| **KubeForge 定位** | 本册实战私有化治理能力（项目/Trivy/Robot/Webhook） | 生产/主实验快速托管 `kubeforge-go` / `operator` 等镜像 |

> **一句话选型建议**：**全云上（单一 GCP）中小团队优先 Artifact Registry 省运维；多云/混合云/金融政企离线/强合规自主可控环境首选 Harbor（底层后端可对接 S3/GCS/Ceph RGW 对象存储 + 外部高可用 PG/Redis）！**

![公有云 Artifact Registry vs 企业私有化 Harbor 选型对比矩阵](../docs/images/17p_ar_vs_harbor_matrix.png)

**看图导览与操作要点**：
- 对比左、中两列：单云小团队用 GCP Artifact Registry 最省运维（零常驻 Pod、GKE 原生 IAM 直拉）；多云、混合云或政企离线内网则必选 Harbor（开源免费内置 Trivy 扫描与审计）。
- 留意中间列的成本边界：Harbor 需常驻约 `~1.8 GiB` 内存，生产落地必须剥离内置 DB/Redis 改接外部托管库与对象存储。
- 中大型团队可优先参考右侧高亮列「AR + Harbor 双仓协同」：研发推 Harbor 过 Trivy 门禁，再仅同步 `v*` 正式包到云仓 AR 节省存储与跨区出网费。

### 2.3 Harbor 推送/拉取镜像的完整鉴权时序图（面试必画！）

很多面试官喜欢追问：“敲下 `docker push harbor.xxx/kubeforge/app:v1` 后，请求在 Harbor 内部到底经过哪几跳？”看下面这张时序图彻底记住：

```mermaid
sequenceDiagram
    autonumber
    participant C as Docker / containerd
    participant N as harbor-nginx (:80/:443)
    participant R as harbor-registry (:5000)
    participant O as harbor-core (:80)
    participant DB as PostgreSQL / Redis
    participant J as harbor-jobservice
    participant T as harbor-trivy

    C->>N: 1. PUT /v2/kubeforge/app/manifests/v1 (未带 Token)
    N->>R: 转发至 Registry
    R-->>C: 2. 返回 401 Unauthorized + WWW-Authenticate (指向 Token 服务)
    C->>N: 3. GET /service/token (携 Robot 凭据或账密)
    N->>O: 转发至 Core
    O->>DB: 校验项目权限 (pull/push) 与账号状态
    DB-->>O: 权限通过
    O-->>C: 4. 签发短期 JWT Bearer Token
    C->>N: 5. 携 Bearer Token 正式推送 Blob 层 + Manifest
    N->>R: 校验 JWT 签名有效 → 落盘存储后端
    R-->>O: 6. 发送 Notification Event (push artifact)
    O->>DB: 写入审计日志 + 入队扫描/复制任务
    J->>DB: 消费异步队列任务
    J->>T: 调用 Trivy 扫描镜像层 CVE 漏洞
    T-->>DB: 回写漏洞报告 (Critical/High/Medium/Low)
```

![Harbor 推扫拉四步实战 SOP](../docs/images/17q_harbor_push_scan_pull_step.png)

**看图导览与操作要点**：
- 第 1–2 步演示了标准认证流程：使用项目级 `robot$kubeforge+ci-pusher`（禁给 `admin`）配合 `--password-stdin` 登录 `:18085`，打标推送时会先触发 `401` 换取短期 JWT 再落盘镜像层。
- 第 3 步把安全门禁左移至仓库端：推送完成即由 `jobservice` 异步调用 Trivy 扫描，命中已开启的 `High/Critical` 阈值会直接阻断后续拉取部署。
- 第 4 步闭环到 K8s：把 Robot 令牌存为 `harbor-pull-secret` 并在 Deployment 声明 `imagePullSecrets`；跨节点生产拉取务必配置合法域名与 TLS 证书。

---

## 三、`labs/04-harbor-rancher/harbor-values.yaml` 逐行精讲

打开仓库真实文件 [`labs/04-harbor-rancher/harbor-values.yaml`](../labs/04-harbor-rancher/harbor-values.yaml)（共 42 行）：

**执行环境**：`[仓库配置文件参考：labs/04-harbor-rancher/harbor-values.yaml]`

```yaml
# Harbor Enterprise Registry Helm values (helm repo add harbor https://helm.goharbor.io)
expose:
  type: clusterIP                            # 仅集群内暴露！通过 SSH + kubectl port-forward 访问，零公网 LB 费用
  tls:
    enabled: false                           # 本地回环隧道实验关闭内部 TLS；生产必开 TLS + cert-manager 签发证书！
externalURL: http://127.0.0.1:18085          # 告诉 Harbor 生成镜像拉取命令和 Webhook 回调时的外部基准地址
# Lab default admin password; MUST override via --set harborAdminPassword=... in real envs
harborAdminPassword: "Harbor12345"           # 【仅实验占位值，生产必改！】务必用 --set 或 Secret 注入强口令
persistence:
  enabled: false # Set true + storageClass: rook-ceph-block (or standard-rwo) for persistent registry
                                             # ↑ 实验期关闭 PVC（重启后镜像会丢，省持久盘费用与解绑时间）
                                             # ↑ 生产/长期使用必改 true，可对接第 14 册 Rook-Ceph 块存储或 GCS/S3！
trivy:
  enabled: true                              # 开启内置 Trivy 漏洞扫描器（Harbor v2.x 默认主推引擎）
notary:
  enabled: false                             # 已逐步被 Cosign/Sigstore 替代，关闭可省 2 个 Pod 和大量内存
chartmuseum:
  enabled: false                             # Harbor v2.x 原生已支持以 OCI Artifact 方式存 Helm Chart，无需单独装 ChartMuseum
core:
  resources:
    requests: { cpu: 50m, memory: 128Mi }    # 按实验规模精调 requests/limits，避免默认值过高挤占 2 节点 Spot 资源
    limits: { cpu: 500m, memory: 512Mi }
registry:
  resources:
    requests: { cpu: 50m, memory: 128Mi }
    limits: { cpu: 500m, memory: 512Mi }
portal:
  resources:
    requests: { cpu: 20m, memory: 64Mi }
    limits: { cpu: 200m, memory: 256Mi }
database:
  internal:
    resources:
      requests: { cpu: 50m, memory: 128Mi }
      limits: { cpu: 500m, memory: 512Mi }
redis:
  internal:
    resources:
      requests: { cpu: 20m, memory: 64Mi }
      limits: { cpu: 200m, memory: 256Mi }
jobservice:
  resources:
    requests: { cpu: 50m, memory: 128Mi }
    limits: { cpu: 500m, memory: 512Mi }
```

> **为什么关了 `notary` 和 `chartmuseum`？**
> 这体现了资深云原生工程师的“**减法架构思维**”：Harbor 2.x 已经把 Helm Chart 统一收编为 OCI Artifact 直接存储在 `registry` 中；旧版 Notary v1 生态停滞且维护复杂，现代镜像签名统一转向 **Cosign / Sigstore**。关闭这两个组件，在双节点集群上直接省下近 1 GiB 内存和 3 个多余 Pod！

---

## 四、手把手实操：部署 Harbor、创建 `kubeforge` 项目、Robot 账号与漏洞门禁

### 4.1 第 1 步：用 Helm 部署 Harbor 到独立 `harbor` 命名空间

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 添加 Harbor 官方 Helm 仓库并更新索引
helm repo add harbor https://helm.goharbor.io
helm repo update harbor

# 2. 部署 Harbor（生产务必将 <REDACTED_STRONG_PASSWORD> 替换为强口令，绝不使用默认占位值！）
kubectl create namespace harbor --dry-run=client -o yaml | kubectl apply -f -
helm upgrade --install harbor harbor/harbor \
  -n harbor \
  -f ~/k8s-learn-gcp/labs/04-harbor-rancher/harbor-values.yaml \
  --set harborAdminPassword="<REDACTED_STRONG_PASSWORD>"

# 3. 观察全部 8 个 Pod 逐步就绪（冷启动含 Trivy 初始化约 2–3 分钟）
kubectl -n harbor get pods -w
```

> **实验提示**：如果直接在学习集群里使用 `harbor-values.yaml` 中的 `harborAdminPassword`（仅实验占位值，生产必改），请确保集群仅限内网 `port-forward` 访问且不开放任何公网端口。

### 4.2 第 2 步：SSH 端口转发打开 Harbor 中文界面

> **一键推荐**：本机可直接运行 `powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User <VM_USER> -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn" -WithOptionalPorts` 自动拉起 Harbor (`:18085`)、Rancher (`:18444`) 等全部可选隧道。

**执行环境**：`[本机 Windows PowerShell]`（另开窗口保持运行）

```powershell
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --format='value(networkInterfaces[0].accessConfigs[0].natIP)'
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N -L 18085:127.0.0.1:18085 -L 18444:127.0.0.1:18444 "<VM_USER>@${MGR_IP}"
```

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n harbor port-forward --address 127.0.0.1 svc/harbor 18085:80 >/tmp/pf-harbor.log 2>&1 &
```

浏览器打开 `http://127.0.0.1:18085`，使用用户名 `admin` 与你设置的口令登录！

### 4.3 第 3 步：创建 `kubeforge` 公开项目并核验截图

![Harbor项目镜像仓](../docs/images/17a_harbor_project_registry_annotated.png)

> **红框 ①→②→③ 导读**：
> - **红框 ①（Harbor 业务隔离空间：`kubeforge` 公开镜像项目）**：顶部 `< 项目` 面包屑下清楚显示新建的 **`kubeforge`** 业务项目空间（当前登录角色：`系统管理员`）。Harbor 强迫所有镜像必须归属某个项目，天然实现多部门/多环境（如 `kubeforge-dev` / `kubeforge-prod`）隔离。
> - **红框 ②（企业能力矩阵页签）**：横向标签栏完整展示了 Harbor 的企业级治理武器库——`概要`、`镜像仓库`（当前高亮，`未发现任何镜像库！` 表示新建待推送状态）、`成员`、`标签`、`扫描器`、`P2P 预热`、`策略`、`机器人账户`、`Webhooks`、`日志`、`配置管理`。顶部蓝条也确认 `默认扫描器已安装`（即 `harbor-trivy-0`）。
> - **红框 ③（访问级别与存储配额控制）**：右侧两张状态卡分别展示 `访问级别：公开`（允许匿名 `docker pull`，推送仍需鉴权）与 `已使用的配额：0Byte of 不设限`（生产强烈建议为每个项目设定硬配额，如 `50 GiB`，防止某个失控流水线把整个仓库磁盘打满！）。

用 API 一键创建 `kubeforge` 项目并验证结果（对应 [`evidence/25-harbor-rancher.txt`](../evidence/25-harbor-rancher.txt)）：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 调用 Harbor API v2.0 创建公开项目 kubeforge（口令从环境变量读取，避免写入 Shell 历史）
read -rsp "Harbor admin password: " HARBOR_PASS; echo
curl -sf -u "admin:${HARBOR_PASS}" -X POST \
  -H "Content-Type: application/json" \
  "http://127.0.0.1:18085/api/v2.0/projects" \
  -d '{"project_name":"kubeforge","metadata":{"public":"true"}}'

# 查询全部项目，输出应包含 kubeforge 与默认 library
curl -sf -u "admin:${HARBOR_PASS}" "http://127.0.0.1:18085/api/v2.0/projects" \
  | python3 -c 'import sys,json; [print(p["project_id"], p["name"], "public="+str(p["metadata"].get("public"))) for p in json.load(sys.stdin)]'
```

**真实 `evidence/25` 返回输出**：

```text
2 kubeforge public=true
1 library public=true
```

![【集群实拍标注】Harbor 项目列表（8/8 Pod 在线，已建公开项目 kubeforge 与默认 library）](../docs/images/17h_real_harbor_projects.png)

**实拍核验要点**：
- 实拍时 Harbor **8/8 Pod 全部正常运行**：右上统计 `Projects: 2`（`Public 2 / Private 0`）、`Repositories: 0`、`Quota used: 0 Byte`。
- 红框 ① 核验已在线创建业务项目 **`kubeforge`**（`Public`、`Project Admin`）与默认 `library`；点击项目名即可继续配置漏洞扫描与 Robot 账号。
- 下方 `17h_harbor_projects_list_webui.png` 为**字段与结构拆解图**，补充拆解私有访问开关与存储配额字段。

![Harbor 项目列表与 kubeforge 公开/私有配额字段与结构拆解图](../docs/images/17h_harbor_projects_list_webui.png)

**看图导览与操作要点**：
- 核对红框 ① 地址栏为 `http://127.0.0.1:18085/harbor/projects`（仅经 `SSH -L` + `port-forward` 回环访问），点击红框 ② `+ 新建项目` 可按部门或环境划分独立镜像空间。
- 红框 ③ 对应 `evidence/25` 真实 API 返回的 `kubeforge` 公开项目（`id=2, public=true`）；教学演示可设为公开方便匿名拉取，点入后可配置扫描与 Robot 账户。
- 红框 ④ 提醒生产规范：业务项目务必取消「公开」设为私有，并设置存储硬配额（如 `50 GiB`）配合定时 GC，防止失控 CI 打爆底层持久盘。

### 4.4 第 4 步：配置 Robot 机器人账号与 Trivy 漏洞扫描门禁（生产必配！）

**为什么 CI 流水线（如第 18 册 Tekton）绝不能用 `admin` 账号推镜像？**
因为 `admin` 拥有删除所有项目和用户的超级权限！一旦某条 CI 脚本泄露，整个镜像库可能被清空。**正确姿势是在 `kubeforge` 项目下创建项目级 Robot 账号**：

1. **Web UI 路径**：`项目` → `kubeforge` → `机器人账户` → `+ 新建机器人账户`：
   - 名称：`ci-pusher`（最终生成登录名形如 **`robot$kubeforge+ci-pusher`**）
   - 过期时间：建议 `90 天`（强制定期轮换，避免永久凭据）
   - 权限勾选：**仅勾选** `镜像仓库: 拉取 (pull) + 推送 (push)` 与 `扫描: 创建`（不给删除项目/管理成员权限！）
   - 将一次性生成的 Secret 存入 **K8s `imagePullSecret` / Tekton Secret / GitHub Actions Secret**（关掉弹窗后系统不再显示明文！）。

2. **创建 Harbor 拉取凭证（供 K8s 私有项目拉镜像用）**：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n kubeforge create secret docker-registry harbor-pull-secret \
  --docker-server=127.0.0.1:18085 \
  --docker-username='robot$kubeforge+ci-pusher' \
  --docker-password='<REDACTED_ROBOT_TOKEN>'
```

![【集群实拍标注】Harbor kubeforge 项目 Robot Accounts 管理页与创建入口](../docs/images/17j_real_harbor_robot.png)

**实拍核验要点**：
- 进入 `Projects -> kubeforge -> Robot Accounts`，当前初装基线为 `0 items`；点击红框 ① **`+ NEW ROBOT ACCOUNT`** 即可为 CI 流水线创建最小权限机器人账号。
- 生成后务必把一次性令牌立即存入 K8s `harbor-pull-secret` 或 Secret Manager，严禁在流水线复用 `admin`。
- 下方 `17j_harbor_robot_account_webui.png` 为**字段与结构拆解图**，补充展开创建弹窗内的过期周期与 `Pull/Push/Scan` 勾选字段。

![Harbor 创建最小权限 CI Robot Account 表单字段与结构拆解图](../docs/images/17j_harbor_robot_account_webui.png)

**看图导览与操作要点**：
- 看红框 ①：Harbor 自动生成带项目前缀的登录名 `robot$kubeforge+ci-pusher`，在 Shell 中必须用**单引号**包裹防止 `$` 被变量展开吞掉。
- 看红框 ② 与 ③：务必设定 `90 天` 过期轮换周期，并在下方权限表中仅勾选 `Pull / Push / Scan`，严禁授予删除项目或成员管理权限以缩小凭据泄露半径。
- 看红框 ④：一次性令牌关闭弹窗后不再展示明文，需立即写入 K8s `harbor-pull-secret` 或 Secret Manager，绝不提交进 Git 仓库。

3. **开启 Trivy 自动扫描 + 漏洞门禁（供应链左移核心防线！）**：
   - 路径：`项目` → `kubeforge` → `配置管理`：
     - [通过] **推送镜像时自动扫描**：开发或 Tekton 刚推上去，Trivy 立刻自动扫 CVE；
     - [通过] **防止运行漏洞镜像（部署安全）**：勾选「阻止严重级别等于或高于 **`严重 (Critical)`**（或 **`高危 (High)`**）的镜像被拉取部署！」
     - [通过] **内容信任 / 标签不可变策略**（`策略` 页签）：生产 tag（如 `v*`）设置为**不可变标签（Immutable）**，防止有人手滑覆盖线上正在跑的 `v2.2.0` 镜像导致节点版本撕裂！

![【集群实拍标注】Harbor kubeforge 项目 Configuration 页与默认内置 Trivy 扫描器就绪提示](../docs/images/17i_real_harbor_trivy_cfg.png)

**实拍核验要点**：
- 顶部红框 ① 蓝色横幅明确提示 **`The default scanner has been installed.`**，证明内置 Trivy 扫描器已随部署就绪（可点击右侧 `All scanners` 查看扫描器健康状态）。
- 红框 ② 标注了漏洞门禁双开关：`Prevent vulnerable images from running`（阈值默认下拉为 `Low`，生产可改为 `High`/`Critical`）与 `Automatically scan images on push`（初装基线未勾选，按上文步骤勾选保存生效）。
- 下方 `17i_harbor_trivy_prevent_pull_webui.png` 为**字段与结构拆解图**，补充拆解开启门禁后的 CVE 等级阻断实效表。

![Harbor 项目配置开启 Trivy 自动扫描与阻止高危漏洞镜像拉取字段与结构拆解图](../docs/images/17i_harbor_trivy_prevent_pull_webui.png)

**看图导览与操作要点**：
- 先在红框 ① 进入 `kubeforge` 项目内的「配置管理」，漏洞门禁按项目独立生效（可仅对生产项目严格阻断，给测试项目保留宽松告警）。
- 依次勾选红框 ②「阻止运行漏洞镜像」（阈值选 `高危 (High)` 或 `严重 (Critical)`）与红框 ③「推送镜像时自动扫描」，保存后即可把安检门禁自动化。
- 对照红框 ④ 实效表：含 `High/Critical` 漏洞的镜像将被拒绝拉取并返回阻断错误，`Medium/Low` 正常放行但保留扫描报告；搭配 `v*` 不可变标签可防止线上版本被覆盖。

> **注意关于 HTTP 镜像仓的拉取限制**：本实验 `harbor-values.yaml` 为本地隧道方便关闭了 TLS（`http://127.0.0.1:18085`），而 containerd 默认要求 HTTPS。生产环境或跨节点真实 `docker push/pull` 时，**务必配置合法域名 + TLS 证书**（例如用下节即将安装的 `cert-manager` 自动签发！），绝不要到处塞 `insecure-registries`。

![Harbor Robot 最小权限鉴权与 Trivy 门禁链路](../docs/images/17d_harbor_robot_pullsecret_flow.png)

> **红框 ①②③ 导读**：① **推送与短期 JWT（步骤 1–3）**：CI 使用项目级 `robot$kubeforge+ci-pusher`（禁给 `admin`），遇 `401` 换取短期 Bearer JWT 后推送至不可变标签 `v*`；② **异步安检与门禁（步骤 4–5）**：推送即触发 Trivy 自动扫描，命中 Critical CVE 直接阻止拉取部署；③ **私有拉取（步骤 6）**：K8s 绑定 `harbor-pull-secret` 并搭配 TLS 域名拉取。

### 4.5 生产运维必配：存储后端、Tag 保留策略、GC 垃圾回收与 Proxy Cache

在真实生产落地 Harbor 时，除了建项目和配 Trivy 门禁，还有 **4 个救命配置** 决定仓库能不能稳稳跑满一年不爆盘：

1. **对象存储后端替代本地单盘 PVC（摆脱 RWO 扩容瓶颈）**
   在 `harbor-values.yaml` 中，生产环境推荐把镜像文件存到 S3 / GCS / MinIO 或第 14 册的 **Rook-Ceph RGW**：
   ```yaml
   persistence:
     enabled: true
     imageChartStorage:
       type: s3                            # 支持 s3 / gcs / azure / oss / swift
       s3:
         region: us-central1
         bucket: kubeforge-harbor-blobs
         regionendpoint: http://rook-ceph-rgw-kubeforge-store.rook-ceph.svc:80
         # accesskey / secretkey 务必通过 existingSecret 注入，严禁明文写入 Git！
   ```
2. **Tag Retention（标签保留规则）—— 自动淘汰陈旧测试包**
   `项目` → `kubeforge` → `策略` → `Tag 保留`：
   - 规则 1：匹配 `v*` 正式发布版本 → **始终保留最近 20 个 Artifact**；
   - 规则 2：匹配 `sha-*` / `dev-*` 开发构建包 → **仅保留最近 14 天内拉取过的 10 个**；
   - 建议先点「**试运行（Dry Run）**」预览将要删除的镜像列表，确认无误再开启定时 Cron！
3. **Garbage Collection（GC 垃圾回收）—— 真正释放物理磁盘空间**
   路径：`系统管理` → `清理服务` → `垃圾回收`（建议设在业务低峰期，如每周日凌晨 `03:00`）：
   - **切记勾选 `删除未标记的构件（untagged artifacts）`**，否则只删 tag 后残留在仓库里的多架构子清单层依然不会回收！
   - GC 期间若版本较老或开启非在线模式，短暂只读窗口可能影响 CI 推送，因此避开白天发版高峰最稳妥。
4. **Proxy Cache（上游代理缓存项目）—— 终结 Docker Hub `429 Too Many Requests` 限流！**
   在 `系统管理` → `仓库管理` 新建 Docker Hub 源，再创建一个勾选「代理缓存」的项目 `dockerhub-proxy`。从此集群只需把 `alpine:3.20` 改为拉取 `harbor.xxx/dockerhub-proxy/library/alpine:3.20`——首次缓存，后续全部内网百兆/万兆直拉，**既省外网流量又彻底免疫上游限流与抖动！**

![【集群实拍标注】Harbor Administration 跨仓复制规则管理页 (Replications)](../docs/images/17k_real_harbor_replication.png)

**实拍核验要点**：
- 左侧导航点击 `Administration -> Replications`，当前基线状态为 `0 items`；红框 ① 标出 **`+ NEW REPLICATION RULE`**、`REPLICATE` 与 `ACTIONS` 管理入口。
- 对接 Artifact Registry 或灾备仓时，先在左侧 `Registries` 配置目标端点凭证，再返回此处建立复制规则与 Tag 过滤。
- 下方 `17k_harbor_replication_rules_webui.png` 为**字段与结构拆解图**，补充拆解复制规则弹窗里的过滤与触发模式字段。

![Harbor 跨仓库镜像同步复制规则（Artifact Registry <-> Harbor）字段与结构拆解图](../docs/images/17k_harbor_replication_rules_webui.png)

**看图导览与操作要点**：
- 红框 ①–②：先在左侧「仓库管理」注册 GCP Artifact Registry 目标端点凭证，再进「复制管理」新建规则，按场景选 `Push-based`（内网推上云）或 `Pull-based`（离线拉回内网）。
- 红框 ③：务必配置名称与 Tag 过滤器（例如仅同步 `kubeforge/**` 下的 `v*` 正式发布包），避免全量测试包同步白白消耗跨区出网流量费。
- 红框 ④：选择 `Event Based` 可在推送后由 `harbor-jobservice` 异步实时触发复制，并建议开启带宽限速与「不覆盖同名 Tag」防止误覆写线上版本。

### 4.6 Webhook 联动示例（推送/扫描完成自动通知）

在 `项目` → `kubeforge` → `Webhooks` 中配置目标 HTTPS 接收端，Harbor 会在 `PUSH_ARTIFACT` / `SCANNING_COMPLETED` / `QUOTA_EXCEED` 时推送结构化 JSON 事件（示意）：

```json
{
  "type": "SCANNING_COMPLETED",
  "occur_at": 1766434320,
  "event_data": {
    "resources": [
      {
        "tag": "v2.2.0",
        "resource_url": "harbor.kubeforge.local/kubeforge/kubeforge-go:v2.2.0",
        "scan_overview": {
          "application/vnd.security.vulnerability.report; version=1.1": {
            "severity": "Low",
            "summary": { "total": 1, "fixable": 0 }
          }
        }
      }
    ],
    "repository": { "name": "kubeforge-go", "namespace": "kubeforge" }
  }
}
```

---

## 五、Rancher v2.9 多集群治理平台架构与实战部署

### 5.1 前置依赖：`cert-manager` 到底在帮 Rancher 干什么？

很多新手照着老教程装 Rancher 直接报 `no endpoints` 或 Webhook TLS 证书报错，原因就是忘了装前置依赖 **`cert-manager`**！

Rancher v2.9 内部包含大量 Admission Webhook（校验集群/项目/用户 CR），而 Kubernetes API Server 强制要求与 Webhook 之间走 **HTTPS TLS**。`cert-manager` 启动三个协作组件，专门自动化签发与轮换 Rancher 所需证书：
- **`cert-manager`**：核心控制器，监听 `Certificate` / `Issuer` CR 并签发证书；
- **`cert-manager-cainjector`**：自动把 CA Bundle 注入 Rancher 的 `ValidatingWebhookConfiguration` / `MutatingWebhookConfiguration`；
- **`cert-manager-webhook`**：校验证书资源本身的合法性。

### 5.2 `labs/04-harbor-rancher/rancher-values.yaml` 逐行精讲

打开仓库真实文件 [`labs/04-harbor-rancher/rancher-values.yaml`](../labs/04-harbor-rancher/rancher-values.yaml)（共 16 行）：

**执行环境**：`[仓库配置文件参考：labs/04-harbor-rancher/rancher-values.yaml]`

```yaml
# Rancher Multi-Cluster Manager Helm values (rancher-latest deploys v2.13+/v2.16+ on GKE 1.36; v2.9 only supported K8s 1.27-1.31)
# helm repo add rancher-latest https://releases.rancher.com/server-charts/latest
# Requires cert-manager installed first.
hostname: rancher.kubeforge.local            # Rancher 访问域名（Agent 纳管其他集群时也会引用此基准地址）
replicas: 1                                  # 学习实验单副本省资源；生产 HA 必须设为 replicas: 3！
bootstrapPassword: "kubeforge-rancher-init"  # 【仅实验占位值，生产必改！】首次登录引导口令（登录后会强制要求改密）
ingress:
  enabled: false                             # 本实验通过 port-forward 访问，避免自动创建公网 LB 产生额外云费用
tls: external                                # 告诉 Rancher TLS 由外部层终止（配合 ingress.enabled: false 或外部反代/LB）
resources:
  requests:
    cpu: 250m
    memory: 1Gi                              # Rancher 内嵌控制器与缓存较多，1Gi 起步最稳（切勿设 256Mi，必 OOM！）
  limits:
    cpu: 1500m
    memory: 3Gi                              # 冷启动建库 + 初始化 Fleet helm-operation 时峰值会冲到 1.5–2Gi
```

### 5.3 手把手安装 `cert-manager` + Rancher v2.9

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 添加 Helm 仓库
helm repo add jetstack https://charts.jetstack.io
helm repo add rancher-latest https://releases.rancher.com/server-charts/latest
helm repo update jetstack rancher-latest

# 2. 必须先装 cert-manager（含 CRD）并等待 3 个组件全部 Ready！
kubectl create namespace cert-manager --dry-run=client -o yaml | kubectl apply -f -
helm upgrade --install cert-manager jetstack/cert-manager \
  -n cert-manager \
  --set crds.enabled=true
kubectl -n cert-manager rollout status deploy/cert-manager --timeout=120s
kubectl -n cert-manager rollout status deploy/cert-manager-cainjector --timeout=120s
kubectl -n cert-manager rollout status deploy/cert-manager-webhook --timeout=120s

# 3. 安装 Rancher v2.9（生产务必用强口令替换占位值！）
kubectl create namespace cattle-system --dry-run=client -o yaml | kubectl apply -f -
helm upgrade --install rancher rancher-latest/rancher \
  -n cattle-system \
  -f ~/k8s-learn-gcp/labs/04-harbor-rancher/rancher-values.yaml \
  --set bootstrapPassword="<REDACTED_STRONG_PASSWORD>"

# 4. 等待 Rancher 主 Pod 就绪，查看自动拉起的 Fleet/Webhook helm-operation 任务
kubectl -n cattle-system rollout status deploy/rancher --timeout=300s
kubectl -n cattle-system get pods,svc
```

### 5.4 Rancher 初始化引导截图与红框导读

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n cattle-system port-forward --address 127.0.0.1 svc/rancher 18444:443 >/tmp/pf-rancher.log 2>&1 &
```

> 本机隧道已在上文 `§4.2`（或 `scripts/tunnel_helper.ps1 -WithOptionalPorts`）中将 `18444` 转发至本机。浏览器访问 `https://127.0.0.1:18444` 并允许自签证书警告（注意：本轮在 GKE `1.36` 经 `rancher-latest` 实际安装的是 Rancher Community **`v2.16`**，而 `v2.9` 官方仅兼容 K8s `1.27–1.31`）。

![Rancher v2.9 初始化引导](../docs/images/17b_rancher_cluster_mgmt_annotated.png)

> **红框 ①→②→③ 导读**：
> - **红框 ①（首次初始化口令读取命令）**：Rancher 社区版首次登录页贴心地直接给出了从集群读取初始引导密码的官方命令：
>   `kubectl get secret --namespace cattle-system bootstrap-secret -o go-template='{{.data.bootstrapPassword|base64decode}}{{"\n"}}'`
>   （注意：如果你通过 Helm 指定了 `bootstrapPassword`，这里解出来的就是你传入的初始占位值；登录后 Rancher 会立刻要求你重新设置正式管理员密码！）。
> - **红框 ②（引导登录表单）**：输入 `bootstrapPassword` 后点击蓝色按钮（图中正处于 `Logging in...` 验证状态）。界面已用圆点自动掩码保护，严禁截图暴露明文密码！
> - **红框 ③（多集群统一治理入口区域）**：说明：本截图真实记录的是 Rancher v2.9 首次初始化引导登录页（右侧为欢迎页插画区，完成引导并修改强口令、确认 `Server URL` 后即可进入多集群总控面板，后续可通过「导入现有集群」生成 `kubectl apply` 注册命令纳管 GKE、AWS EKS 或本地 k3s）。

![【集群实拍标注】Rancher Community 登录页与 Bootstrap 初始密码获取入口 (:18444)](../docs/images/17l_real_rancher_home.png)

**实拍核验要点**：
- 经本地隧道访问 `https://127.0.0.1:18444` 看到 Rancher Community 引导登录页，红框 ① 给出读取初始口令的 `kubectl get secret --namespace cattle-system bootstrap-secret` 命令与登录输入框。
- 本次实测通过 Rancher API 会话 Cookie 完成登录验收，验证平台可用且完成口令初始化后即可进入多集群视图。
- 下方 `17l_rancher_home_multicluster_webui.png` 为**字段与结构拆解图**，用来补充拆解改密后多集群总控首页各模块分区。

![Rancher v2.9 多集群首页与 GKE/自建集群健康总览字段与结构拆解图](../docs/images/17l_rancher_home_multicluster_webui.png)

**看图导览与操作要点**：
- 核对红框 ① 访问地址：按仓库 `scripts/tunnel_helper.ps1` 统一端口规范，Rancher 映射在 `https://127.0.0.1:18444`（避开 Argo CD 占用的 `:18443`）；前文 `17b` 为引导登录页真实截图，本图展示改密后的多集群首页分区。
- 红框 ② 汇总 `local` 管理底座与已纳管的 GKE/边缘集群数量，任一下游集群 Agent 失联都会在首页标红提醒。
- 点击红框 ③ `Import Existing` 可导入已有集群，点击红框 ④ `k8s-learn-gke` 则进入该集群资源、项目权限与 CIS 安全基线视图。

### 5.5 进阶：Rancher 纳管多集群的反向隧道架构与 `Project` 三层权限

很多新手担心：“如果我的另一套 `k3s` 集群在公司内网机房、没有公网 IP，Rancher 怎么管它？”

**答案是 `cattle-cluster-agent` 主动出站建立 WebSocket 反向隧道（Zero Inbound Firewall）！**

```mermaid
flowchart LR
    subgraph MGMT["管理集群 (运行 Rancher v2.9)"]
        RANCHER["rancher Pod (:443)<br/>+ Fleet Controller"]
        AUTH["企业 SSO (AD / OIDC / Keycloak)"]
        AUTH -. "映射组织角色" .-> RANCHER
    end

    subgraph GKE["下游集群 A：GCP GKE"]
        AG1["cattle-cluster-agent<br/>(主动出站 HTTPS/WSS)"]
    end

    subgraph IDC["下游集群 B：公司内网 k3s（无公网 IP）"]
        AG2["cattle-cluster-agent<br/>(仅需放行出站 :443)"]
    end

    subgraph EKS["下游集群 C：AWS EKS"]
        AG3["cattle-cluster-agent<br/>(主动出站 HTTPS/WSS)"]
    end

    AG1 -- "HTTPS/WSS 反向长连接" --> RANCHER
    AG2 -- "HTTPS/WSS 反向长连接" --> RANCHER
    AG3 -- "HTTPS/WSS 反向长连接" --> RANCHER
```

Rancher 在原生 K8s RBAC 之上还多了一层非常适合大企业的 **`Cluster → Project → Namespace`** 治理模型：

```text
  Global (平台管理员 / SSO 组绑定)
    └── Cluster: gke-k8s-learn-prod
          ├── Project: System          ──► kube-system, cert-manager, cattle-system
          ├── Project: KubeForge-App   ──► kubeforge, kubeforge-canary   (研发组统一授 Edit 权)
          └── Project: Observability   ──► monitoring, logging           (SRE 组独享管理权)
```

这样你再也不用给每个新建命名空间重复创建一堆 `RoleBinding`，只要把新命名空间划进 `KubeForge-App` Project，整组开发权限、默认网络隔离与 ResourceQuota 配额自动下发！

![Rancher v2.9 + cert-manager + 多集群反向隧道架构](../docs/images/17e_rancher_certmanager_multicluster_arch.png)

> **红框 ①②③ 导读**：① **`cert-manager` 前置三件套**：为 Rancher Webhook 自动签发 TLS 证书并注入 CA Bundle；② **Rancher 控制平面**：提供企业 SSO 与 Fleet 多集群 GitOps，叠加 `Global → Cluster → Project → NS` 三层联邦 RBAC；③ **零入站反向隧道**：内网 `k3s` / GKE / EKS 由 `cattle-cluster-agent` 主动出站 `:443` 建 WSS 长连接，机房无需暴露公网入站端口！

![【集群实拍标注】Rancher Community (v2.16) 首页纳管状态：local 集群 Active 在线](../docs/images/17m_real_rancher_import_gke.png)

**实拍核验要点**：
- 通过 API 会话 Cookie 登录进入首页后（左下角显示本次实测运行的 Rancher Community **`v2.16`**），红框 ① 可见 `Clusters` 列表中的 **`local`** 宿主集群状态为绿底 **`Active`**。
- 说明：本实拍记录的是已登录后的首页集群在线状态（弹窗点 `Close` 即可操作完整列表并点击导入外部集群）。
- 下方 `17m_rancher_import_gke_cluster_webui.png` 为**字段与结构拆解图**，补充拆解导入既有 GKE/k3s 集群并获取 `cattle-cluster-agent` 清单的向导字段（本册 Helm 清单示例基于 v2.9+ 通用架构）。

![Rancher 导入既有 GKE 集群获取 cattle-cluster-agent 清单向导字段与结构拆解图](../docs/images/17m_rancher_import_gke_cluster_webui.png)

**看图导览与操作要点**：
- 红框 ① 选择 `Import Existing -> Generic / GKE` 纳管现有集群，无需重建节点或中断业务即可完成接入。
- 红框 ② 与 ④ 核查 `Server URL` 必须能被下游集群主动出站 `:443` 解析可达；正因采用 `cattle-cluster-agent` 反向隧道，内网无公网 IP 的 `k3s` 机房也无需开入站端口。
- 复制红框 ③ 命令在具备 `cluster-admin` 的目标集群终端执行，观察 `cattle-system` 中 `cattle-cluster-agent` 变成 `1/1 Running` 后等待首页转为 `Active`。

### 5.6 核验 `cert-manager` 与 `rancher-webhook` 运行态常用命令

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 查看 cert-manager 管理的 CRD 与证书状态
kubectl get crd | grep cert-manager
kubectl get certificate,clusterissuer -A

# 2. 查看 Rancher 注册的 Admission Webhook（确认 CA Bundle 已由 cainjector 自动注入！）
kubectl get validatingwebhookconfiguration | grep -E "rancher|cert-manager"
kubectl get mutatingwebhookconfiguration | grep -E "rancher|cert-manager"

# 3. 查看 Rancher 自动部署的 Fleet 多集群 GitOps 组件进度
kubectl -n cattle-fleet-system get pods
```

![【集群实拍标注】Rancher Cluster Explorer 实时内存 19.1 / 26.45 GiB (72.21%) 与 fault-bad-image 事件](../docs/images/17n_real_rancher_fleet_rbac.png)

**实拍核验要点**：
- 进入 `local` Cluster Explorer 后（左侧菜单显示 `Nodes: 2`、`Events: 12`、`Cluster and Project Members` 等入口），红框 ① 报告全集群实时内存为 **`19.1 / 26.45 GiB (72.21%)`**（Rancher Community `v2.16` 实测视图）。
- 红框 ② 实时捕获底层真实故障事件：Pod **`fault-bad-image`** 触发 **`BackOff`**（`Back-off pulling image ...`，`Count: 547`），直观验证平台可免敲命令即刻暴露拉取失败告警。
- 说明：本实拍聚焦 Cluster Explorer 观测与事件排障视角；下方 `17n_rancher_rbac_fleet_gitops_webui.png` 为**字段与结构拆解图**，用来补充拆解 Global/Project RBAC 与 Fleet `GitRepo` GitOps 持续交付面板结构。

![Rancher Global RBAC 与 Fleet 多集群 GitOps 持续交付面板字段与结构拆解图](../docs/images/17n_rancher_rbac_fleet_gitops_webui.png)

**看图导览与操作要点**：
- 红框 ① `Users & RBAC` 负责对接企业 SSO（AD/LDAP/OIDC/Keycloak），把部门用户组直接绑定到 Global Role 或单个 Project。
- 红框 ② 体现 `Cluster -> Project -> Namespace` 的优势：把新命名空间划进 `KubeForge-App` Project 后，开发组 `Edit` 权限与默认配额自动下发，免去逐空间建 `RoleBinding`。
- 红框 ③–④ 展示 `cattle-fleet-system` 驱动的 Fleet `GitRepo`：按集群标签（如 `env=prod`）批量同步底座基线，业务应用精细灰度仍可与 Argo CD 协同配合。

---

## 六、真实 `evidence/25-harbor-rancher.txt` 完整解读（含 `CrashLoopBackOff` 真相！）

以下是真实采集的 [`evidence/25-harbor-rancher.txt`](../evidence/25-harbor-rancher.txt) 完整输出（推荐在 `standard` `2×e2-standard-2` 4C/16G 运行；*注：该历史原始日志采自早期 `fullstack` `2 × n2-standard-4` 8C/32G 环境*）：

```text
--- Harbor Pods ---
NAME                                     READY   STATUS             RESTARTS      AGE
pod/harbor-core-64f844c856-qvlsn         1/1     Running            0             62s
pod/harbor-database-0                    1/1     Running            0             62s
pod/harbor-jobservice-7b9f896c5b-tnlpb   0/1     CrashLoopBackOff   3 (18s ago)   62s
pod/harbor-nginx-5558547887-bzxww        1/1     Running            0             62s
pod/harbor-portal-85df94f749-gns97       1/1     Running            0             62s
pod/harbor-redis-0                       1/1     Running            0             62s
pod/harbor-registry-d5cccf7bf-l5tjs      2/2     Running            0             62s
pod/harbor-trivy-0                       1/1     Running            0             62s

NAME                        TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)             AGE
service/harbor              ClusterIP   10.30.11.175   <none>        80/TCP              63s
service/harbor-core         ClusterIP   10.30.12.11    <none>        80/TCP              63s
service/harbor-database     ClusterIP   10.30.7.92     <none>        5432/TCP            63s
service/harbor-jobservice   ClusterIP   10.30.10.98    <none>        80/TCP              63s
service/harbor-portal       ClusterIP   10.30.2.249    <none>        80/TCP              63s
service/harbor-redis        ClusterIP   10.30.11.150   <none>        6379/TCP            63s
service/harbor-registry     ClusterIP   10.30.11.179   <none>        5000/TCP,8080/TCP   63s
service/harbor-trivy        ClusterIP   10.30.1.4      <none>        8080/TCP            63s
2 kubeforge public=true
1 library public=true

--- Rancher & cert-manager Pods ---
NAME                                       READY   STATUS    RESTARTS   AGE
cert-manager-786dc5c599-5ht2q              1/1     Running   0          2m9s
cert-manager-cainjector-76db749748-cbk44   1/1     Running   0          2m9s
cert-manager-webhook-544c967465-hd5hj      1/1     Running   0          2m9s
NAME                           READY   STATUS     RESTARTS   AGE
pod/helm-operation-clfbr       2/2     Running    0          19s
pod/helm-operation-lmd94       0/2     Init:0/1   0          19s
pod/helm-operation-p5bmv       2/2     Running    0          19s
pod/rancher-5fb4f7649b-gvhmg   1/1     Running    0          108s

NAME                               TYPE        CLUSTER-IP    EXTERNAL-IP   PORT(S)          AGE
service/imperative-api-extension   ClusterIP   10.30.3.22    <none>        6666/TCP         53s
service/rancher                    ClusterIP   10.30.13.77   <none>        80/TCP,443/TCP   108s
service/rancher-internal           ClusterIP   10.30.2.170   <none>        443/TCP          108s
```

![Harbor 与 Rancher Pods 真实部署终端快照标注](../docs/images/17f_harbor_rancher_pods_evidence_annotated.png)

> **红框 ①②③ 导读**：① **`harbor-jobservice` 瞬态重启**：62s 时 8 组件并行冷启动竞态导致重启 3 次，先看 `logs --previous` 等待 `core`/PG 就绪自愈；② **项目创建验真**：`harbor-registry` 含 `2/2` 容器，API 实测返回 `2 kubeforge public=true` 与默认 `1 library public=true`；③ **`helm-operation-*` 作业**：Rancher 自动异步装内置 `webhook` 与 `fleet` Chart，切勿误删！

![Harbor 与 Rancher 及 cert-manager 部署形态与端口拓扑](../docs/images/17o_harbor_rancher_placement_topology.png)

**看图导览与操作要点**：
- 顶部横条汇总推荐隧道端口：`k8s-mgr` 将 Harbor 转发至 `127.0.0.1:18085`、将 Rancher 转发至 `127.0.0.1:18444`（避开 Argo CD `:18443`），集群外 Kuboard v3 则常驻 `:10088`。
- `harbor` 命名空间列出 `core / registry(2/2) / portal / database-0 / redis-0 / trivy-0` 六大核心组件（另配 `nginx` 与 `jobservice` 共 8 个 Pod，关闭 `notary/chartmuseum` 约省 `1 GiB`）。
- 右侧两列展示安装先后依赖：必须先部署 `cert-manager` 三件套待全部 Ready，再部署 `cattle-system` 的 Rancher 主 Pod（期间自动拉起 `helm-operation-*` 安装 Fleet 与 Webhook，切勿误删）。

### 6.1 实测亮眼细节 #1：`harbor-jobservice` 为什么在 62s 时出现了 `CrashLoopBackOff (3 restarts)`？

**这正是真实云端实验最珍贵的排障教学样本！**
看 `AGE` 全部都是 **`62s`**——Helm 把 8 个 Harbor 组件**同时并行创建**。`harbor-jobservice` 启动时必须立刻连接 `harbor-core` 拉取配置校验，同时连接 `harbor-redis` 初始化后台任务池。在第 0–40 秒之间，`harbor-core` 还在等 `harbor-database-0` 完成 PostgreSQL 建表迁移，于是 `jobservice` 前 3 次启动失败触发了 `CrashLoopBackOff`。

**排障三连（遇到类似现象先这么查，别慌着重装！）**：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 看上一轮崩溃容器的真实报错日志（注意加 --previous！）
kubectl -n harbor logs deploy/harbor-jobservice --previous --tail=40

# 2. 确认依赖组件 core / redis / database 已真正 Ready
kubectl -n harbor get pods -l 'component in (core,database,redis,jobservice)'

# 3. 典型原因排查：
#    a) 冷启动竞态：等 core/redis 就绪后，退避结束自动变成 1/1 Running；
#    b) core 与 jobservice 的 Secret 不一致（二次 helm upgrade 误覆盖 CORE_SECRET）；
#    c) jobservice 启动权限/只读文件系统报错（检查 PVC/emptyDir 挂载）。
```

### 6.2 实测亮眼细节 #2：Rancher 下面那 3 个 `helm-operation-*` Pod 是什么？

看 `evidence/25` 中 `cattle-system` 里刚起来 `19s` 的 3 个 Pod：`helm-operation-clfbr`、`helm-operation-lmd94`、`helm-operation-p5bmv`（甚至还有 `Init:0/1`）。
**千万别误删它们！** 它们是 Rancher v2.9 内部用 **Helm Controller** 自动异步安装内置系统扩展 Chart 的一次性作业 Pod（包括 `rancher-webhook`、`fleet-crd`、`fleet`、`rancher-provisioning-capi` 等）。等 1–2 分钟变成 `Completed` 后，Rancher 的多集群管理、Webhook 与 Fleet GitOps 能力才算彻底点亮！

---

## 七、企业级关键对比：Rancher v2.9 vs 第 12 册 Kuboard v3

很多面试官都会问：“**你们公司同时了解 Kuboard 和 Rancher，怎么选型？**”直接背这张对比表：

| 对比维度 | **Kuboard v3（第 12 册）** | **Rancher v2.9（本册）** |
| --- | --- | --- |
| **核心定位** | **轻量单/少集群可视化排障与教学运维面板** | **企业级多集群统一治理与生命周期管理平台** |
| **界面与中文体验** | **原生全中文**，卡片分层，初学者零门槛 | 英文为主（有中文包），概念偏平台工程级 |
| **部署架构** | **集群外单 Docker 容器**（装在 `k8s-mgr`，集群挂了也能救火） | **集群内高可用 Deployment**（3 副本 + `cert-manager` + 内置 Fleet） |
| **资源占用** | 极低（实测 **~376 MiB RAM**） | 较高（单副本 `1Gi–3Gi`，叠加 `fleet`/`webhook`/`cert-manager` 约 **3–5 GiB**） |
| **身份与 SSO** | 内置账号 + K8s SA Token 双阶段授权 | **原生企业 SSO**：AD / LDAP / SAML / OIDC / Keycloak / GitHub |
| **权限抽象层级** | 直接映射 K8s RBAC（ClusterRole / Role） | 抽象出 **`Project`（跨多命名空间项目）** + 全局角色，更贴合公司组织架构 |
| **GitOps 与批量分发** | 不内置（需另接 Argo CD） | **内置 Fleet**，一条 Git 仓库可批量向 100 个边缘 k3s / 云集群推应用 |
| **集群创建与升级** | 不负责造集群（仅纳管） | **支持一键创建/升级/备份** RKE2 / k3s / EKS / GKE / AKS |
| **合规安全扫描** | 无内置 CIS 扫描 | **内置 CIS Benchmark 安全基线扫描** + 集群策略模板 |
| **最佳实践场景** | **中小团队、开发联调、单集群排障与零基础教学** | **中大型企业、多云/混合云几十上百集群统一管控与合规审计** |

> **组合拳用法**：不少团队在真实生产里甚至会**双开**：平台团队用 **Rancher** 做多集群纳管、SSO 和 Fleet 基线分发；一线开发与值班 SRE 仍用 **Kuboard v3**（绑定只读/限定命名空间 SA）秒级看 Pod 日志和进容器排障！

![Kuboard v3 vs Rancher v2.9 vs Argo CD 定位对照矩阵](../docs/images/17g_kuboard_vs_rancher_positioning.png)

> **红框 ①②③ 导读**：① **Kuboard v3（左）**：集群外单容器仅 `~376 MiB`，主打单/少集群中文值班秒级排障；② **Rancher v2.9（中）**：集群内中台（`3–5 GiB`），负责多云纳管、企业 SSO、Project RBAC 与 CIS 合规扫描；③ **Argo CD（右）**：专攻声明式 GitOps 持续交付与漂移自愈，三者分工正交、可双开/三开协同！

---

## 八、GUI ↔ CLI 对照表与常见踩坑急救包

### 8.1 GUI ↔ CLI 运维对照表

| 运维动作 | Web UI 操作（Harbor / Rancher） | 等价 CLI / API 命令 |
| --- | --- | --- |
| 查看 Harbor 项目列表 | Harbor 左侧「项目」 | `curl -u "admin:${HARBOR_PASS}" http://127.0.0.1:18085/api/v2.0/projects` |
| 创建公开镜像项目 | `+ 新建项目` → 勾选公开 | `curl -u "admin:${HARBOR_PASS}" -X POST .../api/v2.0/projects -d '{"project_name":"kubeforge","metadata":{"public":"true"}}'` |
| 触发某镜像 Trivy 扫描 | 项目 → 镜像仓库 → 选中 tag →「扫描」 | `curl -X POST .../api/v2.0/projects/kubeforge/repositories/<repo>/artifacts/<tag>/scan` |
| 查看 Harbor 各组件健康度 | 系统管理 → 配置/状态 | `kubectl -n harbor get pods` |
| 读取 Rancher 初始口令 | 欢迎页提示命令 | `kubectl get secret -n cattle-system bootstrap-secret -o go-template='{{.data.bootstrapPassword\|base64decode}}{{"\n"}}'` |
| 查看 Rancher 内置 Chart 安装进度 | 集群详情 → Apps | `kubectl -n cattle-system get pods -l 'job-name'` 或 `kubectl -n cattle-fleet-system get pods` |
| 导出纳管集群导入清单 | Rancher → Cluster Management → Import | 界面复制 `curl --insecure -sfL https://.../v3/import/xxx.yaml \| kubectl apply -f -` |

### 8.2 踩坑急救包

| 报错现象 | 根因定位 | 修复方案 |
| --- | --- | --- |
| `harbor-jobservice` 启动初期 `CrashLoopBackOff` | 并行冷启动竞态（`core`/`redis` 尚未 Ready）或 `CORE_SECRET` 变更 | 执行 `kubectl -n harbor logs deploy/harbor-jobservice --previous` 核实；等待依赖就绪自动恢复 |
| 推送到 Harbor 报错 `http: server gave HTTP response to HTTPS client` | 实验版关闭了 TLS，而 Docker/containerd 默认强制 HTTPS | 生产必配 TLS + 合法证书；仅本地实验可在 Docker daemon `insecure-registries` 中临时加入 `127.0.0.1:18085` |
| 安装 Rancher 报错 `failed calling webhook ... cert-manager` | 未安装前置依赖 `cert-manager` 或 Webhook 尚未 Ready | 先部署 `jetstack/cert-manager` 并 `rollout status` 确认 3 个 Deployment 全绿 |
| Rancher Pod 反复重启 `OOMKilled (Exit 137)` | 内存 `limits` 给太小（例如只给了 `512Mi`） | 对照 `rancher-values.yaml` 将 `requests` 设为 `1Gi`、`limits` 设为 `3Gi` |
| Harbor 重启后刚推送的镜像全没了 | `harbor-values.yaml` 中 `persistence.enabled: false`（实验模式） | 长期保留镜像需改为 `true` 并指定 `storageClass` 或对接外部 GCS/S3/Ceph RGW 对象存储 |
| 误把实验占位密码当生产密码上线 | 直接照搬 `Harbor12345` / `kubeforge-rancher-init` | 生产**必须**通过 `--set` / ExternalSecrets / Secret Manager 注入 ≥ 16 位随机强口令并启用 MFA/SSO |

---

## 九、清理指南（释放内存，为第 18 册腾出空间！）

Harbor（8 个 Pod）+ Rancher（含 Fleet 与 `helm-operation`）+ `cert-manager` 合起来占用了不少内存。完成实验后建议及时卸载：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 卸载 Rancher 与命名空间
helm uninstall rancher -n cattle-system 2>/dev/null || true
kubectl delete namespace cattle-system --ignore-not-found --wait=false

# 2. 卸载 Harbor 与命名空间
helm uninstall harbor -n harbor 2>/dev/null || true
kubectl delete namespace harbor --ignore-not-found --wait=false

# 3. 确认第 18 册不依赖 cert-manager 后再清理 cert-manager
#    （注意：若集群中其他服务仍依赖 cert-manager 签发证书，请保留！）
helm uninstall cert-manager -n cert-manager 2>/dev/null || true
kubectl delete namespace cert-manager --ignore-not-found --wait=false

# 4. 清理本机残留的 port-forward 进程
pkill -f "port-forward.*18085" 2>/dev/null || true
pkill -f "port-forward.*18444" 2>/dev/null || true
```

---

## 本章高频面试真题与深挖追问

### Q1. Harbor 有哪些核心组件？推送一个镜像时请求是怎么流转的？
> **满分答法**：「8 个运行组件：`nginx`、`portal`、`core`、`registry(含 registryctl)`、`database(PG)`、`redis`、`jobservice`、`trivy`。`docker push` 时：请求进 `nginx` `/v2/*` → 转 `registry` → 无 Token 返 `401` 指向 Auth → 客户端携 Robot/账密找 `core` 查 PG 验权签发短期 JWT → 携 JWT 推 `registry` 落盘层 → 触发 `core` 写审计并经 `redis` 通知 `jobservice` 调 `trivy` 扫 CVE 及推 Webhook。」
>
> **面试官连环追问**：实测刚部署完 `harbor-jobservice` 出现 `CrashLoopBackOff` 怎么排查？
> - **追问要点**：① 先用 `kubectl -n harbor logs deploy/harbor-jobservice --previous` 看真实报错；② 核查 `core` / `redis` / `database` 是否处于冷启动初始化竞态（并行拉起前 40s 常见，退避后自愈）；③ 检查多次 `helm upgrade` 是否误覆盖导致 `CORE_SECRET` / `JOBSERVICE_SECRET` 不一致或只读卷权限报错。

### Q2. Harbor 和公有云托管仓库（Artifact Registry / ECR / ACR）怎么选型？怎么防 Docker Hub `429` 限流？
> **满分答法**：「单公有云小团队追求免运维与 IAM 原生直拉选云托管；**多云/混合云、金融政企离线内网、跨仓复制、P2P 预热与免费内置 Trivy 门禁**选 Harbor（生产应剥离内置 PG/Redis 改接托管 RDS/Redis，后端接 S3/GCS/Ceph RGW 对象存储实现无状态化）。」
>
> **面试官连环追问**：内网集群频繁触发 Docker Hub 拉取限流 `429 Too Many Requests` 怎么用 Harbor 彻底解决？
> - **追问要点**：在 Harbor 配置 **Proxy Cache（上游代理缓存项目）** 对接 Docker Hub 并填认证凭证，工作负载改为从内网 `harbor.xxx/dockerhub-proxy/library/alpine:3.20` 拉取——首次穿透缓存，后续全部内网高速复用，兼顾加速、省外网流量与免疫上游抖动。

### Q3. Harbor 的垃圾回收（GC）为什么重要？直接删 tag 磁盘空间会立刻释放吗？
> **满分答法**：「**不会立刻释放！** 删除 UI 上的 tag 只是软删除 Manifest 引用（多个镜像可能共享同一个底层 Blob Layer）。必须搭配 **Tag Retention（保留策略）** 自动淘汰旧测试包，并低峰期执行 **GC 垃圾回收**（勾选删除未标记构件 `untagged artifacts`），才能扫描回收孤儿 Blob 真正释放磁盘。」
>
> **面试官连环追问**：执行 GC 时会对线上业务或 CI 流水线造成什么影响？生产怎么规避？
> - **追问要点**：老版本或非在线 GC 期间仓库可能短暂进入只读模式，阻塞 CI `docker push`。生产务必排程在业务低峰期（如每周日凌晨 `03:00`），并先用 `Dry Run` 试运行 Tag 保留策略防止误删在线回滚所需的 `v*` 镜像！

### Q4. CI/CD 流水线访问 Harbor 应该用什么账号？为什么？
> **满分答法**：「绝不使用 `admin` 或个人账号，必须使用 **项目级 Robot 机器人账号**（如 `robot$kubeforge+ci-pusher`），按最小权限仅授予目标项目的 `pull`/`push`/`scan` 并设过期轮换周期（如 90 天），凭据加密存入 K8s `docker-registry` Secret / Secret Manager；同时对生产 `v*` 标签开启 **不可变标签（Immutable）** 与 **Trivy Critical 漏洞阻断拉取** 门禁。」
>
> **面试官连环追问**：为什么本地实验 `harbor-values.yaml` 关了 TLS，生产却严禁到处配 `insecure-registries`？
> - **追问要点**：HTTP 明文传输会让 Robot Token 和镜像内容暴露在中间人窃听/篡改风险下，且新集群扩容节点时手工改每台 containerd `insecure-registries` 极难维护。生产必须配合法域名 + HTTPS TLS 证书（可由 `cert-manager` 自动签发续期）。

### Q5. 为什么安装 Rancher v2.9 之前必须先装 `cert-manager`？内网无公网 IP 集群怎么纳管？
> **满分答法**：「Rancher 依赖大量 Validating/Mutating Admission Webhook，而 API Server 调用 Webhook 强制校验 HTTPS TLS 证书。`cert-manager`（含 `cainjector`）负责自动签发私钥/证书并注入 CA Bundle。安装完成后会自动拉起 3 个 `helm-operation-*` 作业安装内置 `webhook` 和 `fleet` Chart（千万别误删！）。」
>
> **面试官连环追问**：被纳管的公司内网 `k3s` 集群没有公网 IP，防火墙需要开公网入站端口吗？
> - **追问要点**：**不需要任何入站端口！** 下游集群部署的 `cattle-cluster-agent` 会**主动向 Rancher 控制面出站建立 TCP `:443` HTTPS/WSS 反向长连接隧道**，机房侧仅需放行出站 `443` 访问 Rancher 域名即可安全纳管。

### Q6. Rancher、Kuboard 和 Argo CD 分别解决什么问题？生产高可用怎么改造？
> **满分答法**：「三者正交不冲突：**Rancher** 负责多集群纳管、企业 SSO、Project 三层 RBAC、CIS 合规扫描与生命周期；**Kuboard v3** 负责集群外轻量中文单集群秒级排障；**Argo CD** 负责应用层 GitOps 声明式交付与漂移自愈。实际生产常打“Rancher 管底座与 SSO + Argo CD/Fleet 管应用 + Kuboard/k9s 快速查障”组合拳。」
>
> **面试官连环追问**：把本册实验版 Harbor 和 Rancher 升级到生产高可用（HA），最小改造清单是什么？
> - **追问要点**：**Harbor HA**：外置高可用 PG + Redis、`core/portal/registry/jobservice` 扩至 ≥2 副本、镜像存 S3/GCS/Ceph RGW 对象存储 + 前挂 HTTPS LB；**Rancher HA**：`replicas: 3` + 合法 TLS 证书 + 外部 LB + 定期启用 `rancher-backup` Operator 备份至对象存储。

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 场景 | 执行命令 | 费用与进度影响 |
| --- | --- | --- |
| **隔夜休眠（明天继续第 18 册）** | `bash scripts/pause_lab.sh --detach-lb` | 节点池缩 **0** + 停 `k8s-mgr`，保留命名空间与状态，算力 **`$0/h`**！ |
| **次日快速续学** | `bash scripts/resume_lab.sh --chapter 18` | 约 **2 分钟**恢复 `standard`（4C/16G）集群。 |
| **跨周销毁（彻底归零）** | `bash scripts/lab_profile.sh down harbor` / `down rancher` → `bash scripts/down_gke.sh` + `python scripts/cleanup_gcp_api.py` | 清除重型平台与 GKE 资源，账单彻底归 **`$0/h`**！ |

---

## 十一、本册完成自检清单

- [ ] 能用自己的话向初学者讲清 Harbor 8 个组件（`nginx/portal/core/registry/db/redis/jobservice/trivy`）的协作链路；
- [ ] 已在 Harbor 中创建 `kubeforge` 公开项目，并理解项目级 Robot 账号与 Trivy 漏洞阻断门禁；
- [ ] 已核验 `harbor-values.yaml` 与 `rancher-values.yaml` 中的占位口令，明确标注 **「仅实验占位值，生产必改」**；
- [ ] 能准确排查 `harbor-jobservice` 冷启动 `CrashLoopBackOff` 并理解 Rancher `helm-operation-*` Pod 的职责；
- [ ] 能从定位、资源占用、SSO、Project、Fleet 与场景 6 个维度对比 Rancher v2.9 与第 12 册 Kuboard v3；
- [ ] 实验完毕已卸载多余 Helm Release 并清理本地 `port-forward` 进程。

---

> **下一站预告**：仓库（Harbor）与多集群管家（Rancher）已经就位！接下来进入 [第 18 册：Tekton 架构与声明式持续集成实战](./18-云原生CICD流水线引擎_Tekton架构与声明式持续集成实战.md)，用 **“零常驻 Slave + 无特权 Kaniko 构建 + 零 `cluster-admin` 协同 Argo CD”** 打造下一代云原生 CI 流水线！
>
> **导航**：← 上一册：[第 16 册：Kubernetes 扩展机制——Operator 架构原理与自定义控制器实战](./16-Kubernetes扩展机制_Operator架构原理与自定义控制器实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 18 册：云原生 CI/CD 流水线引擎——Tekton 架构与声明式持续集成实战](./18-云原生CICD流水线引擎_Tekton架构与声明式持续集成实战.md) →
