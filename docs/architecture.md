# KubeForge 企业级云原生全栈平台总架构与集群落位文档

> 对应分册：[第 00 册：企业级云原生全栈项目总架构设计、技术全景与演进蓝图](../tutorials/00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md) · 迁移对照：[kubeadm-to-cloud-migration.md](./kubeadm-to-cloud-migration.md) · 清单索引：[artifacts-and-manifests.md](./artifacts-and-manifests.md)
> 仓库主页：[KubeForge GitHub 仓库](https://github.com/shiranzby/KubeForge) · 在线交互沙盘：[点击弹出七层全景沙盘](https://sre.shydev.cc.cd/#arch)

## 一、设计目标与分层边界

KubeForge 采用「**核心主干常驻（Core）+ 企业级模块化实验档（Modular Lab Profiles）**」架构，覆盖 **网络 → 存储 → 中间件 → 扩展开发 → 制品与多集群治理 → 云原生 CI/CD → 流量网格 → 三位一体可观测 → AI 大模型 AIOps** 全部 7 层能力。

![KubeForge 七层企业级云原生全栈总架构全景图](./images/00_master_architecture_panorama.png)

## 二、物理集群拓扑：几 Master 几 Node？各跑什么软件？

### 2.1 GKE 实操拓扑 vs 企业自建 `kubeadm` 生产对标

| 角色 | 本项目 GCP GKE 实操拓扑 | 自建 `kubeadm` 企业生产对标 | 职责边界 |
| --- | --- | --- | --- |
| **控制面（Master）** | **1 套 Google 全托管控制面**（Zonal 单区免费额度，不占用户节点内存） | **3 台 Master 节点**（`apiserver`/`scheduler`/`controller-manager` + 3 节点奇数仲裁 `etcd` + Keepalived/HAProxy VIP） | 集群调度、API 鉴权、状态存储（GKE 上无法 SSH Master，看 Cloud Audit Log） |
| **外部运维管理机** | **1 台 `k8s-mgr`**（`e2-medium` 2C/4G + 30GB `pd-standard` 系统盘） | **1 台独立运维/堡垒机**（不入集群节点池） | 运行 `gcloud`/`kubectl`/`helm`/`trivy`/`yq` 与 **Jenkins (`:8080`) / Kuboard (`:10088`)** Docker 容器，作为 7+8 条 `SSH -L` 隧道唯一中枢 |
| **工作节点（Worker）** | **2 台 `default-pool` Spot 节点**（`node-1` / `node-2`，`UBUNTU_CONTAINERD` 24.04.5） | **3+ 台 Worker 节点**（On-Demand 为主，满足 Rook-Ceph 3 故障域主机副本要求） | 承载全部业务 Pod、有状态中间件、存储 OSD、网络代理与可观测组件 |

### 2.2 全栈 24 组件与后台系统落位分配总表

| 宿主节点 / 位置 | 分配的软件 / Pod / 容器 | 关键端口 / 存储盘 | 调度策略 / 说明 |
| --- | --- | --- | --- |
| **Google 托管 Master** | `kube-apiserver` · `etcd` · `kube-scheduler` · `kube-controller-manager` · GKE Gateway 控制器 | HTTPS `:443`（`gke-gcloud-auth-plugin` 短期令牌） | 全托管免运维，0 节点休眠期间完整保留所有 NS/CRD/Helm/RBAC/Argo 状态 |
| **外部管理机 `k8s-mgr`** | **Jenkins LTS**（`jenkins_home` 卷）· **Kuboard v3**（`kuboard_data` 卷）· CLI 工具链 | `:8080` / `:10088`（仅绑 `127.0.0.1`，经 SSH `-L` 回传） | 隔离于 Worker 之外，关机保留 30GB 系统盘数据（`~$1.2/月`） |
| **双 Worker 必驻 DaemonSet**（每台 1 份） | `kube-proxy` · `calico-node` · `csi-gce-pd-node` · `rook-ceph-csi` (`rbd`/`cephfs`) · `prometheus-node-exporter` · `grafana-alloy` · `filebeat` | `UDP 53`/`BGP 179`/宿主 `/var/log/pods` | 随节点自动启停，提供网络策略、存储挂载、指标与日志采集能力 |
| **无状态微服务 / 网关 / 控制面**（跨 `node-1` & `node-2` 反亲和分布） | `kubeforge-frontend ×2` · `kubeforge-go ×2~5` · `kubeforge-shc-operator` · `ingress-nginx` · `istiod` + `kiali` · `argocd` · `tekton` · `harbor` · `cert-manager` + `rancher` | `:8080` / LB `:80/:443` / `:18443` / `:19097` / `:18085` / `:18444` / `:20001` | 软 `podAntiAffinity` 分散到两台 Worker，防单台 Spot 被回收导致全站中断 |
| **Worker `node-1` 有状态 / 磁盘绑定** | `rook-ceph-osd-0` · `rook-ceph-osd-2` · `rabbitmq-0/2` · `kafka-0/2` · `loki-0` · `ollama` | `/dev/sdb` (20G) + `/dev/sdc` (20G) · `loki 5Gi PVC` · `ollama 5Gi PVC` | 2 节点紧凑拓扑下 3 块 OSD 分布在 2 台节点（生产至少 3 台节点保证主机级故障域） |
| **Worker `node-2` 有状态 / 磁盘绑定** | `rook-ceph-osd-1` · `kubeforge-redis-0` · `rabbitmq-1` · `zookeeper-0` · `kafka-1` · `elasticsearch-0` · `pinpoint-hbase` · `skywalking-oap` | `/dev/sdb` (20G) · Redis（实验 `emptyDir`，生产改 PVC+AOF） / ES / SkyWalking / Pinpoint | 独立命名空间与 `ResourceQuota` 隔离，通过 `lab_profile.sh` 按章节启停 |

## 三、三档实测弹性集群规格与 Profile 编排表

全部 7 层 24 个组件同时常驻的**实测稳态工作集为 `17.4 GiB / 26.45 GiB`**（按 11 项 UI Profile 叠加预估上限为 **`24.2 GiB`**，含 `cni 0.1` 则 `24.3 GiB`），因此经云上实测确定采用**三档弹性规格**（全档统一 `default-pool` / `UBUNTU_CONTAINERD`，从 Core 平滑切入第 14 册 Rook-Ceph 无需重建集群）：

| 档位（`--mode`） | 集群拓扑与规格（Spot） | 节点 OS 镜像 | 实际可分配 RAM | 预估成本 | 适用章节与场景 |
| --- | --- | --- | --- | --- | --- |
| **`minimal`**（零集群底座） | 仅 `k8s-mgr`（`e2-medium` 2C/4G）+ 本地 `kind` | Ubuntu 24.04 | 0（无 GKE 节点） | 仅运行管理机 `~$0.02/h` | 第 `00–04`、`13`、`23` 册（架构/账号/VPC/IAM/镜像/Flannel/面试） |
| **`standard`**（默认推荐 · 90% 章节） | **1 托管 Master + `2 × e2-standard-2`**（4 vCPU / **16 GiB RAM**） | **`UBUNTU_CONTAINERD`** | **`~11.8 GiB`**（`~5.9 GiB`/节点） | **`~$0.04/h`** | Core + 任意 1–2 个进阶模块（**含第 14 册 Rook-Ceph**） |
| **`fullstack`**（全栈七层联调） | **1 托管 Master + `2 × n2-standard-4`**（8 vCPU / **32 GiB RAM**） | **`UBUNTU_CONTAINERD`** | **`~26.45 GiB`**（`~13.2 GiB`/节点） | **`~$0.08/h`** | 全部 7 层 24 组件同时在线联调（实测稳态 `17.4 GiB`，Profile 预估上限 `24.2 GiB`；走独立 `N2_CPUS=32` 避开 `E2_CPUS=8` 与 `k8s-mgr` 碰撞） |

> 兼容别名：`up_gke.sh --mode=core` 等价于 `standard`；`--mode=enterprise` 等价于 `fullstack`。

### 3.1 模块 Profile 编排表（`scripts/lab_profile.sh`）

| Profile | 所在分册 | 核心组件 | 实测工作集 RAM | 推荐集群档位 | 验证命令 |
| --- | --- | --- | --- | --- | --- |
| `core` | `01–12` | `kubeforge` 三层 + Gateway + Argo CD + Prometheus/Grafana/Loki + Kuboard v3 | ~3.2 GiB | `standard`（4C/16G） | `up_gke.sh --mode=standard` |
| `cni` | `13` | `kind` Flannel vs Calico 对比 / GKE `calico-node` 检查 | ~0.1 GiB | `minimal` / `standard` | `lab_profile.sh up cni` |
| `storage` | `14` | Rook-Ceph Operator + 3 × 20GB Raw OSD + RBD/CephFS/RGW + Dashboard | **`~3.0 GiB`**（`requests ~2.0 GiB`） | `standard`（4C/16G） | `lab_profile.sh up storage` |
| `middleware` | `15` | RabbitMQ 3 节点 HA + ZooKeeper + Kafka 3 Broker（+ KRaft 参考） | ~2.5 GiB | `standard`（4C/16G） | `lab_profile.sh up middleware` |
| `operator` | `16` | 自定义 CRD `ServiceHealthCheck` + Go Reconcile Controller | ~0.1 GiB | `standard`（4C/16G） | `lab_profile.sh up operator` |
| `harbor` / `rancher` | `17` | Harbor + Trivy / cert-manager + Rancher `v2.13+/v2.16+`（GKE `1.36`） | ~1.8 / ~1.8 GiB | `standard`（4C/16G） | `lab_profile.sh up harbor` |
| `tekton` | `18` | Tekton Pipelines + Dashboard + Kaniko 构建流水线 | ~1.2 GiB | `standard`（4C/16G） | `lab_profile.sh up tekton` |
| `traffic` | `19` | NGINX Ingress Canary + Istio Sidecar + mTLS + Kiali | ~1.8 GiB | `standard`（4C/16G） | `lab_profile.sh up traffic` |
| `efk` | `20` | Elasticsearch + Kibana + Filebeat → Kafka → Logstash | ~3.2 GiB | `standard`（4C/16G） | `lab_profile.sh up efk` |
| `tracing` | `21` | Apache SkyWalking OAP/UI + Pinpoint HBase/Collector/Web | ~3.6 GiB | `fullstack`（8C/32G） | `lab_profile.sh up tracing` |
| `llm` | `22` | Ollama（`qwen2.5:0.5b`）+ Open WebUI + `/api/ai/diagnose`（含 GPU `vLLM` 蓝图） | ~2.0 GiB | `standard`（4C/16G） | `lab_profile.sh up llm` |

### 3.2 课程日常生命周期双模式（本机 Git Bash / WSL 执行）

1. **隔夜 0 节点休眠（推荐连续学习期使用）**：在**本机终端（不要在 `k8s-mgr` 内执行）**运行 `bash scripts/pause_lab.sh` 将节点池缩至 `0` 并停机 `k8s-mgr`——Zonal GKE 控制面（`etcd`）在免费额度内 **$0/h** 完整保留所有 Namespace、CRD、Helm Release、RBAC 与 Argo CD 状态；注意若存在活跃 `CephCluster`，脚本会拒绝暂停以防丢失临时 `/var/lib/rook` MON DB。次日运行 `bash scripts/resume_lab.sh --chapter NN` 约 2 分钟无缝恢复。
2. **跨周彻底销毁（防任何磁盘/LB 残留）**：执行 `bash scripts/down_gke.sh` + `python scripts/cleanup_gcp_api.py`，确保持续闲置费用严格归 **`$0.00`**。

### 3.3 生态演进与版本兼容声明（生产选型必读）

- **NGINX Ingress Retirement（2026-03）**：社区 `kubernetes/ingress-nginx` 已于 2026 年 3 月宣布退役维护，新立项生产环境应优先采用 **Kubernetes Gateway API（`HTTPRoute`）** 或 Envoy Gateway / Istio；第 `19` 册保留 NGINX Ingress Canary 实战用于存量维护与面试对比。
- **Rancher 与 GKE 1.36 兼容性**：`rancher-latest` Chart 在 GKE `1.36` 上实际部署 **`Rancher v2.13+ / v2.16+`**（与第 17 册实拍图一致）；旧版 **`Rancher v2.9` 官方认证仅支持 K8s `1.27–1.31`**，生产环境严禁在 GKE `1.36` 锁死 `v2.9`。
- **Istio 1.24 EOL 提示**：Istio 社区每个小版本维护周期约 6 个月（1.24 已进入生命周期末期）；教学侧重原理（Sidecar 注入、EnvoyFilter、`STRICT mTLS`、VirtualService），生产请升级至受支持的 Istio 稳定分支。
- **Endpoints → EndpointSlice（K8s 1.33+）**：Kubernetes 1.33+ 逐步弃用旧 `Endpoints` API，生产告警与排障应同步关注 `EndpointSlice`。

## 四、自建 `kubeadm` 与公有云 `GKE` 双轨映射

| 能力域 | 自建 / 课程环境 | GCP 云上对应（本项目） | 阿里云对应（面试迁移） |
| --- | --- | --- | --- |
| 控制面与节点 | `kubeadm` 3 Master + 1 Ops + 3 Worker | GKE 1.36 1 托管 Master + `k8s-mgr` + 2 Spot Worker（4C/16G 或 8C/32G） | ACK Pro / ECS 自建 |
| 镜像仓库 | Harbor 自建 | Artifact Registry（`0.5 GiB` 免费） + Harbor 实战 | ACR |
| 容器网络 | Flannel / Calico | GKE VPC-Native + `--enable-network-policy` | Terway / Flannel |
| 分布式存储 | Rook-Ceph / NFS | GCE `standard-rwo` + GKE Ubuntu Rook-Ceph | ESSD / NAS / Ceph |
| 入口流量 | NGINX Ingress / MetalLB | GCE Ingress / Gateway API + NGINX Canary + Istio | ALB / MSE |
| 面板管理 | Kuboard / Rancher | Kuboard v3（`k8s-mgr:10088`） + Rancher `v2.13+/v2.16+` | ACK 控制台 / Kuboard |

## 五、演进与成本红线

1. **投递优先**：先跑通 `V1`（核心交付 + 监控告警 + 3 大故障复盘）与 `V2`（Helm + Argo CD + Loki），即可开始投递。
2. **按需插拔**：日常分节学习用 `up_gke.sh --mode=standard`（`2 × e2-standard-2` 4C/16G）；七层全量联调用 `--mode=fullstack`（`2 × n2-standard-4` 8C/32G，使用 `N2_CPUS=32` 独立配额避开 `k8s-mgr` 所占 `2 E2_CPUS`），严守 `us-central1` 区域外部 IPv4 配额上限（`4`）。
3. **零残留关停**：隔夜休眠用 `pause_lab.sh`，跨周退役执行 `down_gke.sh` + `detach_gke_osd_disks.sh` + `cleanup_gcp_api.py`，确保持续闲置费用为 `$0.00`（仅保留 `k8s-mgr` 30GB 关机系统盘与免费额度内 AR 镜像）。
