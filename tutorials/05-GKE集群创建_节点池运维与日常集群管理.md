# 第 05 册：GKE 集群创建、节点池运维与日常集群管理

> **导航**：← 上一册：[第 04 册：管理机 `k8s-mgr` 搭建与 Artifact Registry 镜像工程](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 06 册：三层微服务架构设计、探针 QoS 与东西向治理](./06-三层微服务架构设计_探针QoS与东西向治理.md) →
>
> **KubeForge 全链路位置**：**第 5 站（Kubernetes 托管计算底座）** · 上一站：[04 管理机与 AR](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) → 本站产出：GKE `1.36` Spot 集群与节点维护能力 → 下一站：[06 三层微服务架构](./06-三层微服务架构设计_探针QoS与东西向治理.md)
>
> **初学者同步搭档（强烈推荐！）**：从本册起正式进入 Kubernetes 集群内部！如果你是零基础新手，建议立刻同时打开 [**第 12 册：Kuboard 可视化面板部署、GKE 接入与图形化运维实战**](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)（通过 `http://127.0.0.1:10088` 中文图形界面对照学习），**先点界面看懂全局，再敲 `kubectl` 练成肌肉记忆！**
>
> **本册对应里程碑**：`G0`–`G1`（L1 托管集群创建、三档科学选型、0 节点休眠与 Day-2 SRE 运维基本功） · **预计学习时长**：90–120 分钟 · **包含标注图**：**24 张**（含真实中文控制台实拍标注截图与原理/排障图解）
> **本册学完你能独立做到**：用生活类比彻底看懂 K8s 控制面 vs Worker 节点架构、掌握 **`4C/16G standard` vs `8C/32G fullstack`（默认 `UBUNTU_CONTAINERD`）** 三档科学选型、用 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 创建带 **VPC-Native + Gateway API + `--enable-network-policy` + Workload Identity + Spot 节点池** 的 GKE 1.36 集群、用 **`pause_lab.sh` / `resume_lab.sh` 实现 0 节点隔夜休眠与次日 2 分钟恢复**、搞懂 `kubeconfig` 与 `gke-gcloud-auth-plugin` 动态鉴权、掌握 **初学者 `kubectl` 全套生存指令**，并熟练演练 `cordon / drain / uncordon`、污点容忍、节点池扩缩容、`ResourceQuota / LimitRange` 与 Pod 反亲和性防 Spot 单点故障。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册拉起 GKE 1.36 托管集群并练习节点运维与配额治理。

| 类别 | 仓库路径 / 镜像 | 版本 / 说明 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **建群与销毁脚本** | `scripts/up_gke.sh` / `down_gke.sh` | `default-pool` + `UBUNTU_CONTAINERD` | [up_gke.sh](../scripts/up_gke.sh) · [down_gke.sh](../scripts/down_gke.sh) |
| **休眠与唤醒脚本** | `scripts/pause_lab.sh` / `resume_lab.sh` | 本机执行，0 节点省钱 | [pause_lab.sh](../scripts/pause_lab.sh) · [resume_lab.sh](../scripts/resume_lab.sh) |
| **配额与限额清单** | `deploy/governance/quota-limitrange.yaml` | `ResourceQuota` + `LimitRange` | [quota-limitrange.yaml](../deploy/governance/quota-limitrange.yaml) |
| **反亲和演练清单** | `deploy/governance/anti-affinity-demo.yaml` | `podAntiAffinity` 防 Spot 单点 | [anti-affinity-demo.yaml](../deploy/governance/anti-affinity-demo.yaml) |
| **节点实测证据** | `evidence/01-nodes.txt` · `31-fullstack-all-layers-pods.txt` | 早期基线 vs 全栈实测 | [01-nodes.txt](../evidence/01-nodes.txt) · [31-fullstack-all-layers-pods.txt](../evidence/31-fullstack-all-layers-pods.txt) |
| **演示镜像** | `kubeforge-nginx:v1.0.0` | Artifact Registry / Nginx `1.27` | [Docker Hub Nginx](https://hub.docker.com/_/nginx) · [GCP GKE 发行说明](https://cloud.google.com/kubernetes-engine/docs/release-notes) |

---

## 一、零基础大白话导读：K8s 集群里面到底住着谁？

### 1.1 生活类比：「餐厅前厅总指挥部（控制面）」 vs 「后厨灶台（工作节点）」

把整座 Kubernetes 集群想象成一家生意火爆的连锁餐厅：

- **控制面（Control Plane，由 Google 在后台全自动免费托管 1 套！）** = **店长办公室**，里面坐着 4 位核心主管：
  - **`kube-apiserver`（唯一前台窗口）**：所有命令（不管你敲 `kubectl`、点 Kuboard 还是节点汇报）都**必须**先通过它登记鉴权；其他组件也只和它说话。
  - **`etcd`（总账本数据库）**：全集群的唯一真相源！记录“有几个 Pod、镜像是什么版本、ConfigMap 写了什么”。在 GKE 里 Google 帮你托管运维了 `etcd`，你不用担心它挂掉。
  - **`kube-scheduler`（排班经理）**：看到有个新 Pod 还没决定去哪台机器时，根据 CPU/内存剩余量、污点容忍、反亲和性打分，把它派到最合适的 Worker 节点。
  - **`kube-controller-manager`（巡查保安队）**：死盯着“期望状态 == 实际状态”。一旦发现某个 Deployment 要求 2 个副本却只剩 1 个，立刻补建新的！
- **工作节点（Worker Nodes = 你花钱租的 2 台 `e2-standard-2` Spot 虚拟机）** = **两间干活的后厨**，每台节点上常驻 3 个关键角色：
  - **`kubelet`（后厨领班）**：听店长 `apiserver` 的吩咐，叫容器引擎把 Pod 拉起来，定时跑健康探针并汇报状态。
  - **`kube-proxy`（传菜对讲机 / 路由员）**：维护节点上的网络转发规则（iptables/IPVS 或 eBPF），确保访问 `Service` 虚拟 IP 的请求能送到健康的 Pod。
  - **`containerd`（真正做菜的灶台）**：底层容器运行时（GKE 已彻底淘汰旧版 Docker shim），负责真正拉镜像、启停隔离容器进程。

```mermaid
flowchart TB
    YOU["你 (kubectl / Kuboard)"] -- "HTTPS :443 + OAuth Token" --> API["kube-apiserver (唯一入口)"]
    subgraph CP["控制面 Control Plane (GKE 全托管, 首集群免 $74.40/月)"]
        API --> ETCD["etcd (集群状态账本)"]
        API --> SCH["kube-scheduler (调度打分)"]
        API --> CTL["controller-manager (期望状态巡检)"]
    end
    subgraph N1["Worker 节点 1 (e2-standard-2, cos_containerd)"]
        KL1["kubelet"] --> CD1["containerd://2.2.7"]
        KP1["kube-proxy / NetPol"]
        CD1 --> P1["Pod (业务容器 + CoreDNS / Alloy)"]
    end
    subgraph N2["Worker 节点 2 (e2-standard-2, cos_containerd)"]
        KL2["kubelet"] --> CD2["containerd://2.2.7"]
        KP2["kube-proxy / NetPol"]
        CD2 --> P2["Pod (业务容器 + Prometheus / Loki)"]
    end
    API <--> KL1
    API <--> KL2
```

### 1.2 科学选型对照：`kubeadm` 自建 vs `GKE Standard (4C/16G)` vs `Full-Stack (8C/32G)`

![控制面与节点池选型对照：本地 kubeadm vs GKE Standard vs Full-Stack](../docs/images/05f_kubeadm_master_vs_gke_controlplane.png)

> **关键演进说明（务必看清 `COS` 与 `UBUNTU_CONTAINERD` 差异！）**：
> 早期截图 `05c` 与 `evidence/01-nodes.txt` 采集自历史 **`COS_CONTAINERD`** 节点；但进入第 14 册 Rook-Ceph 时需要内核原生 `rbd`/`ceph` 模块。因此最新 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 已在 **`standard`（默认推荐 `2×e2-standard-2` 4C/16G，可分配 ~12.5G，~$0.04/h）** 和 **`fullstack`（全栈 24 组件同跑 `2×n2-standard-4` 8C/32G，可分配 ~28.5G，~$0.08/h）** 两档全部统一默认 **`UBUNTU_CONTAINERD`**——后续切入进阶实验**无需重建集群**！`fullstack`（`2 × n2-standard-4` 8C/32G，~$0.18/h）仅在跑 7B+ LLM 或多节点 HBase 时按需启用。

| 维度 | GKE Standard · **`standard` (默认)** | GKE Standard · **`fullstack`** | GKE Standard · Regional | GKE Autopilot |
| --- | --- | --- | --- | --- |
| **节点规格 / OS** | `2 × e2-standard-2` Spot `UBUNTU` (**4C/16G**) | `2 × n2-standard-4` Spot `UBUNTU` (**8C/32G**) | 跨 3 区节点直接 **×3（变 6 台！）** | 无可见节点概念 |
| **控制面管理费** | 单区 Zonal，**Free Tier 免 `$74.40/月`** | 同左，仅改 Worker 规格 | 首集群可抵扣，但节点贵 3 倍 | 按 Pod 申请单价计费 |
| **预估 Spot 算力费** | **`~$0.04/h`**（覆盖 90% 章节） | **`~$0.08/h`**（24 组件同跑） | ~$0.12–0.24+/h | 视 Pod 规模波动 |
| **底层运维掌控力** | **完全可控**（可练 `drain`/污点/Rook-Ceph） | 完全可控 | 完全可控 | **黑盒化**，不支持部分底层实验 |
| **适合场景** | **日常分节学习 & 面试首选** | 第 21 册双 APM 全量联调 | 生产核心高可用业务 | 中小团队省人力运维 |

---

> [!IMPORTANT] **先认清本项目集群是「几 Master 几 Node」**：
> - **1 套 Google 全托管控制面（Master）**：Zonal 免费额度托管 `apiserver`/`etcd`/`scheduler`/`controller-manager`，不占你的节点内存；
> - **1 台集群外管理机 `k8s-mgr`**（`e2-medium` 2C/4G）：运行 Jenkins (`:8080`)、Kuboard (`:10088`) 与 CLI 工具链；
> - **2 台 Worker 节点**（`default-pool` Spot `UBUNTU_CONTAINERD`）：按 `standard`（`2×e2-standard-2`，`4C/16G`，可分配 `~11.8 GiB`）或 `fullstack`（`2×n2-standard-4`，`8C/32G`，可分配 `~26.45 GiB`）运行全栈组件。
> - 完整 24 组件节点落位分配表见 [第 00 册 §5.0](./00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md) 或顶栏 **[集群规格](#sizing)** 页。

![KubeForge GKE 集群详细拓扑：1 托管 Master + 1 k8s-mgr + 2 Workers](../docs/images/05m_gke_cluster_topology_1plus1plus2.png)

**看图导览与操作要点**：

- **① 三类节点各司其职**：Google 全托管 1 套 Zonal 控制面（免费免运维、不可 SSH），集群外 `k8s-mgr`（`e2-medium`）独立跑 Kuboard/Jenkins/CLI，2 台 Spot Worker 专心跑业务与可观测栈。
- **② 三段 VPC-Native CIDR 零冲突**：主子网 Nodes 用 `10.10.0.0/20`，Pod 用次要范围 `10.20.0.0/16`，Service 用 `10.30.0.0/20`，容器原生 LB 可直达 Pod。
- **③ 系统 DaemonSets 全节点覆盖**：`calico-node`、`kube-proxy`、`alloy`、`node-exporter` 等每台 Worker 自动各跑 1 份；`standard`（`4C/16G`）可分配 `~11.8 GiB`，`fullstack`（`8C/32G`）约 `~26.45 GiB`。

## 二、真实红框截图手把手导航：看懂 GKE 三大核心控制台页面

### 2.1 集群列表页（确认控制面 `$0.00` 免费额度！）

**执行环境**：`[GCP 网页控制台点击路径]`
`导航菜单 → Kubernetes Engine → 集群`

![GKE 集群列表标注图](../docs/images/06_gke_clusters_annotated.png)

红框 `① → ② → ③ → ④` 逐项学习：

1. **红框 ①（`新建 GKE 集群`）**：点击 **`+ 创建`** 可用网页向导建集群。**新手防坑**：向导默认可能推荐 Autopilot 或多区 Regional，一定记得切回 **Standard → 单可用区（Zonal）→ `us-central1-a`**，否则节点翻 3 倍且不好练底层运维！
2. **红框 ②（`复制 kubectl 连接命令`）**：点 **`连接集群`** 会弹窗给你一条现成的 `gcloud container clusters get-credentials ...` 命令，省得自己拼参数。
3. **红框 ③（`k8s-learn-gke（us-central1-a 单区免控制面费，点名称进详情/删除）`）**：核对集群名称、位置 `us-central1-a`、堆栈类型 `IPv4`；点集群名字进详情页，右上角有回收集群用的「删除」按钮。
4. **红框 ④（`控制面健康与费用摘要`）**：看到 `健康状况 100% 健康状况良好`、`升级 100% 是最新的`，以及 **`估算的每月费用：每月 $0.00 · 0%`**。**千万别被 `$0.00` 骗了！** 这里**只算控制面管理费**（已被 Free Tier 抵扣），你租的 2 台 Spot 节点、外部负载均衡（`$18/月`）和 PVC 磁盘费都在「结算」页面里单独算！

### 2.2 集群详情页（获取连接命令、等效 Terraform 代码与排障选项卡）

**执行环境**：`[GCP 网页控制台点击路径]`
`点击列表里的 k8s-learn-gke → 进入集群详情`

![GKE 集群详情标注图](../docs/images/05b_gke_cluster_details_annotated.png)

红框 `① → ② → ③ → ④` 逐项学习：

1. **红框 ①（`点击获取 get-credentials 连接命令`）**：顶部 **`连接`** 按钮，随时弹出接入 CLI 命令。
2. **红框 ②（`等效 gcloud / Terraform 代码`）**：**SRE 学 IaC 的宝藏按钮！** 点 **`等效代码`**，GCP 会把当前集群的所有真实配置自动翻译成等效的 `gcloud` 命令、REST JSON 和 Terraform HCL 代码，对照 [`infra/terraform/main.tf`](../infra/terraform/main.tf) 学超快！
3. **红框 ③（`切换查看节点数 / 存储 / 日志 / 应用错误`）**：七大常用选项卡——`概览 | 详情 | 节点数 | 存储空间 | 可观测性 | 日志 | 应用错误（5 个）`。其中「存储空间」查 Loki PVC，「应用错误」一眼汇总最近崩溃/异常的 Pod！
4. **红框 ④（`Standard · 可用区 (Zonal) · us-central1-a`）**：确认核心不可变属性（注意右侧小锁图标 [锁定]，代表集群创建后**无法原地更改**！）：`模式: Standard`、`Autopilot 计算类兼容性: 已停用`、`位置类型: 可用区`、`控制平面可用区: us-central1-a`。

### 2.3 节点池与资源容量页（查 `Pending` 神器！）

**执行环境**：`[GCP 网页控制台点击路径]`
`k8s-learn-gke 详情页 → 节点数 选项卡`

![GKE 节点池与可分配资源标注图](../docs/images/05c_gke_nodes_pools_annotated.png)

红框 `① → ② → ③` 逐项学习：

1. **红框 ①（`可新增 Spot / 按量混合节点池`）**：点 **`+ 创建由用户管理的节点池`**。真实生产经常给集群挂 2 个池子：一个便宜的 Spot 池跑无状态前端/批处理，一个按量（On-Demand）池打污点专跑数据库或关键服务。
2. **红框 ②（`default-pool：2 台 e2-standard-2 · cos_containerd`）**：这里显示 `版本 1.36.6-gke.1146000`、`节点数 2`、`机器类型 e2-standard-2`、`映像类型 Container-Optimized OS (cos_containerd)`、`自动扩缩 关闭`。
   - **命名坦白说明**：你可能注意到前文图 `05` 和 `evidence/01-nodes.txt` 里的节点池叫 `spot-pool`，而这张图里叫 **`default-pool`**！这是因为后来按 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 重建集群时，脚本没传 `--node-pool` 参数，GKE 就采用了默认名 `default-pool`。下面扩缩容命令里我们会先查真实池名再操作！
3. **红框 ③（`看懂“请求的 CPU/内存” vs “可分配容量”（查 Pending！）`）**：看图上实测数字：单台 `e2-standard-2` 虽然物理规格是 `2 vCPU / 8 GB`，但扣掉 Linux 内核与 kubelet 预留后，真正**可分配的 CPU 是 `1.93 CPU`、可分配的内存是 `6.32 GB`**！此时该节点已被系统与业务 Pod 申请走了 `1.09 CPU / 1.69 GB`（注意这里是 **`requests` 总和**，不是实时使用率！）。如果你新部署的 Pod `requests.memory` 要 `5 GB`，虽然机器空闲内存还有一大把，但 `1.69 + 5 > 6.32`，调度器就会无情把它卡在 **`Pending`**！
   - **历史对照提醒**：本截图 `05c` 与下方 `evidence/01-nodes.txt` 采集于早期 `COS_CONTAINERD` 节点；现行 `up_gke.sh` 默认已切为 **`UBUNTU_CONTAINERD`**（同样 `2 × e2-standard-2` 可分配总内存约 `11.8 GiB`；切 `fullstack` `2 × n2-standard-4` 实测可分配约 `26.45 GiB`），其余容量判读公式完全一致！

---

## 三、用 `scripts/up_gke.sh` 创建 GKE 1.36 集群（含全部关键开关！）

### 3.1 直接运行脚本 vs 逐行拆解参数

![【云端实拍标注】GKE 集群总览（k8s-learn-gke 100% 健康就绪）](../docs/images/05i_real_gke_create_wizard.png)

**实拍核验与点击要点**：
- **① 控制面健康与版本状态**：顶部进度条显示 **`100% 健康状况良好`** 与 **`100% 是最新的`**，且「估算的每月费用」栏在 Zonal 免费额度内显示 **`$0.00`**。
- **② 核对集群运行条目**：`k8s-learn-gke` 位于单可用区 `us-central1-a`、`IPv4` 堆栈，避免误建多区 Regional 导致节点翻 3 倍。
- **③ 配套下方建群拆解图**：从零使用网页向导新建 Standard 集群时的开关选项（VPC-Native / `NetworkPolicy` / Gateway API）请对照下方字段与结构拆解图。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解创建 GKE Standard 集群向导的关键勾选项与网络开关，补充说明上方已建好就绪的集群总览实拍。

![GCP Console 创建 GKE Standard 单可用区集群表单导览](../docs/images/05i_gke_create_cluster_webui.png)

**看图导览与操作要点**：

- **① 锁定 `Standard` + 单可用区 `us-central1-a`**：网页向导常默认推荐 Autopilot 或多区 Regional；误选 Regional 会让节点直接从 2 台翻 3 倍变成 6 台。
- **② 开启 VPC-Native 与两项核心开关**：绑定 `gke-pods` / `gke-services` 别名网段，并务必勾选 `NetworkPolicy` 与 `Gateway API Standard`，否则后续第 06/07 册策略失效或报 CRD 缺失。
- **③ 确认 `Spot` + `UBUNTU_CONTAINERD`**：选 `30GB pd-standard` 标准盘替代默认 `100GB SSD`，控制面 `$74.40/月` 免费额度不包含 Worker 节点与外部负载均衡费用。

**执行环境**：`[管理机 k8s-mgr 终端 A]`（也可以在 `[本机 Windows PowerShell]` 把 `\` 换成 `` ` ``）

```bash
# 方式 A（推荐）：直接跑仓库内置脚本，支持三档科学规格！
bash ~/k8s-learn-gcp/scripts/up_gke.sh --mode=standard    # 默认：2×e2-standard-2 (4C/16G UBUNTU_CONTAINERD, ~$0.04/h)
# bash ~/k8s-learn-gcp/scripts/up_gke.sh --mode=fullstack # 全栈：2×n2-standard-4 (8C/32G UBUNTU_CONTAINERD, ~$0.08/h)

# 方式 B：手动敲一遍 standard 档（推荐初学者手敲体验每个参数！）
gcloud container clusters create k8s-learn-gke \
  --project=k8s-learn-shy \
  --zone=us-central1-a \
  --network=k8s-learn-vpc \
  --subnetwork=k8s-learn-subnet \
  --enable-ip-alias \
  --cluster-secondary-range-name=gke-pods \
  --services-secondary-range-name=gke-services \
  --gateway-api=standard \
  --enable-network-policy \
  --workload-pool=k8s-learn-shy.svc.id.goog \
  --image-type=UBUNTU_CONTAINERD \
  --machine-type=e2-standard-2 \
  --disk-type=pd-standard \
  --disk-size=30 \
  --num-nodes=2 \
  --spot

# 耗时约 4–6 分钟，创建完毕后立刻拉取连接凭据并核验集群！
gcloud container clusters get-credentials k8s-learn-gke \
  --zone=us-central1-a \
  --project=k8s-learn-shy

kubectl get nodes -o wide
kubectl top nodes
kubectl get ns
kubectl -n kube-system get pods
```

### 3.2 `scripts/up_gke.sh` 全参数逐行掰开讲

| 参数 | 作用与底层原理 | 漏写 / 写错会怎样？ |
| --- | --- | --- |
| `--zone=us-central1-a` | 指定创建 **Zonal 单可用区** 集群 | 若误写成 `--region=us-central1`，**节点数会翻 3 倍变 6 台**，赠金燃烧飞快！ |
| `--network` / `--subnetwork` | 放入第 02 册建好的自定义 VPC 与子网 | 掉回默认开放宽松防火墙的 `default` VPC |
| `--enable-ip-alias` | 开启 VPC-Native 别名 IP 模式 | Pod IP 不从 VPC 次要范围分配，无法使用 GKE 原生 Container-Native LB (NEG) |
| `--cluster-secondary-range-name=gke-pods` | 绑定 `10.20.0.0/16` 给 Pod 分配独立 VPC 内网 IP | 报错找不到网段或 CIDR 与公司/其他子网冲突 |
| `--services-secondary-range-name=gke-services` | 绑定 `10.30.0.0/20` 给 Service `ClusterIP` | 同上 |
| **`--gateway-api=standard`** | **在集群里原生安装 Gateway API Standard CRD 与 GKE 控制器** | 第 07 册 `kubectl apply -f deploy/gateway/...` 会报错 `no matches for kind "Gateway"` |
| **`--enable-network-policy`** | **在 GKE Standard 上启用 Calico NetworkPolicy 执行引擎！** | **超级大坑！** 漏掉它，第 06 册的 `NetworkPolicy` 虽然能成功创建，但**根本不会拦截任何数据包**，Redis 零信任隔离变成纸老虎！（替代方案是开启 `--enable-dataplane-v2`） |
| **`--workload-pool=k8s-learn-shy.svc.id.goog`** | **启用 GKE Workload Identity Federation（配合第 03 册）** | Pod 无法免 JSON 密钥直接映射成 GCP IAM ServiceAccount |
| **`--image-type=UBUNTU_CONTAINERD`** | **统一节点 OS 为 Ubuntu（含内核 `rbd`/`ceph` 模块）** | 若留默认 `COS_CONTAINERD`，后续第 14 册 Rook-Ceph 会因缺内核模块失败被迫重建集群！ |
| `--machine-type=e2-standard-2` | 默认 `standard` 档 `2 vCPU / 8 GB`（2 台共 `4C/16G`）；全栈同跑传 `--mode=fullstack` 升至 `n2-standard-4`（`8C/32G`） | 选 `e2-small`/`e2-medium` 跑 Prom+Loki+ArgoCD+三层微服务必频繁 `Pending` / `OOM` |
| `--disk-type=pd-standard --disk-size=30` | 30GB 经济型 HDD 标准盘 | GKE 默认是 `pd-balanced` SSD（**贵 2.5 倍！**）且默认 100GB |
| `--num-nodes=2` | 初始节点数 2 台 | 只有 1 台节点没法演示 `drain` 迁移、PDB 保护和跨节点反亲和性 |
| **`--spot`** | **启用 Spot 抢占式虚拟机（立省 60%–91%！）** | 费用翻 3–10 倍；学习期间偶尔被 Google 回收，正好免费练一次 Pod 故障自愈！ |

> **提示**：注意 `--enable-network-policy` 在早年版本中不会与旧 `up_gke.sh` 自动同步；本仓库最新 [`scripts/up_gke.sh`](../scripts/up_gke.sh) **已经包含** `--enable-network-policy`！同时若你在已有集群上想补开，可跑 `gcloud container clusters update k8s-learn-gke --zone=us-central1-a --enable-network-policy`（会短暂重建节点池）。

![【云端实拍标注】default-pool 节点池详情（n2-standard-4 · ubuntu_containerd · Spot）](../docs/images/05j_real_gke_nodepool_ubuntu_spot.png)

**实拍核验与点击要点**：
- **① 映像与机型锁定**：实拍核对 `节点版本 = 1.36.6-gke.1146000`、`映像类型 = ubuntu_containerd`（`Ubuntu 24.04` 镜像）、`机器类型 = n2-standard-4`（节点数 `2`、`us-central1-a`）。
- **② 存储与 Spot 预配模型**：每节点启动磁盘 **`50 GB` 标准盘**，预配模型为 **`Spot（抢占）`**，以极低成本承载全栈 7 层联调。
- **③ 为什么全栈档选 N2 不选 E2**：受免费试用配额 `E2_CPUS=8`、`N2_CPUS=32`、`CPUS_ALL_REGIONS=12`、`PREEMPTIBLE_CPUS=0`（Spot 共享基础家族配额）约束，管理机 `k8s-mgr` 已占 `2 E2_CPUS`，因此 `fullstack 8C/32G` **必须选 `2 × n2-standard-4` Spot**（`8/32 N2_CPUS`，`10/12 CPUS_ALL_REGIONS`）。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解节点池配置页的核心字段与 `standard`/`fullstack` 切换要点，与上方云端实拍相互对照。

![GKE 节点池配置页导览：UBUNTU_CONTAINERD、Spot 与 2 节点规模](../docs/images/05j_gke_node_pool_config_webui.png)

**看图导览与操作要点**：

- **① 映像统一选 `UBUNTU_CONTAINERD`**：早期默认 `COS_CONTAINERD` 裁剪了 `rbd`/`ceph` 内核模块，统一 Ubuntu 后切入第 14 册 Rook-Ceph 无需重建集群。
- **② 保持 2 节点且关闭自动扩缩**：2 台节点是演练 `drain` 迁空、PDB 保护和跨节点反亲和的最低配置；学习期关闭 CA 可锁死预算上限。
- **③ 开启 Spot 与两档机型区分**：`--spot` 可省 60%–91% 算力费；日常选 `standard`（`2×e2-standard-2`，`30GB pd-standard`），24 组件全量联调切 `fullstack`（`2×n2-standard-4`，`50GB`）。

### 3.3 实测标准输出逐列判读（摘自 `evidence/01-nodes.txt` & `02-top-nodes.txt`）

```text
NAME                                        STATUS   ROLES    AGE     VERSION               INTERNAL-IP   EXTERNAL-IP     OS-IMAGE                             KERNEL-VERSION      CONTAINER-RUNTIME
gke-k8s-learn-gke-spot-pool-fe91e0ef-1q4t   Ready    <none>   8m58s   v1.36.6-gke.1146000   10.10.0.4     35.222.54.239   Container-Optimized OS from Google   6.12.114+ (amd64)   containerd://2.2.7
gke-k8s-learn-gke-spot-pool-fe91e0ef-wf9q   Ready    <none>   8m58s   v1.36.6-gke.1146000   10.10.0.5     34.55.242.185   Container-Optimized OS from Google   6.12.114+ (amd64)   containerd://2.2.7

NAME                                        CPU(cores)   CPU(%)   MEMORY(bytes)   MEMORY(%)
gke-k8s-learn-gke-spot-pool-fe91e0ef-1q4t   123m         6%       1121Mi          18%
gke-k8s-learn-gke-spot-pool-fe91e0ef-wf9q   108m         5%       975Mi           16%
```

逐列判读 `kubectl get nodes -o wide`：
- `NAME`：节点主机名（同时也是 `kubernetes.io/hostname` 标签值，后面做反亲和性会用到）。
- `STATUS`：`Ready` 表示节点健康且接受调度；`NotReady` 排查节点宕机/kubelet 挂掉；`Ready,SchedulingDisabled` 表示刚被你执行了 `cordon` 封锁！
- `ROLES`：GKE 托管控制面不暴露 Master 节点，所以这里全显示 `<none>`（正常现象，别以为丢了 master！）。
- `VERSION`：`v1.36.6-gke.1146000`，代表 Kubernetes `1.36.6` 的 GKE 补丁版。
- `INTERNAL-IP`：`10.10.0.4` / `10.10.0.5`，严格落在第 02 册主子网 `k8s-learn-subnet` 里！
- `OS-IMAGE` / `CONTAINER-RUNTIME`：**历史基线说明**——上方 `evidence/01-nodes.txt` 采集于早期 `spot-pool` + 只读 **COS（Container-Optimized OS）** 节点；现行 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 已统一为 **`default-pool` + `UBUNTU_CONTAINERD`**（`standard`: `2 × e2-standard-2` ~`11.8 GiB`；`fullstack`: `2 × n2-standard-4` ~`26.45 GiB`），运行时同为 **`containerd`**（告别 Docker shim）。

逐列判读 `kubectl top nodes`：
- `CPU(cores)`：`123m` 中的 **`m` = millicore（毫核）**，**`1000m = 1 个完整 vCPU`**！所以 `123m` ≈ `0.123` 核（`123m / ~1930m ≈ 6%`）。
- `MEMORY(bytes)`：`1121Mi` 中的 **`Mi` = MiB（1024 进制兆字节）**；GKE 自带 `metrics-server`，所以 `kubectl top` 开箱即用（它也是后面第 06 册 HPA 自动扩缩容的数据来源！）。

![【云端实拍标注】GKE 集群双节点 Ready 与全栈请求水位实拍](../docs/images/05k_real_gke_nodes_ready.png)

**实拍核验与点击要点**：
- **① 节点池与版本核对**：`default-pool` 显示 `1.36.6-gke.1146000`、`2 × n2-standard-4`、`ubuntu_containerd`、自动扩缩「关闭」，Pod 网段为 `10.20.0.0/16`。
- **② 双节点 `Requests` vs 实时工作集**：控制台实拍展示已承诺**请求**内存 **`11.53 GB + 8.98 GB / 28.4 GB`**（十进制 GB；CPU 请求 `3.75 / 3.92`、`3.77 / 3.92`）；对照 `evidence/31-fullstack-all-layers-pods.txt` 实测 `kubectl top nodes` 实时工作集，全部 7 层同时运行仅消耗 **`9,604 Mi + 8,220 Mi = 17.4 GiB / 26.45 GiB`**（`70% / 60%` RAM，单节点可分配 `3920m` CPU、`Ubuntu 24.04.5 LTS`）。
- **③ 排查 `Pending` 先看 `Requests`**：即使实时工作集还有余量，只要新增 Pod 的 `requests` 让合计超过 `Allocatable`（如 `3.92 CPU`），调度器仍会报 `Insufficient cpu`。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解节点列表页 `Allocatable`、`Requests` 与污点字段含义，与上方云端实拍相互对照。

![GKE 节点列表页导览：Ready 状态、可分配容量与污点检查](../docs/images/05k_gke_nodes_status_webui.png)

**看图导览与操作要点**：

- **① 看懂 `Allocatable` 与物理规格的差值**：单台 `e2-standard-2`（8 GiB）扣除内核与 `kubelet` 预留后约剩 `6.32 GiB` 可分配，2 台合计约 `11.8 GiB`（`standard` 档）。
- **② 区分 `Requests` 与实时使用率**：列表里展示的是已承诺预留的 `Requests` 总和而非 `kubectl top` 实时消耗；新 Pod 只要让 `Requests` 超过 `Allocatable` 就会卡在 `Pending`。
- **③ 检查节点污点与维护封锁态**：健康节点应为 `Ready` 且无异常污点；若看到 `SchedulingDisabled` 说明执行过 `cordon`，维护完务必立刻 `uncordon`。

### 3.4 节点池自动扩缩容（Cluster Autoscaler）vs 手动 `resize`

新手看到图 `05c` 红框 ② 写着 `自动扩缩 关闭`，常问：“生产里难道要半夜爬起来手动敲 `resize` 吗？”——**生产不靠人肉，靠 Cluster Autoscaler（CA）！** 但在学习实验里我们故意关掉它：

| 对比维度 | 手动 `resize`（本项目默认） | 自动扩缩 `--enable-autoscaling`（生产推荐） |
| --- | --- | --- |
| **触发条件** | SRE 敲命令决定几台节点 | 只要有 Pod 因为 `Insufficient cpu/memory` 卡在 `Pending` 就自动加节点 |
| **缩容条件** | 手动敲回 `2` | 节点空闲超过 ~10 分钟且无阻塞 Pod 时自动删机 |
| **学习期风险** | **费用完全可控**（绝对不会自己狂买机器） | 如果压测失控或 `replicas` 写错，可能偷偷飙到 `max-nodes` 吃光赠金！ |
| **开启命令参考** | 见下文 6.3 节 | `gcloud container clusters update ... --enable-autoscaling --min-nodes=2 --max-nodes=4` |

> **关键联动关系**：**HPA（第 06 册）加减的是 Pod 数量，CA（Cluster Autoscaler）加减的是 Node 虚拟机数量**！先由 HPA 扩 Pod，直到节点装不下变 `Pending`，再由 CA 扩机器！

---

## 四、彻底搞懂 `kubeconfig` 与 `gke-gcloud-auth-plugin` 认证流转


![kubeconfig 三大核心块逐行解剖](../docs/images/05h_kubeconfig_three_blocks_anatomy.png)

> **图解导读**：记住三角关系——`clusters` 写去哪连+CA 验真、`users` 写调用 `gke-gcloud-auth-plugin` 动态换票（不存永久管理员私钥）、`contexts` 把两者和默认命名空间粘合在一起，切换多集群只需 `kubectl config use-context`。

很多初学者把 `~/.kube/config` 当成神秘天书。其实它就是一个 YAML **“通信录 + 门禁卡夹”**，里面只有三块内容：`clusters`（去哪连 API Server + CA 根证书）、`users`（我是谁 + 怎么拿通行证）、`contexts`（把哪个集群 + 哪个用户 + 默认哪个命名空间绑成一套快捷方式）。

```mermaid
sequenceDiagram
    participant K as kubectl
    participant F as ~/.kube/config
    participant P as gke-gcloud-auth-plugin
    participant M as GCE Metadata / gcloud 登录态
    participant A as GKE API Server (:443)
    K->>F: 读取 current-context
    F-->>K: server=https://34.x.x.x, user.exec=gke-gcloud-auth-plugin
    K->>P: 调用 exec 插件获取短期凭证
    P->>M: 拉取短期 OAuth Access Token (约 1h 过期)
    M-->>P: 返回 Token
    P-->>K: 输出 ExecCredential JSON
    K->>A: HTTPS 请求 + Authorization Bearer Token + 校验 CA 证书
    A-->>K: RBAC / IAM 鉴权通过，返回集群资源!
```

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 查看当前生效的精简 kubeconfig 结构（不含私钥，可安全截图学习！）
kubectl config view --minify
kubectl config get-contexts

# 常用高效操作：切换默认命名空间（以后不用每条命令手敲 -n kubeforge！）
kubectl config set-context --current --namespace=kubeforge

# 如果你以后有多个集群，这样切换上下文：
# kubectl config use-context gke_k8s-learn-shy_us-central1-a_k8s-learn-gke
```

> **安全亮点**：你会看到 `user.exec.command: gke-gcloud-auth-plugin`，而不是明文写死的密码或永不过期的客户端证书——即使 `~/.kube/config` 意外泄露，别人机器上没有你的 GCP 登录态或 `k8s-mgr-sa` 身份也**完全连不进来**！（不过注意：第 12 册接入 Kuboard 时，因为 Kuboard 容器里没有 `gke-gcloud-auth-plugin`，所以专门签发了受 RBAC 管控的静态 `ServiceAccount` Token，见 [第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)！）

---

## 五、零基础初学者 `kubectl` 全套生存指南（背熟这 10 招横着走！）

![【云端实拍标注】全栈 7 层工作负载运行清单（节选）](../docs/images/05l_real_gke_workloads_all.png)

**实拍核验与点击要点**：
- **① 核心组件全线 `OK`**：筛选条件「是系统对象：False」后，可见 `alertmanager`、`argocd-*`（5 个核心组件）、`capi-controller-manager`、`cert-manager-*` 与 `elasticsearch` 均显示绿勾 `OK`。
- **② 真实配额作用域告警案例**：底部 `rook-ceph` 的 `csi-cephfsplugin-provisioner` 与 `csi-rbdplugin-provisioner` 提示 `insufficient quota to match these scopes: PriorityClass In [system-node-critical system-cluster-critical]`，演示了 `ResourceQuota` 作用域错配如何拦截高优先级系统插件。
- **③ 按命名空间分段巡检**：在顶部「命名空间」下拉中切换 `kubeforge`、`monitoring`、`logging-efk` 等目标组，快速核对副本就绪比。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解工作负载概览页筛选栏、副本比例与异常状态定位分区，与上方云端实拍相互对照。

![GKE 工作负载概览页导览：Namespace 筛选、副本就绪与异常红点排查](../docs/images/05l_gke_workloads_overview_webui.png)

**看图导览与操作要点**：

- **① 先按 `Namespace` 过滤视野**：勾选 `kubeforge`、`logging` 等业务命名空间，避免被大量 `kube-system` 系统组件干扰判断。
- **② 核对副本就绪比（如 `2 / 2`）**：只有全部副本通过 `Readiness` 探针才算健康；若长期停在 `0 / 1` 或 `1 / 2`，说明新副本调度或启动受阻。
- **③ 点开红色异常行直达排障**：红色 `Pending` 行点击名称可直看 Events 与容器 Logs，也可切至「应用错误」视图汇总全集群故障（等价下方 `kubectl get pods -A --field-selector=status.phase!=Running`）。

**执行环境**：`[管理机 k8s-mgr 终端 A]`（在 `[本机 Windows PowerShell]` 用时记得不要用 `alias`，而用 `Set-Alias -Name k -Value kubectl` 且不支持 `|` 接 `tail`/`grep`，改用 `Select-Object -Last 30` 和 `Select-String`）

```bash
# 0. 配置快捷别名（写进 ~/.bashrc 永久生效）
alias k=kubectl
alias kgp='kubectl get pods -o wide'

# 1. 【get】看列表：支持多资源逗号连写、-A 全命名空间、-o wide 看 IP 和节点、-w 实时盯变化
kubectl get deploy,sts,ds,pods,svc -n kubeforge -o wide
kubectl get pods -A --field-selector=status.phase!=Running    # 一秒揪出全集群所有不健康的 Pod！
kubectl get pods -n kubeforge -w                               # 实时监听（按 Ctrl+C 退出）

# 2. 【describe】查户口 + 看最后面 Events（排 Pending / ImagePullBackOff / CrashLoop 第一招！）
kubectl describe node "$(kubectl get nodes -o jsonpath='{.items[0].metadata.name}')" | grep -A 15 "Allocated resources"
kubectl describe pod <POD_NAME> -n kubeforge

# 3. 【logs】看容器输出日志（必会三个王炸参数：-f 追踪、--previous 看上次崩溃遗言、-c 指定多容器之一！）
kubectl logs -n kubeforge <POD_NAME> --tail=50 -f
kubectl logs -n kubeforge <POD_NAME> --previous                # 容器重启了？加 --previous 才能看到死前最后一行！

# 4. 【exec】钻进容器黑框里亲手排查（-- 后面的命令才是容器里执行的）
kubectl exec -it -n kubeforge <POD_NAME> -- sh                 # alpine/busybox 用 sh；Debian/Ubuntu 用 bash

# 5. 【top】看实时 CPU / 内存占用（记得是实时消耗，不是 requests！）
kubectl top nodes
kubectl top pods -n kubeforge --containers

# 6. 【events】看全集群近期告警事件时间线（谁在重启、谁拉镜失败、谁触发扩缩容一目了然！）
kubectl get events -A --sort-by=.lastTimestamp | tail -n 30

# 7. 【explain】离线自带的 YAML 字典！（忘缩进、忘字段名、忘取值范围？比搜 Google 快 10 倍！）
kubectl explain deployment.spec.strategy.rollingUpdate
kubectl explain pod.spec.containers.readinessProbe --recursive

# 8. 【jsonpath】精准抠字段（SRE 写自动化脚本必备）
kubectl get pods -n kubeforge \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.podIP}{"\t"}{.spec.nodeName}{"\n"}{end}'

# 9. 【custom-columns】自定义清爽表格（看每个 Pod 实际配了哪些 requests/limits！）
kubectl get pods -n kubeforge \
  -o custom-columns="NAME:.metadata.name,NODE:.spec.nodeName,CPU_REQ:.spec.containers[0].resources.requests.cpu,MEM_LIM:.spec.containers[0].resources.limits.memory"

# 10. 【rollout】零停机发布管理三连（看进度、看历史版本、一键秒级回滚！）
kubectl rollout status deployment/kubeforge-go -n kubeforge
kubectl rollout history deployment/kubeforge-go -n kubeforge
# kubectl rollout undo deployment/kubeforge-go -n kubeforge
```

### 5.1 小白必背：`kubectl` 高频资源短名缩写 & PowerShell 对照表

在 Linux 终端少敲一半字母的秘密——官方内置短名（用 `kubectl api-resources` 可查全部）：

| 完整资源名 | 官方短名 | 本项目示例命令 |
| --- | --- | --- |
| `pods` | `po` | `kubectl get po -n kubeforge` |
| `deployments` | `deploy` | `kubectl get deploy -n kubeforge` |
| `statefulsets` | `sts` | `kubectl get sts -n kubeforge` |
| `daemonsets` | `ds` | `kubectl get ds -n logging` |
| `services` | `svc` | `kubectl get svc -n kubeforge` |
| `namespaces` | `ns` | `kubectl get ns` |
| `nodes` | `no` | `kubectl get no -o wide` |
| `configmaps` | `cm` | `kubectl get cm -n kubeforge` |
| `networkpolicies` | `netpol` | `kubectl get netpol -n kubeforge` |
| `horizontalpodautoscalers` | `hpa` | `kubectl get hpa -n kubeforge` |
| `poddisruptionbudgets` | `pdb` | `kubectl get pdb -n kubeforge` |
| `persistentvolumeclaims` | `pvc` | `kubectl get pvc -n logging` |
| `events` | `ev` | `kubectl get ev -n kubeforge` |

如果你偶尔直接在 **`[本机 Windows PowerShell]`** 敲 `kubectl`，记住这 4 个管道替换：

| Linux Bash 写法（`k8s-mgr`） | Windows PowerShell 5.1 等价写法 |
| --- | --- |
| `kubectl get events -A \| tail -n 30` | `kubectl get events -A \| Select-Object -Last 30` |
| `kubectl describe node $NODE \| grep -A 15 "Allocated"` | `kubectl describe node $NODE \| Select-String -Pattern "Allocated" -Context 0,15` |
| `kubectl logs pod --tail=50 \| grep error` | `kubectl logs pod --tail=50 \| Select-String "error"` |
| `NODE=$(kubectl get nodes -o jsonpath=...)` | `$NODE = kubectl get nodes -o jsonpath=...` |

![日常集群运维高频 kubectl 命令对照：三大核心场景速查矩阵](../docs/images/05q_kubectl_daily_ops_matrix.png)

**看图导览与操作要点**：

- **① 节点诊断列**：按「`get no -o wide` → `describe no` 看 `Allocated` → `top` 看实时 → `get ev -A` 看事件」顺序定位异常，不混用 `Requests` 与实时用量。
- **② 上下文切换列**：用 `set-context --current --namespace=kubeforge` 省掉重复敲 `-n`；排查崩溃重启务必加 `--previous` 看上一任容器遗言。
- **③ 扩缩容维护列**：修节点严格遵守 `cordon -> drain --ignore-daemonsets -> uncordon`，移除污点直接在命令末尾加减号 `-`，云层节点数量调整则用 `gcloud node-pools resize`。

### 5.2 逐行判读 `kubectl describe node` 的 `Allocated resources`（对照图 `05c` 红框 ③！）

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
NODE=$(kubectl get nodes -o jsonpath='{.items[0].metadata.name}')
kubectl describe node "$NODE" | grep -A 12 "Allocated resources"
```

典型实测结构解读（与图 `05c` `1.09 CPU / 1.93 CPU`、`1.69 GB / 6.32 GB` 互相印证）：

```text
Allocated resources:
  (Total limits may be over 100 percent, i.e., overcommitted.)
  Resource           Requests       Limits
  --------           --------       ------
  cpu                1090m (56%)    2450m (126%)
  memory             1690Mi (26%)   4096Mi (63%)
  ephemeral-storage  0 (0%)         0 (0%)
  hugepages-2Mi      0 (0%)         0 (0%)
```

- **看懂括号里的超卖提醒！** `Total limits may be over 100 percent`（如上面 `cpu limits = 126%`）是**完全正常的超卖（Overcommit）**！调度器只按 **`Requests`（保证预留，本例 `56%` / `26%`）** 决定能不能把新 Pod 放进来；只要 `Requests` 没超 `100%`，就能调度！
- **但如果 `memory Limits` 远超 `100%` 且所有业务同时冲高**，节点物理内存就会真的耗尽，触发 Linux 内核和 `kubelet` 按第 06 册的 QoS 顺序逐个杀掉 `BestEffort` → `Burstable` Pod！

![【云端实拍标注】GKE 审计日志流（含自定义 Operator 状态调谐）](../docs/images/05r_real_gke_events_logs.png)

**实拍核验与点击要点**：
- **① 捕捉自定义 Operator 调谐审计**：顶部高亮行直接抓到 `kubeforge-shc-operator` 调用 **`io.kubeforge.ops.v1alpha1.servicehealthchecks.status.patch`** 更新 `ServiceHealthCheck` 健康状态。
- **② 同屏观察多控制器协作**：下方同时滚动输出 `istio-system:istio-leader`、`tekton-pipelines` 与 `filestore-csi` 等租约续期与资源变更审计日志，便于定位谁在何时改了集群对象。
- **③ 按严重级别与过滤条件秒筛**：排障时把「严重级别」切至 `Error` / `Warning` 或搜索 `FailedScheduling` / `Insufficient`，即可配合下方 Events 排障拆解图锁定根因。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解控制台 Events 选项卡排查 `Insufficient` 与 `Quota` 报错的字段结构，补充说明上方实时审计日志流实拍。

![GKE 控制台 Events 选项卡排查 Insufficient cpu/memory 与调度失败导览](../docs/images/05r_gke_events_audit_webui.png)

**看图导览与操作要点**：

- **① 用关键词秒筛调度故障**：在控制台筛选栏组合 `FailedScheduling`、`Insufficient`、`violate`，可快速从海量普通事件里定位真正阻塞点。
- **② 区分 `Insufficient` 与 `Quota` 满额**：`Insufficient memory` 是节点 `Requests` 满了，而 `exceeded quota` 是命名空间 `ResourceQuota` 总电闸满了，哪怕节点很空也会拒建。
- **③ 见 `EvictionBlocked` 切勿强删**：它说明 PDB（`minAvailable: 1`）正在忠实护盘，务必等另一台节点上的新副本变为 `1/1 Ready` 后再重新 `drain`。

---

> [!TIP] **本地 `kubeadm` ↔ 公有云 `GKE` 迁移速查（控制面与备份）**
> - 本地 `kubeadm` 控制面以静态 Pod 跑在 `/etc/kubernetes/manifests/*.yaml`，日常须自行 `etcdctl snapshot save` 备份 `etcd` 与续期证书；
> - GKE 控制面全托管（无法 SSH 登录 Master，排障改看 **Cloud Audit Log** 与控制面事件），且利用 Zonal 免费控制面可通过 **`pause_lab.sh` 缩至 0 节点保留全部 `etcd` 对象状态**！

## 六、Day-2 SRE 节点运维：`cordon / drain / uncordon`、节点池扩缩容与污点容忍

### 6.1 生活类比：高速公路修路分流

给一台正在跑业务的节点打补丁或下线，**绝不能直接拔电源（`poweroff`）！** 标准动作就像高速交警修路：
1. **`cordon`（放雪糕筒封道）**：只禁止新车（新 Pod）开进这条车道，已在里面的车先照常开完。
2. **`drain`（温和疏散车辆）**：礼貌通知节点上的现有 Pod“请收拾好正在处理的请求（`SIGTERM` 优雅停机），搬到旁边节点去！”，且**严格遵守 PDB 最低可用副本数**。
3. **`uncordon`（修完撤除雪糕筒）**：节点维护好后恢复接单，重新接受新 Pod 调度。

### 6.2 实操 `cordon` → `drain` → `uncordon`

![节点无损维护与滚动升级：cordon -> drain -> uncordon 全流程](../docs/images/05g_cordon_drain_rolling_upgrade.png)

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 先选中第 1 台节点名字放进变量
NODE=$(kubectl get nodes -o jsonpath='{.items[0].metadata.name}')
echo "目标维护节点: $NODE"

# 第一步：封锁节点（STATUS 会变为 Ready,SchedulingDisabled）
kubectl cordon "$NODE"
kubectl get nodes

# 第二步：安全驱逐该节点上所有业务 Pod（会自动遵守第 06 册的 PDB minAvailable: 1！）
#   --ignore-daemonsets      忽略每台节点必跑的 alloy / node-exporter 等 DaemonSet（不加必报错！）
#   --delete-emptydir-data   允许驱逐挂载了临时 emptyDir 的 Pod（如实验版 Redis；注意会清空内存/临时盘！）
#   --grace-period=30        给 Go 服务最多 30 秒处理完在途 HTTP 请求再退出
kubectl drain "$NODE" \
  --ignore-daemonsets \
  --delete-emptydir-data \
  --grace-period=30

# 验收：观察 kubeforge 下所有业务 Pod 是否都平滑漂到了另一台节点，且 curl 不中断！
kubectl get pods -n kubeforge -o wide

# 第三步：维护完毕，解除封锁恢复调度！
# （注意：已飘走的 Pod 不会自动迁回来，这是 K8s 的正常行为，新创建的 Pod 会重新打散进来）
kubectl uncordon "$NODE"
kubectl get nodes
```

> **遇到这个报错反而要恭喜你！**
> `error when evicting pods/"kubeforge-go-..." : Cannot evict pod as it would violate the pod's disruption budget.`
> 这证明你配的 **PDB（`minAvailable: 1`）正在忠实护盘**！常见原因：副本只有 1 个，或者另一个副本还没 `Ready`，或者目标节点资源不够起新副本。先确认另一台节点资源够、新副本就绪后再重新 `drain`——**千万别图省事加 `--disable-eviction`！**

### 6.3 节点池扩缩容与 `Taints & Tolerations`（污点与容忍）

生活类比：
- **污点（Taint）** = 节点贴在门上的告示牌：“**非请勿入 / 只接待持通行证的贵宾！**”
- **容忍（Toleration）** = 某个特殊 Pod 怀里揣着的“**贵宾通行证**”（如监控/GPU 任务）。

![【云端实拍标注】GKE 集群可观测性 CPU 与内存请求曲线实拍](../docs/images/05o_real_gke_nodepool_resize.png)

**实拍核验与点击要点**：
- **① 前 5 命名空间 CPU / 内存请求曲线**：实拍直观对比 `argocd`、`cattle-turtles-system`、`gmp-system`、`istio-system`、`monitoring` 与 `tekton-pipelines` 在 1 小时窗口内的请求利用率，为决定何时扩容或缩容节点池提供数据依据。
- **② 盯住容器重启与托管指标**：下方卡片同步展示「每分钟容器重启次数」与「注入的托管式 Prometheus 示例」，排查 OOM 或重启风暴无需先开外部看板。
- **③ 搭配下方扩缩容拆解图操作**：确认水位趋势后，若需把 `default-pool` 缩到 `0` 休眠或跨机型迁移，请按下方字段与结构拆解图与 `resize` 命令执行。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 GKE 节点池数量原地 `resize` 归零与跨机型新建节点池迁移动作，补充说明上方可观测性容量水位实拍。

![GKE 节点池缩容 2->0 休眠与按需升配 standard->fullstack 页面导览](../docs/images/05o_gke_resize_pool_webui.png)

**看图导览与操作要点**：

- **① 数量支持原地 `resize` 归零**：把 `default-pool` 改到 `0` 可隔夜休眠省算力，临时压测可扩到 `3`；操作前先用 `list` 确认池名是 `default-pool` 还是 `spot-pool`。
- **② 机型升配必须新建节点池**：GKE 不支持把现有池从 `e2-standard-2` 原地改成 `n2-standard-4`；标准流程是「新建 `fullstack-pool` → `cordon/drain` 迁移旧池 → 删除旧池」。
- **③ 迁空核验后再删旧池**：务必确认旧池上无业务 Pod 再执行删除，以免出现业务中断或双倍节点池同时计费。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 先查出当前集群真实的节点池名称（可能是 default-pool 或 spot-pool！）
POOL=$(gcloud container node-pools list \
  --cluster=k8s-learn-gke --zone=us-central1-a --project=k8s-learn-shy \
  --format="value(name)" | head -n 1)
echo "当前节点池名称: $POOL"

# 2. 手动扩到 3 台节点（大压测或跑大型组件时临时加资源，用完立刻缩回省钱！）
gcloud container node-pools resize "$POOL" \
  --cluster=k8s-learn-gke --zone=us-central1-a --project=k8s-learn-shy \
  --num-nodes=3 --quiet

# 3. 缩回 2 台节点
gcloud container node-pools resize "$POOL" \
  --cluster=k8s-learn-gke --zone=us-central1-a --project=k8s-learn-shy \
  --num-nodes=2 --quiet

# 4. 给节点打污点（三种级别：NoSchedule / PreferNoSchedule / NoExecute）
kubectl taint nodes "$NODE" workload=critical:NoSchedule
kubectl describe node "$NODE" | grep -A 3 Taints

# 5. 练习完毕立刻移除污点（秘密武器：在末尾加一个减号 - ！）
kubectl taint nodes "$NODE" workload=critical:NoSchedule-
```

三种污点效果必背对比表（面试高频！）：

| 污点 Effect | 对**新来的**无容忍 Pod 怎么办？ | 对**已在节点上跑着的**旧 Pod 怎么办？ | 典型生产场景 |
| --- | --- | --- | --- |
| **`NoSchedule`** | **硬拦截**，绝不调度进来 | 不赶走，继续跑完 | GPU 专机、按量核心池 |
| **`PreferNoSchedule`** | **软劝退**，实在没别的地方再去 | 不赶走 | 尽量避开特定节点 |
| **`NoExecute`** | **硬拦截**，绝不调度进来 | **立刻驱逐赶走！**（Node 失联时系统自动加此污点） | 节点故障隔离、紧急排空 |

配套 Pod YAML 怎么写“贵宾通行证（Toleration）”：

```yaml
spec:
  tolerations:
    - key: "workload"          # 对应节点污点 key
      operator: "Equal"        # Equal 精确匹配值；或 Exists 只看 key 存在
      value: "critical"        # 对应污点 value
      effect: "NoSchedule"     # 对应污点级别（不写则容忍所有级别）
```

---

## 七、命名空间资源治理：`ResourceQuota` 与 `LimitRange`

> **一键下发清单**：本节成对的 `ResourceQuota` + `LimitRange` 已固化为仓库文件 [`deploy/governance/quota-limitrange.yaml`](../deploy/governance/quota-limitrange.yaml)，可直接执行 `kubectl apply -f deploy/governance/quota-limitrange.yaml`。

### 7.1 生活类比：整栋楼的总电闸 vs 每户人家的漏电开关

在多团队共享集群里，如果某实习生写了个 Deployment 忘了填 `limits` 或者手滑写成 `replicas: 100`，一瞬间就能把所有节点内存吃爆拖垮别人！两道护栏分工明确：
- **`ResourceQuota`（总电闸）**：管**整个命名空间**的总账（最多 20 个 Pod，全空间总申请 CPU 不超 1 核、总上限内存不超 2Gi）。
- **`LimitRange`（单户空开）**：管**单个容器**的默认底线与上限——谁交 YAML 忘了写 `resources`，自动帮他补上默认值，消灭“裸奔”的 `BestEffort` Pod！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ResourceQuota
metadata:
  name: kubeforge-quota
  namespace: kubeforge
spec:
  hard:
    requests.cpu: "1"          # 整个 kubeforge 空间所有容器 requests.cpu 之和 <= 1 核 (1000m)
    requests.memory: 1Gi       # 所有容器 requests.memory 之和 <= 1 GiB
    limits.cpu: "2"            # 所有容器 limits.cpu 之和 <= 2 核
    limits.memory: 2Gi         # 所有容器 limits.memory 之和 <= 2 GiB
    pods: "20"                 # 最多允许同时存在 20 个 Pod（防死循环狂起 Pod）
---
apiVersion: v1
kind: LimitRange
metadata:
  name: kubeforge-defaults
  namespace: kubeforge
spec:
  limits:
    - type: Container
      default:                 # 没写 limits 的容器自动补：100m / 128Mi
        cpu: 100m
        memory: 128Mi
      defaultRequest:          # 没写 requests 的容器自动补：25m / 32Mi
        cpu: 25m
        memory: 32Mi
EOF

# 查看配额当前已用（Used）vs 上限（Hard）！
kubectl describe quota kubeforge-quota -n kubeforge
kubectl describe limitrange kubeforge-defaults -n kubeforge
```

> **超级坑点提醒**：一旦在命名空间配了 `ResourceQuota`（限了 `requests.cpu`/`limits.memory`），**任何没写 `resources` 且没被 `LimitRange` 补齐默认值的 Pod 都会直接创建失败！** 所以生产上 `ResourceQuota` 和 `LimitRange` **总是成对下发**。

---

## 八、Pod 调度进阶：`podAntiAffinity` 反亲和性（防单台 Spot 被回收全军覆没！）

> **一键演练清单**：本节演示 Deployment 已固化为仓库文件 [`deploy/governance/anti-affinity-demo.yaml`](../deploy/governance/anti-affinity-demo.yaml)，可直接执行 `kubectl apply -f deploy/governance/anti-affinity-demo.yaml` 核验双副本打散落点。

本项目 GKE 跑的是 2 台 **Spot 抢占式节点**。如果 `kubeforge-go` 的 2 个副本凑巧被调度到同一台节点上，一旦那台 Spot 机器被 Google 提前 30 秒通知回收，业务就会**瞬间 100% 宕机**！

解法：**Pod 反亲和性（`podAntiAffinity`）+ 软约束（`preferredDuringSchedulingIgnoredDuringExecution`）**——平时尽量把相同 `app` 的两个副本**拆散放到 2 台不同节点**；万一某刻只剩 1 台节点，也依然允许调度启动（比硬约束 `required...` 不容易卡死 `Pending`！）。

![Spot 抢占回收全链路自愈流：PDB 护盘到副本重建与卷重挂](../docs/images/05p_spot_preemption_recovery_flow.png)

**看图导览与操作要点**：

- **① 提前 30 秒抢占通知触发护盘**：Spot 回收时 `kubelet` 发送 `SIGTERM` 收尾在途请求，PDB（`minAvailable: 1`）与反亲和备机保障业务不断线。
- **② 底层自动补建新节点**：GKE 实例组在约 2–3 分钟内自动拉起新 `UBUNTU_CONTAINERD` 节点，并补齐所有系统 `DaemonSets`。
- **③ 无状态重建与有状态重挂双路自愈**：无状态副本立即在健康节点拉起；挂了 `standard-rwo` 云盘的有状态 Pod 待旧盘解绑后自动重挂，`Readiness` 通过即恢复引流。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubeforge-ha-demo
  namespace: kubeforge
spec:
  replicas: 2
  selector:
    matchLabels:
      app: kubeforge-ha-demo
  template:
    metadata:
      labels:
        app: kubeforge-ha-demo
    spec:
      affinity:
        # 1) 节点亲和性（硬约束）：必须调度到 amd64 架构节点
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/arch
                    operator: In
                    values: ["amd64"]
        # 2) Pod 反亲和性（软约束权重 100）：尽量不让相同 app 的两个 Pod 挤同一宿主机！
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                topologyKey: kubernetes.io/hostname   # 跨节点打散；若跨可用区则写 topology.kubernetes.io/zone
                labelSelector:
                  matchExpressions:
                    - key: app
                      operator: In
                      values: ["kubeforge-ha-demo"]
      containers:
        - name: web
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.0
          ports: [{ containerPort: 8080 }]
          resources:
            requests: { cpu: 20m, memory: 24Mi }
            limits:   { cpu: 50m, memory: 48Mi }
EOF

# 等待就绪，核验 2 个 Pod 的 NODE 列是否分别落在 2 台不同的节点上！
kubectl -n kubeforge rollout status deployment/kubeforge-ha-demo --timeout=120s
kubectl -n kubeforge get pods -l app=kubeforge-ha-demo -o wide

# 练习完毕删除演示 Deployment（保持命名空间整洁）
kubectl -n kubeforge delete deployment kubeforge-ha-demo
```

### 8.1 四大调度控制机制一图总结（面试必问！）

| 机制 | 谁在挑谁？ | 硬约束 vs 软约束 | 典型生产用途 |
| --- | --- | --- | --- |
| `nodeSelector` | Pod 简单等值挑节点 | 仅硬约束 | `disktype: ssd` |
| `nodeAffinity` | Pod 灵活条件挑节点 | 支持 `required`（硬）/ `preferred`（软）+ `In/NotIn/Exists` | 区分 Spot 池与按量核心池 |
| `podAntiAffinity` | Pod 躲开其他 Pod | 硬 / 软 + `topologyKey` | **核心服务副本跨节点/跨可用区打散** |
| `Taints & Tolerations` | **节点主动排斥 Pod** | `NoSchedule` / `PreferNoSchedule` / `NoExecute` | GPU 节点专用、故障隔离 |

> **一句话神总结**：`Affinity` 是 **Pod 主动挑节点/避邻居**；`Taint` 是 **节点主动贴门禁赶 Pod**；`Drain` 是 **SRE 平滑清空整台节点**！

---

## 分节学习省钱实战：0 节点隔夜休眠（保留 etcd 状态）与次日 2 分钟恢复

如果你每天学 1–2 小时、连续学一两周，**每次下课都 `down_gke.sh` 删掉整个集群再重装 Argo CD、Prometheus、Rook-Ceph，太浪费时间！** 反过来如果不关机让集群挂一整夜，白白烧赠金。利用 **Zonal GKE 控制面 Free Tier `$0/月`**，我们打造了「**隔夜 0 节点休眠（模式 A）**」闭环——Worker 节点归 `0` + `k8s-mgr` 关机，**算力与临时公网 IP 费归 `$0/h`**，但 **Namespace / CRD / Helm Release / RBAC / Argo CD 状态 100% 留在托管 `etcd` 里**，第二天 2 分钟一键满血恢复！

![隔夜 0 节点休眠 vs 跨周彻底销毁闭环](../docs/images/05d_hibernate_zero_node_flow.png)

### 休眠 vs 彻底销毁决策对照表

| 场景维度 | 模式 A：隔夜 0 节点休眠（`pause_lab.sh`） | 模式 B：跨周彻底销毁（`down_gke.sh` + `cleanup_gcp_api.py --apply`） |
| --- | --- | --- |
| **适用停学时长** | 连续学习期（隔夜 / 停学 **≤ 3 天**） | 停学 **> 3 天** 或全部结课归档 |
| **GKE 控制面 & `etcd` 状态** | **100% 保留**（Zonal Free Tier **`$0/h`**） | 彻底删除 |
| **Worker 节点算力费** | 缩至 `0` 台 → **`$0/h`** | **`$0/h`** |
| **LB Forwarding Rule 费** | 加 `--detach-lb` 删除后 → **`$0/h`**（否则 `~$0.025/h`） | 自动清理 → **`$0/h`** |
| **保留的磁盘小额费用** | `k8s-mgr` 30G (`~$1.2/月`) + 可选 Loki 5G PVC (`~$0.20/月`) | 仅留 `k8s-mgr` 30G (`~$1.2/月`) |
| **次日恢复耗时** | **约 90 秒 – 2 分钟**（无需重装 Helm / 插件） | 重建集群 + 重装核心栈约 **8–15 分钟** |

### 一键休眠与次日按册恢复实操

![隔夜 0 节点休眠与次日 2 分钟恢复四步 SOP](../docs/images/05n_pause_resume_step_guide.png)

**看图导览与操作要点**：

- **① 必须在「本机 Git Bash / WSL」执行**：切勿 SSH 进 `k8s-mgr` 后在里面跑 `pause_lab.sh`，否则 VM 一停机当前连接会直接中断。
- **② 先 `--dry-run` 再加 `--detach-lb`**：提前核对活跃 Rook-Ceph 与收费 LoadBalancer（每条约 `$0.025/h`），节点归 `0` 后算力与临时 IP 归 `$0/h` 且托管 `etcd` 状态 100% 留存。
- **③ 次日按册唤醒并重跑隧道助手**：`resume_lab.sh --chapter <NN>` 自动拉起 `k8s-mgr` 与匹配档位集群（约 90–120 秒），随后用 `tunnel_helper.ps1` 刷新新临时 IP 并重连 7 端口。

![分节学习一键休眠与次日恢复脚本执行演示](../docs/images/05e_resume_chapter_terminal_annotated.png)

**执行环境**：`[管理机 k8s-mgr 终端 A]` 或 `[本机 Windows PowerShell（支持 Git Bash / WSL）]`

```bash
# 1. 下课隔夜休眠（先演练确认命令可加 --dry-run）
#    加 --detach-lb 可同时摘掉收费的 Gateway/Ingress/LoadBalancer 规则（避免 $0.025/h）
bash scripts/pause_lab.sh --detach-lb

# 2. 次日上课按章节自动唤醒最低科学档位（如第 14 册自动匹配 standard 4C/16G）
#    - 01/02/03/04/13 -> minimal (GKE $0/h)
#    - 05..12, 14..20, 22 -> standard (4C/16G UBUNTU_CONTAINERD)
#    - 21 -> fullstack (8C/32G UBUNTU_CONTAINERD)
bash scripts/resume_lab.sh --chapter 14
```

**执行环境**：`[本机 Windows PowerShell]`（恢复后一键拉起 7 端口 SSH 加密隧道）

```powershell
powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1
```

> **成本红线提醒**：`pause_lab.sh` 会刻意保留你的 `rook-osd-*`（3×20G，约 `$2.4/月`）和 `loki` PVC（5G，约 `$0.20/月`）以免丢实验数据；`scripts/up_gke.sh` 现已默认附带 `--no-enable-managed-prometheus` 避免 GMP 双写采样费（`HK$2.63/两天实测`）。如果超过 3 天不碰集群，请先跑只读巡检 `python scripts/cleanup_gcp_api.py --project=<PROJECT_ID>`，核对列表后再显式执行 `bash scripts/down_gke.sh && python scripts/cleanup_gcp_api.py --apply --project=<PROJECT_ID> --yes`！

---

## 本章高频面试真题与深挖追问

### Q1. 请画出 Kubernetes 控制面 4 个组件和 Worker 节点 3 个组件，并说明一条 `kubectl apply` 的完整流转路径。

控制面有 **`kube-apiserver`**（唯一 REST 入口与鉴权）、**`etcd`**（集群状态账本）、**`kube-scheduler`**（未绑定 Pod 的打分调度）、**`kube-controller-manager`**（期望与实际状态持续调谐）；Worker 节点有 **`kubelet`**（对接 apiserver 启停 Pod 并跑探针）、**`kube-proxy`**（维护 Service iptables/IPVS/eBPF 规则）、**`containerd`**（容器运行时）。执行 `kubectl apply` 时：请求经 `kubeconfig` → `gke-gcloud-auth-plugin` 拿到 Bearer Token → `apiserver` 完成认证/RBAC/准入控制后写入 `etcd` → `controller-manager` 发现副本不足建 Pod 对象 → `scheduler` 过滤打分绑定节点名写入 `etcd` → 目标节点 `kubelet` watch 到变化，调 `containerd` 拉镜像并拉起容器。

> **面试官连环追问**：为什么说 GKE 里的 `etcd` 和 `kube-apiserver` 不用我们自己 SSH 上去排障？那出调度故障我们还能看什么？
> 答：在 Zonal/Regional 托管集群（GKE/ACK/EKS）里，Google/云厂商全权接管控制面高可用、证书轮换和 `etcd` 备份，用户无权 SSH Master。排查调度或控制面异常主要依靠 **`kubectl get events`、Pod/Deployment Conditions、Cloud Audit Log** 以及 GKE 控制台「日志 / 应用错误」选项卡。

### Q2. 为什么本项目新集群全部默认用 `UBUNTU_CONTAINERD` 而不是 GKE 默认的 `COS_CONTAINERD`？

`COS_CONTAINERD`（Container-Optimized OS）是 Google 极简只读加固镜像，安全面小但裁掉了 **`rbd` / `ceph`** 等内核模块，也不允许随便修改根文件系统。当课程推进到第 14 册部署 **Rook-Ceph** 分布式块/文件存储时，COS 节点会直接报错无法挂载 RBD 卷！直接在 `standard`（`4C/16G`）和 `fullstack`（`8C/32G`）默认统一 **`UBUNTU_CONTAINERD`**，可以从 Core 微服务零重建平滑切入企业级 Rook-Ceph 实验。

> **面试官连环追问**：GKE `standard`（`2×e2-standard-2` 4C/16G）标称 16G 内存，为什么真正能分给业务 Pod 的只有约 `11.8 GiB`？如果 Pod 卡在 `Pending` 第一步查什么？
> 答：每台节点要扣除 Linux 内核、系统守护进程、`kubelet`/`containerd` 预留（`kube-reserved`/`system-reserved`）以及 `eviction-hard` 阈值，所以单台 8 GiB 节点实际 `Allocatable` 仅约 `6.3 GiB`（2 台合计约 `11.8 GiB`）。Pod `Pending` 第一步永远跑 `kubectl describe pod <name>` 拉到底部看 `Events`，确认是 `Insufficient cpu/memory`（`requests` 总和满载，不是实时用量！）、`taint/toleration` 不匹配还是 `nodeAffinity` 无匹配节点。

### Q3. `kubectl cordon`、`drain` 和 `uncordon` 各自做什么？执行 `drain` 遇到哪些参数或阻断最常见？

`cordon` 只是给节点打上 `NoSchedule` 污点（STATUS 变 `Ready,SchedulingDisabled`），禁止新 Pod 调度但不影响存量；`drain` 会在 `cordon` 基础上通过 Eviction API 温和驱逐业务 Pod（发 `SIGTERM` 优雅停机并受 PDB 保护）；维护完成后 `uncordon` 解除封锁，**但已迁走的老 Pod 不会自动迁回原节点**。必加 `--ignore-daemonsets`（否则 `alloy`/`node-exporter` 会阻断驱逐）；遇到挂载 `emptyDir` 的 Pod 需评估数据可丢后再加 `--delete-emptydir-data`。

> **面试官连环追问**：执行 `drain` 时报错 `Cannot evict pod as it would violate the pod's disruption budget`，能直接加 `--disable-eviction` 跳过吗？正确做法是什么？
> 答：**生产绝对严禁直接加 `--disable-eviction` 暴力强删！** 报这个错说明 PDB（如 `minAvailable: 1`）正在忠实保护业务不中断——通常是因为副本只有 1 个、或对端节点资源不够新副本还没 `Ready`。正确做法是检查另一台节点余量、确保副本数 ≥ 2 且新副本变为 `1/1 Running` 后再重新 `drain`。

### Q4. 请解释 `Taints & Tolerations` 三种 Effect 的区别，以及它和 `nodeAffinity` 的核心差异。

`nodeAffinity` 是 **Pod 主动挑节点**（硬约束 `required` / 软约束 `preferred`）；`Taints` 是 **节点主动排斥 Pod**。三种污点级别：**`NoSchedule`** 硬拒绝无容忍的新 Pod 但不赶老 Pod；**`PreferNoSchedule`** 软劝退（没别处可去仍会放进来）；**`NoExecute`** 既拒新 Pod，**也会立刻驱逐节点上已运行的无容忍老 Pod**（节点失联 `NotReady` 时系统会自动打上此污点）。移除污点只需在命令末尾加减号 **`-`**。

> **面试官连环追问**：为什么生产里给 GPU 专用节点同时要配 `Taint`（`gpu=true:NoSchedule`）又要在 AI Pod 上配 `nodeAffinity`？只配 `Taint` 行不行？
> 答：只配 `Taint` + `Toleration` **只能防止普通业务 Pod 误挤进 GPU 节点**，但无法保证 GPU Pod **一定**调度到 GPU 节点上（它仍可能被调度到普通 CPU 节点）！因此生产标准搭配是「GPU 节点打 `Taint` + AI Pod 同时写 `Toleration` 和 `nodeAffinity`（硬要求 `gpu=true`）」。

### Q5. 什么是 HPA 与 Cluster Autoscaler（CA）的协同关系？学习集群为什么默认关掉 CA？

**HPA（Horizontal Pod Autoscaler）** 根据 CPU/内存利用率（来自 `metrics-server`）或自定义指标**加减 Pod 副本数**；当 Pod 扩到节点装不下出现 `Pending (Insufficient cpu/memory)` 时，**CA（Cluster Autoscaler）** 负责向云厂商 API **加减 Worker 虚拟机数量**（空闲约 10 分钟后缩回）。学习实验关闭 CA 是为了费用完全封顶可控，防止压测或 `replicas` 写错触发自动狂买机器吃光赠金。

> **面试官连环追问**：为什么 `kubectl describe node` 的 `Allocated resources` 里看到 `cpu Limits = 126%` 却没有任何报错？这会导致什么风险？
> 答：`Limits` 超过 `100%` 叫 **资源超卖（Overcommit）**，完全正常——**调度器只看 `Requests` 总和是否 ≤ `Allocatable`**。风险在于如果所有容器同时突发冲高逼近各自内存 `Limits`，节点物理内存就会耗尽，触发内核 OOM Killer 或 kubelet 按 QoS 优先级（先杀 `BestEffort`，再杀超额最狠的 `Burstable`）驱逐容器。

### Q6. `ResourceQuota` 和 `LimitRange` 为什么总是在命名空间里成对下发？

`ResourceQuota` 是整间屋子的“总电闸”，限制整个 Namespace 的 `requests`/`limits` 总和与 Pod 上限（如最多 20 个 Pod），防止某服务死循环拉起大量副本拖垮集群；`LimitRange` 是每户的“默认空开”，为忘记填 `resources` 的容器自动补齐 `defaultRequest`/`default`。如果只配 `ResourceQuota`（限了 `requests.cpu` 等）却不配 `LimitRange`，任何没显式写 `resources` 的裸 Pod 都会被 API Server 直接拒绝创建！

> **面试官连环追问**：如果某 Pod 用了 `preferredDuringSchedulingIgnoredDuringExecution` 软反亲和性来打散两个副本到 2 台 Spot 节点，什么时候它反而比 `required` 硬反亲和性更安全？
> 答：当只有 2 台节点、其中 1 台被 Spot 抢占回收或正在 `drain` 维护只剩 1 台节点时，如果用了 `required` 硬约束，重建出来的第 2 个副本会永久卡在 **`Pending`** 无法调度，甚至阻塞滚动升级；而 `preferred`（`weight: 100`）平时仍会尽力把 2 个副本打散到不同节点，单机故障期又能容忍临时挤在同一节点保活业务。

### Q7. GKE 0 节点休眠（`pause_lab.sh`）为什么能把算力费降到 `$0/h` 同时还不丢集群对象？有什么隐藏费用坑？

因为 Zonal GKE 单可用区集群享受 Google **Free Tier 控制面免费额度（抵扣 `$74.40/月`）**，所有 Namespace、CRD、RBAC、Helm Release 和 Argo CD 配置全存储在托管控制面的 `etcd` 里。把节点池 `resize --num-nodes=0` 并停止 `k8s-mgr` 后，所有 Worker 算力和临时公网 IP 费立即归 `$0/h`，次日 `resize --num-nodes=2` 仅需约 90 秒即可恢复全部环境。隐藏费用坑有两个：**一是公网 `LoadBalancer` Forwarding Rule（`~$0.025/h`）不会随节点缩 0 自动删除**（需加 `--detach-lb`）；**二是挂着的 PVC 云盘**（`~$0.04/GiB·月`，如 5G Loki 约 `$0.20/月`、3×20G Rook 裸盘约 `$2.4/月`）。

> **面试官连环追问**：节点池缩回 `0` 台再扩回 `2` 台时，所有业务 Pod 会自动回来吗？哪些数据会丢、哪些不会丢？
> 答：全部 Deployment/StatefulSet/DaemonSet/Service/ConfigMap/Secret/RBAC/CRD 对象都在托管 `etcd` 里，新节点 `Ready` 后控制器会自动把所有 Pod 重新拉起来；挂载了持久卷 **PVC**（如 `standard-rwo`）的数据不会丢；**但存在 `emptyDir` 或容器可写层里的临时数据会彻底丢失**（节点已销毁替换）。

### Q8. `kubeconfig` 里为什么不直接放长期静态密码？`gke-gcloud-auth-plugin` 底层是怎么工作的？

`~/.kube/config` 中的 `users` 段配置的是 `exec` 动态插件 `gke-gcloud-auth-plugin` 而不是写死的密码或永不过期证书。每次执行 `kubectl` 时，`kubectl` 会调该插件向 GCE Metadata Server（管理机上）或本地 `gcloud` 登录态换取约 1 小时有效期的 OAuth `ExecCredential` Bearer Token，再带着该令牌与 `certificate-authority-data` CA 校验连接 API Server。即使 `~/.kube/config` 文件意外泄露，别人没有对应云身份也无法连入集群。

> **面试官连环追问**：如果把 `~/.kube/config` 原样粘进一个跑在 Docker 里的可视化工具（如 Kuboard），为什么直接连接会报错？
> 答：因为 Kuboard 容器镜像内部**没有安装 `gke-gcloud-auth-plugin` 和 `gcloud` SDK**，无法执行 `exec` 换令牌！所以必须专门为 Kuboard 签发基于 K8s 原生 `ServiceAccount` 的静态 Token Secret（`kuboard-admin` / `kuboard-viewer`）并生成独立的 `kubeconfig`（详见第 03 册第 5 节与第 12 册）。

---

## 九、GUI（GCP 控制台 + Kuboard）↔ CLI 三视角对照表

| 运维动作 | GCP GKE 控制台 | Kuboard v3（[第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)） | 等价终端命令（`[管理机 k8s-mgr 终端 A]`） |
| --- | --- | --- | --- |
| 查看集群状态与费用 | `Kubernetes Engine → 集群`（图 `06`） | 首页多集群卡片状态 | `gcloud container clusters list --project=k8s-learn-shy` |
| 看节点池与可分配 CPU/内存 | 集群 → `节点数`（图 `05c` 红框 ③） | `集群管理 → 节点` | `kubectl get nodes -o wide` + `kubectl describe node <NODE>` |
| 获取等效 Terraform 代码 | 集群详情 → `等效代码`（图 `05b` 红框 ②） | — | 查看 [`infra/terraform/main.tf`](../infra/terraform/main.tf) |
| 节点封锁 / 排空 / 解封 | 需通过 Cloud Shell 敲命令 | 节点行操作菜单「暂停调度 / 驱逐」 | `kubectl cordon / drain --ignore-daemonsets / uncordon <NODE>` |
| 查看全集群近期事件排障 | 集群详情 → `应用错误` / `日志`（图 `05b` ③） | 顶部 `事件` 中心 | `kubectl get events -A --sort-by=.lastTimestamp \| tail -n 30` |
| 查看命名空间配额用量 | — | `命名空间 → 资源配额` | `kubectl describe quota -n kubeforge` |
| 调整节点池机器数量 | 节点池 → `修改` → 节点数 | —（节点池属云厂商层） | `gcloud container node-pools resize "$POOL" --num-nodes=3` |

---

## 十、新手急救箱 & 一键回滚 / 销毁命令

### 10.1 本册 Top-7 新手常见报错急救表

| 报错现象 | 真实原因 | 立刻这样修 |
| --- | --- | --- |
| `exec: "gke-gcloud-auth-plugin": executable file not found` | 漏装 GKE 鉴权插件或不在 `PATH` | 回到第 04 册 3.2 节第 3 步安装 `google-cloud-cli-gke-gcloud-auth-plugin` |
| `no matches for kind "Gateway" in version "gateway.networking.k8s.io/v1"` | 建集群时漏加 `--gateway-api=standard` | 执行 `gcloud container clusters update k8s-learn-gke --zone=us-central1-a --gateway-api=standard` |
| Pod 永远 `Pending`（Events 提示 `Insufficient cpu/memory`） | 某节点 `requests` 总和满载（对照图 `05c` 红框 ③！）或 `ResourceQuota` 满额 | `kubectl describe pod` 看原因；减副本/调小 `requests` 或把节点池临时 `resize` 到 3 台 |
| `kubectl drain` 报 `violate the pod's disruption budget` | PDB 正在保护最后 1 个可用副本 | 先等其他节点的新副本变成 `1/1 Running`；或临时核查 `kubectl get pdb -A` |
| `kubectl drain` 报 `cannot delete DaemonSet-managed Pods` | 忘记加 `--ignore-daemonsets` | 加上 `--ignore-daemonsets --delete-emptydir-data` |
| 集群意外变成 6 台节点，账单飙升！ | 建集群时误写 `--region=us-central1` 而不是 `--zone=us-central1-a` | **立刻删掉重建！** 严格用 `--zone=us-central1-a` |
| Spot 节点突然变 `NotReady` 并换了新机器名 | 正常的 Spot 抢占回收事件 | 等 2–3 分钟 GKE 自动补新节点，业务 Pod 自动重调度；看 `kubectl get events -A` 见证自愈！ |

### 10.2 一键撤销 / 回滚与安全销毁集群（学完省钱！）

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 撤销 1：删除本册练习建的配额、污点和演示 Deployment
kubectl -n kubeforge delete quota kubeforge-quota --ignore-not-found
kubectl -n kubeforge delete limitrange kubeforge-defaults --ignore-not-found
kubectl -n kubeforge delete deployment kubeforge-ha-demo --ignore-not-found

# 撤销 2：如果你 cordon 过某节点忘了恢复，赶紧解封！
kubectl uncordon --all 2>/dev/null || true

# 撤销 3：如果哪天测试完毕要彻底销毁 GKE 集群省钱（先清 LB/Gateway/PVC 防孤儿扣费！）
bash ~/k8s-learn-gcp/scripts/down_gke.sh
```

> **提示**：第 06 册紧接着要往这个集群部署三层微服务，所以**现在不要跑 `down_gke.sh`**！只有当你今天学习全部结束准备收工时再跑（详见第 11 册日终 SOP）。

---

## 十一、本册自检清单

- [ ] 能不看笔记画出控制面 4 组件（`apiserver` / `etcd` / `scheduler` / `controller-manager`）和 Worker 3 组件（`kubelet` / `kube-proxy` / `containerd`）。
- [ ] 能说清 Zonal vs Regional 差异以及为什么图 `06` 上的 `$0.00` 只代表控制面免费，不含 Worker/LB/PVC。
- [ ] 知道建集群时 `--enable-network-policy`、`--gateway-api=standard`、`--workload-pool`、`--spot` 缺一不可的后果。
- [ ] 能解释 `kubectl` → `kubeconfig` → `gke-gcloud-auth-plugin` → GKE API Server 的动态鉴权链路。
- [ ] 会在终端熟练区分并使用 `get` / `describe` / `logs --previous` / `exec` / `top` / `events` / `explain` / `jsonpath`。
- [ ] 已亲手跑通 `cordon → drain --ignore-daemonsets → uncordon` 与 `taint` 添加/移除（末尾 `-`）。
- [ ] 已理解 `standard`（`4C/16G UBUNTU_CONTAINERD`）与 `fullstack`（`8C/32G`）的边界，并会用 `pause_lab.sh --detach-lb` 与 `resume_lab.sh --chapter <NN>` 隔夜休眠省钱、保留 `etcd` 状态！
- [ ] 能解释图 `05c` 上“请求的 CPU/内存” vs “可分配容量”如何决定 `Pending`，以及为什么反亲和性选 `preferred` 软约束。

---

> **导航**：← 上一册：[第 04 册：管理机 `k8s-mgr` 搭建与 Artifact Registry 镜像工程](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 06 册：三层微服务架构设计、探针 QoS 与东西向治理](./06-三层微服务架构设计_探针QoS与东西向治理.md) →
>
> **KubeForge 全链路位置**：**第 5 站（Kubernetes 托管计算底座）** · 上一站：[04 管理机与 AR](./04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) → 本站产出：GKE `1.36` Spot 集群与节点维护能力 → 下一站：[06 三层微服务架构](./06-三层微服务架构设计_探针QoS与东西向治理.md)
