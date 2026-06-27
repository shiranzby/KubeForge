# GCP 赠金核对、成本护栏与零残留销毁验真记录

> 核验时间：2026-12-22 · 项目：`k8s-learn`（`k8s-learn-shy` / `<PROJECT_NUMBER>`） · 结算账号：`billingAccounts/0197E4-XXXXXX-XXXXXX`（`<YOUR_GCP_EMAIL>`） · 迁移对照：[kubeadm-to-cloud-migration.md](./kubeadm-to-cloud-migration.md)

---

## 一、实测赠金余额与预算护栏（控制台截图核验）

| 项 | 实测值 | 核验来源 |
| --- | --- | --- |
| 迎新赠金（Free Trial Welcome Credit） | **HK$2,351.09 / HK$2,351.17**（可用 100%） | `docs/images/01b_billing_credits_annotated.png` |
| Google Developer Program premium benefit（月度） | **HK$783.73 / HK$783.73**（可用 100%） | `docs/images/01b_billing_credits_annotated.png` |
| 本月结算概览（2026/12/1 – 2026/12/22） | 费用 `$5.21` − 节省 `$5.21` = **实付 `$0.00`** | `docs/images/01_billing_overview_annotated.png` |
| 预算护栏（`k8s-learn-budget-guard`） | **`HKD 200 / 月`**，阈值 `50%` / `80%` / `100%` 提醒 | `docs/images/02_billing_budgets_annotated.png` |

---

## 二、GCP 云原生资源计费规则与隐性踩坑清单

| 资源 | 计费规则 | 本次学习省钱/防坑策略 |
| --- | --- | --- |
| **GKE 控制面** | 标准价 `$0.10/小时`（约 `$74.40/月`） | 选 **Zonal 单可用区集群（`us-central1-a`）**，由 **GKE Free Tier** 每月 `$74.40` 免费额度全额抵扣 |
| **GKE Worker 节点（standard · 默认推荐）** | `e2-standard-2` Spot 约 **`$0.02/小时`/台** | `2 × e2-standard-2`（**4C / 16G**, `UBUNTU_CONTAINERD`），覆盖 Core + 任意单模块（含 Rook-Ceph），合计仅约 **`$0.04/h`** |
| **GKE Worker 节点（fullstack · 全栈联调）** | `n2-standard-4` Spot 约 **`$0.04/小时`/台** | `2 × n2-standard-4`（**8C / 32G**, `default-pool` / `UBUNTU_CONTAINERD`，避开 `E2_CPUS=8` 与 `k8s-mgr` 碰撞，使用 `N2_CPUS=32` 配额），实测 7 层 24 组件稳态工作集 **`17.4 GiB / 26.45 GiB`**（Profile 叠加预估上限 **`24.2 GiB`**），合计约 **`$0.08/h`** |
| **L7 负载均衡（隐性大坑）** | Ingress / Gateway API 创建的 Forwarding Rule 约 **`$0.025/小时`（约 `$18/月`）** | 删除集群前先执行 `kubectl -n kubeforge delete gateway,httproute,ingress,svc --all`，防止孤儿转发规则持续扣费 |
| **公网 IPv4（隐性大坑）** | 运行中临时 IPv4 或保留未绑定静态 IPv4 均按 **`$0.005/小时`** 计费 | 绝不保留无用静态 IPv4；停止 `k8s-mgr` 后临时 IP 自动释放，计费归 `$0.00` |
| **GCE 云盘 / PVC** | `pd-standard` 约 `$0.04/GiB·月` | Loki 用的 5Gi `standard-rwo` PVC 在销毁前显式删除；仅保留 `k8s-mgr` 30GB 系统盘（内含 `jenkins_home` 与 **`kuboard_data`** Docker 持久化卷，约 `$1.20/月`，赠金覆盖） |
| **Artifact Registry** | 每结算账号每月 **前 0.5 GiB 免费** | `kube-forge` 存放 `kubeforge-go:v2.0.0/v2.1.0/v2.2.0`（~7 MB/个）、`kubeforge-operator:v1.0.0`（~6 MB）与 `kubeforge-nginx:v1.0.0/v1.0.1`（~21 MB/个），合计仅 **~69 MB**（约 0.07 GiB），永久保留 **`$0.00`** |
| **管理节点 `k8s-mgr`** | `e2-medium` 仅在 `RUNNING` 状态计费 | 停机（`TERMINATED`）后 CPU / 内存 / 临时公网 IP 全部 **`$0.00`**，工具、Jenkins 与 Kuboard v3 数据全量保留在系统盘 |

---

## 三、最新全量销毁与零残留验真记录（含 Kuboard v3 & v2.1.0 复测轮）

> 复测轮时间：2026-12-23（UTC `2026-12-22T18:07Z`） · 已在本次复测前完成：`v2.1.0` / `v2.2.0` 镜像构建推送、GKE `1.36.6-gke.1146000` 全栈（含 `kube-prometheus-stack` / Grafana `512Mi` 防 OOM / Loki / Alloy / Argo CD `v3.6.7` / 集群内 `git-server` / Gateway API 金丝雀）、Jenkins Build `#1`、**Kuboard `v3.5.2.9`**（绑定 `127.0.0.1:10088`）及全套 **519 张**图解与 **111 张脱敏红框实拍标注图**采集。

执行脚本：[`scripts/down_gke.sh`](../scripts/down_gke.sh)（先删 Argo CD `Application`、`Gateway`、`HTTPRoute`、故障/灰度 `Service`、`statefulset/loki` 与 `pvc/storage-loki-0`，再删 `k8s-learn-gke`）+ [`scripts/cleanup_gcp_api.py`](../scripts/cleanup_gcp_api.py)（停止 `k8s-mgr` 并全量清扫孤儿网络/磁盘资源）。

**Artifact Registry 保留镜像明细（含后续进阶轮 `v2.2.0` 与 Operator，合计 ~69 MB，远低于 0.5 GiB 免费额度）**：

```text
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go       v2.0.0  sha256:25f2ed58...   6,991,223 B
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go       v2.1.0  sha256:58b89c11...   7,005,249 B
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go       v2.2.0  (latest lab image)  ~7,000,000 B
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-operator v1.0.0  (CRD controller)    ~6,000,000 B
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx    v1.0.1  sha256:08258895...  20,977,096 B
us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx    v1.0.0  sha256:4178df1f...  20,977,097 B
```

**API 最终盘点输出（`cleanup_gcp_api.py` 实测）**：

```text
=== 2. Stopping GCE VM k8s-mgr ===
  STOP_VM: DONE
=== 3. Sweeping orphan LB/IP resources ===
  global forwardingRules: 0
  regional forwardingRules: 0
  global targetHttpProxies: 0
  global targetHttpsProxies: 0
  global urlMaps: 0
  global backendServices: 0
  regional backendServices: 0
  global healthChecks: 0
  zonal NEGs: 0
  regional addresses: 0
  global addresses: 0
=== 4. Checking disks (only k8s-mgr boot disk should remain) ===
  DISK k8s-mgr size=30GB users=1
=== 5. FINAL INVENTORY CHECK ===
CLUSTERS: []
INSTANCES: [('k8s-mgr', 'TERMINATED')]
DISKS: [('k8s-mgr', '30', 1)]
GLOBAL_FWD_RULES: []
REGIONAL_FWD_RULES: []
GLOBAL_ADDRS: []
REGIONAL_ADDRS: []
```

对应控制台验真截图：

- GCE 管理机已停止（`TERMINATED`）：![管理机停机验真截图](./images/09_cleanup_verified_annotated.png)
- GKE 集群列表已清空（零运行集群）：![GKE 清空验真截图](./images/11b_cleanup_gke_empty_disks_annotated.png)

---

## 四、未来彻底退役（整个求职周期结束后）

若不再需要保留 `k8s-mgr` 里的工具、Jenkins 容器与 Kuboard `kuboard_data` 数据卷，可直接执行以下命令彻底删除管理节点与镜像仓库：

```bash
# 删除管理机 k8s-mgr（含 30GB 系统盘）
gcloud compute instances delete k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --quiet

# 可选：删除 Artifact Registry 仓库
gcloud artifacts repositories delete kube-forge --location=us-central1 --project=k8s-learn-shy --quiet
```


---

## 企业级全栈实测销毁验真记录（2026-12-23）

完成全部第 `13`–`22` 册云上真实部署验真（含 Rook-Ceph 3×20GB 裸盘、RabbitMQ/ZK/Kafka、Harbor / Rancher `v2.13+` (GKE `1.36`)、Tekton、NGINX Canary LB `146.148.61.190`、Istio/Kiali、ELFK、SkyWalking/Pinpoint、Ollama `qwen2.5:0.5b`）并回传实拍截图与 `evidence/` 后，已立即运行 `python scripts/cleanup_gcp_api.py` 彻底清理归零：

```text
CLUSTERS: []
INSTANCES: [('k8s-mgr', 'TERMINATED')]
DISKS: [('k8s-mgr', '30', 1)]
GLOBAL_FWD_RULES: []
REGIONAL_FWD_RULES: []
GLOBAL_ADDRS: []
REGIONAL_ADDRS: []
```

全部 3 块 `rook-osd-1..3` 裸盘与 2 块 PVC 云盘（5GB Ollama 模型盘 + 1GB Tekton Workspace 盘）均已 100% 删除，闲置账单严格保持 **`$0.00`**。
