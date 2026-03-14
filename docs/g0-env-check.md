# G0 环境检查与基线记录（GCP 上云版）

> 检查日期：2026-12-22 · 基线文档：[architecture.md](./architecture.md) · [kubeadm-to-cloud-migration.md](./kubeadm-to-cloud-migration.md)

## 一、云账号与项目基线

| 项目 | 实测值 |
| --- | --- |
| 结算账号 | `billingAccounts/0197E4-XXXXXX-XXXXXX`（`<YOUR_GCP_EMAIL>`，货币 `HKD`） |
| 组织 ID | `<YOUR_ORG_ID>` |
| GCP 项目显示名 / ID / 编号 | `k8s-learn` / `k8s-learn-shy` / `<PROJECT_NUMBER>` |
| 预算护栏 | `k8s-learn-budget-guard`（`HKD 200 / 月`，50% / 80% / 100% 告警） |
| 实测可用赠金（2026-12-22 截图核验） | 迎新赠金 `HK$2,351.09 / $2,351.17`（100%）+ Google Developer Program 月度赠金 `HK$783.73 / $783.73`（100%） |
| 本月已产生费用（截至 2026-12-22） | `HK$5.21 − 节省 HK$5.21 = 实付 HK$0.00` |

## 二、已启用 API

- `compute.googleapis.com`
- `container.googleapis.com`
- `artifactregistry.googleapis.com`
- `cloudbilling.googleapis.com`
- `billingbudgets.googleapis.com`
- `iam.googleapis.com`
- `monitoring.googleapis.com`
- `logging.googleapis.com`

## 三、网络与计算拓扑

| 层级 | 资源名 | 规格 / 地址 | 备注 |
| --- | --- | --- | --- |
| 自定义 VPC | `k8s-learn-vpc` | `autoCreateSubnetworks: false`, `REGIONAL` | 避免自动子网污染 |
| 子网 | `k8s-learn-subnet` | 主网段 `10.10.0.0/20`（`us-central1`） | 启用 `Private Google Access` |
| GKE 次要网段 | `gke-pods` / `gke-services` | `10.20.0.0/16` / `10.30.0.0/20` | VPC-Native IP Alias |
| 防火墙 | `k8s-learn-allow-internal` / `k8s-learn-allow-mgr-ssh` | 内网全通 / `22/TCP` 仅限标签 `k8s-mgr` | 最小暴露面 |
| 管理节点 VM | `k8s-mgr` | `e2-medium`（2 vCPU / 4 GB），`Ubuntu 24.04 LTS`，30GB `pd-standard`，`STANDARD` 网络层 | 实验期公网 IP `35.208.182.245`，练完停机 |
| 管理节点 SA | `k8s-mgr-sa@k8s-learn-shy.iam.gserviceaccount.com` | `artifactregistry.writer`, `container.admin`, `logging.logWriter`, `monitoring.metricWriter` | 专机专用最小权限 |
| GKE 节点 SA | `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com` | 追加 `artifactregistry.reader`, `logging.logWriter`, `monitoring.metricWriter` | 修复新建项目拉镜像 403 |
| 镜像仓库 | `us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge` | Docker 标准仓库（0.5 GiB Always-Free 额度内） | 存放 V1/V2 OCI 镜像 |

## 四、实测集群与组件版本矩阵

| 组件 | 实测版本 / 状态 | 证据文件 |
| --- | --- | --- |
| Kubernetes (GKE) | `v1.36.6-gke.1146000`（单可用区 `us-central1-a`，初始轮次 `2 × e2-standard-2` Spot `spot-pool`；现行默认统一 `default-pool` / `UBUNTU_CONTAINERD`） | `evidence/01-nodes.txt` |
| 节点 OS / 运行时 | 初始轮次：`Container-Optimized OS from Google` / `6.12.114+` / `containerd://2.2.7`（现行默认已切换 `UBUNTU_CONTAINERD` 24.04.5 LTS，兼容 Rook-Ceph） | `evidence/01-nodes.txt` |
| `metrics-server` | 已就绪（`kubectl top nodes`：CPU 5%-6%，内存 16%-18%） | `evidence/02-top-nodes.txt` |
| Helm / Trivy / gcloud | `v3.22.2` / `0.77.0` / `596.0.0` | 构建机 `k8s-mgr` 实测 |
| Prometheus Stack | `kube-prometheus-stack`（Prometheus + Grafana + Alertmanager 全部 Running，4 条自定义规则 `health: ok`） | `evidence/11-monitoring.txt`, `evidence/19-prom-rules.txt` |
| Loki + Alloy | Chart `loki 7.7.0` / Loki `3.6.20`（`storage-loki-0` 5Gi `standard-rwo` Bound）+ Alloy DaemonSet 2/2 | `evidence/12-logging.txt`, `evidence/18-loki-query.txt` |
| Argo CD | 官方 `stable`（通过 `--server-side --force-conflicts` 安装） | `evidence/13-argocd.txt` |
| V1 镜像 | `kubeforge-nginx:v1.0.0`（`sha256:4178df1f...`）& `v1.0.1`（`sha256:08258895...`） | Artifact Registry |
| V2 镜像 | `kubeforge-go:v2.0.0`（`sha256:25f2ed58...`，Go `1.23.12`，Alpine 3.20 非 root UID `10001`） | `evidence/15-v2-http-metrics.txt` |


---

## 企业级全栈实测追加记录（2026-12-23）

- **企业级全栈实测规格**：`fullstack` 档采用 **`2 × n2-standard-4` Spot**（`default-pool`、`UBUNTU_CONTAINERD`, Ubuntu 24.04.5 LTS, Kernel `6.8.0-1066-gke`, 8 vCPU / 32 GiB RAM，可分配 **`~26.45 GiB`**，走独立 `N2_CPUS=32` 配额以避开 `k8s-mgr` 占 `2 / 8 E2_CPUS`），实测 7 层 24 组件稳态工作集 **`17.4 GiB / 26.45 GiB`**（11 项 UI Profile 叠加预估上限 **`24.2 GiB`**）。日常分节学习默认 **`standard`（`2 × e2-standard-2` 4C/16G `default-pool`）**。
- **Artifact Registry 新增镜像**：`kubeforge-go:v2.2.0` (`sha256:fa40cc7d...`) 与 `kubeforge-operator:v1.0.0` (`sha256:0eb6ffbb...`)。
- **区域公网 IPv4 配额实测**：`IN_USE_ADDRESSES = 4`（`k8s-mgr` 1 + GKE 节点 2 + `ingress-nginx` LB `146.148.61.190` 1 = `4/4`；Istio `demo` 采用 `ClusterIP` 网关规避申请第 5 个 IP）。
- **零残留验收（`cleanup_gcp_api.py`）**：`CLUSTERS: []`、`INSTANCES: [('k8s-mgr', 'TERMINATED')]`、`DISKS: [('k8s-mgr', '30', 1)]`（3 块 20GB `rook-osd-*` 与 2 块 PVC 盘已全删）、`GLOBAL_FWD_RULES: []`、`REGIONAL_FWD_RULES: []`、`GLOBAL_ADDRS: []`、`REGIONAL_ADDRS: []`。
