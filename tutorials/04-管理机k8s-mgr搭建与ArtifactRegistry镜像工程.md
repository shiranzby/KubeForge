# 第 04 册：管理机 `k8s-mgr` 搭建与 Artifact Registry 镜像工程

> **导航**：← 上一册：[第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 05 册：GKE 集群创建、节点池运维与日常集群管理](./05-GKE集群创建_节点池运维与日常集群管理.md) →
>
> **KubeForge 全链路位置**：**第 4 站（堡垒机与不可变镜像工厂）** · 上一站：[03 双层权限](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) → 本站产出：`k8s-mgr` 管理机与 Artifact Registry 镜像仓库 → 下一站：[05 GKE 集群创建](./05-GKE集群创建_节点池运维与日常集群管理.md)
>
> **本册对应里程碑**：`G1`–`G3`（L5 CI 构建机、制品库与不可变镜像） · **预计学习时长**：90–120 分钟 · **包含标注图**：**24 张**（含真实中文控制台实拍标注截图、界面分区导览与原理/排障图解）
> **适合人群**：Kubernetes / 云原生零基础入门者（从“为什么不能直接在我 Windows 电脑上敲所有命令”讲起）
> **本册学完你能独立做到**：用 `gcloud` 创建低成本管理机 `k8s-mgr` 并打通 **7 条安全 SSH `-L` 加密隧道（含 Kuboard `:10088` 避开 Chrome `ERR_UNSAFE_PORT`）**、在 Ubuntu 24.04 上装齐 Docker / `kubectl` / `gke-gcloud-auth-plugin` / Helm / Trivy / Argo CD CLI / Jenkins LTS、配置 Artifact Registry 免密认证、逐行读懂非 root 多阶段 `Dockerfile`、用免费 Trivy 替代付费扫描执行漏洞门禁，并掌握基于 `sha256` Digest 的不可变镜像全链路追踪。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册完成管理机 `k8s-mgr`、工具链、非 root 多阶段镜像构建与 Artifact Registry 推送。

| 类别 | 仓库路径 / 镜像 | 固定版本 / 标签 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **管理机初始化脚本** | `scripts/bootstrap_mgr.sh` | Ubuntu 24.04 x86_64 | [bootstrap_mgr.sh](../scripts/bootstrap_mgr.sh) |
| **管理机 Compose 编排** | `deploy/mgr/docker-compose.yaml` | Jenkins + Kuboard | [docker-compose.yaml](../deploy/mgr/docker-compose.yaml) |
| **定制 Jenkins 镜像** | `jenkins/Dockerfile` | 基于 `lts-jdk17` | [jenkins/Dockerfile](../jenkins/Dockerfile) |
| **前端 & 后端 Dockerfile** | `app-v1-nginx/Dockerfile` · `app-go/Dockerfile` | `v1.0.0/v1.0.1` · `v2.0.0–v2.2.0` | [Nginx Dockerfile](../app-v1-nginx/Dockerfile) · [Go Dockerfile](../app-go/Dockerfile) |
| **基础镜像** | `nginx` / `golang` / `alpine` | `1.27-alpine` / `1.23-alpine` / `3.20` | [Docker Hub Nginx](https://hub.docker.com/_/nginx) · [Go](https://hub.docker.com/_/golang) · [Alpine](https://hub.docker.com/_/alpine) |
| **CI 镜像** | `jenkins/jenkins` | `lts-jdk17` | [Docker Hub Jenkins](https://hub.docker.com/r/jenkins/jenkins) |
| **CLI 官方下载** | `kubectl` · `Helm 3` · `Trivy` · `Argo CD CLI` | `v1.36.x` / `v3.22.2` / `v0.77.0` / `v3.6.x` | [kubectl](https://kubernetes.io/docs/tasks/tools/) · [Helm Releases](https://github.com/helm/helm/releases) · [Trivy Releases](https://github.com/aquasecurity/trivy/releases) · [Argo CD Releases](https://github.com/argoproj/argo-cd/releases) |

---

## 一、大白话导读：为什么要单独建一台管理机 `k8s-mgr`？

### 1.1 生活类比：远程指挥建筑工地，别从家里搬砖过去

假设你在美国爱荷华州（GCP `us-central1-a` 机房）承包了一栋写字楼（你的 GKE 集群）。现在你面临两种干活方式：

- **方案 A（全装在你自己的 Windows 笔记本上）**：每改一行代码，你都要在家里打好包装（构建镜像），再花好几分钟顺着跨国快递（校园网/家用宽带 + 代理）把几十上百 MB 的包裹寄到美国机房；一旦你合上笔记本睡觉，CI 流水线也跟着断了。
- **方案 B（在工地门口租一间「现场总控板房」= `k8s-mgr`）**：你在同一个美国机房租一台便宜的 Linux 小机器（`e2-medium`，2 核 4G，开机约 `$0.033/h`）。所有设计图（代码）用几十 KB 传进去，**打包、安检（Trivy）、入库（Artifact Registry）、发车（`kubectl`/`helm`）全部走 Google 机房内网千兆专线**，秒级完成！练完点一下 `Stop`，板房租金（计算费 + 临时公网 IP 费）立刻归 `$0.00`，只保留 30GB 标准盘存工具。

```mermaid
flowchart LR
    PC["你的 Windows 笔记本 (PowerShell + Chrome)"] -- "SSH 密钥加密通道 + 7 条 -L 隧道" --> MGR["管理机 k8s-mgr (e2-medium, Ubuntu 24.04)"]
    subgraph GCP["GCP us-central1 内网 (免跨区流量费)"]
        MGR -- "内网高速 docker push" --> AR["Artifact Registry (kube-forge)"]
        AR -- "内网拉取不可变 Digest" --> GKE["GKE 集群 k8s-learn-gke (2x e2-standard-2)"]
        MGR -- "kubectl / helm / argocd" --> GKE
    end
```

### 1.2 本机直干 vs `k8s-mgr` 管理机对比

| 对比维度 | 在 Windows 本机直接构建推镜像 | 在同区域 `k8s-mgr`（`us-central1-a`）操作 |
| --- | --- | --- |
| **镜像推送速度** | 跨洋网络 + 代理上传 100MB 镜像易超时中断 | **Google 内网千兆推拉 Artifact Registry，秒级完成** |
| **CPU / OS 架构** | 本机需装 Docker Desktop（吃 4G+ 内存且套 WSL2） | 原生 Linux `x86_64`，与 GKE 节点架构 100% 一致 |
| **CI/CD 与面板常驻** | 关机或休眠就断流水线 | 可同时托管 Jenkins LTS（`:8080`）与 Kuboard v3（`:10088`） |
| **故障隔离** | — | 集群挂了，`k8s-mgr` 依然活着，还能连 API Server 救火 |
| **成本控制** | — | `e2-medium` 约 `$0.033/h`，**练完 Stop 后计算/IP 费归 `$0.00`**，工具永久留在 30GB `pd-standard` 盘 |

### 1.3 真实红框截图手把手导航：在 GCP 控制台认识 `k8s-mgr`

**执行环境**：`[GCP 网页控制台点击路径]`
`左上角确认项目为 k8s-learn → 导航菜单 → Compute Engine → 虚拟机实例`

![GCE 实例列表标注图](../docs/images/05_gce_instances_annotated.png)

请按图上的红色编号 `① → ② → ③` 逐一核对：

1. **红框 ①（`GKE 自动托管的 2 台 Spot 节点（删集群后消失）`）**：列表里两台以 `gke-k8s-learn-gke-spot-pool-` 开头的虚拟机（`1q4t` 与 `wf9q`，均在 `us-central1-a`）是 GKE 集群创建后自动拉起来的 Worker 节点。**新手红线：严禁在这个页面手工点“停止”或“删除”它们！** GKE 控制器发现节点少了会立刻又给你拉起新的，正确回收方式是去 GKE 页面删集群（或跑 `scripts/down_gke.sh`）。
2. **红框 ②（`管理节点 k8s-mgr（练完可停止省钱）`）**：这台就是我们的“现场总控板房”——独立的 `e2-medium`（Ubuntu 24.04 LTS），不在 GKE 管辖范围内，平时所有 Docker 构建、Trivy 扫描、`helm` 部署、Kuboard 与 Jenkins 都跑在它里面。
3. **红框 ③（`网页一键 SSH 登录 k8s-mgr`）**：应急时可以直接点这个 `SSH` 按钮，在浏览器里弹出一个临时黑框终端；但**日常学习强烈建议用下文 PowerShell SSH 命令**，因为只有本地 SSH 才能顺手传文件和搭建 `-L` 加密隧道。

> **小贴士**：你在以后重新建集群时，如果节点名字里看到的是 `default-pool` 而不是 `spot-pool`，别慌！第 05 册会专门解释这是因为 `scripts/up_gke.sh` 没有显式传 `--node-pool` 参数，GKE 就用默认名 `default-pool` 命名。

![【云端实拍标注】运行中 VM 实例列表（k8s-mgr 与双 GKE Spot 节点）](../docs/images/04h_real_vm_list_running.png)

**实拍核验与点击要点**：
- **① 2 台 GKE 托管 Spot 节点**：同在 `us-central1-a`，内网 IP 为 `10.10.0.13` / `10.10.0.14`，外部 IP 为 `136.80.89.176` / `136.116.238.218`，由节点池托管请勿手动停机。
- **② 独立管理机 `k8s-mgr`**：内网 IP `10.10.0.2`、临时外部 IP `35.208.182.245`，右侧直供 `SSH` 入口与实例菜单。
- **③ 关停省钱边界**：日常下课只停止 `k8s-mgr`；GKE 节点务必通过 `pause_lab.sh` 或节点池 `resize 0` 缩容，否则节点池会自动把被停的 VM 拉起来。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 VM 列表启停按钮、临时 IP 变化与 SSH 入口分区，与上方云端实拍相互对照。

![VM 实例列表页启停按钮、临时外部 IP 与 SSH 入口导览](../docs/images/04h_vm_list_start_stop_webui.png)

**看图导览与操作要点**：

- **① 顶部「启动 / 停止 / 重置」按钮**：下课省钱时**只勾选 `k8s-mgr`** 再点「停止」；停机后计算与临时公网 IP 费归 `$0.00/h`，30GB 工具盘与 Docker 卷全部保留。
- **② 临时外部 IP 与行末 SSH**：每次 `Stop -> Start` 后临时公网 IP 都会变化，开机务必用 `gcloud compute instances describe k8s-mgr` 重取最新 `$MGR_IP`；右侧 `SSH` 按钮适合应急排查。
- **③ 忽略 `gke-*` 自动托管节点**：GKE 节点在此页手动停止会被控制器立刻重建，正确扩缩/销毁入口在 GKE 集群页面（或 `scripts/down_gke.sh`）。

---

## 二、创建 `k8s-mgr`、配置 SSH 密钥与 7 条安全 `-L` 隧道


![SSH 密钥对生成与本机 vs k8s-mgr 双终端分工图](../docs/images/04f_ssh_keypair_and_dual_terminal_sop.png)

> **图解导读**：初学者 90% 的报错源于“命令贴错了窗口”——`pause_lab.sh` / `resume_lab.sh` / `cleanup_gcp_api.py` 与 PowerShell 7 端口隧道必须在**本机窗口**跑；`docker` / `kubectl` / `helm` 在 **`k8s-mgr` SSH 窗口**跑。

### 2.1 生活类比：SSH 密钥 = 机械钥匙 + 锁芯；`-L` 隧道 = 给内网仪表盘挖一条私密地下通道

- **SSH 密钥对（`ed25519`）**：**公钥（`.pub`）**是装在 `k8s-mgr` 门上的“锁芯”，可以放心贴给云平台；**私钥（无后缀文件）**是揣在你口袋里的“唯一钥匙”，**永远不要提交到 Git、发微信或贴给别人！**
- **SSH `-L` 本地端口转发**：Jenkins、Kuboard、Grafana 这些控制台都是“超级总闸”，绝不能直接开在公网上让黑客撞密码。`-L 10088:127.0.0.1:10088` 的意思是：“请帮我在本机 Chrome 和 `k8s-mgr` 之间拉一条 SSH 加密暗管——我访问**我自己电脑**的 `127.0.0.1:10088`，流量就偷偷通过 SSH 暗管钻进 `k8s-mgr` 的 `127.0.0.1:10088`。”防火墙只需要开一个 `22` 端口！

```mermaid
flowchart LR
    B["本机 Chrome (127.0.0.1:10088 / 8080 / 13000 ...)"] --> L["SSH 客户端 (-L 本地端口监听)"]
    L -- "公网仅过 TCP 22 (SSH 密钥加密)" --> S["k8s-mgr sshd (127.0.0.1)"]
    S --> K["Kuboard v3 (:10088)"]
    S --> J["Jenkins LTS (:8080)"]
    S --> P["kubectl port-forward 进程 (:13000 / :18080 / :18443 / :19090 / :19093)"]
    P --> GKE["GKE 内网 Service (Grafana / Go API / Argo CD / Prometheus / Alertmanager)"]
```

### 2.2 生成 SSH 密钥并创建 `k8s-mgr`（复现用，本环境已建好）

**执行环境**：`[本机 Windows PowerShell]`（提示符 `PS C:\...>`，换行符用反引号 `` ` ``，命令串联用 `;`）

```powershell
# 1. 若你还没有专用密钥，生成一对 ed25519 密钥（回车跳过 passphrase 或设一个自己记得的口令）
#    本环境已存在 "$env:USERPROFILE\.ssh\id_k8s_learn"，如复用则跳过这一行！
if (-not (Test-Path "$env:USERPROFILE\.ssh\id_k8s_learn")) {
  ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\id_k8s_learn" -C "k8s-learn-key"
}

# 2. 确认公钥文件存在（注意：传给 GCP 的是 .pub 公钥，绝不是私钥！）
Get-Content "$env:USERPROFILE\.ssh\id_k8s_learn.pub"

# 3. 创建管理机 k8s-mgr（自定义子网、最小权限服务账号、Standard 网络层、30GB 标准盘）
gcloud compute instances create k8s-mgr `
  --project=k8s-learn-shy `
  --zone=us-central1-a `
  --machine-type=e2-medium `
  --network-interface="subnet=k8s-learn-subnet,network-tier=STANDARD" `
  --tags=k8s-mgr `
  --image-family=ubuntu-2404-lts-amd64 `
  --image-project=ubuntu-os-cloud `
  --boot-disk-size=30GB `
  --boot-disk-type=pd-standard `
  --service-account="k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com" `
  --scopes=cloud-platform `
  --metadata-from-file="ssh-keys=$env:USERPROFILE\.ssh\id_k8s_learn.pub"

# 4. 查询当前分配到的临时公网 IPv4（注意：每次 Stop 后再 Start，临时 IP 会变！）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)"
Write-Host "k8s-mgr 当前公网 IP: $MGR_IP"
```

### 2.3 创建 VM 每个参数逐行掰开讲

| 参数 | 值 | 大白话作用 | 写错/漏写会怎样？ |
| --- | --- | --- | --- |
| `--project` | `k8s-learn-shy` | 指定把机器建在哪个项目 | 误建到别的项目导致网络找不到 |
| `--zone` | `us-central1-a` | 与 GKE 集群同可用区 | 跨区会产生内网流量费且延迟升高 |
| `--machine-type` | `e2-medium` | 2 vCPU / 4 GB 内存共享核性价比机型 | 选 `e2-micro`（1G）跑 Jenkins + Kuboard + Docker 构建会卡死 OOM |
| `--network-interface` | `subnet=k8s-learn-subnet,network-tier=STANDARD` | 挂进第 02 册的自定义子网并选标准网络层 | 默认走 `PREMIUM` 网络层流量单价更贵 |
| `--tags` | `k8s-mgr` | 给网卡贴标签，匹配 `k8s-learn-allow-mgr-ssh` 防火墙规则 | 漏贴则防火墙不放行 TCP 22，SSH 直接超时 |
| `--image-family` | `ubuntu-2404-lts-amd64` | 始终拉取 Ubuntu 24.04 LTS 最新安全补丁镜像 | 若选 arm64 镜像会与 GKE `amd64` 节点不兼容 |
| `--boot-disk-size` | `30GB` | 足够存放 Docker 缓存、Jenkins 卷、Kuboard 数据与 Helm 缓存 | 默认 10GB 拉完 3 个镜像和 Jenkins 就报 `no space left on device` |
| `--boot-disk-type` | `pd-standard` | 最便宜的 HDD 标准持久盘（`$0.04/GB/月`） | `pd-balanced`/`pd-ssd` 价格翻 2.5~4 倍 |
| `--service-account` | `k8s-mgr-sa@...` | 绑定第 03 册创建的最小权限身份 | 不绑会用权限过大的默认 Compute SA |
| `--scopes` | `cloud-platform` | 打开新版 IAM 全权交接开关 | 不写的话旧版 OAuth Scope 会误拦截 Artifact Registry / GKE API |
| `--metadata-from-file` | `ssh-keys=...pub` | 把公钥自动写入 VM 的 `~/.ssh/authorized_keys` | 若错传私钥文件，私钥会被明文写进项目元数据（严重安全事故！） |

> **新手高频疑惑：为什么 `--scopes=cloud-platform` 不等于给它最高权限？**
> 在 GCP 里，Access Scope 只是**十年前老式 OAuth 粗粒度总闸**；真正决定 `k8s-mgr` 能干什么的，是它身上绑定的 **`k8s-mgr-sa` 的 IAM Role**（权限取两者交集）。Google 官方最佳实践是一律打开 `--scopes=cloud-platform`，然后完全用第 03 册的 IAM 精细化控制最小权限！

![【云端实拍标注】创建管理机 VM 表单（机型家族与实时费率预估）](../docs/images/04g_real_create_vm_form.png)

**实拍核验与点击要点**：
- **① 区分 E2 与 N2 独立配额家族**：机型家族列表中 `E2` 与 `N2` 分属不同配额池；管理机 `k8s-mgr` 选 `e2-medium` 占 `2 E2_CPUS`，后续 `fullstack 8C/32G` GKE 节点池因此必须选 `N2`（`2 × n2-standard-4` Spot）。
- **② 核对右侧实时月费估算**：默认 `e2-medium`（2 vCPU + 4 GB 内存）+ 10 GB 平衡磁盘估价约 **`US$25.46/月`（`US$0.03/小时`）**，按秒计费，停机即归零算力费。
- **③ 牢记同区部署原则**：区域锁死 `us-central1`（爱荷华），与 Artifact Registry 和 GKE 保持同区免跨区流量费。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解创建 `k8s-mgr` 表单各必填项与启动盘选型字段，与上方云端实拍相互对照。

![Compute Engine 创建管理机 k8s-mgr 表单导览](../docs/images/04g_create_vm_k8s_mgr_webui.png)

**看图导览与操作要点**：

- **① 核对可用区与机型**：选与 GKE 同可用区的 `us-central1-a` 和 `e2-medium`（2 vCPU / 4 GB），避免 `e2-micro`（1 GB）运行 Jenkins + Kuboard + Docker 构建时 OOM。
- **② 启动盘选 `30GB pd-standard`**：镜像家族选 `ubuntu-2404-lts-amd64`（对齐 GKE `amd64` 架构），30GB 标准持久盘兼顾工具缓存空间与约 `$1.20/月` 的极低停机留存成本。
- **③ 核对网络标记与最小权限身份**：必须贴上 `k8s-mgr` 标签以放行 TCP 22 防火墙规则；绑定 `k8s-mgr-sa` 并将 Access Scope 设为 `cloud-platform`。
- **④ SSH 公钥只贴 `.pub`**：仅把 `id_k8s_learn.pub` 内容写入元数据，绝不要误贴无后缀私钥文件。

### 2.4 一条命令打通全部 7 条安全 `-L` 隧道（含 Kuboard `:10088` 避坑！）

**执行环境**：`[本机 Windows PowerShell]`（另开一个窗口专门挂隧道，我们叫它「本机隧道窗口」）

```powershell
# 第一步：每次开机后先动态获取 k8s-mgr 最新公网 IP（Stop 再 Start 后临时 IP 会变！）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)"

# 第二步：若本地还没有仓库，先执行 git clone（已有则跳过！）
# git clone https://github.com/shiranzby/KubeForge.git k8s-learn-gcp
# 同步本地项目代码到管理机（首次或改动本地文件后执行）
scp -r -i "$env:USERPROFILE\.ssh\id_k8s_learn" `
  "<你的仓库路径>\k8s-learn-gcp" "<VM_USER>@${MGR_IP}:~/k8s-learn-gcp"

# 第三步：打开 7 条本地加密端口转发隧道！
# （-N 表示只做端口转发不开 shell，黑框静悄悄停住是正常的，别按 Ctrl+C！）
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N `
  -L 10088:127.0.0.1:10088 `
  -L 8080:127.0.0.1:8080 `
  -L 13000:127.0.0.1:13000 `
  -L 18080:127.0.0.1:18080 `
  -L 18443:127.0.0.1:18443 `
  -L 19090:127.0.0.1:19090 `
  -L 19093:127.0.0.1:19093 `
  "<VM_USER>@${MGR_IP}"
```

**全套 7 条安全隧道端口总对照表**（全课程第 04–12 册通用）：

| 本机浏览器 / curl 地址 | 管理机目标端口 | 背后是什么服务？ | 谁在监听管理机端口？ | 首次使用分册 |
| --- | --- | --- | --- | --- |
| `http://127.0.0.1:10088` | `127.0.0.1:10088` | **Kuboard v3 中文可视化面板** | `k8s-mgr` Docker 容器（`kuboard`） | [第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) |
| `http://127.0.0.1:8080` | `127.0.0.1:8080` | **Jenkins LTS 持续集成** | `k8s-mgr` Docker 容器（`jenkins`） | 第 08 册 |
| `http://127.0.0.1:13000` | `127.0.0.1:13000` | **Grafana 监控大屏** | `kubectl port-forward svc/kube-prom-stack-grafana 13000:80` | 第 09 册 |
| `http://127.0.0.1:18080` | `127.0.0.1:18080` | **`kubeforge-go` API / `/metrics` / `/debug/fault`** | `kubectl -n kubeforge port-forward svc/kubeforge-go 18080:80` | 第 06 / 09 / 10 册 |
| `https://127.0.0.1:18443` | `127.0.0.1:18443` | **Argo CD GitOps 控制台** | `kubectl -n argocd port-forward svc/argocd-server 18443:443` | 第 08 册 |
| `http://127.0.0.1:19090` | `127.0.0.1:19090` | **Prometheus 指标与 PromQL** | `kubectl -n monitoring port-forward svc/...prometheus 19090:9090` | 第 09 册 |
| `http://127.0.0.1:19093` | `127.0.0.1:19093` | **Alertmanager 告警路由与静默** | `kubectl -n monitoring port-forward svc/...alertmanager 19093:9093` | 第 09 册 |

> **关键避坑：为什么 Kuboard 用 `10088`，绝对不要用网上常见的 `10080`？**
> Chrome / Edge / Firefox 浏览器内核默认将 TCP **`10080`** 列入高危禁用端口黑名单（防范 Amanda 历史漏洞与 NAT Slipstreaming 攻击）。如果你照抄老教程写 `-L 10080:127.0.0.1:10080`，浏览器会直接拒之门外并报：
> **`net::ERR_UNSAFE_PORT at http://127.0.0.1:10080/`**
> 改用本项目标准端口 **`10088`**（见 [`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh)），所有浏览器开箱直通！

另外，新开一个 PowerShell 窗口做日常交互式登录（用于敲命令）：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 日常交互式 SSH 登录（单独开窗口，和上面 -N 隧道窗口互不干扰）
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" "<VM_USER>@${MGR_IP}"
```

> **Windows 用户名提示**：上面的 `<VM_USER>` 取决于你 `~/.ssh/id_k8s_learn.pub` 末尾备注或 GCP metadata 里 `ssh-keys` 冒号前的用户名（格式为 `username:ssh-ed25519 AAAA...`）。如果不一致，SSH 会提示 `Permission denied (publickey)`。

![【云端实拍标注】管理机 k8s-mgr 详情页（停机按钮、SSH 与 Ubuntu 24.04 镜像）](../docs/images/04o_real_vm_detail_ssh.png)

**实拍核验与点击要点**：
- **① 顶部关停与修改入口**：点击顶部「关停」即可安全停机保留 30GB 工具盘；需要升降配或改标签时须先关停再点「修改」。
- **② 网页 SSH 应急入口**：中段提供 `SSH` 下拉按钮（适合本地密钥失效时应急排障，但无法建立 `-L` 本地端口转发隧道）。
- **③ 核验运行态与系统镜像**：基本信息栏确认状态「正在运行」、位置 `us-central1-a`、启动磁盘来源镜像为 **`ubuntu-2404-noble-amd64-v20261217`**。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解网页 SSH-in-Browser 与本地终端双窗口分工结构，与上方云端实拍相互对照。

![GCP Console 一键 SSH-in-Browser 与本地 Git Bash 双终端协同导览](../docs/images/04o_ssh_in_browser_terminal_webui.png)

**看图导览与操作要点**：

- **① 网页 SSH-in-Browser 的定位**：由 GCP 注入临时密钥免配本机私钥，最适合在本地报 `Permission denied` 时一键进机器救急，但**不支持挂载 `-L` 端口转发隧道**。
- **② 应急排查三板斧**：进网页黑框后优先核对 `~/.ssh/authorized_keys` 用户名、`sudo docker ps` 是否仅绑 `127.0.0.1`、以及 `df -h /` 的 30GB 磁盘余量。
- **③ 主力操作留在本地终端**：`scp` 传代码、7 条 `-L` 加密隧道（含 Kuboard `:10088`）、以及 `stop` / `pause_lab.sh` 必须在本地 Git Bash 或 PowerShell 执行。

---

## 三、在 `k8s-mgr`（Ubuntu 24.04）逐行安装全套云原生工具链

> 本环境 `k8s-mgr` 已按 [`scripts/bootstrap_mgr.sh`](../scripts/bootstrap_mgr.sh) 跑通以下全部安装；如需用声明式编排统一管理 Jenkins 与 Kuboard，也可直接参考 [`deploy/mgr/docker-compose.yaml`](../deploy/mgr/docker-compose.yaml) 与预装 CLI 的定制构建文件 [`jenkins/Dockerfile`](../jenkins/Dockerfile)。这里把每一行都拆开解释清楚，方便你理解每个工具在 K8s 体系里扮演什么角色。

### 3.1 工具链全家桶速览

| 工具 | 生活类比 | 在本项目中的实际用途 |
| --- | --- | --- |
| **`docker.io`** | 打包机 | 读取 `Dockerfile` 把代码打成 OCI 镜像，并运行 Jenkins / Kuboard 容器 |
| **`kubectl`** | K8s 遥控器 | 向 GKE API Server 发送增删改查指令的官方 CLI |
| **`gke-gcloud-auth-plugin`** | 自动换证助手 | 每次敲 `kubectl` 自动去向 GCP 申请短期 OAuth Token，避免保存永久密码 |
| **`helm`** | K8s 应用商店包管理器 | 把 10+ 个分散的 YAML（Deployment/HPA/PDB/NetPol/Redis）打包成一套模板一键安装升级 |
| **`trivy`** | 免费 X 光安检仪 | 扫描容器镜像里的 OS 包与 Go 依赖漏洞（CVE），替代 `$0.26/镜像` 的 GCP 付费扫描 |
| **`argocd` CLI** | GitOps 遥控器 | 查看 Argo CD 同步状态、手动触发 Sync/Diff/Rollback |
| **`jenkins/jenkins:lts-jdk17`** | 自动化流水线机器人 | 拉代码 → 编译 → Trivy 扫 → 推镜像 → 更新部署清单 |

![集群外管理机 k8s-mgr 内部容器、CLI 工具盘与挂载卷拓扑](../docs/images/04l_mgr_vm_toolstack_topology.png)

**看图导览与操作要点**：

- **① Docker 常驻容器层**：`kuboard`（`:10088->80`，避开 Chrome 禁用端口 `10080`）与 `jenkins`（`:8080->8080` / `:50000`）全部仅绑 `127.0.0.1`，绝不暴露 `0.0.0.0`。
- **② 原生 `x86_64` CLI 工具盘**：`kubectl`、`gke-gcloud-auth-plugin`、`helm`、`trivy`、`argocd` 与 `gcloud` 装在 30GB `pd-standard` 系统盘上，与 GKE 节点架构一致。
- **③ 凭据与持久化卷**：`kuboard_data`、`jenkins_home` 保证停机或重建容器不丢配置；`~/.docker/config.json` 与 `~/.kube/config` 均采用零明文短期令牌机制（注意 DooD 挂 `docker.sock` 仅限单人实验）。

### 3.2 逐段安装命令（含 Ubuntu 24.04 两个实测 apt 坑！）

**执行环境**：`[管理机 k8s-mgr 终端 A]`（`<VM_USER>@k8s-mgr:~$`）

```bash
# 先把从 Windows scp 上来的所有脚本转成 Linux LF 换行符，防 CRLF 报错！
find ~/k8s-learn-gcp -name "*.sh" -exec sed -i 's/\r$//' {} +

# 1. 安装基础依赖与 Docker Engine
sudo apt-get update -qq
sudo apt-get install -y -qq docker.io git curl jq apt-transport-https ca-certificates gnupg
sudo usermod -aG docker "$USER"
sudo systemctl enable --now docker
# 参数解读：
#   jq        - 在终端里漂亮格式化/提取 JSON（看 docker inspect / curl API 必备）
#   usermod   - 把当前用户加进 docker 组（需退出 SSH 重新登录一次才生效！）
#   enable --now - 设置开机自启并立刻启动 Docker 守护进程

# 2. 安装最新稳定版 kubectl（直接下官方二进制，避开 Ubuntu 默认源找不到包！）
KVER=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
curl -fsSL "https://dl.k8s.io/release/${KVER}/bin/linux/amd64/kubectl" -o /tmp/kubectl
sudo install -m 0755 /tmp/kubectl /usr/local/bin/kubectl
# 参数解读：
#   -f        - HTTP 4xx/5xx 时直接失败退出，不会把错误网页存成 kubectl！
#   -sS       - 静默下载但出错时打印原因
#   -L        - 跟随 302 重定向
#   install -m 0755 - 复制文件并赋予所有人可执行权限

# 3. 添加 Google Cloud 官方 apt 源并安装 gke-gcloud-auth-plugin（连 GKE 必装！）
sudo mkdir -p /usr/share/keyrings
curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg \
  | sudo gpg --dearmor --yes -o /usr/share/keyrings/cloud.google.gpg
echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
  | sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list >/dev/null
sudo apt-get update -qq
sudo apt-get install -y -qq google-cloud-cli-gke-gcloud-auth-plugin
# 说明：gpg --dearmor 把 ASCII 公钥转成二进制密钥环；signed-by 确保只信任这个源

# 4. 安装 Helm 3（生产可传 DESIRED_VERSION=v3.22.2 锁定小版本，见 https://github.com/helm/helm/releases）
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | DESIRED_VERSION=v3.22.2 bash

# 5. 安装 Trivy 免费容器漏洞扫描器（省掉 GCP $0.26/镜像的扫描费！可指定 v0.77.0，见 GitHub Releases）
curl -fsSL https://raw.githubusercontent.com/aquasecurity/trivy/main/contrib/install.sh \
  | sudo sh -s -- -b /usr/local/bin v0.77.0

# 6. 安装 Argo CD CLI（与集群端 Argo CD v3.6.7 保持主版本一致；latest 随上游漂移，建议按需锁 tag）
ARGOCD_VER="v3.6.7"
curl -fsSL -o /tmp/argocd \
  "https://github.com/argoproj/argo-cd/releases/download/${ARGOCD_VER}/argocd-linux-amd64"
sudo install -m 0755 /tmp/argocd /usr/local/bin/argocd

# 7. 启动 Jenkins LTS 容器（安全铁律：仅绑 127.0.0.1:8080，绝不暴露 0.0.0.0！）
if ! sudo docker ps -a --format '{{.Names}}' | grep -qx jenkins; then
  sudo docker run -d --name jenkins --restart unless-stopped \
    -p 127.0.0.1:8080:8080 \
    -p 127.0.0.1:50000:50000 \
    -v jenkins_home:/var/jenkins_home \
    -v /var/run/docker.sock:/var/run/docker.sock \
    jenkins/jenkins:lts-jdk17
fi
# 参数解读：
#   -p 127.0.0.1:8080:8080  - 仅管理机本机回环可连，靠 SSH -L 隧道访问
#   -p 127.0.0.1:50000:50000 - Jenkins Agent 通信端口，同样仅限本机
#   -v jenkins_home:/var/jenkins_home - 持久化作业/插件/历史，重启容器不丢配置
#   -v /var/run/docker.sock:... - DooD (Docker-outside-of-Docker)，注意生产需警惕宿主机提权风险！
```

### 3.3 实测标准输出与逐列判读

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
docker --version
gcloud --version | head -n 1
gke-gcloud-auth-plugin --version
kubectl version --client
helm version --short
trivy --version | head -n 1
argocd version --client --short
sudo docker ps --filter name=jenkins --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
```

实测输出基准（2026-12-22）：

```text
Docker version 29.1.3
Google Cloud SDK 596.0.0
Kubernetes v1.36.6-alpha+... (gke-gcloud-auth-plugin 596.0.1)
Client Version: v1.36.x
v3.22.2
Version: 0.77.0
argocd: v2.x.x+...

NAMES     IMAGE                       STATUS         PORTS
jenkins   jenkins/jenkins:lts-jdk17   Up 2 hours     127.0.0.1:8080->8080/tcp, 127.0.0.1:50000->50000/tcp
```

逐列判读 `docker ps`：
- `NAMES`：容器名字 `jenkins`，后续看日志直接 `sudo docker logs jenkins`。
- `IMAGE`：固定用 `lts-jdk17`（长期支持版），避免用飘忽不定的 `latest`。
- `STATUS`：`Up ...` 表示运行正常；若显示 `Restarting` 则是启动崩溃循环。
- `PORTS`：**最关键的安全检查列！** 必须是 **`127.0.0.1:8080->8080/tcp`**；如果你看到的是 `0.0.0.0:8080->8080/tcp`，说明监听在了所有网卡上，万一防火墙误放行就会被全网扫描器发现！

> **Ubuntu 24.04 两个实测踩坑提示**：
> 1. 直接 `sudo apt-get install kubectl google-cloud-cli-gke-gcloud-auth-plugin` 会报 `E: Unable to locate package`（因为 GCP Ubuntu 镜像预装的 `gcloud` 来自 snap，默认没有 Google apt 源）。按上面第 2–3 步分别拉官方二进制 + 添加 `packages.cloud.google.com` 源即可彻底解决。
> 2. Windows 编辑器默认保存 `CRLF (\r\n)` 行尾，Linux Bash 会把 `\r` 当成命令一部分，报 `syntax error near unexpected token` 或 `\r: command not found`！养成习惯：每次传完脚本先跑 `sed -i 's/\r$//' *.sh`。

---

## 四、Artifact Registry 企业级制品库与免密认证原理

### 4.1 生活类比：私家车库 + 人脸识别门禁

- **Artifact Registry（AR）**：相当于你在 GCP 机房内部租的一座「私家容器镜像车库」，**替代了已退役的旧版 `gcr.io`**。把镜像停在同区域 `us-central1`，GKE 节点来提车既飞快又**免跨区流量费**。
- **`credHelpers` 免密认证**：以前大家往 Docker Hub 推镜像要在电脑里存一个明文密码（Base64 一解码就能偷走！）；GCP 用的是“人脸识别闸机”——`docker push` 遇到 `us-central1-docker.pkg.dev` 时，立刻去问旁边的 GCE Metadata Server（`169.254.169.254`）：“帮我按 `k8s-mgr-sa` 身份开一张 1 小时后作废的临时通行证！”**磁盘上零明文密码！**

```mermaid
sequenceDiagram
    participant D as docker push
    participant C as ~/.docker/config.json
    participant G as docker-credential-gcloud
    participant M as GCE Metadata Server
    participant AR as Artifact Registry (us-central1)
    D->>C: 查 us-central1-docker.pkg.dev 凭据助手
    C-->>D: credHelpers -> "gcloud"
    D->>G: 调用 helper 获取令牌
    G->>M: 请求 k8s-mgr-sa 短期 OAuth Token
    M-->>G: 返回临时 Token (无磁盘私钥!)
    G-->>D: 返回授权头
    D->>AR: 携带临时 Token 上传镜像层
    AR-->>D: 200 OK + 返回不可变 sha256 Digest
```

### 4.2 真实红框截图手把手导航：Artifact Registry `kube-forge` 仓库

**执行环境**：`[GCP 网页控制台点击路径]`
`导航菜单 → Artifact Registry → 代码库 → 点击 kube-forge`

![Artifact Registry 标注图](../docs/images/04_artifact_registry_annotated.png)

请按图上的红色编号 `① → ② → ③` 逐一核对：

1. **红框 ①（`一键复制仓库地址`）**：点「复制路径」得到的标准格式是 **`<REGION>-docker.pkg.dev/<PROJECT_ID>/<REPO_NAME>`**，本项目即为 **`us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge`**。注意绝对不要再用老教程里的 `gcr.io/`！
2. **红框 ②（`已推送 OCI 镜像：kubeforge-go & kubeforge-nginx`）**：表格里记录了两个镜像包——`kubeforge-go`（Tier 2 Go API 微服务）和 `kubeforge-nginx`（Tier 1 Nginx 前端 / V1 静态服务）。点击任意一个就能进去看所有历史版本和 `sha256` 摘要（见下文 5.5 截图 `04b`）。
3. **红框 ③（`核对项目 k8s-learn-shy / us-central1 / kube-forge`）**：面包屑确认三要素——项目 `k8s-learn-shy`、位置 `us-central1`（必须和 GKE 同区域！）、格式 `Docker`、类型 `标准`。

### 4.3 创建仓库与配置 Docker 凭据助手

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. （复现用，本环境已建好）创建 Docker 格式标准仓库
gcloud artifacts repositories create kube-forge \
  --project=k8s-learn-shy \
  --location=us-central1 \
  --repository-format=docker \
  --description="KubeForge OCI container registry"

# 2. 为当前用户与 root（sudo docker）分别注册 gcloud 凭据助手
#    坑点提醒：如果你只配了当前用户没配 sudo，跑 sudo docker push 会报 unauthorized！
gcloud auth configure-docker us-central1-docker.pkg.dev --quiet
sudo gcloud auth configure-docker us-central1-docker.pkg.dev --quiet

# 3. 眼见为实：检查 ~/.docker/config.json 里没有任何明文密码！
cat ~/.docker/config.json
```

预期标准输出：

```json
{
  "credHelpers": {
    "us-central1-docker.pkg.dev": "gcloud"
  }
}
```

逐字段判读：
- 键 `"credHelpers"`：告诉 Docker“去哪个仓库就找哪个外挂助手要临时令牌”，而不是读不安全的 `"auths"` Base64 密码字段。
- `"us-central1-docker.pkg.dev": "gcloud"`：只对这个区域域名生效，调用本机预装的 `docker-credential-gcloud`。

![【云端实拍标注】创建 Artifact Registry Docker 私有仓库表单](../docs/images/04i_real_ar_create_repo.png)

**实拍核验与点击要点**：
- **① 格式与模式锁定**：格式选 **`Docker`**、模式选 **`标准`**，托管课程全部私有容器镜像。
- **② 位置类型选「区域」并锁定 `us-central1`**：与 GKE 集群及 `k8s-mgr` 同区，避开多区域额外存储与跨区拉取流量费用。
- **③ 加密与不可变标记**：保持「Google 管理的加密密钥」即可，生产仓库还可按需开启「不可变的映像标记」防止同 Tag 被静默覆盖。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解仓库命名、格式及区域字段位置说明，与上方云端实拍相互对照。

![Artifact Registry 创建 Docker 仓库表单导览](../docs/images/04i_ar_repo_create_webui.png)

**看图导览与操作要点**：

- **① 仓库名与格式**：名称填 `kube-forge`、格式选 `Docker`、模式选 `标准`，统一托管 `kubeforge-nginx` 与 `kubeforge-go` 镜像（替代已退役的 `gcr.io`）。
- **② 锁定区域 `us-central1`**：务必选「区域」并对齐 GKE 所在 `us-central1`，不要误选多区域（`us`），以免产生额外跨区存储与拉取费用。
- **③ 预留免费层与一键复制路径**：建库后配套「保留最新 5 版」清理策略稳居每月 **`0.5 GiB` 免费额度**，并复制标准地址 `us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge`。

---

## 五、容器镜像工程：OCI 层原理、多阶段 `Dockerfile`、Trivy 门禁与 Digest 追踪

### 5.1 大白话导读：什么是 OCI 镜像层（Layers）与不可变 `sha256` 摘要（Digest）？

- **镜像层（Layers）= 透明千层蛋糕**：`Dockerfile` 里每一条 `FROM` / `COPY` / `RUN` 指令都会烤出薄薄一层只读透明片（Layer），从上往下叠在一起就是完整的容器文件系统。**好处是极速复用**：如果你只改了一行 Go 代码，前面 `alpine` 基础层都不用重推，只上传变化的那一层！
- **Tag vs Digest = 「便利贴」 vs 「SHA-256 身份证指纹」**：
  - **`Tag`（如 `v2.1.0`、`latest`）**只是一张**可以随便撕下来重贴的便利贴**！今天贴在张三身上，明天张三犯错重编了一个同名 `v2.1.0` 覆盖上去，你就不知道线上的 `v2.1.0` 到底是上午那份还是下午那份了。
  - **`Digest`（如 `sha256:58b89c11aace...`）**是把整块千层蛋糕的所有内容丢进加密哈希算法算出来的**唯一指纹**——哪怕源码里只多了一个空格，Digest 就会彻底变样！

最严谨的 SRE 镜像全链路追踪公式（面试满分回答）：
> **`Git Commit SHA → OCI Labels + 语义化 Tag（绝不用 latest）→ Artifact Registry 不可变 sha256 Digest → Pod status.containerStatuses[].imageID`**

![多阶段构建、Trivy 免费门禁与不可变 Digest 全链路追踪图](../docs/images/04c_multistage_trivy_digest_flow.png)

> **图解速读**：把整个构建交付看作一条 6 站流水线——①② 在 `k8s-mgr` 完成双阶段瘦身至 `6.7 MB` 并钉死 `USER 10001`；③ 用本地免费 Trivy 替掉 `$0.26/镜像` 的 AR 付费扫描；④⑤ 借 `credHelpers` 免密走内网推入 AR 生成不可变 `sha256`；⑥ 线上出故障时反查 Pod `imageID` 秒级定位 Git Commit！

### 5.2 Tier 1：V1 Nginx `Dockerfile` 逐行掰开讲（非 root `UID 101`）

先看 `root :80` 改造为非 root `UID 101 :8080` 的安全三步对照：

```mermaid
flowchart LR
    OLD["旧写法（高危）<br/>USER root (UID 0)<br/>listen 80 · /var/run/nginx.pid"] --> S1["步骤 1：改监听非特权端口<br/>listen 8080 / EXPOSE 8080<br/>(UID 大于 1000 或 101 可绑定 >=1024)"]
    S1 --> S2["步骤 2：移交可写目录与 PID<br/>chown nginx:nginx 缓存与日志<br/>pid 改写到 /tmp/nginx.pid"]
    S2 --> S3["步骤 3：降权运行<br/>USER nginx (UID 101)<br/>兼容 runAsNonRoot: true"]
```

查看仓库真实文件 [`app-v1-nginx/Dockerfile`](../app-v1-nginx/Dockerfile)：

```dockerfile
FROM nginx:1.27-alpine

ARG APP_VERSION=v1.0.0
ARG GIT_SHA=dev

LABEL org.opencontainers.image.title="kubeforge-nginx" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.source="https://github.com/shiranzby/KubeForge"

COPY default.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html

RUN sed -i "s/__APP_VERSION__/${APP_VERSION}/g; s/__GIT_SHA__/${GIT_SHA}/g" /usr/share/nginx/html/index.html && \
    chown -R nginx:nginx /usr/share/nginx/html /var/cache/nginx /var/log/nginx /etc/nginx/conf.d && \
    touch /var/run/nginx.pid && chown nginx:nginx /var/run/nginx.pid && \
    sed -i 's|/var/run/nginx.pid|/tmp/nginx.pid|g' /etc/nginx/nginx.conf

USER nginx
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
```

逐行精讲表：

| 行 / 指令 | 大白话作用 | 如果新手写错会出什么故障？ |
| --- | --- | --- |
| `FROM nginx:1.27-alpine` | 锁定具体小版本 + 极简 Alpine 基础系统 | 写 `latest` 会导致某天重构建突然换了大版本破坏兼容 |
| `ARG APP_VERSION / GIT_SHA` | 仅在 `docker build` 期间生效的外部传参槽位 | 忘了传 `--build-arg` 则页面会显示默认 `v1.0.0` / `dev` |
| `LABEL org.opencontainers...` | 把版本、Commit SHA、源码地址刻在镜像元数据“铭牌”上 | 出线上事故时，运维从容器 `imageID` 反查不到对应哪次 Git 提交 |
| `COPY default.conf / index.html` | 拷贝配置文件与静态首页模板 | 注意：第 06 册 Helm 部署时还会用 ConfigMap 挂载覆盖 `default.conf` 开启 `/api/` 反代 |
| `sed -i "s/__APP_VERSION__/..."` | 构建期把首页里的占位符替成真实版本与 Git SHA | 网页显示 `__APP_VERSION__` 乱码占位符 |
| `chown -R nginx:nginx ...` + `pid` 改 `/tmp` | 把缓存/日志/PID 目录交给非 root 用户 `nginx`（UID `101`） | 切到 `USER nginx` 后启动秒退，报错 `open() "/var/run/nginx.pid" failed (13: Permission denied)` |
| `USER nginx` | 强制降权到 **UID `101`** 运行（不是 root `0`！） | 若留着 root，一旦 Nginx 被攻击漏洞突破，黑客在容器内就是管理员 |
| `EXPOSE 8080` | 声明监听 `8080`（非 root 进程无权绑定 `1024` 以下特权端口！） | 若写成 `listen 80;`，非 root 启动直接报 `bind() to 0.0.0.0:80 failed (13: Permission denied)` |
| `CMD ["nginx", "-g", "daemon off;"]` | 用 JSON **exec 数组格式**前台运行，让 Nginx 当容器 PID 1 | 少了 `daemon off;` Nginx 会转后台，容器以为任务做完立刻退出（`Completed`/`CrashLoopBackOff`）！ |

### 5.3 Tier 2：V2 Go API 多阶段 `Dockerfile` 逐行掰开讲（极小 6.7 MB 攻击面！）

![非 root 多阶段 Go Dockerfile 逐行解剖](../docs/images/04d_go_dockerfile_anatomy.png)

查看仓库真实文件 [`app-go/Dockerfile`](../app-go/Dockerfile)（注：当前 `v2.2.0` 已默认包含 `traceparent`/`sw8` 与 `/api/ai/diagnose` 诊断端点）：

```dockerfile
# ========== 第一阶段 builder：带着编译器把源码打成单个静态二进制 ==========
FROM golang:1.23-alpine AS builder
WORKDIR /src

COPY go.mod ./
RUN go mod download || true
COPY . .
RUN go mod tidy && CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

# ========== 第二阶段 运行态镜像：彻底扔掉 Go 编译器和源码！ ==========
FROM alpine:3.20
ARG APP_VERSION=v2.2.0
ARG GIT_SHA=dev

LABEL org.opencontainers.image.title="kubeforge-go" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.source="https://github.com/shiranzby/KubeForge"

RUN adduser -D -u 10001 appuser
COPY --from=builder /out/server /usr/local/bin/server
ENV APP_VERSION=${APP_VERSION} \
    GIT_SHA=${GIT_SHA} \
    PORT=8080 \
    ENABLE_DEBUG_FAULT=false

USER 10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

> **生活类比：造家具 vs 住房子**
> - 单阶段构建 = 搬家时把电锯、刨子、木屑全搬进新卧室（镜像几百 MB，漏洞一堆）。
> - **多阶段构建（Multi-stage）** = 在木工车间（`builder` 阶段）用 `golang:1.23-alpine` 把椅子打磨好，搬家时**只把成品椅子 `/out/server` 搬进干净极简的卧室（`alpine:3.20`）**！结果 `kubeforge-go:v2.1.0` 在 Artifact Registry 里**虚拟大小只有惊人的 `6.7 MB`！**

逐项关键参数精讲：
- `COPY go.mod ./` 写在 `COPY . .` 前面：利用 Docker **层缓存**——只要依赖没变，每次改代码重构建都不用重新下载 Go 包！
- `CGO_ENABLED=0`：禁用 C 动态链接库依赖，生成**纯静态二进制**，在任何干净 Linux 里都能独立跑起来。
- `-trimpath -ldflags="-s -w"`：`-trimpath` 抹除构建机绝对路径（防泄露 + 可复现）；`-s -w` 剥离符号表和调试信息，进一步瘦身约 30%。
- `adduser -D -u 10001 appuser` + **`USER 10001`**：**为什么写数字 `10001` 而不是用户名 `appuser`？** 因为 K8s Pod 里配了 `securityContext.runAsNonRoot: true`，**kubelet 在启动前只能校验纯数字 UID，看不到容器 `/etc/passwd` 里的用户名**！如果写 `USER appuser`，K8s 会报错 `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`！
- `ENABLE_DEBUG_FAULT=false`：**默认安全原则（Secure by Default）**，哪怕镜像误发生产，故障注入接口 `/debug/fault` 也是关闭状态（返回 `403`）。

![单阶段 Go 镜像与多阶段 distroless/alpine 体积与攻击面对比](../docs/images/04m_multistage_size_compare.png)

**看图导览与操作要点**：

- **① 单阶段 `~850 MB` 的代价**：把编译器、源码与 `gcc`/`curl`/包管理器全打包进运行态，攻击面极大、拉取慢，且推 1 个版本就撑破 AR `0.5 GiB` 免费层。
- **② 多阶段通用基线 `~18 MB`**：`builder` 阶段编译后仅把静态二进制拷入 `distroless`/`alpine`（附带 CA 证书），体积缩小约 98%，高危 CVE 骤降。
- **③ 本项目实测 `6.7 MB`**：`app-go/Dockerfile` 使用 `CGO_ENABLED=0 -trimpath -ldflags="-s -w"` + `alpine:3.20` + `USER 10001`，既极小又保留极简 `sh` 方便学习排障。

### 5.4 构建、本地冒烟测试、Trivy 免费安检与推送 `v2.0.0 / v2.1.0 / v2.2.0`

![镜像工程 build -> trivy scan -> push -> digest pin 四步闭环 SOP](../docs/images/04n_build_scan_push_step_guide.png)

**看图导览与操作要点**：

- **① Build + 冒烟**：传入 `APP_VERSION` 与 `GIT_SHA` 写入 OCI Labels，禁止 `latest`；推库前先本地起容器测通 `/healthz`。
- **② Trivy 免费安检**：在 `push` 前完成扫描拦截——学习期用 `--exit-code 0` 看报告，生产 CI 切为 `--exit-code 1` 硬阻断 `HIGH`/`CRITICAL` 漏洞。
- **③ Push + Digest Pin**：借助 `credHelpers` 走内网免密推送到 `us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge`，再记录不可变 `sha256:` Digest 与 Pod `imageID` 逐字比对。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp
REG="us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge"

# 1. 构建 V1 Nginx（v1.0.0 与 v1.0.1 两个不可变版本，供第 07/08 册滚动升级与回滚）
sudo docker build --build-arg APP_VERSION=v1.0.0 --build-arg GIT_SHA=init100 \
  -t "${REG}/kubeforge-nginx:v1.0.0" app-v1-nginx/
sudo docker build --build-arg APP_VERSION=v1.0.1 --build-arg GIT_SHA=roll101 \
  -t "${REG}/kubeforge-nginx:v1.0.1" app-v1-nginx/

# 2. 本地冒烟测试（好习惯：推上仓库前先本地跑通健康探针！）
sudo docker run -d --name smoke-nginx -p 127.0.0.1:18081:8080 "${REG}/kubeforge-nginx:v1.0.0"
curl -fsS http://127.0.0.1:18081/healthz
curl -fsS http://127.0.0.1:18081/ | grep "v1.0.0"
sudo docker rm -f smoke-nginx

# 3. 构建 V2 Go 服务三代不可变版本：v2.0.0（历史基准）、v2.1.0（三层 Redis）、v2.2.0（含 Trace/AI 诊断，第 06–08 册默认镜像！）
sudo docker build --build-arg APP_VERSION=v2.0.0 --build-arg GIT_SHA=gitops200 \
  -t "${REG}/kubeforge-go:v2.0.0" app-go/
sudo docker build --build-arg APP_VERSION=v2.1.0 --build-arg GIT_SHA=tier3redis \
  -t "${REG}/kubeforge-go:v2.1.0" app-go/
sudo docker build --build-arg APP_VERSION=v2.2.0 --build-arg GIT_SHA=v220release \
  -t "${REG}/kubeforge-go:v2.2.0" app-go/

# 4. 本地 Trivy 安全漏洞门禁扫描（完全免费，替代 GCP $0.26/镜像的付费扫描！）
#    学习阶段用 --exit-code 0（只打报告不阻断）；
#    生产 CI 硬门禁把 --exit-code 0 改为 --exit-code 1，遇到 HIGH/CRITICAL 立刻挂断流水线！
sudo trivy image --exit-code 0 --severity HIGH,CRITICAL "${REG}/kubeforge-nginx:v1.0.0"
sudo trivy image --exit-code 0 --severity HIGH,CRITICAL "${REG}/kubeforge-go:v2.2.0"

# 5. 推送至 Artifact Registry（走 Google 内网，秒级完成！缺 v2.2.0 会导致第 06 册 Helm 部署 ImagePullBackOff）
sudo docker push "${REG}/kubeforge-nginx:v1.0.0"
sudo docker push "${REG}/kubeforge-nginx:v1.0.1"
sudo docker push "${REG}/kubeforge-go:v2.0.0"
sudo docker push "${REG}/kubeforge-go:v2.1.0"
sudo docker push "${REG}/kubeforge-go:v2.2.0"

# 6. 查看仓库中真实的不可变 Digest（sha256）与 Tag 对照表
gcloud artifacts docker images list "${REG}" \
  --include-tags \
  --format="table(package,version,tags)"

# 7. 查看镜像内部 OCI Labels（面试问“怎么从运行容器反查源码 Commit”就答这个！）
sudo docker inspect "${REG}/kubeforge-go:v2.1.0" \
  --format='{{json .Config.Labels}}' | jq .
```

### 5.5 真实红框截图手把手导航：核验 `v2.1.0` 摘要与避开 `$0.26/镜像` 付费坑！

**执行环境**：`[GCP 网页控制台点击路径]`
`Artifact Registry → 代码库 → kube-forge → 点击 kubeforge-go`

![Artifact Registry 镜像摘要与付费扫描提醒标注图](../docs/images/04b_ar_image_digests_annotated.png)

请按图上的红色编号 `① → ② → ③ → ④` 逐一核对：

1. **红框 ①（`一键复制完整 AR 镜像路径`）**：点击「复制路径」直接拿到 `us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go`，粘贴到 Helm `values.yaml` 或 Jenkinsfile，避免手工拼错一个字母报 `ImagePullBackOff`！
2. **红框 ②（`付费扫描 $0.26/镜像（保持停用，改用免费 Trivy）`）**：看清横幅提示——*“Google Cloud 提供对过去 30 天内推送或拉取的所有映像自动进行漏洞监控的服务，费用为每个映像 $0.26。”* **初学者千万别手滑点蓝色/白底的「开启」按钮！** 你每天推 10 次镜像就是 `$2.60`。看列表最右列「漏洞和恶意软件包」显示 **`API 已停用`** 才是正确的省钱姿势——安全门禁我们完全用管理机上免费的 **Trivy** 搞定！
3. **红框 ③（`最新 v2.1.0（sha256:58b89c..., 仅 6.7 MB）`）**：表格第一行显示最新推送的三层微服务版本——摘要前缀 **`58b89c11aace`**（完整格式 `sha256:58b89c11aace...`），标记 `v2.1.0`，**虚拟大小仅 `6.7 MB`**（多阶段 Go 静态二进制 + Alpine 的恐怖瘦身效果！）。
4. **红框 ④（`历史 v2.0.0（不可变摘要支持秒回滚）`）**：第二行保留着历史版本 `v2.0.0`（完整摘要 `sha256:25f2ed58eb5ab02e475d48ef61d616d7986294e923bca68c610b44f1242b7f10`，同样 `6.7 MB`）。万一 `v2.1.0` 上线发现 Bug，直接按不可变 Digest 或 Tag 切回 `25f2ed58eb5a`，**无需重新构建**，秒级回滚！

![【云端实拍标注】Artifact Registry kubeforge-go 镜像摘要与体积实拍](../docs/images/04j_real_ar_go_digests.png)

**实拍核验与点击要点**：
- **① 核验多版本极小体积**：表格实拍可见 `v2.2.0`（摘要 `fa40cc7d8d18`，虚拟大小 **`6.9 MB`**）、`v2.1.0`（`58b89c11aace`，`6.7 MB`）与 `v2.0.0`（`25f2ed58eb5a`，`6.7 MB`）。
- **② 确认付费扫描保持停用**：顶部横幅提示按量漏洞扫描收费 `$0.26/镜像`，列表右列显示 **`API 已停用`** 即正确省钱状态。
- **③ 一键复制完整路径**：点击标题旁「复制路径」获取完整镜像前缀，杜绝手工拼写错误导致 `ImagePullBackOff`。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 Tag、不可变 Digest 与路径复制字段结构，与上方云端实拍相互对照。

![AR 仓库镜像列表页识别 Tag 与不可变 sha256 Digest 导览](../docs/images/04j_ar_images_digest_webui.png)

**看图导览与操作要点**：

- **① 区分「Tag」与「Digest」**：`v2.2.0`/`v2.1.0` 只是可读便利贴，可能被同名覆盖；`sha256:` 开头的 Digest 才是内容指纹，生产 GitOps 推荐直接钉死 `image@sha256:...`。
- **② 保留回滚基准版**：保留历史 `v2.0.0`（`6.7 MB`）可直接按摘要秒级回滚，无需重走编译构建。
- **③ 确认「API 已停用」并一键复制路径**：保持 AR 付费扫描停用省钱，用右上角按钮复制路径写入 Helm `values.yaml` 防拼写错误。

![【云端实拍标注】kubeforge-nginx 镜像版本与 $0.26 按需付费扫描提示](../docs/images/04k_real_ar_nginx_scan.png)

**实拍核验与点击要点**：
- **① 前端镜像版本与体积**：`kubeforge-nginx` 实拍保留 **`v1.0.1`**（`082588952c96`，`20 MB`）与 **`v1.0.0`**（`4178df1fb3ca`，`20 MB`）两个不可变版本，供第 `07/08` 册演练滚动升级与回滚。
- **② 切勿点击付费扫描「开启」按钮**：红框明确提示按推送/拉取镜像收费 **`$0.26/镜像`**，保持 `API 已停用` 并改用管理机本地免费 **Trivy** 扫描。
- **③ 对比 Go 与 Nginx 体积**：多阶段静态 Go 仅 `~6.9 MB`，Alpine 非 root Nginx 仅 `20 MB`，三个版本合计远低于 AR `0.5 GiB` 免费存储额度。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 CVE 漏洞分级报告结构与 CI 门禁阻断策略，补充说明上方保持付费 API 停用的实拍页面。

![镜像漏洞扫描详情页 CVE 分级与阻断策略导览](../docs/images/04k_ar_vuln_scan_webui.png)

**看图导览与操作要点**：

- **① 切勿开启 AR 付费扫描**：GCP 按每个推送或拉取镜像收 `$0.26`，高频联调很快烧掉赠金；本图演示 CVE 报告结构（表内编号为教学占位符），真实扫描改用免费 **Trivy**。
- **② 按 4 级严重度处置**：优先关注 `CRITICAL` 与 `HIGH` 两档，对照「修复版本」升级基础镜像或依赖包收益最大。
- **③ 门禁前移到 Push 之前**：把 `sudo trivy image --exit-code 0` 改为 `--exit-code 1`，即可在 CI 入库前直接阻断高危镜像进入 Artifact Registry。

### 5.6 实测标准输出逐列判读（镜像列表 + Pod `imageID` 反查）

![AR 免密配置、镜像摘要清单与 Pod imageID 溯源实录](../docs/images/04e_ar_push_digest_terminal_annotated.png)

> **图中 4 个核验重点**：**①** `~/.docker/config.json` 只有 `credHelpers` 无明文密码；**②** Trivy 本地扫描 `$0/次`（CI 改成 `--exit-code 1` 硬阻断高危 CVE）；**③** `v2.2.0`（`sha256:fa40cc7d...`）、`v2.1.0`（`sha256:58b89c11aace...`，`6.7 MB`）、`v2.0.0` 各自对应唯一不可变指纹；**④** Pod `imageID` 与 AR 逐字一致，实现全链路审计闭环！

运行 `gcloud artifacts docker images list ... --include-tags` 后的真实记录（其中 `v2.0.0` / `v1.0.1` / `v1.0.0` 为完整实测 Digest，`v2.1.0` 对应上方控制台截图 `04b`）：

```text
IMAGE                                                                DIGEST                                                                   TAGS
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go     sha256:58b89c11aace...  (控制台实测 6.7 MB)                              v2.1.0
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go     sha256:25f2ed58eb5ab02e475d48ef61d616d7986294e923bca68c610b44f1242b7f10  v2.0.0
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx  sha256:082588952c9605695e4421c00ead1b7cc310d375cc9b31c8ebe6c9fb372bf65c  v1.0.1
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx  sha256:4178df1fb3ca122c2c5bfd52458b9e8688c8655c8e44d0903d705696e3807393  v1.0.0
```

> 想要拿到 `v2.1.0` 的完整 64 位十六进制 Digest？在 `k8s-mgr` 上直接执行：
> `gcloud artifacts docker images list us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go --include-tags --filter="tags:v2.1.0" --format="value(version)"`

逐列判读：
- **`IMAGE`**：完整仓库域名 + 项目 + 仓库 + 镜像包名。
- **`DIGEST`（命令字段名叫 `version`！）**：`sha256:` 开头的 64 位哈希指纹——内容不变它永不变，**生产最严格的 Helm/GitOps 甚至会直接用 `image@sha256:...` 部署**，彻底杜绝 Tag 被人悄悄覆盖！
- **`TAGS`**：给人类看的便利贴（`v2.1.0`、`v2.0.0`、`v1.0.1`、`v1.0.0`）。

等第 06 册把 Pod 部署到 GKE 后，还可以做一次完美的**全链路反查**：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 查看正在运行的 Pod 实际拉下来的不可变 imageID（带 sha256 Digest！）
kubectl -n kubeforge get pods -l app=kubeforge-go \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

拿出来的 `sha256:...` 和 Artifact Registry 控制台核对一致，就证明**线上跑的就是你扫描过、打包过的那份代码，丝毫不差！**

### 5.7 守住 `0.5 GiB` 免费额度：定期清理旧镜像

Artifact Registry 每月只有 **`0.5 GiB` 免费存储额度**。虽然 `kubeforge-go` 只有 `6.7 MB`，但如果你在 CI 演练里推了几十个测试版本，记得及时清理废弃镜像：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 清理单个废弃 Tag（连同指向它的 Tag 一并删除；别删正在运行的 v2.1.0 和回滚备份 v2.0.0！）
gcloud artifacts docker images delete \
  "us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:old-tag" \
  --delete-tags --quiet

# 查看仓库总占用容量（核对是否在 0.5 GiB 免费额度内）
gcloud artifacts repositories describe kube-forge \
  --project=k8s-learn-shy --location=us-central1 \
  --format="yaml(name,format,sizeBytes)"
```

![【云端实拍标注】kube-forge 私有仓库全部 3 大核心镜像实拍](../docs/images/04p_real_ar_cleanup_policy.png)

**实拍核验与点击要点**：
- **① 三大核心镜像齐备**：`kube-forge`（格式 `Docker`、类型 `标准`）已完整托管 **`kubeforge-go`**（`~6.9 MB`）、**`kubeforge-nginx`**（`~20 MB`）与 **`kubeforge-operator`** 三类核心业务/控制器镜像。
- **② 搭配清理策略控容量**：在上方「修改代码库」入口内配置保留规则，控制总存储长期低于 `0.5 GiB` 永久免费额度。
- **③ 配套下方拆解图核对规则**：清理策略的 `Keep` / `Delete` 优先级与天数阈值结构详见下方字段与结构拆解图。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 AR 清理策略配置抽屉的 `Keep` / `Delete` 规则结构，补充说明上方已入库 3 大镜像的仓库实拍。

![AR 清理策略配置界面（保留最新 5 版控制存储 < 0.5Gi 永久免费）导览](../docs/images/04p_ar_cleanup_policy_webui.png)

**看图导览与操作要点**：

- **① 先建 `Keep` 保留规则**：`Keep` 优先级永远高于 `Delete`；设置「保留最新 5 个版本」即可兜住当前 `v2.2.0`/`v2.1.0` 与回滚基准 `v2.0.0`。
- **② 再加 `Delete` 清理旧层**：自动清理超过 7 天的无 Tag 悬空层与超过 30 天的 `test-*`/`dev-*` 废弃镜像，告别手工扫地。
- **③ 务必先开 `Dry run` 试运行**：检查试运行命中清单确认不会误删在线运行版本后，再切换为正式执行，稳守每月 **`0.5 GiB`（512 MB）免费上限**。

---

## 六、GUI ↔ CLI 双视角对照表

| 你想完成的事 | GCP 网页控制台点哪里 | 等价终端命令（`[管理机 k8s-mgr 终端 A]` / `[本机 PowerShell]`） |
| --- | --- | --- |
| 查看 `k8s-mgr` 是否开机及公网 IP | `Compute Engine → 虚拟机实例`（图 `05` 红框 ②） | `gcloud compute instances describe k8s-mgr --zone=us-central1-a --format="get(status,networkInterfaces[0].accessConfigs[0].natIP)"` |
| 练完停止管理机省钱 | 勾选 `k8s-mgr` → 顶部「停止」 | `gcloud compute instances stop k8s-mgr --zone=us-central1-a --project=k8s-learn-shy` |
| 应急打开管理机终端 | `k8s-mgr` 行右侧「SSH」（图 `05` 红框 ③） | `ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" "<VM_USER>@${MGR_IP}"` |
| 查看 Artifact Registry 镜像地址 | `Artifact Registry → kube-forge → 复制路径`（图 `04` 红框 ①） | `gcloud artifacts repositories list --location=us-central1 --project=k8s-learn-shy` |
| 查看 `v2.1.0` 的 `sha256` 摘要与体积 | 点进 `kubeforge-go` → 版本表（图 `04b` 红框 ③） | `gcloud artifacts docker images list us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go --include-tags` |
| 执行镜像漏洞扫描 | **保持付费扫描 API 已停用！**（图 `04b` 红框 ②） | `sudo trivy image --exit-code 0 --severity HIGH,CRITICAL <IMAGE>` |
| 清理旧镜像防超免费额度 | 勾选废弃摘要行 → 顶部「删除」 | `gcloud artifacts docker images delete <IMAGE>:<TAG> --delete-tags --quiet` |

---

## 七、新手急救箱 & 一键回滚 / 撤销命令

### 7.1 本册 Top-7 新手常见报错急救表

| 报错现象 | 真实原因（99% 概率） | 立刻这样修 |
| --- | --- | --- |
| SSH 报 `Connection timed out` | 1) `k8s-mgr` 已停机；2) 重启后 `$MGR_IP` 变了；3) 漏贴 `--tags=k8s-mgr` | 重跑 `gcloud compute instances describe k8s-mgr ...` 查新 IP；确认状态为 `RUNNING` |
| SSH 报 `Permission denied (publickey)` | 私钥路径写错，或登录用户名和元数据 `ssh-keys` 里的用户名不一致 | 检查 `ssh -v` 输出；应急可先点控制台网页 `SSH`（红框 ③）排查 `~/.ssh/authorized_keys` |
| Chrome 打开 `127.0.0.1:10080` 报 `ERR_UNSAFE_PORT` | 浏览器拦截高危端口 `10080` | 统一改用 `-L 10088:127.0.0.1:10088` 并访问 `http://127.0.0.1:10088`（见第 12 册） |
| `docker ps` 报 `permission denied while trying to connect to the Docker daemon socket` | 刚执行完 `usermod -aG docker "$USER"` 还没重新登录 | 退出 SSH 重新登录一次，或临时用 `sudo docker ...` |
| `sudo apt-get install kubectl` 报 `Unable to locate package` | Ubuntu 24.04 GCP 镜像默认无 Kubernetes/Cloud SDK apt 源 | 严格按 3.2 节第 2–3 步直接下官方二进制 + 配 `packages.cloud.google.com` 源 |
| 跑 `.sh` 脚本报 `\r: command not found` 或莫名语法错 | Windows 编辑保存成了 `CRLF` 行尾 | 运行 `sed -i 's/\r$//' 脚本名.sh` 再重跑 |
| `sudo docker push` 报 `denied: Unauthenticated` 或 `403` | 没对 `root` 运行 `sudo gcloud auth configure-docker`，或 `k8s-mgr-sa` 缺 `roles/artifactregistry.writer` | 补跑 `sudo gcloud auth configure-docker us-central1-docker.pkg.dev --quiet`；核对第 03 册 IAM 授权 |

### 7.2 一键撤销 / 回滚与清理命令（放心试错，随时还原！）

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 撤销 1：本地冒烟容器忘了删，清理掉
sudo docker rm -f smoke-nginx 2>/dev/null || true

# 撤销 2：想重建 Jenkins 容器（注意：保留 -v jenkins_home 就不会丢作业数据！）
sudo docker rm -f jenkins
# 彻底清空 Jenkins 数据重来（慎用！会删除历史构建与管理员密码）：
# sudo docker volume rm jenkins_home

# 撤销 3：清理本机旧 Docker 构建缓存释放 30GB 磁盘空间（当 df -h 超过 80% 时必跑）
df -h /
sudo docker image prune -f
sudo docker builder prune -f

# 撤销 4：刚推上去的镜像标签有问题？重新给历史安全版本补挂标签或直接删掉坏版本
gcloud artifacts docker images delete \
  "us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:bad-tag" \
  --delete-tags --quiet
```

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 撤销 5：学习结束只停止管理机省钱（保留 30GB 工具盘、Jenkins 与 Kuboard 数据，下回秒起！）
gcloud compute instances stop k8s-mgr --zone=us-central1-a --project=k8s-learn-shy
```

---

## 本章高频面试真题与深挖追问

### Q1. 为什么要专门建一台同区域管理机 `k8s-mgr`，而不是在本地笔记本或云端节点里直接构建？

第一，同在 `us-central1-a` 机房推拉 Artifact Registry 走 Google 内网千兆专线，**秒级完成且免跨区流量费**；第二，原生 Linux `x86_64` 与 GKE 节点架构一致，避免 macOS ARM/Windows WSL2 编译出的平台不兼容问题；第三，承担“带外控制面”角色——集群节点全挂时，`k8s-mgr` 里的 `kubectl`、Kuboard v3（`:10088`）和 Jenkins 依然活着可随时救火。练完直接 `stop`，计算和 IP 费立即归 `$0.00`。

> **面试官连环追问**：给管理机建 VM 时同时传了 `--service-account=k8s-mgr-sa@...` 和 `--scopes=cloud-platform`，这会不会让管理机变成超级管理员？
> 答：不会！GCP Access Scope 是老式 OAuth 粗粒度总闸，真实权限取 **`Scope` 与 `IAM Role` 的交集**。Google 官方最佳实践是一律把 Scope 设为 `cloud-platform`，再用 IAM Role 精确卡死 `k8s-mgr-sa` 的最小权限（无 `billing.admin`、无 `projectIamAdmin`）。

### Q2. 容器镜像的 `Tag` 和 `Digest（sha256:...）` 有什么本质区别？生产发布应该用哪个？

`Tag`（如 `v2.1.0`、`latest`）只是可以随时重新指向新内容的“便利贴”，存在被同名覆盖导致环境不一致的风险；`Digest`（`sha256:...`）是基于整个镜像内容计算的加密哈希指纹，只要改动一个字节指纹就会彻底变化，具备严格不可变性。生产发布应遵循 `Git SHA → OCI Labels + 语义化 Tag（禁用 latest）→ AR sha256 Digest → Pod imageID`，最严格的 GitOps 仓库甚至直接钉死 `image@sha256:...`。

> **面试官连环追问**：线上某个 Pod 出 bug 了，我手里只有它的运行信息，怎么最快反查出它到底跑的是哪一次 Git Commit 的代码？
> 答：先用 `kubectl get pod <name> -o jsonpath='{.status.containerStatuses[0].imageID}'` 取出精确的 `sha256` Digest，再对该镜像执行 `docker inspect --format='{{json .Config.Labels}}'`（或在 AR 控制台查元数据），读取构建时写入的 `org.opencontainers.image.revision`（`GIT_SHA`），直接精准定位到 Git 提交。

### Q3. 多阶段构建（Multi-stage Build）为什么能把 Go 镜像压到仅 `6.7 MB`？还有哪些收益？

第一阶段（`builder`）使用 `golang:1.23-alpine` 完成依赖下载和 `CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w"` 静态编译；第二阶段切换成干净极简的 `alpine:3.20`，仅通过 `COPY --from=builder` 把单个可执行二进制搬过去，彻底丢弃 Go 编译器、源码和构建缓存。收益不只是体积缩小到 `6.7 MB`（拉取极快、守住 AR `0.5 GiB` 免费线），更关键是**大幅削减攻击面**（容器内没有 gcc/curl/包管理器等工具供黑客利用，CVE 漏洞数剧降）。

> **面试官连环追问**：为什么 `app-go/Dockerfile` 里 `COPY go.mod ./` 要写在 `COPY . .` 前面？另外如果用 `scratch` 基础镜像会有什么好处和坑？
> 答：把 `go.mod` 放前面是为了利用 **Docker 构建层缓存**：只要依赖不变，改业务代码时不会重新执行 `go mod download`，构建速度提升数倍。用 `scratch` 可以做到比 Alpine 更极致（0 OS 漏洞），但缺点是**缺少 CA 根证书（调 HTTPS API 会失败）、缺少时区数据、也没有 `sh` 供排障 `exec`**；选 `alpine:3.20` 或 `distroless` 往往是工程与安全最好的平衡点。

### Q4. 为什么 `Dockerfile` 必须写 `USER 10001`（纯数字）而不是 `USER appuser`？以及 `CMD/ENTRYPOINT` 为什么要写 JSON 数组格式？

当 Kubernetes Pod 的 `securityContext` 开启 `runAsNonRoot: true` 时，**kubelet 在启动容器前无法解析容器内部 `/etc/passwd` 里的用户名**，只认纯数字 UID；若写成 `USER appuser`，Pod 会直接报 `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`！至于 JSON exec 数组格式（`ENTRYPOINT ["/usr/local/bin/server"]`），是为了让业务进程直接成为容器 **PID 1**，能够准确接收 `kubelet` 发来的 `SIGTERM` 信号做优雅停机；若写成 shell 字符串形式，`sh -c` 会吞掉信号导致强制等待 30 秒后 `SIGKILL`。

> **面试官连环追问**：把 Nginx 改成非 root 用户 `USER nginx`（UID `101`）后，为什么不能继续监听 `80` 端口和写 `/var/run/nginx.pid`？
> 答：Linux 默认规定非 root 进程无权绑定 `< 1024` 的特权端口，因此必须改 `EXPOSE 8080` / `listen 8080;`；同时 `/var/run/` 默认归 root 所有，必须把 PID 路径改为 `/tmp/nginx.pid` 并 `chown -R nginx:nginx` 缓存和日志目录，否则会直接 `Permission denied` 启动秒退。

### Q5. `docker push` 到 Artifact Registry 是怎么做到「磁盘零明文密码」免密认证的？

在 `~/.docker/config.json` 中不存放 Base64 编码的 `"auths"` 静态密码，而是通过 `gcloud auth configure-docker us-central1-docker.pkg.dev` 注册 **`credHelpers`**。每当执行 `docker push/pull` 时，Docker 自动调用 `docker-credential-gcloud`，后者向本机 GCE Metadata Server（`169.254.169.254`）换取 `k8s-mgr-sa` 的短期 OAuth Access Token（约 1 小时过期）。

> **面试官连环追问**：新手在 `k8s-mgr` 上配置完 `gcloud auth configure-docker` 之后，为什么跑 `sudo docker push` 还是会报 `Unauthenticated`？
> 答：因为 `gcloud auth configure-docker` 默认只写入**当前普通用户**的 `~/.docker/config.json`！使用 `sudo docker push` 时 Docker 读取的是 `/root/.docker/config.json`。必须再补跑一次 `sudo gcloud auth configure-docker us-central1-docker.pkg.dev --quiet`（或把当前用户加入 `docker` 组并重新登录 SSH）。

### Q6. 为什么本项目在 Jenkins 里挂 `/var/run/docker.sock`（DooD）需要警惕风险，企业级 CI 怎么替代？

挂载宿主机 `docker.sock` 的本质是让容器内部进程直接操控宿主机 root 权限的 Docker Daemon——一旦 CI 任务执行了恶意构建脚本或被供应链投毒，攻击者一行命令就能挂宿主机根目录完成**容器逃逸接管整台机器**。因此学习期单人 `k8s-mgr` 可用 DooD，但企业级 K8s 平台（见第 18 册）会改用 **Kaniko / BuildKit rootless** 在用户态无守护进程、零特权构建镜像，并把 Trivy 从 `--exit-code 0` 切为 `--exit-code 1` 做硬门禁阻断。

> **面试官连环追问**：在 GCP 上除了 Trivy 还有官方 Artifact Registry 自动漏洞扫描，为什么课程强调千万别点开启？
> 答：AR 内置自动扫描按**每个推送或拉取的镜像 `$0.26`** 计费！研发联调一天推拉 10–20 个版本就会烧掉 `$2.6–$5.2/天`。在 CI 流水线节点用开源免费的 **Trivy**（配合定时更新漏洞库）扫描 `HIGH,CRITICAL` 并设 `--exit-code 1`，不仅零额外云账单，还能把门禁前移到推镜像之前，不让带病镜像污染仓库。

---

## 八、本册自检清单

- [ ] 能在图 `05` 上一眼区分「GKE 自动托管节点（严禁手删）」和「管理机 `k8s-mgr`」。
- [ ] 会用 PowerShell 动态查 `$MGR_IP` 并打开全部 **7 条安全 `-L` 隧道**（记住 Kuboard 用 `10088` 避开 `ERR_UNSAFE_PORT`！）。
- [ ] 能说出 `ubuntu-2404` 上安装 `kubectl` / `gke-gcloud-auth-plugin` 的正确姿势与 CRLF 处理方法。
- [ ] 能画/讲出 `~/.docker/config.json` 中 `credHelpers` 如何配合 GCE Metadata Server 实现零明文密码推送。
- [ ] 能脱口说出多阶段 Go `Dockerfile`（`builder` → `alpine:3.20` 仅 `6.7 MB`）和 `USER 10001`（纯数字 UID）的重要性。
- [ ] 确认 Artifact Registry 付费漏洞扫描保持 **`API 已停用`**，改用免费 Trivy 扫描。
- [ ] 能演示从 Pod 的 `imageID` 反查 Artifact Registry 的 `sha256` Digest 与镜像内 OCI Labels 的 Git SHA。

> **无 GCP 账号本地替代路线（T07）**：
> 暂时没有 Artifact Registry 权限的读者，可直接在本机运行 `bash scripts/local_quickstart.sh --mode=docker`（单容器验证 `GET /api/items`）或 `--mode=kind`（构建 `kubeforge-go:local` / `kubeforge-nginx:local` 并用 `kind load docker-image` 直载本地集群，零云凭据复现本册镜像与探针实验）。

> **下课停机省钱卡片（`k8s-mgr` 止损提醒）**：
> 如果你只学完第 01–04 册、今天不继续启 GKE（第 05 册），请立即在 Windows PowerShell 停止管理机：
> ```powershell
> gcloud compute instances stop k8s-mgr --zone=us-central1-a --project=k8s-learn-shy
> ```
> 停机后 **vCPU / 内存 / 临时公网 IP 费立即归 `$0/h`**，仅留 30GB `pd-standard` 系统盘（约 **`$1.20/月`**，赠金全额抵扣），已装工具链、Docker 构建缓存、`jenkins_home` 与 `kuboard_data` **100% 无损保留**！

---

> **导航**：← 上一册：[第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 05 册：GKE 集群创建、节点池运维与日常集群管理](./05-GKE集群创建_节点池运维与日常集群管理.md) →
>
> **KubeForge 全链路位置**：**第 4 站（堡垒机与不可变镜像工厂）** · 上一站：[03 双层权限](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) → 本站产出：`k8s-mgr` 管理机与 Artifact Registry 镜像仓库 → 下一站：[05 GKE 集群创建](./05-GKE集群创建_节点池运维与日常集群管理.md)
