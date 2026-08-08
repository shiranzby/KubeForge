# 第 14 册：云原生分布式存储 Rook 架构深度解析与对接 Ceph 全栈持久化实战

> **导航**：← 上一册：[第 13 册：容器网络 CNI 深度剖析：Flannel 与 Calico 原理对比及 GKE 网络实战](./13-容器网络CNI深度剖析_Flannel与Calico原理对比及GKE网络实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 15 册：有状态中间件容器化：Helm 进阶与 RabbitMQ / ZooKeeper / Kafka 高可用集群实战](./15-有状态中间件容器化_Helm进阶与RabbitMQ-ZooKeeper-Kafka高可用集群实战.md) →
>
> **KubeForge 全链路位置**：前置依赖（第 03 册 GCP IAM 最小权限边界 + 第 05 册 GKE `standard` `UBUNTU_CONTAINERD` 节点池 + 第 13 册跨节点网络底座） → **本册位于七层架构 `L2`（分布式持久化存储层，一套底座同时交付 `RWO` 块 / `RWX` 文件 / `S3` 对象三合一能力）** → 承接第 15 册（中间件 `volumeClaimTemplates` 持久化）、第 20 册（Elasticsearch 存储）与第 22 册（`vLLM` 多 Pod 共享大模型权重）
>
> **本册定位**：基于仓库真实 [`labs/02-rook-ceph/`](../labs/02-rook-ceph/) 全部 10 个脚本/清单、真实云端探针证据 [`evidence/22-rook-disk-probe.txt`](../evidence/22-rook-disk-probe.txt) 与真实集群快照 [`evidence/22-rook-ceph-status.txt`](../evidence/22-rook-ceph-status.txt) 编写的 **Rook-Ceph v1.15 + Ceph v18.2.4 (Reef)** 全栈落地指南。
> **预计学习时长**：120 分钟 · **本册包含**：**20 张高清实测与架构图**（原 7 张实测红框与原理图：Ceph Dashboard / COS vs Ubuntu / 分层架构 / 裸盘探针 / `ceph -s` / CSI Pending 真坑 / 三合一矩阵 + 新增 13 张入门导览与 SOP 图：Dashboard 首页 / OSD 列表 / Pools 与 RBD / CephFS 双 MDS / RGW S3 桶 / GCP 挂 3×20GB 裸盘 / 双 Worker 物理拓扑 / COS vs Ubuntu 内核矩阵 / 安装开 CSI 四步 SOP / 零残留销毁四步 SOP 等）+ GCP 配额与 `UBUNTU_CONTAINERD` 内核真实避坑 + **`k8s-mgr-sa` 最小权限裸盘挂载实录** + **Rook v1.15 CSI 驱动默认关闭真坑修复** + RBD/CephFS/RGW 全套 YAML 逐行精讲 + 安全零残留卸载 SOP + 6 道高频面试真题与追问。
> **学完你能独立做到**：讲清 Rook 与 Ceph 各自的职责边界；规避 GKE `COS_CONTAINERD` 缺 `rbd/ceph` 内核模块与 `Rook v1.15` 默认不启 CSI 的两大拦路虎；用 3×20GB 裸盘拉起 `3 OSD up/in`、`60 GiB RAW`（副本池 `~28 GiB` 可用）、含 `RBD` / `CephFS` / `RGW` 的真实 Ceph 集群，并排查 `PG degraded` 与 PVC `Pending`！
>
> ### 本章最低配置与断档恢复卡
>
> | 项目 | 本章推荐 | 说明 |
> | --- | --- | --- |
> | **最低集群档位** | **`standard`（`2×e2-standard-2 Spot`，4C/16G，`UBUNTU_CONTAINERD`）** | Rook-Ceph `requests` 仅约 `~2.0 GiB`（全套含 RBD/CephFS/RGW 常驻工作集约 **`~3.0 GiB`**），配合 Core 绰绰有余（约 `$0.04/h`）。另需 Owner 凭证挂载 `3×20GB pd-standard` 裸盘。 |
> | **断档一键恢复** | `bash scripts/resume_lab.sh --chapter 14` | 自动启动 `k8s-mgr` 并唤醒/创建 `standard`（`UBUNTU_CONTAINERD`）集群。 |
> | **一键拉起实验** | `bash scripts/lab_profile.sh up storage` | 先确认本机 Owner 已挂好 3 块裸盘；脚本已固化 Rook v1.15 双 CSI Helm 开关！ |

### 本册资产、Helm Chart 与镜像版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **裸盘挂载/卸载脚本** | [`labs/02-rook-ceph/attach_gke_osd_disks.sh`](../labs/02-rook-ceph/attach_gke_osd_disks.sh) · [`labs/02-rook-ceph/detach_gke_osd_disks.sh`](../labs/02-rook-ceph/detach_gke_osd_disks.sh) | Bash 版（Windows 请用 §2.4 纯 `gcloud` PowerShell 命令，免本地 `kubectl`） | 仓库脚本 |
| **Ceph 集群与三类存储** | [`labs/02-rook-ceph/rook-operator-values.yaml`](../labs/02-rook-ceph/rook-operator-values.yaml) · [`labs/02-rook-ceph/toolbox.yaml`](../labs/02-rook-ceph/toolbox.yaml) · [`labs/02-rook-ceph/cluster-gke-ubuntu.yaml`](../labs/02-rook-ceph/cluster-gke-ubuntu.yaml) · [`labs/02-rook-ceph/storageclass-rbd.yaml`](../labs/02-rook-ceph/storageclass-rbd.yaml) · [`labs/02-rook-ceph/storageclass-cephfs.yaml`](../labs/02-rook-ceph/storageclass-cephfs.yaml) · [`labs/02-rook-ceph/object-store-rgw.yaml`](../labs/02-rook-ceph/object-store-rgw.yaml) · [`labs/02-rook-ceph/demo-rbd-pod.yaml`](../labs/02-rook-ceph/demo-rbd-pod.yaml) · [`labs/02-rook-ceph/demo-rwx-pods.yaml`](../labs/02-rook-ceph/demo-rwx-pods.yaml) | Operator 双 CSI Values、Toolbox、块 (`RWO`) / 文件 (`RWX`) / 对象 (`S3`) 与双示例 Pod | 仓库清单 |
| **集群与管理脚本** | [`scripts/up_gke.sh`](../scripts/up_gke.sh) · [`scripts/lab_profile.sh`](../scripts/lab_profile.sh) | `UBUNTU_CONTAINERD` + 双 CSI Helm 开关 | 仓库脚本 |
| **实测证据文件** | [`evidence/22-rook-disk-probe.txt`](../evidence/22-rook-disk-probe.txt) · [`evidence/22-rook-ceph-status.txt`](../evidence/22-rook-ceph-status.txt) | 裸盘探针、`ceph -s`、`osd tree`、12 Pools 与 CSI Pending 真坑 | 仓库证据 |
| **Rook Helm Chart** | `rook-release/rook-ceph` | `v1.15.6`（必须显式开双 CSI；官方 `toolbox.yaml` 需单独部署） | [rook/rook Releases](https://github.com/rook/rook/releases) |
| **Ceph 镜像** | `quay.io/ceph/ceph:v18.2.4` | Reef 稳定版（含 `pg_autoscaler` 与 Dashboard） | [Quay: ceph/ceph](https://quay.io/repository/ceph/ceph) |
| **验证 Pod 镜像** | `busybox:1.36` | `cephfs-rwx-demo` 跨节点写入验证 | [Docker Hub: busybox](https://hub.docker.com/_/busybox) |

---

## 一、零基础大白话导读：Rook 是什么？Ceph 是什么？为什么云原生还要它？

### 1.1 生活类比：「自动化仓储总包商（Rook）」+「智能立体仓库（Ceph）」

很多新手把 Rook 和 Ceph 混为一谈。其实记住这个类比，一辈子都不会忘：

- **Ceph（本体干活的仓库系统）**：是一个极其强大但也出了名难运维的开源分布式存储系统——它能把一堆散落在不同服务器上的裸硬盘拼成一个池子，数据自动多副本备份，坏一块盘自动从别处补齐，而且**一套系统同时吐出三种完全不同的存储服务**：
  - **RBD（块存储，`ReadWriteOnce` / `RWO`）**：像给某个 Pod **独享的一把带锁机械硬盘**（最适合 MySQL、Redis、RabbitMQ、Kafka 单实例数据盘，性能极高，但同一时间只能挂给一个节点写）；
  - **CephFS（文件存储，`ReadWriteMany` / `RWX`）**：像**办公室所有人同时能读写的共享网盘文件夹**（多个节点的 Pod 同时往 `/mnt/shared/hello.log` 里追加日志、共享上传附件或大模型权重文件！）；
  - **RGW（对象存储，`S3` 协议）**：像**菜鸟驿站扫码存取快递**（通过 HTTP REST API `PUT/GET` 存制品包、日志归档和备份文件，无需挂载文件系统）。
- **Rook（K8s 原生管家 / Operator）**：以前手工装 Ceph 要改几十个配置文件、手动生成密钥环、手动起 `mon/mgr/osd/mds/rgw` 进程，小白装三天三夜都会崩溃。**Rook 就是一个跑在 K8s 里的 Go Operator**，你只要丢给它几份简洁的 YAML（如 `CephCluster`、`CephBlockPool`、`CephFilesystem`），Rook 自动帮你拉起所有守护进程、格式化裸盘、签发 CSI 密钥、盯紧节点故障并自动调谐恢复！

### 1.2 架构分层全景图（从 GCP 裸盘到业务 Pod 挂载）

```mermaid
flowchart TB
    classDef gcp fill:#1e293b,stroke:#64748b,stroke-width:2px,color:#e2e8f0
    classDef os fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef ceph fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef sc fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef app fill:#24193f,stroke:#8b5cf6,stroke-width:2px,color:#f3e8ff

    subgraph L_GCP["GCP 块设备底座 (Owner 权限创建挂载)"]
        D1["rook-osd-1 (20GB pd-standard)<br/>挂至 hppv → /dev/sdb"]:::gcp
        D2["rook-osd-2 (20GB pd-standard)<br/>挂至 s4hn → /dev/sdb"]:::gcp
        D3["rook-osd-3 (20GB pd-standard)<br/>挂至 hppv → /dev/sdc"]:::gcp
    end

    subgraph L_OS["GKE 节点操作系统前置条件"]
        NODE["standard: 2 × e2-standard-2 Spot (4 vCPU / 16 GiB)<br/>UBUNTU_CONTAINERD (Ubuntu 24.04.5 LTS)<br/>Kernel 6.8.0-1066-gke (原生含 rbd / ceph 模块!)"]:::os
    end

    subgraph L_CEPH["Rook v1.15.6 Operator 编排的 Ceph v18.2.4 (Reef)"]
        OP["rook-ceph-operator"]:::ceph
        MON["MON (mon-a 账本 quorum) + MGR (Dashboard :7000)"]:::ceph
        OSD["3 × BlueStore OSD (osd.0 / osd.1 / osd.2)<br/>汇成 60 GiB RAW → 副本池 size=2 (~28 GiB 可用)"]:::ceph
        MDS["2 × MDS (1 up / 1 standby)<br/>管理 CephFS 元数据"]:::ceph
        RGW["1 × RGW Gateway (:80)<br/>提供 S3 兼容 HTTP 接口"]:::ceph
    end

    subgraph L_SC["三大 K8s StorageClass + Rook CSI 驱动"]
        RBD_SC["rook-ceph-block (RBD CSI · RWO)"]:::sc
        FS_SC["rook-cephfs (CephFS CSI · RWX)"]:::sc
        S3_SC["rook-ceph-bucket (OBC · S3)"]:::sc
    end

    subgraph L_APP["业务 Pod 消费方"]
        P1["数据库 / MQ / ES Pod<br/>(独享高性能块盘)"]:::app
        P2["多节点共享 Pod ×2<br/>(跨节点同时读写)"]:::app
        P3["备份 / 制品上传 Pod<br/>(S3 Endpoint + AccessKey)"]:::app
    end

    D1 & D2 & D3 --> NODE --> OSD
    OP -.-> MON & OSD & MDS & RGW
    OSD --> RBD_SC --> P1
    OSD & MDS --> FS_SC --> P2
    OSD & RGW --> S3_SC --> P3
```

![Rook-Ceph v1.15 分层架构全景图](../docs/images/14c_rook_ceph_layered_architecture.png)

> **红框 ①②③ 导读**：① **`MON + MGR` 控制脑**：维护集群仲裁拓扑与 `pg_autoscaler` / Dashboard `:7000`；② **`3 × BlueStore OSD`**：直写 `3×20GB` 未分区裸盘汇成 `60 GiB RAW`（`size=2` 下单池可用约 `28 GiB`）；③ **`MDS + RGW` 协议网关**：叠加 `provider: host` 宿主网络，同时吐出 `RBD (RWO)`、`CephFS (RWX)` 与 `RGW (S3)` 三大 StorageClass。

### 1.3 什么时候自建 Rook-Ceph？什么时候直接用云盘？

| 对比维度 | **Rook-Ceph（本册）** | **GCE PD (`standard-rwo`) + Filestore** |
| --- | --- | --- |
| **适用场景** | **私有云 / 裸金属机房 / 混合多云统一存储抽象** | 纯公有云业务集群（省运维人力、降故障半径） |
| **一套底座给几种存储？** | **3 合 1！** 同时提供 `RWO` + `RWX` + `S3` | 块盘仅 `RWO`；`RWX` 需另购昂贵托管 Filestore（`1 TiB` 起步！） |
| **OS 内核要求** | 需完整 Linux 内核（如 **`UBUNTU_CONTAINERD`** 含 `rbd`/`ceph`） | 默认极简 `COS_CONTAINERD` 即可开箱即用 |
| **运维复杂度与风险** | **高**（需理解 CRUSH Map、PG 状态、磁盘故障替换、脑裂恢复） | 极低（云厂商 SLA 托底） |
| **面试含金量** | **极高！** 国内政企、银行、自建 IDC K8s 岗高频必考 | 基础云上操作 |

---

> [!TIP] **本地 `kubeadm` ↔ 公有云 `GKE` 迁移速查（存储选型）**
> - 本地 `kubeadm`/机房常用 **NFS / Longhorn / 裸金属 Rook-Ceph**；
> - 公有云 GKE 日常优先用托管盘 **`standard-rwo`（GCE PD）** / **Filestore（`RWX`）** / **GCS（对象）**，学习 Rook-Ceph 时须强制选用 **`UBUNTU_CONTAINERD`** 镜像（规避 `COS_CONTAINERD` 缺 `rbd/ceph` 内核模块）。

## 二、上云前置铁律：GCP 配额实测、`UBUNTU_CONTAINERD` 内核与最小权限裸盘挂载

在敲下第一条 `helm install` 之前，本项目连续踩中并验证了 **3 个极具含金量的真实云端工程约束**——这才是比照抄官方文档值钱十倍的地方！

### 2.1 真实约束 ①：科学选型 `standard`（`2 × e2-standard-2 Spot`，4C/16G）+ `UBUNTU_CONTAINERD`

最初很多同学会想：“我开 3 台 `n2-standard-4`（12 vCPU）做 3 节点 Ceph 岂不是最标准？”
但在我们的真实赠金项目 `k8s-learn-shy` 中：
- 全球总 CPU 配额 **`CPUS_ALL_REGIONS = 12`**；
- 常驻管理机 `k8s-mgr`（`e2-medium`）已占用部分配额，`3 × 4 = 12` 会直接触发 `429 Quota Exceeded`！
- 另一方面，本册 Rook-Ceph `requests` 约 `~2.0 GiB`（全套常驻工作集约 **`~3.0 GiB`**），完全不需要为单章实验常开 8C/32G 机器。

**科学默认选型（见 [`scripts/up_gke.sh`](../scripts/up_gke.sh)）**：
- **`standard`（默认推荐）：`2 × e2-standard-2 Spot`**（合计 **`4 vCPU / 16 GiB RAM`**，约 `$0.04/h`，`UBUNTU_CONTAINERD`）——省钱 ~50%，稳稳承载 Core + Rook-Ceph！
- （*注：早期初版全栈验证曾采用 `fullstack` `2 × n2-standard-4 Spot` 8C/32G，现已降级为可选大规格；同时跑齐第 13–22 册 24 组件才推荐 `fullstack` `2 × n2-standard-4 Spot` 8C/32G。*）
- **强制指定 `--image-type=UBUNTU_CONTAINERD`**：GKE 默认的 **`COS_CONTAINERD`**（Container-Optimized OS）为了极致安全裁掉了内核模块 `rbd` 和 `ceph`，会导致 Rook RBD/CephFS 挂载时直接报 `modprobe: FATAL: Module rbd not found`！切换为 `UBUNTU_CONTAINERD` 后，实测节点系统为 **`Ubuntu 24.04.5 LTS` / Kernel `6.8.0-1066-gke`**，原生自带完整 `rbd` / `ceph` 内核驱动！

![GKE COS vs Ubuntu 部署 Rook-Ceph 前置对照](../docs/images/14b_cos_vs_ubuntu_kernel_rbd.png)

> **红框 ①②③ 导读**：① **默认 `COS_CONTAINERD` 踩坑**：只读根文件系统裁剪掉了 `rbd`/`ceph` 内核模块，挂载必报 `modprobe: FATAL: Module rbd not found`；② **`UBUNTU_CONTAINERD` 一劳永逸**：全课程统一使用 `Ubuntu 24.04.5`（内核 `6.8.0-1066-gke`），从 Core 无缝切入第 14 册无需重建集群；③ **科学规格 `standard`**：`2×e2-standard-2`（4C/16G）+ Owner 挂载 3×20GB 裸盘即可完成全部验证。

![GKE COS_CONTAINERD 与 UBUNTU_CONTAINERD 内核模块对比矩阵](../docs/images/14o_cos_vs_ubuntu_kernel_matrix.png)

**看图导览与操作要点**：
- 对照左列红色 `COS_CONTAINERD`：因内核裁剪掉 `rbd` 与 `ceph` 模块且根文件系统只读，只适合纯无状态应用或托管云盘，跑 Rook-Ceph 必报 `modprobe: FATAL: Module rbd not found`。
- 对照右列绿色 `UBUNTU_CONTAINERD`：`Ubuntu 24.04.5 LTS`（内核 `6.8.0-1066-gke`）原生内置完整驱动，且自带 `lsblk / wipefs / sgdisk` 方便排查裸盘残留签名。
- 创建 GKE 集群前先核对 `up_gke.sh` 是否锁定 `--image-type=UBUNTU_CONTAINERD`，避免进入第 14 册时推倒重建节点池。

### 2.2 真实约束 ②：`k8s-mgr-sa` 最小权限没有 `compute.disks.create` → 用 Owner 权限挂裸盘！

在第 03 册中我们严格践行最小权限原则，没有给管理机服务账号 `k8s-mgr-sa` 开高危的云盘增删权限。因此执行 `attach_gke_osd_disks.sh` 创建和挂载 `rook-osd-1..3` 裸盘时，**如果直接在 `k8s-mgr` 上跑会报 `403 Required 'compute.disks.create' permission`**！
- **正确做法**：**在本机 Windows PowerShell（持有项目 Owner 账号凭证）** 执行裸盘创建与挂载（或仅临时切账号运行脚本），千万不要为了跑一次实验去永久放大 `k8s-mgr-sa` 的权限！

### 2.3 真实约束 ③：给 Ceph 的盘必须是“**未格式化、无分区、无文件系统**”的裸盘（Raw Disk）！

BlueStore 是 Ceph 最新的存储引擎，它绕开 `ext4`/`xfs` 文件系统直接霸占整块裸盘做极速读写。所以：
- **千万不要**自己 `mkfs.ext4 /dev/sdb` 或 `mount` 它！只要挂上去留白就行；
- 系统盘 **`sda`** 上已经有了 `sda1/14/15/16` 分区，Rook 绝对不会也不允许碰它（我们在 YAML 里用 `deviceFilter: "^sd[b-z]$"` 双重保险锁死！）。

### 2.4 逐行精讲 [`labs/02-rook-ceph/attach_gke_osd_disks.sh`](../labs/02-rook-ceph/attach_gke_osd_disks.sh) 与 Windows 纯 `gcloud` 挂盘法

> **Windows 本机零依赖挂盘推荐**：因为 `k8s-mgr-sa` 最小权限没有建盘权限，且 Windows 本机可能没装 Bash 或 `kubectl`，**推荐直接在 `[本机 Windows PowerShell（Owner 账号）]` 运行下面这段纯 `gcloud` 命令**（只靠 `--filter="name~gke-k8s-learn-gke"` 动态发现节点名，零 `kubectl` 依赖！）：

```powershell
# [本机 Windows PowerShell（Owner 账号）] 创建并挂载 3×20GB 未分区裸盘
$PROJECT_ID = "k8s-learn-shy"
$ZONE       = "us-central1-a"
$DISK_SIZE  = "20GB"

$NODES = @(gcloud compute instances list --filter="name~gke-k8s-learn-gke" --zones=$ZONE --project=$PROJECT_ID --format="value(name)")
if ($NODES.Count -lt 2) { throw "至少需要 2 台 GKE Worker 节点！当前找到: $($NODES.Count)" }
$TARGETS = @($NODES[0], $NODES[1], $NODES[0])

for ($i = 1; $i -le 3; $i++) {
  $DISK = "rook-osd-$i"
  $NODE = $TARGETS[$i - 1]
  gcloud compute disks describe $DISK --zone=$ZONE --project=$PROJECT_ID *> $null
  if ($LASTEXITCODE -ne 0) {
    gcloud compute disks create $DISK --size=$DISK_SIZE --type=pd-standard --zone=$ZONE --project=$PROJECT_ID
  }
  $USERS = gcloud compute disks describe $DISK --zone=$ZONE --project=$PROJECT_ID --format="value(users)"
  if (-not $USERS) {
    gcloud compute instances attach-disk $NODE --disk=$DISK --device-name=$DISK --zone=$ZONE --project=$PROJECT_ID
  } else {
    Write-Host "$DISK already attached: $USERS"
  }
}
```

若你在已登录 Owner 且有 `kubectl` 的 Linux/WSL 环境里操作，则等价于运行 [`labs/02-rook-ceph/attach_gke_osd_disks.sh`](../labs/02-rook-ceph/attach_gke_osd_disks.sh)：

```bash
#!/usr/bin/env bash
set -euo pipefail

PROJECT="${GCP_PROJECT:-k8s-learn-shy}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
DISK_SIZE="${ROOK_OSD_SIZE_GB:-20}"          # ① 单块裸盘 20GB pd-standard，3 块合计 60 GiB RAW

echo "=== 1. Discover GKE worker nodes ==="
# ② 动态读取当前集群里的节点名数组（因为重建集群后哈希后缀 hppv/s4hn 会变！）
mapfile -t NODES < <(kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}')
echo "Nodes: ${NODES[*]}"

if [[ "${#NODES[@]}" -lt 2 ]]; then
  echo "Need at least 2 GKE worker nodes!"
  exit 1
fi

# ③ 3 块盘分配策略：rook-osd-1 -> node0, rook-osd-2 -> node1, rook-osd-3 -> node0
#    (因受配额约束仅有 2 台节点，至少保证跨节点拥有 OSD 以测试跨机复制！)
TARGETS=("${NODES[0]}" "${NODES[1]}" "${NODES[0]}")
for i in 1 2 3; do
  DISK="rook-osd-${i}"
  NODE="${TARGETS[$((i-1))]}"
  # ④ 幂等检查：磁盘不存在才创建
  if ! gcloud compute disks describe "${DISK}" --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
    echo "Creating raw disk ${DISK} (${DISK_SIZE}GB pd-standard)..."
    gcloud compute disks create "${DISK}" --size="${DISK_SIZE}GB" --type="pd-standard" --zone="${ZONE}" --project="${PROJECT}"
  fi
  # ⑤ 幂等检查：未挂载才执行 attach-disk，并显式命名 device-name=${DISK}
  #    于是 Linux udev 会在节点内生成稳定符号链接 /dev/disk/by-id/google-rook-osd-{1,2,3}
  USERS="$(gcloud compute disks describe "${DISK}" --zone="${ZONE}" --project="${PROJECT}" --format='value(users)')"
  if [[ -z "${USERS}" ]]; then
    echo "Attaching ${DISK} -> ${NODE} (device-name=${DISK})..."
    gcloud compute instances attach-disk "${NODE}" --disk="${DISK}" --device-name="${DISK}" --zone="${ZONE}" --project="${PROJECT}"
  else
    echo "${DISK} already attached: ${USERS}"
  fi
done
echo "Done! Raw disks visible inside nodes under /dev/disk/by-id/google-rook-osd-{1,2,3}"
```

![【云端实拍标注】GCP 控制台全栈期 9 块云盘全貌（含 3×20GB rook-osd 裸盘）](../docs/images/14m_real_disks_3x20g_rook_osd.png)

**实拍核验要点**：
- 实拍记录云上全部 **9 块持久云盘**：红框 ① 为 `2×50GB` GKE Worker 节点盘与 `30GB` `k8s-mgr` 管理机盘（标准永久性磁盘）；中间 3 块为动态 PVC 卷（`1GB` / `5GB` / `5GB` 平衡永久性磁盘）；红框 ② 为 **`rook-osd-1`、`rook-osd-2`、`rook-osd-3`**（`3×20GB pd-standard`）。
- 最小权限实证：`rook-osd-1..3` 均通过本机 **Owner ADC** 凭证创建，因 `k8s-mgr-sa` 按最小权限设计拒绝了 `compute.disks.create` 操作，证实了权限隔离边界真实有效。
- 下方 `14m_gcp_attach_3x20g_raw_disks_webui.png` 为**字段与结构拆解图**，用来补充说明 `--device-name=rook-osd-*` 挂载参数与 `by-id` 稳定映射关系。

![GCP Console 给双 Worker 挂载 3 块 20GB rook-osd-* 裸盘字段与结构拆解图](../docs/images/14m_gcp_attach_3x20g_raw_disks_webui.png)

**看图导览与操作要点**：
- 红框 ① 确认操作身份：因 `k8s-mgr-sa` 最小权限没有 `compute.disks.create`（会报 `403`），必须在本机 PowerShell 或 GCP Console 用项目 Owner 凭证建盘和挂盘。
- 红框 ②-③ 核对 2+1 分布与固定名：`rook-osd-1/3` 挂至 `hppv`（`sdb/sdc`），`rook-osd-2` 挂至 `s4hn`（`sdb`），并显式指定 `--device-name=rook-osd-*` 生成稳定 `by-id` 链接。
- 红框 ④ 严守未格式化铁律：保持磁盘空白无分区（切勿执行 `mkfs.ext4`），停学超 3 天务必执行 `detach_gke_osd_disks.sh` 删盘避免静置月费。

### 2.5 真实裸盘探针证据核验 `evidence/22-rook-disk-probe.txt`

挂完盘后，在节点内探测 `/host/dev/disk/by-id/google-*` 得到的**真实回显**如下：

```text
>>> NODE=gke-k8s-learn-gke-default-pool-d7d05450-s4hn
lrwxrwxrwx  1 root root   9 Dec 22 19:49 /host/dev/disk/by-id/google-persistent-disk-0 -> ../../sda
lrwxrwxrwx  1 root root  10 Dec 22 19:49 /host/dev/disk/by-id/google-persistent-disk-0-part1 -> ../../sda1
lrwxrwxrwx  1 root root  11 Dec 22 19:49 /host/dev/disk/by-id/google-persistent-disk-0-part14 -> ../../sda14
lrwxrwxrwx  1 root root  11 Dec 22 19:49 /host/dev/disk/by-id/google-persistent-disk-0-part15 -> ../../sda15
lrwxrwxrwx  1 root root  11 Dec 22 19:49 /host/dev/disk/by-id/google-persistent-disk-0-part16 -> ../../sda16
lrwxrwxrwx  1 root root   9 Dec 22 20:12 /host/dev/disk/by-id/google-rook-osd-2 -> ../../sdb
---
loop0..loop7, sda, sdb

>>> NODE=gke-k8s-learn-gke-default-pool-d7d05450-hppv
... (sda 系统盘分区同上) ...
lrwxrwxrwx  1 root root   9 Dec 22 20:12 /host/dev/disk/by-id/google-rook-osd-1 -> ../../sdb
lrwxrwxrwx  1 root root   9 Dec 22 20:13 /host/dev/disk/by-id/google-rook-osd-3 -> ../../sdc
---
loop0..loop7, sda, sdb, sdc
```

**核验要点**：
- **`s4hn` (`10.10.0.11`)**：除了系统盘 `sda`，成功多出 1 块裸盘 `google-rook-osd-2 -> ../../sdb`；
- **`hppv` (`10.10.0.10`)**：成功多出 2 块裸盘 `google-rook-osd-1 -> ../../sdb` 与 `google-rook-osd-3 -> ../../sdc`；
- 3 块盘都没有 `-part1` 后缀，证明是**纯净无分区的 Raw 裸盘**，完全符合 Rook BlueStore 要求！

![GKE Ubuntu 节点裸盘探针实测标注](../docs/images/14d_lsblk_raw_disk_filter_annotated.png)

> **红框 ①②③ 导读**：① **保护系统盘 `sda`**：带有 `part1/14/15/16` 四个分区，`deviceFilter: "^sd[b-z]$"` 正则白名单将其彻底排除；② **`s4hn` 裸盘 `osd-2 -> sdb`**：无 `-part*` 后缀的纯净 Raw 裸盘；③ **`hppv` 裸盘 `osd-1/3 -> sdb/sdc`**：2 节点 3 盘呈 `1+2` 分布，因此 Rook 存储池故障域须设 `osd` 而非 `host`。

---

## 三、手把手部署 Rook Operator 与 `CephCluster`（含重大真实避坑！）

### 3.1 [注意] 必读真坑实录：Rook v1.15 Helm Chart 默认不启 CSI 驱动导致 PVC 永远 `Pending`！

> **真实踩坑回显（见 [`evidence/22-rook-ceph-status.txt`](../evidence/22-rook-ceph-status.txt) 底部！）**：
> ```text
> NAMESPACE   NAME                STATUS    VOLUME   CAPACITY   ACCESS MODES   STORAGECLASS   AGE
> default     shared-cephfs-rwx   Pending                                      rook-cephfs    2m29s
> --- Cross-node CephFS RWX read/write proof ---
> Waiting for deployment "cephfs-rwx-demo" rollout to finish: 0 of 2 updated replicas are available...
> error: timed out waiting for the condition
> ```

**为什么会卡死在 `Pending`？**
在 **Rook v1.15.x**（本项目使用 `v1.15.6`）的 Helm Chart 里，上游正逐步推进向独立 `ceph-csi-operator` 迁移，不同小版本 Chart 对 RBD/CephFS CSI 插件的默认开关容易让人踩坑；**显式传入 `--set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true` 可确保任意 Rook v1.15+ 子版本都稳定拉起 CSI 插件 Pod**（否则 `shared-cephfs-rwx` 会因无驱动接单卡在 `Pending`！）。结果 `CephCluster` 本身建得好好的，StorageClass 也有了，可一旦业务提交 `shared-cephfs-rwx` PVC，集群里压根没有 `rook-ceph.cephfs.csi.ceph.com` 驱动接单，只能干等超时！

**彻底解法（已固化到 [`scripts/lab_profile.sh`](../scripts/lab_profile.sh) 第 42–43 行！）**：在 `helm upgrade --install` 时**必须显式传入双开关**：

```bash
# [管理机 k8s-mgr 终端]
helm repo add rook-release https://charts.rook.io/release --force-update

helm upgrade --install rook-ceph rook-release/rook-ceph \
  --namespace rook-ceph \
  --create-namespace \
  --version v1.15.6 \
  --set csi.enableRbdDriver=true \
  --set csi.enableCephfsDriver=true \
  --wait
```

> **提示**：你也可以一键运行 `bash ~/k8s-learn-gcp/scripts/lab_profile.sh up storage`（前提：裸盘已通过 Owner 凭证挂好！），或像下面一样逐份 `apply` 清单亲眼看每一步变化。

![Rook v1.15 Helm 默认不启 CSI 驱动踩坑与修复](../docs/images/14f_csi_helm_flag_pending_pitfall.png)

> **红框 ①②③ 导读**：① **假正常陷阱**：`rook-ceph-block`、`rook-cephfs`、`rook-ceph-bucket` 三个 StorageClass 看似齐全；② **真实超时故障**：因无 CSI 插件接单，`shared-cephfs-rwx` 一直 `Pending`，导致 `cephfs-rwx-demo` `0/2` 超时；③ **一招根治**：`helm upgrade --install` 必须显式传 `--set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true`，部署完立即用 `kubectl get csidrivers` 验收！

### 3.2 逐行精讲 [`labs/02-rook-ceph/cluster-gke-ubuntu.yaml`](../labs/02-rook-ceph/cluster-gke-ubuntu.yaml)

```yaml
apiVersion: ceph.rook.io/v1            # ① Rook 提供的核心自定义资源组
kind: CephCluster                      # ② 告诉 Rook Operator：我要一套完整的 Ceph 集群
metadata:
  name: rook-ceph
  namespace: rook-ceph
spec:
  cephVersion:
    image: quay.io/ceph/ceph:v18.2.4   # ③ 锁定 Ceph 18.2.4 Reef 稳定版（严禁用 latest！）
    allowUnsupported: false
  dataDirHostPath: /var/lib/rook       # ④ MON/MGR 元数据与集群配置落盘宿主机路径
  skipUpgradeChecks: false
  mon:
    count: 1                           # ⑤ 实验环境 2 节点用 1 个 MON 省内存（★ 生产环境必须 3 或 5 奇数个！）
    allowMultiplePerNode: true         #    (生产关闭此项并配合 3+ 节点实现跨故障域高可用)
  mgr:
    count: 1                           # ⑥ 1 个活跃 MGR（生产建议 2 个，一主一备）
    modules:
      - name: pg_autoscaler            # ⑦ ★ 开启 PG 自动扩缩模块！自动把多余 PG 调优收敛（本实验实测 179 → 169 PGs）
        enabled: true
  dashboard:
    enabled: true                      # ⑧ 启用官方内置 Web Dashboard（见第四章红框标注图）
    ssl: false                         #    仅通过本地 SSH 隧道 port-forward 访问，关 SSL 避免自签证书警告
    port: 7000                         #    对应 Service: rook-ceph-mgr-dashboard:7000
  monitoring:
    enabled: false                     # ⑨ 实验环境暂不额外占资源对接 ServiceMonitor（生产必改 true！）
  network:
    provider: host                     # ⑩ ★ 关键性能优化！Ceph 守护进程直接使用宿主机网络（10.10.0.10/11），绕过 Overlay 封包！
  crashCollector:
    disable: true                      #    节省轻量实验内存
  storage:
    useAllNodes: true                  # ⑪ 自动扫描集群内全部节点
    useAllDevices: false               # ⑫ ★ 安全铁律！关闭盲目吞盘，避免误毁数据
    deviceFilter: "^sd[b-z]$"          # ⑬ ★ 正则白名单：只吃 sdb~sdz 裸盘，绝对绕开系统盘 sda！
    config:
      osdsPerDevice: "1"               #    每块物理裸盘起 1 个 BlueStore OSD 进程
  resources:                           # ⑭ 精细化 CPU/内存边界，防止吃光宿主机导致 OOM 驱逐
    mgr:
      requests: { cpu: "100m", memory: "256Mi" }
      limits: { cpu: "500m", memory: "1Gi" }
    mon:
      requests: { cpu: "100m", memory: "256Mi" }
      limits: { cpu: "500m", memory: "1Gi" }
    osd:
      requests: { cpu: "200m", memory: "512Mi" }
      limits: { cpu: "1000m", memory: "2Gi" }
```

![Rook-Ceph 在双 Ubuntu Worker 与 3×20GB 裸盘上的物理拓扑](../docs/images/14n_rook_ceph_2worker_osd_topology.png)

**看图导览与操作要点**：
- 对照中间两列：`hppv`（`10.10.0.10`）承载 `osd.1/2` 两块 20GB 裸盘，`s4hn`（`10.10.0.11`）承载 `osd.0` 与 `mon-a / mgr-a / mds-a/b / rgw-a`，系统盘 `sda` 由 `^sd[b-z]$` 正则保护。
- 留意顶部横条：`network.provider: host` 让核心存储守护进程直接使用宿主机 IP（`10.10.0.10/11`），绕过 Overlay 封包损耗，仅 `operator` 与 `tools` 留在 Pod 网段。
- 核对底部 DaemonSet 条带：`rook-ceph-exporter`（`:9926`）与双 CSI 插件必须覆盖双 Worker；本图如实反映 2 节点实验布局，线上生产需至少 3 节点跨主机/AZ 配 `size=3`。

### 3.3 依次创建 `RBD` / `CephFS` / `RGW` 三大存储类与验证 Pod

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 创建 CephCluster 并等待 Operator 拉起 MON/MGR/OSD（约 3~5 分钟）
kubectl apply -f ~/k8s-learn-gcp/labs/02-rook-ceph/cluster-gke-ubuntu.yaml
kubectl -n rook-ceph get cephcluster -w
# 等到 PHASE 变为 Ready、MESSAGE 为 "Cluster created successfully" 后按 Ctrl+C

# 2. 【必做前置！】部署 Rook Toolbox 工具箱（后续所有 `kubectl exec deploy/rook-ceph-tools -- ceph ...` 都依赖它！）
kubectl apply -f ~/k8s-learn-gcp/labs/02-rook-ceph/toolbox.yaml
kubectl -n rook-ceph rollout status deploy/rook-ceph-tools --timeout=120s

# 3. 部署三大存储能力：块存储(RBD) + 文件系统(CephFS) + 对象存储(RGW)
kubectl apply -f ~/k8s-learn-gcp/labs/02-rook-ceph/storageclass-rbd.yaml
kubectl apply -f ~/k8s-learn-gcp/labs/02-rook-ceph/storageclass-cephfs.yaml
kubectl apply -f ~/k8s-learn-gcp/labs/02-rook-ceph/object-store-rgw.yaml

# 4. 核验三套 StorageClass 均已注册（同时可以看到 GKE 自带的 standard / standard-rwo / standard-rwx）
kubectl get sc

# 5. 可选：部署跨节点共享 RWX 读写验证 Pod（需确保上一步 CSI 驱动开关已开启！）
kubectl apply -f ~/k8s-learn-gcp/labs/02-rook-ceph/demo-rwx-pods.yaml
kubectl rollout status deploy/cephfs-rwx-demo --timeout=180s
# 验证两个不同节点上的 Pod 都在向同一个 /mnt/shared/hello.log 追加内容！
kubectl exec deploy/cephfs-rwx-demo -- tail -n 10 /mnt/shared/hello.log
```

![Rook v1.15.6 安装与显式开启双 CSI 验收 HEALTH_OK 四步 SOP](../docs/images/14p_rook_install_csi_enable_step.png)

**看图导览与操作要点**：
- 严格按 `1 -> 4` 顺序执行：先用 Owner 凭证挂好 `3×20GB` 裸盘，再在 `k8s-mgr` 用 Helm 安装 Rook `v1.15.6` 并显式传入 `--set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true`。
- 第 3 步先等 `CephCluster` 变为 `Ready` 再 apply 三大存储类清单，随后用 `kubectl get sc` 确认 `rook-ceph-block / rook-cephfs / rook-ceph-bucket` 全部注册。
- 第 4 步同时验两道门：一是 `kubectl get csidrivers` 与 `shared-cephfs-rwx` 为 `Bound`，二是进 `rook-ceph-tools` 确认 `3 osds up/in` 且稳态达成 `HEALTH_OK`。

---

## 四、三大存储类全量 YAML 逐行精讲（RBD vs CephFS vs RGW）

### 4.1 块存储 RBD（`RWO`）— [`labs/02-rook-ceph/storageclass-rbd.yaml`](../labs/02-rook-ceph/storageclass-rbd.yaml)

```yaml
apiVersion: ceph.rook.io/v1
kind: CephBlockPool
metadata:
  name: replicapool                    # ① 块存储资源池名
  namespace: rook-ceph
spec:
  failureDomain: osd                   # ② ★ 关键！因本实验只有 2 台节点却有 3 个 OSD，故障域设为 osd
  replicated:                          #    (若设为 host + size: 3，会因找不到第 3 台主机永久卡在 undersized!)
    size: 2                            # ③ 2 副本：60 GiB 裸盘除 2 副本与开销后，单池 MAX AVAIL ≈ 28 GiB
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: rook-ceph-block                # ④ 业务 PVC 填写 storageClassName: rook-ceph-block 即可动态开盘！
provisioner: rook-ceph.rbd.csi.ceph.com # ⑤ RBD CSI 驱动名（必须配合 --set csi.enableRbdDriver=true）
parameters:
  clusterID: rook-ceph
  pool: replicapool
  imageFormat: "2"                     # ⑥ RBD v2 格式（支持快照/克隆/分层）
  imageFeatures: layering              # ⑦ 精简置备/克隆特性（避免老内核不支持 exclusive-lock 等特性报错）
  csi.storage.k8s.io/provisioner-secret-name: rook-csi-rbd-provisioner
  csi.storage.k8s.io/provisioner-secret-namespace: rook-ceph
  csi.storage.k8s.io/controller-expand-secret-name: rook-csi-rbd-provisioner
  csi.storage.k8s.io/controller-expand-secret-namespace: rook-ceph
  csi.storage.k8s.io/node-stage-secret-name: rook-csi-rbd-node
  csi.storage.k8s.io/node-stage-secret-namespace: rook-ceph
reclaimPolicy: Delete                  # ⑧ 删 PVC 时自动回收 RBD 镜像（★ 生产数据库请改 Retain 防手滑删库！）
allowVolumeExpansion: true             # ⑨ 支持在线扩容 PVC（只可改大不可改小）
```

![Ceph Dashboard Pools 与 RBD 块设备映像管理页导览](../docs/images/14j_ceph_pools_rbd_webui.png)

**看图导览与操作要点**：
- 红框 ①-② 看清池总数与故障域：`1` 块池 + `2` 文件池 + `1` MGR 池 + `8` 对象池合计正好 `12 Pools`；2 节点实验环境须把 `replicapool` 的 `failureDomain` 设为 `osd`、`size=2`。
- 红框 ③ 记住共享容量算法：`.mgr` 池 `STORED 577 KiB -> USED 1.1 MiB` 直观印证了 `2` 倍副本放大，所有 `12` 个池共享底层同一批 `~28 GiB` 上限，切勿相加误算。
- 红框 ④ 严守 `RWO` 边界：`rook-ceph-block` 适合数据库、RabbitMQ 与 Kafka 独享盘；若错给多节点 Pod 同时挂载会报 `Multi-Attach error`。

### 4.2 文件存储 CephFS（`RWX`）— [`labs/02-rook-ceph/storageclass-cephfs.yaml`](../labs/02-rook-ceph/storageclass-cephfs.yaml)

```yaml
apiVersion: ceph.rook.io/v1
kind: CephFilesystem
metadata:
  name: kubeforge-fs
  namespace: rook-ceph
spec:
  metadataPool:                        # ① 元数据池（存目录树、inode、权限；自动命名 kubeforge-fs-metadata）
    failureDomain: osd
    replicated: { size: 2 }
  dataPools:                           # ② 数据池（存真实文件内容；自动命名 kubeforge-fs-replicated）
    - name: replicated
      failureDomain: osd
      replicated: { size: 2 }
  preserveFilesystemOnDelete: false    # ③ 实验环境卸载时允许自动清理（生产请改 true！）
  metadataServer:
    activeCount: 1                     # ④ 1 个活跃 MDS 服务目录树元数据
    activeStandby: false               #    (注：若在 Helm/历史版本开启过热备，可见 1 up + 1 standby 双 MDS Pod)
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: rook-cephfs
provisioner: rook-ceph.cephfs.csi.ceph.com # ⑤ CephFS CSI 驱动名（必须开启 --set csi.enableCephfsDriver=true）
parameters:
  clusterID: rook-ceph
  fsName: kubeforge-fs
  pool: kubeforge-fs-replicated
  csi.storage.k8s.io/provisioner-secret-name: rook-csi-cephfs-provisioner
  csi.storage.k8s.io/provisioner-secret-namespace: rook-ceph
  csi.storage.k8s.io/controller-expand-secret-name: rook-csi-cephfs-provisioner
  csi.storage.k8s.io/controller-expand-secret-namespace: rook-ceph
  csi.storage.k8s.io/node-stage-secret-name: rook-csi-cephfs-node
  csi.storage.k8s.io/node-stage-secret-namespace: rook-ceph
reclaimPolicy: Delete
allowVolumeExpansion: true
```

![CephFS 文件系统与双 MDS 多 Pod 共享 RWX 界面导览](../docs/images/14k_cephfs_mds_volumes_webui.png)

**看图导览与操作要点**：
- 红框 ① 看懂与 RBD 的本质区别：`CephFS` 多了元数据池 `kubeforge-fs-metadata` 和 MDS 进程管理 POSIX 目录树与文件锁，因此能安全支撑跨节点多 Pod 同时写同一个文件。
- 红框 ②-③ 核对双 MDS 角色：`evidence/22` 快照呈现 `1 active + 1 standby`（`kubeforge-fs-a/b`）；注意本实验两者同在 `s4hn`，生产环境必须开启 `activeStandby: true` 并配置跨主机反亲和。
- 红框 ④ 排查 `Pending` 优先查 CSI：确认 `rook-ceph.cephfs.csi.ceph.com` 已注册后再验证 `cephfs-rwx-demo` 双 Pod 追加写入 `/mnt/shared/hello.log`。

### 4.3 对象存储 RGW（`S3`）— [`labs/02-rook-ceph/object-store-rgw.yaml`](../labs/02-rook-ceph/object-store-rgw.yaml)

```yaml
apiVersion: ceph.rook.io/v1
kind: CephObjectStore
metadata:
  name: kubeforge-store                # ① 对应自动建出的 7 个 .rgw / kubeforge-store.rgw.* 内部池！
  namespace: rook-ceph
spec:
  metadataPool: { failureDomain: osd, replicated: { size: 2 } }
  dataPool:     { failureDomain: osd, replicated: { size: 2 } }
  preservePoolsOnDelete: false
  gateway:
    port: 80                           # ② 暴露 ClusterIP Service: rook-ceph-rgw-kubeforge-store:80
    instances: 1
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: rook-ceph-bucket               # ③ Bucket 供应类（动态创建 S3 桶，无需人工敲 radosgw-admin！）
provisioner: rook-ceph.ceph.rook.io/bucket
reclaimPolicy: Delete
parameters:
  objectStoreName: kubeforge-store
  objectStoreNamespace: rook-ceph
---
apiVersion: objectbucket.io/v1alpha1
kind: ObjectBucketClaim              # ④ 就像申请磁盘用 PVC 一样，申请 S3 桶用 OBC！
metadata:
  name: kubeforge-artifacts-obc
  namespace: kubeforge
spec:
  generateBucketName: kubeforge-artifacts
  storageClassName: rook-ceph-bucket   #    成功后自动在 kubeforge 下生成同名 ConfigMap(端点/桶名) + Secret(AK/SK)！
```

![RGW 对象网关 S3 Bucket 与 Access/Secret Key 管理界面导览](../docs/images/14l_ceph_rgw_s3_buckets_webui.png)

**看图导览与操作要点**：
- 红框 ①-② 体验云原生 OBC 开桶：在 `kubeforge` 命名空间提交 `ObjectBucketClaim` 后，Rook 自动在 `kubeforge-store`（ClusterIP `:80`）建桶，无需手动敲 `radosgw-admin`。
- 红框 ③ 查看自动回填的连接信息：同名 `ConfigMap` 下发内网 Endpoint 与桶名，同名 `Secret` 下发 `AWS_ACCESS_KEY_ID` 与 `AWS_SECRET_ACCESS_KEY`，业务 Pod 直接 `envFrom` 挂载即可。
- 红框 ④ 严守凭据脱敏红线：真实 AK/SK 绝不能截图外传或提交 Git，线上生产建议为不同业务单独创建最小权限与配额的 Bucket 用户。

### 4.4 跨节点 `RWX` 验证清单 — [`labs/02-rook-ceph/demo-rwx-pods.yaml`](../labs/02-rook-ceph/demo-rwx-pods.yaml)

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-cephfs-rwx
  namespace: default
spec:
  accessModes: [ReadWriteMany]         # ① 只有 CephFS / NFS / Filestore 支持，RBD/GCE PD 无法绑定！
  storageClassName: rook-cephfs
  resources:
    requests: { storage: 1Gi }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cephfs-rwx-demo
  namespace: default
spec:
  replicas: 2                          # ② 两个副本同时挂载同一张 PVC，每 10s 追加写入时间与主机名
  selector: { matchLabels: { app: cephfs-rwx-demo } }
  template:
    metadata: { labels: { app: cephfs-rwx-demo } }
    spec:
      containers:
        - name: busybox
          image: busybox:1.36
          command: ["sh", "-c", "while true; do echo \"$(date -u) from $(hostname)\" >> /mnt/shared/hello.log; sleep 10; done"]
          volumeMounts: [{ name: shared, mountPath: /mnt/shared }]
      volumes:
        - name: shared
          persistentVolumeClaim: { claimName: shared-cephfs-rwx }
```

![Ceph 三合一存储能力选型对比：RBD vs CephFS vs RGW](../docs/images/14g_rbd_cephfs_rgw_usecases.png)

> **红框 ①②③ 导读**：① **RBD（`RWO` 块盘）**：无 MDS 链路最短、随机 IOPS 最优，适合数据库 / RabbitMQ / Kafka 独享盘；② **CephFS（`RWX` 共享文件）**：多节点同时 POSIX 读写，省去昂贵的云 Filestore（`1 TiB` 起购），适合多 Pod 共享附件与 LLM 模型权重；③ **RGW（`S3` 对象）**：通过 OBC 申领并生成 `ConfigMap(桶) + Secret(AK/SK)`，零节点挂载，适合 Harbor 镜像层后端与日志备份。

---

## 五、Ceph Dashboard 真实界面红框图解与实测输出深度解读

### 5.1 安全打开 Ceph Dashboard（本地隧道，零公网暴露）

**执行环境**：`[管理机 k8s-mgr 终端]`（先查初始管理员密码，再开 `port-forward`）

```bash
# 1. 解码 Rook 自动生成的 Dashboard admin 密码（切勿贴进公开文档或 Git！）
kubectl -n rook-ceph get secret rook-ceph-dashboard-password -o jsonpath='{.data.password}' | base64 -d; echo

# 2. 后台端口转发至管理机回环 17000（不阻塞当前终端！配合本机 ssh -L 17000:127.0.0.1:17000 打开 http://127.0.0.1:17000）
kubectl -n rook-ceph port-forward svc/rook-ceph-mgr-dashboard 17000:7000 --address=127.0.0.1 >/tmp/pf-ceph.log 2>&1 &
# 查看转发日志或随时停掉：cat /tmp/pf-ceph.log | pkill -f 'rook-ceph-mgr-dashboard'
```

### 5.2 真实截图红框导读（按图中 ①→②→③ 顺序看）

![Rook-Ceph Dashboard 实测](../docs/images/14a_rook_ceph_dashboard_annotated.png)

**红框图解导读（按图中 ①→②→③ 顺序看）**：

- **红框 ①（左下 `Inventory` 清单）**：真实集群资源盘点一目了然——**`2 Hosts`**（2 绿，即 `hppv` 与 `s4hn`）、**`1 Monitor`**（1 绿）、**`1 Manager`**（1 绿）、**`3 OSDs`**（3 绿，`osd.0/1/2` 全部 `up & in`）、**`12 Pools`**（12 绿）、**`169 PGs`**（`168` 绿 + `1` 琥珀色告警，正好对应下文的 `pg_autoscaler` 收敛与初始化瞬间过渡态！）、**`1 Object Gateway`**（1 绿，RGW）、**`2 Metadata Servers`**（1 绿 `active` + 1 蓝 `standby`）。
- **红框 ②（右上 `Capacity` 环形容量表）**：3 块 20GB `pd-standard` 裸盘汇成 **`60 GiB` 裸容量**（快照时刻已用 `187.6 MiB`，占比 `0.30%`，告警水位 `85%` / 危险水位 `95%`）。按 `replicated size=2` 计算，每个副本池实际可用 **`~28 GiB`**。
- **红框 ③（左侧深灰导航栏）**：日常运维三大入口——**`Block`**（管理 RBD 镜像与快照）、**`File Systems`**（查看 CephFS 目录与活跃 MDS）、**`Object Gateway`**（管理 RGW 桶、用户与 S3 配额），加上顶部的 **`Pools`** 可逐池调整副本数和故障域。

![【集群实拍标注】Rook-Ceph 四大 CR 全栈就绪状态（Block / CephFS / RGW）](../docs/images/14h_real_ceph_overview.png)

**实拍核验要点**：
- 红框 ① 确认 4 大 Rook-Ceph 自定义资源全部 **`PHASE=Ready`**：`cephcluster/rook-ceph`（`MONCOUNT=1`, `Cluster created successfully`，实测快照显示 `HEALTH_WARN`）、`cephblockpool/replicapool`（`Replicated`, `osd` 故障域, `REPLICATION=2`）、`cephfilesystem/kubeforge-fs`（`ACTIVEMDS=1`）、`cephobjectstore/kubeforge-store`（内网端点 `http://rook-ceph-rgw-kubeforge-store.rook-ceph.svc:80`）。
- 点击/巡检顺序：先确认 `cephcluster` 的 `PHASE=Ready`，再依次检查块池、文件系统与对象网关三类 CR 状态；若见 `HEALTH_WARN`，请按第 5.3 节检查原因。
- 下方 `14h_ceph_dashboard_overview_webui.png` 为**字段与结构拆解图**，补充拆解 Ceph Dashboard (`:17000`) 首页容量环图与导航入口布局。

![Ceph Dashboard (:17000) 首页 HEALTH_OK 与容量总览字段与结构拆解图](../docs/images/14h_ceph_dashboard_overview_webui.png)

**看图导览与操作要点**：
- 红框 ① 盯住稳态健康灯：刚建完前 5-8 分钟可能短暂停留 `HEALTH_WARN`（如 `remaining: 1s` 收尾或默认池 `size=3`），按第 5.3 节排查对齐后即可看到 `HEALTH_OK` 绿灯。
- 红框 ② 核对资源盘点卡片：确认 `2 Hosts`、`3 OSDs (3 up / 3 in)`、`1 MON / 1 MGR`、`2 MDS`、`1 RGW`、`12 Pools / 169 PGs` 全部就绪。
- 红框 ③-④ 理解容量与导航：3 块 20GB 裸盘汇成 `60 GiB RAW`（双副本单池可用约 `28 GiB`），左侧菜单可一键跳转 Block、File Systems 与 Object Gateway。

### 5.3 逐行解读真实证据 `evidence/22-rook-ceph-status.txt`

在部署完 Rook-Ceph 并进入 `rook-ceph-tools` 工具箱执行 `ceph -s`、`ceph osd tree`、`ceph df` 后，得到真实快照：

```text
--- cephcluster status ---
NAME                                 DATADIRHOSTPATH   MONCOUNT   AGE    PHASE   MESSAGE                        HEALTH        EXTERNAL   FSID
cephcluster.ceph.rook.io/rook-ceph   /var/lib/rook     1          5m2s   Ready   Cluster created successfully   HEALTH_WARN              166351a0-31f4-4925-9222-eed3f0bacc6e

--- ceph -s & osd tree ---
  cluster:
    id:     166351a0-31f4-4925-9222-eed3f0bacc6e
    health: HEALTH_WARN
            Degraded data redundancy: 2/512 objects degraded (0.391%), 1 pg degraded, 1 pg undersized
  services:
    mon: 1 daemons, quorum a (age 4m)
    mgr: a(active, since 3m)
    mds: 1/1 daemons up, 1 standby
    osd: 3 osds: 3 up (since 2m), 3 in (since 2m)
    rgw: 1 daemon active (1 hosts, 1 zones)
  data:
    volumes: 1/1 healthy
    pools:   12 pools, 179 pgs       # ← 3 分钟后自动收敛为 169 pgs（pg_autoscaler 正在工作！）
    objects: 255 objects, 595 KiB
    usage:   186 MiB used, 60 GiB / 60 GiB avail
    pgs:     2/512 objects degraded (0.391%)
             178 active+clean
             1   active+undersized+degraded
  progress:
    Global Recovery Event (5m)
      [===========================.] (remaining: 1s)

ID  CLASS  WEIGHT   TYPE NAME                                            STATUS  REWEIGHT  PRI-AFF
-1         0.05846  root default
-5         0.05846      region us-central1
-4         0.05846          zone us-central1-a
-9         0.03897              host ...-hppv                            # ← 挂了 2 块盘 (sdb + sdc)
 1    hdd  0.01949                  osd.1                                up      1.00000   1.00000
 2    hdd  0.01949                  osd.2                                up      1.00000   1.00000
-3         0.01949              host ...-s4hn                            # ← 挂了 1 块盘 (sdb)
 0    hdd  0.01949                  osd.0                                up      1.00000   1.00000
```

**这段输出藏着 3 个面试级硬核知识点（很多照搬博客的人根本注意不到）**：

1. **实事求是看 `HEALTH_WARN` → 如何最终达成并确认 `HEALTH_OK`？**
   截图与快照抓取在集群刚建好 5–8 分钟的瞬间，可以看到 **`Global Recovery Event ... remaining: 1s`**——唯一 1 个 `active+undersized+degraded` PG 只有 `2/512` 个内部对象（`0.391%`，通常来自 Rook 自动建出的 `.mgr` 等默认池默认 `size: 3` 碰上只有 `2` 台宿主机/刚加入新 OSD 的短暂恢复窗口）。
   **怎么查出是哪个池、并让 2 节点集群彻底变绿 `HEALTH_OK`？**（在 `rook-ceph-tools` Pod 内执行）：
   ```bash
   # [Pod 容器内调试终端] kubectl -n rook-ceph exec -it deploy/rook-ceph-tools -- bash
   ceph health detail                                   # 精确打印到底是哪一个 PG 处于 undersized
   ceph osd pool ls detail | grep -E "pool |size"       # 看是不是某个默认池（如 .mgr）仍是 size 3
   # 若确认实验环境仅 2 host 且只想验证 HEALTH_OK：可把非自定义池也对齐 size=2 / crush_rule=osd
   ceph osd pool set .mgr size 2
   ceph osd pool set .mgr min_size 1
   ceph -s                                              # 等待数秒即见绿灯: health: HEALTH_OK !
   ```
   > **生产铁律**：线上生产集群至少 **3 台物理机/节点（最好跨可用区）+ `failureDomain: host` + `replicated size: 3, min_size: 2`**，绝不能为了消除告警在生产随意把 `size` 改成 2 或 `min_size` 改成 1！
2. **为什么 `pools: 12` 突然多了这么多池？** 看 `evidence/22` 的真实清单：
   - 块存储 **1 个**：`replicapool`（ID 2）
   - 文件存储 **2 个**：`kubeforge-fs-metadata`（ID 4）、`kubeforge-fs-replicated`（ID 6）
   - MGR 管理 **1 个**：`.mgr`（ID 9）
   - 对象存储 RGW **8 个**：`.rgw.root`（ID 1）+ `kubeforge-store.rgw.{control, meta, log, buckets.index, buckets.non-ec, otp, buckets.data}`（ID 3/5/7/8/10/11/12）
   - 合计正好 **1 + 2 + 1 + 8 = 12 个 Pools**，每个池 `MAX AVAIL` 都是 **`28 GiB`**（共享底层同一批 60 GiB 物理空间，不是 12×28 GiB！）。
3. **为什么 `179 pgs` 自己变成了 `169 pgs`？** 因为我们在 `cluster-gke-ubuntu.yaml` 里启用了 `pg_autoscaler` 模块，Ceph 发现初始池都是空数据，主动合并回收冗余 PG 以降低 OSD 内存与心跳开销！

![ceph -s 与 osd tree 实测快照与 HEALTH_OK 排查](../docs/images/14e_ceph_health_ok_osd_annotated.png)

> **红框 ①②③ 导读**：① **瞬态 `HEALTH_WARN` -> `HEALTH_OK`**：截图瞬间仅 `2/512` 对象处于收尾恢复（后续见 `remaining: 1s`），用 `ceph health detail` 核实非自定义池是否仍为 `size: 3` 后，实验环境调至 `size=2` 即可转绿 `HEALTH_OK`；② **五大组件全活**：`mon` / `mgr` / `mds (1+1)` / `3 osds up & in` / `rgw` 全绿；③ **`osd tree` 真实权重**：`hppv` 承载 `osd.1 + osd.2`，`s4hn` 承载 `osd.0`，共 `60 GiB RAW`。

### 5.4 完整 `RAW STORAGE` 与 `12 POOLS` 真实实测数据表（逐池对齐 `evidence/22`）

```text
--- RAW STORAGE ---
CLASS    SIZE   AVAIL     USED  RAW USED  %RAW USED
hdd    60 GiB  60 GiB  186 MiB   186 MiB       0.30
TOTAL  60 GiB  60 GiB  186 MiB   186 MiB       0.30

--- POOLS ---
POOL                                ID  PGS   STORED  OBJECTS     USED  %USED  MAX AVAIL
.rgw.root                            1   17  5.0 KiB       17  128 KiB      0     28 GiB
replicapool                          2   32     19 B        1    8 KiB      0     28 GiB
kubeforge-store.rgw.control          3    8      0 B        8      0 B      0     28 GiB
kubeforge-fs-metadata                4   16   10 KiB       22   80 KiB      0     28 GiB
kubeforge-store.rgw.meta             5    8  2.7 KiB       13   80 KiB      0     28 GiB
kubeforge-fs-replicated              6   32      0 B        0      0 B      0     28 GiB
kubeforge-store.rgw.log              7    8  3.7 KiB      181  280 KiB      0     28 GiB
kubeforge-store.rgw.buckets.index    8    8      0 B       11      0 B      0     28 GiB
.mgr                                 9    1  577 KiB        2  1.1 MiB      0     28 GiB
kubeforge-store.rgw.buckets.non-ec  10    8      0 B        0      0 B      0     28 GiB
kubeforge-store.rgw.otp             11    8      0 B        0      0 B      0     28 GiB
kubeforge-store.rgw.buckets.data    12   32      0 B        0      0 B      0     28 GiB
```

**看懂这张表的两个小窍门**：
- 盯住第 9 行 `.mgr`：`STORED` 是 **`577 KiB`**，实际磁盘占用 `USED` 是 **`1.1 MiB`**——**正好 2 倍放大**，这就是 `replicated size=2` 的铁证！
- 所有 12 个池的 `MAX AVAIL` 都是 **`28 GiB`**（`(60 GiB - BlueStore/元数据保留) ÷ 2 ≈ 28 GiB`），意味着所有池**共享**同一批 3 块裸盘，写入任何一个池都会同时压缩其余池的剩余可用空间！

### 5.5 零基础 1 分钟看懂 CRUSH 算法与 PG（为什么它不用查一张中央总表？）

```text
业务文件 / RBD 块 / S3 对象
   │  ① 切片成若干 Object (默认 ~4MB)
   ▼
HASH(Object 名称) % PG 总数  ──►  落入某个 PG (Placement Group，逻辑归置组，如 2.1a)
   │
   ▼  ② CRUSH 算法（纯数学伪随机计算，无需查中心数据库！）
结合 Cluster Map + 规则 (failureDomain: osd, size: 2)
   │
   ├──► 主副本 (Primary):  osd.1 (hppv / sdb)
   └──► 从副本 (Replica):  osd.0 (s4hn / sdb)
```

> **秒懂**：如果让你单独记几亿个对象放在哪块盘，元数据服务器早炸了！Ceph 用 **`PG` 把对象先分组打包，再用 `CRUSH` 规则按节点/机架/OSD 权重直接算位置**——这就是为什么把 `failureDomain` 从 `host` 改成 `osd` 后，CRUSH 才能在只有 2 台主机、3 块裸盘的实验集群里立刻算出合法副本位点！

### 5.6 Rook v1.15 CSI 驱动三步验收命令（避免再栽 `Pending` 坑！）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 确认两个核心 CSIDriver 对象已向 kube-apiserver 成功注册
kubectl get csidrivers | grep -E "NAME|rook-ceph"
# 正常必须同时看到：
# rook-ceph.rbd.csi.ceph.com
# rook-ceph.cephfs.csi.ceph.com

# 2. 确认 CSI 控制器与每节点 DaemonSet 插件 Pod 全部 Running
kubectl -n rook-ceph get pods | grep -E "NAME|csi-"
# 若此处为空输出，100% 是安装 Helm 时漏加了：
# --set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true

# 3. 验证 PVC 是否成功绑定 PV（STATUS=Bound）
kubectl describe pvc shared-cephfs-rwx -n default | tail -n 15
```

### 5.7 生产 OSD 坏盘标准安全替换 4 步 SOP（加分实操）

如果未来线上真有一块 `osd.2` 硬盘损坏告警，**千万不要直接拔盘重启**，正确标准动作是：

```bash
# [Pod 容器内调试终端] kubectl -n rook-ceph exec -it deploy/rook-ceph-tools -- bash
ceph osd out osd.2            # ① 通知集群“不要再往 osd.2 放数据”，触发自动把副本搬到健康 OSD
ceph -w                       # ② 盯住恢复进度，直到所有 PG 重新回到 100% active+clean！
# ③ 再执行磁盘下线、销毁旧 OSD Pod 并挂载新裸盘 (Rook 自动重新扫描准备新 OSD)
ceph osd purge osd.2 --yes-i-really-mean-it
```

![【集群实拍标注】Rook-Ceph 全部组件 Pod 与 13 个 StorageClass 实测回显](../docs/images/14i_real_ceph_osds_bluestore.png)

**实拍核验要点**：
- 红框 ① 确认核心组件全部 `1/1 Running`（`0` 重启）：**MON（1）、MGR（1）、OSD 0/1/2（3）、MDS a/b（2）、RGW（1）**、operator 与 2 个 exporter 均健康在线；`rook-ceph-osd-prepare-*` 为一次性初始化任务（`0/1 Completed`）。
- 红框 ② 展示集群共注册 **13 个 StorageClass**，除 GKE 原生云盘与 Filestore 类外，Rook 已就绪 **`rook-ceph-block`**、**`rook-cephfs`**（均支持在线扩容 `true`）与 **`rook-ceph-bucket`**（对象桶动态申请）。
- 下方 `14i_ceph_osd_bluestore_webui.png` 为**字段与结构拆解图**，补充拆解 Dashboard OSD 列表中 `up`/`in` 状态与 BlueStore 裸盘对应字段。

![Ceph Dashboard OSD 列表页 BlueStore 20GB 裸盘映射字段与结构拆解图](../docs/images/14i_ceph_osd_bluestore_webui.png)

**看图导览与操作要点**：
- 红框 ① 区分 `up` 与 `in` 两个状态：`up` 代表守护进程在线，`in` 代表参与 CRUSH 副本分配；健康集群应为全绿 `3 up / 3 in`。
- 红框 ②-③ 核对节点与盘符映射：`osd.0` 对应 `s4hn` 的 `rook-osd-2 (/dev/sdb)`，`osd.1/2` 对应 `hppv` 的 `rook-osd-1/3 (/dev/sdb, /dev/sdc)`，每盘均为 `20 GiB` BlueStore。
- 红框 ④ 牢记安全换盘顺序：遇坏盘先点 `Mark Out`（等价 `ceph osd out`），盯住 `ceph -w` 回到 `100% active+clean` 后再执行 `ceph osd purge`，绝不直接拔盘重启。

---

## 六、GUI ↔ CLI 常用对照表（Ceph Dashboard ↔ `ceph` / `kubectl`）

| 运维动作 | GUI 入口（Ceph Dashboard `:17000` / GCP / Kuboard） | 等价命令行（`[管理机 k8s-mgr 终端]`） |
| --- | --- | --- |
| 查看集群整体健康与容量 | Dashboard 首页 `Status` / `Capacity` / `Inventory` | `kubectl -n rook-ceph exec deploy/rook-ceph-tools -- ceph -s` |
| 查看 3 块 OSD 分布与权重 | Dashboard → `Cluster` → `OSDs` | `kubectl -n rook-ceph exec deploy/rook-ceph-tools -- ceph osd tree` |
| 查看 12 个池实际用量与上限 | Dashboard → `Pools` | `kubectl -n rook-ceph exec deploy/rook-ceph-tools -- ceph df` |
| 查看挂到节点的原始裸盘 | GCP 控制台 → Compute Engine → **磁盘**（筛选 `rook-osd-*`） | `gcloud compute disks list --filter="name~rook-osd" --project=k8s-learn-shy` |
| 查看 StorageClass 与 PVC 绑定 | Kuboard v3 → 集群概览 → **存储类** / **PVC** | `kubectl get sc; kubectl get pvc -A` |
| 查看异常 PG 原因 | Dashboard → `Cluster` → `Logs` / 警告图标悬停 | `kubectl -n rook-ceph exec deploy/rook-ceph-tools -- ceph health detail` |

---

## 七、排障急救包（6 大 Rook-Ceph 高频真坑）

| 编号 | 报错 / 异常现象 | 真正根因 | 一步到位的急救动作 |
| :---: | --- | --- | --- |
| **1** | PVC 创建后永远 `Pending`，无 Events 报 CSI 创建失败 | **Rook v1.15 Helm 默认未启 CSI 驱动！**（本次实测真坑！） | 重跑 `helm upgrade --install` 显式加 **`--set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true`** |
| **2** | 挂载 RBD / CephFS 时 Pod 卡在 `ContainerCreating`，报 `modprobe: rbd not found` | GKE 节点用了默认 `COS_CONTAINERD`，内核裁掉了 `rbd`/`ceph` 模块 | 重建节点池显式指定 **`--image-type=UBUNTU_CONTAINERD`** |
| **3** | 跑 `attach_gke_osd_disks.sh` 报 `403 compute.disks.create` | `k8s-mgr-sa` 最小权限没有建盘权限 | 在**本机 Windows PowerShell（Owner 账号）** 执行挂载脚本，严禁给管理机永久提权 |
| **4** | `osd-prepare` Job 完成了，但集群里 **0 个 OSD**！ | 磁盘之前被格式化过（留有残留 LVM/分区/文件系统签名）或 `deviceFilter` 匹配错了盘名 | 确认 `lsblk -f` 为空；若为旧实验盘先 `sgdisk --zap-all /dev/sdb && wipefs -a /dev/sdb`（**再三确认不是 `sda`！**） |
| **5** | 2 节点集群建完永远 `HEALTH_WARN: undersized+degraded` | 默认池 `size: 3` 或 `failureDomain: host` 找不到第 3 台主机 | `ceph health detail` 查具体池；实验环境改为 `failureDomain: osd` 且 `size: 2` |
| **6** | `kubectl delete ns rook-ceph` 永远卡在 **`Terminating`**！ | `CephCluster` / `CephBlockPool` 上有保护性 `finalizer` 防误删数据 | 务必按第八章**正确顺序**先删 PVC/App 再删 `CephCluster`；确认盘无用后才 patch 移除 finalizer |

---

## 八、安全卸载与裸盘零残留清理 SOP（顺序千万别反！）

**顺序铁律**：业务 Pod/PVC → 存储类/池/对象存储 → `CephCluster` → Helm Release & NS → **Owner 权限卸载并删除 `rook-osd-1..3` 裸盘**！

**第 1 步：`[管理机 k8s-mgr 终端]`（清理 K8s 层资源）**

```bash
kubectl delete -f ~/k8s-learn-gcp/labs/02-rook-ceph/demo-rwx-pods.yaml --ignore-not-found || true
kubectl delete -f ~/k8s-learn-gcp/labs/02-rook-ceph/object-store-rgw.yaml --ignore-not-found || true
kubectl delete -f ~/k8s-learn-gcp/labs/02-rook-ceph/storageclass-cephfs.yaml --ignore-not-found || true
kubectl delete -f ~/k8s-learn-gcp/labs/02-rook-ceph/storageclass-rbd.yaml --ignore-not-found || true
kubectl delete -f ~/k8s-learn-gcp/labs/02-rook-ceph/cluster-gke-ubuntu.yaml --ignore-not-found || true
helm uninstall rook-ceph -n rook-ceph || true
kubectl delete ns rook-ceph --ignore-not-found || true
```

**第 2 步：`[本机 Windows PowerShell（Owner 账号）]`（纯 `gcloud` 解绑删除裸盘，免本地 `kubectl`！）或 Bash 环境运行 [`detach_gke_osd_disks.sh`](../labs/02-rook-ceph/detach_gke_osd_disks.sh)**

```powershell
# [本机 Windows PowerShell（Owner 账号）] 解绑并删除 3 块 rook-osd-* 裸盘
$PROJECT_ID = "k8s-learn-shy"
$ZONE       = "us-central1-a"
for ($i = 1; $i -le 3; $i++) {
  $DISK = "rook-osd-$i"
  gcloud compute disks describe $DISK --zone=$ZONE --project=$PROJECT_ID *> $null
  if ($LASTEXITCODE -eq 0) {
    $USERS = gcloud compute disks describe $DISK --zone=$ZONE --project=$PROJECT_ID --format="value(users)"
    if ($USERS) {
      $INST = Split-Path ($USERS -split ";")[0] -Leaf
      gcloud compute instances detach-disk $INST --disk=$DISK --zone=$ZONE --project=$PROJECT_ID
    }
    gcloud compute disks delete $DISK --zone=$ZONE --project=$PROJECT_ID --quiet
  }
}
```

Linux/WSL 环境等价 Bash 脚本 [`labs/02-rook-ceph/detach_gke_osd_disks.sh`](../labs/02-rook-ceph/detach_gke_osd_disks.sh)：

```bash
# 逐行看懂 detach_gke_osd_disks.sh 做的事（确保绝不留孤儿计费云盘！）
for i in 1 2 3; do
  DISK="rook-osd-${i}"
  if gcloud compute disks describe "${DISK}" --zone="us-central1-a" --project="k8s-learn-shy" >/dev/null 2>&1; then
    USERS="$(gcloud compute disks describe "${DISK}" --zone="us-central1-a" --project="k8s-learn-shy" --format='value(users)')"
    if [[ -n "${USERS}" ]]; then
      INST="$(basename "${USERS%%;*}")"
      gcloud compute instances detach-disk "${INST}" --disk="${DISK}" --zone="us-central1-a" --project="k8s-learn-shy" || true
    fi
    gcloud compute disks delete "${DISK}" --zone="us-central1-a" --project="k8s-learn-shy" --quiet || true
  fi
done
```

> **若遇 `Terminating` 卡死**：先在 `rook-ceph` 确认无业务数据后，可按 Rook 官方清理说明清理 `cephcluster.ceph.rook.io/rook-ceph` 的 finalizers，并确保宿主机 `/var/lib/rook` 仅在重建集群时清空。完成后务必核验：`gcloud compute disks list --project=k8s-learn-shy` 中**不再包含任何 `rook-osd-*`**！

![彻底清理 Rook-Ceph 防卡死与裸盘漏扣四步 SOP](../docs/images/14q_rook_teardown_clean_disk_step.png)

**看图导览与操作要点**：
- 第 1-2 步严守由上到下逆序：先删 `demo-rwx-pods` 与 `object-store-rgw` 等业务/OBC 引用，再删 `CephFilesystem / CephBlockPool / CephCluster`，让运行中的 Operator 主动摘除 `finalizer`。
- 第 3 步再执行 `helm uninstall` 与删除 `rook-ceph` 命名空间；若误操作先删命名空间导致卡在 `Terminating`，务必先核实零业务数据再按官方流程清理。
- 第 4 步必须用 Owner 凭证跑 `detach_gke_osd_disks.sh` 解绑并删除 3 块裸盘（或直接用 `lab_profile.sh down storage`），核验 `gcloud compute disks list` 中再无 `rook-osd-*` 才算彻底归 `$0`。

---

## 本章高频面试真题与深挖追问

### Q1. Rook 和 Ceph 是什么关系？Ceph 里 `MON / MGR / OSD / MDS / RGW` 各自干什么？
> **满分答法**：「Ceph 是软件定义分布式存储引擎，Rook 是跑在 K8s 里的 **Operator**，用 CRD 声明式地自动化部署、扩容和自愈 Ceph 集群并打通 CSI。五大组件各司其职：**`MON`** 维护集群拓扑图与仲裁账本（必须奇数个防脑裂）；**`MGR`** 承担指标采集、`pg_autoscaler` 与 Dashboard；**`OSD`** 一盘一进程，BlueStore 直写裸盘存数据与复制；**`MDS`** 仅服务 **CephFS** 目录树元数据；**`RGW`** 提供兼容 S3/Swift 的 HTTP 对象接口。」
>
> **面试官连环追问**：为什么 `MON` 挂掉 1 台（3 台变 2 台）集群还能写，3 台挂 2 台就彻底只读？
> - **追问要点**：`MON` 使用 Paxos/Monitor 仲裁协议，必须拥有严格超过半数的法定票数（`quorum = floor(N/2) + 1`）。3 节点允许挂 1 台（2/3 仍成多数派）；挂 2 台只剩 1/3，无法确认谁是唯一合法 Cluster Map，为防止脑裂双写会主动冻结写操作。

### Q2. RBD、CephFS、RGW 分别适合什么 K8s 场景？`RWO` 和 `RWX` 怎么选？
> **满分答法**：「**RBD（块存储，`RWO`）** 延迟最低、随机 IOPS 最好，适合 MySQL、PostgreSQL、Redis、RabbitMQ、Kafka 的 `volumeClaimTemplates`；**CephFS（文件存储，`RWX`）** 支持跨多节点多 Pod 同时 POSIX 读写同一份目录，适合 CMS 附件、CI 缓存、多副本 AI 推理共享大模型权重；**RGW（对象存储，`S3`）** 走 HTTP API 无节点挂载限制，适合海量大文件、备份归档与 Harbor 镜像层后端，结合 OBC 可像 PVC 一样动态申领。」
>
> **面试官连环追问**：如果我错把 RBD 当 `ReadWriteMany` 给 2 副本 Deployment 同时挂，会发生什么？
> - **追问要点**：如果 2 个 Pod 调度到同一节点且内核支持，底层仍可能面临文件系统并发写毁坏（ext4/xfs 不是集群文件系统！）；如果调度到不同节点，第 2 个 Pod 会永久卡在 `ContainerCreating`，报 **`Multi-Attach error for volume`**。

### Q3. 你在 GKE 上真实落地 Rook-Ceph 踩过哪些坑？
> **满分答法**：「实战踩过 4 个真坑：**第一**，GKE 默认 `COS_CONTAINERD` 镜像裁剪了内核 `rbd/ceph` 模块，必须切 **`UBUNTU_CONTAINERD`**（`Ubuntu 24.04.5` / `6.8.0-1066-gke`）；**第二**，受 GCP `CPUS_ALL_REGIONS=12` 配额限制，日常学习收敛至科学规格 **`standard`（`2×e2-standard-2 Spot`，4C/16G）**（历史初版全栈验证曾用 `fullstack` `2 × n2-standard-4` 8C/32G）；**第三**，`k8s-mgr-sa` 最小权限没有 `compute.disks.create`，改用 Owner 凭证挂 3×20GB 未分区裸盘并加 `deviceFilter: "^sd[b-z]$"` 保护 `sda`；**第四**，**Rook v1.15 Helm Chart 默认不启 CSI 驱动**，导致 `shared-cephfs-rwx` PVC 卡 `Pending`，显式加上 `--set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true` 才打通！」
>
> **面试官连环追问**：为什么 `cluster-gke-ubuntu.yaml` 里把 `network.provider` 设成了 `host`？不设会怎样？
> - **追问要点**：OSD 之间有极其高频的多副本同步和 PG 恢复流量。若不设 `host` 而走默认 Overlay（如 VXLAN/IPIP），每次存储复制都要做额外封解包并承受 MTU 损耗，吞吐大幅下降且节点 CPU 飙升。

### Q4. 为什么不能在 2 节点集群上强行设 `failureDomain: host` + `replicated size: 3`？
> **满分答法**：「CRUSH 算法选副本位置时严格遵守 `failureDomain` 约束——设为 `host` 意味着 3 份副本必须分散在 3 台不同宿主机。集群只有 2 台节点时，第 3 份永远找不到合法位置，所有 PG 会永久卡在 `active+undersized+degraded`。因此 2 节点实验环境应设 `failureDomain: osd` 且 `size: 2`；生产环境必须 ≥ 3 节点跨主机/可用区配 `failureDomain: host` + `size: 3, min_size: 2`。」
>
> **面试官连环追问**：那线上 3 节点 `size: 3, min_size: 2` 时，挂掉 1 台节点还能正常写入吗？挂掉 2 台呢？
> - **追问要点**：挂 1 台剩 2 份有效副本满足 `min_size: 2`，**集群降级告警但读写继续不中断**；挂 2 台只剩 1 份副本 `< min_size`，Ceph 宁可拒绝写入（防单点数据腐烂丢数）也绝不放行。

### Q5. 怎么理解 Ceph 的 `PG` 和 `CRUSH` 算法？为什么 `179 PGs` 会自己变成 `169 PGs`？
> **满分答法**：「Ceph 把大文件切成 ~4MB 的对象，先用哈希归入逻辑组 **`PG`（Placement Group）** 减少追踪规模，再通过纯数学伪随机函数 **`CRUSH`** 结合拓扑权重直接算出主从 OSD 位置，**无需查中心元数据总表**。我们开启了 `pg_autoscaler` 模块，MGR 发现初始 12 个池几乎为空，便自动合并冗余 PG（`179 → 169`）以节省 OSD 内存与心跳开销。」
>
> **面试官连环追问**：为什么 `PG` 数不是越多越好？也不是越少越好？
> - **追问要点**：PG 太少会导致数据与 IO 严重偏斜到少数几块盘，单盘写爆其他盘闲着；PG 太多则每个 OSD 都要维护大量内存状态机和 Peering 心跳，容易把 CPU 和内存吃爆（经验值：每块 OSD 约 `100–200` 个 PG，或直接交给 `pg_autoscaler` 托管）。

### Q6. 删除 Rook-Ceph 时 `kubectl delete ns rook-ceph` 永远卡在 `Terminating` 怎么办？
> **满分答法**：「这是 Rook 刻意加的保护性 **`finalizer`**，防止管理员手滑把整个分布式存储连带数据一起清空。正确顺序是：先删业务 Pod/PVC → 再删 StorageClass / Pool / ObjectStore → 删除 `CephCluster` → 卸载 Helm Release 与 NS → 最后用 Owner 凭证跑 `detach_gke_osd_disks.sh` 卸载并删除计费裸盘 `rook-osd-*`。」
>
> **面试官连环追问**：如果业务已确认废弃、还是卡 `Terminating` 怎么办？强删 finalizer 会有什么风险？
> - **追问要点**：在逐一确认零业务 PVC/数据后，可按官方文档 `patch` 移除 `cephcluster` 的 finalizer 并清空宿主机 `/var/lib/rook`（仅限彻底废弃集群）；风险是若磁盘上仍有未迁出的数据或未清理干净 LVM/BlueStore 签名，下次重装会误识旧集群数据或报 `0 OSD`（需 `wipefs -a` + `sgdisk --zap-all` 擦盘）。

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 场景 | 执行命令 | 费用与进度影响 |
| --- | --- | --- |
| **隔夜休眠（明天继续第 15 册）** | `bash scripts/pause_lab.sh --detach-lb` | 节点池缩 **0** + 停 `k8s-mgr`，etcd 状态全留，算力 `$0/h`；*提示：3×20GB `pd-standard` 裸盘静置约 `$0.04/GiB-月`（合计约 `$2.4/月`），若暂停超过 3 天建议连裸盘一起删！* |
| **次日快速续学** | `bash scripts/resume_lab.sh --chapter 15` | 约 **2 分钟**恢复 `standard`（4C/16G）集群。 |
| **跨周销毁（彻底归零）** | 先 `bash scripts/lab_profile.sh down storage`（自动调用 `detach_gke_osd_disks.sh` 清空 `rook-osd-*`）→ 再 `bash scripts/down_gke.sh` + `python scripts/cleanup_gcp_api.py` | 零孤儿裸盘、零孤儿 LB，账单彻底归 **`$0/h`**！ |

---

## 本册自检清单

- [ ] 能用类比讲清 Rook Operator 与 Ceph 本体分工，以及五大守护进程角色
- [ ] 牢记 GKE 部署 Rook 的 3 大前提：`UBUNTU_CONTAINERD`、未分区裸盘 `^sd[b-z]$`、`--set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true`
- [ ] 读懂真实 `ceph -s` 与 `ceph osd tree`：3 OSD `60 GiB RAW` → `~28 GiB` 可用池、12 Pools、`pg_autoscaler` 收敛与 `HEALTH_WARN` 过渡排查
- [ ] 能说清 RBD (`RWO`) / CephFS (`RWX`) / RGW (`S3`) 选型边界
- [ ] 已掌握先删 PVC/`CephCluster`、再删 NS、最后 `detach_gke_osd_disks.sh` 清理裸盘的零残留顺序

---

> **导航**：← 上一册：[第 13 册：容器网络 CNI 深度剖析：Flannel 与 Calico 原理对比及 GKE 网络实战](./13-容器网络CNI深度剖析_Flannel与Calico原理对比及GKE网络实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 15 册：有状态中间件容器化：Helm 进阶与 RabbitMQ / ZooKeeper / Kafka 高可用集群实战](./15-有状态中间件容器化_Helm进阶与RabbitMQ-ZooKeeper-Kafka高可用集群实战.md) →
