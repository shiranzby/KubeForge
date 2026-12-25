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

| 资源 | 标价 / 免费层规则 | 0 节点暂停时是否计费 | 本次实测校准与省钱/防坑策略 |
| --- | --- | --- | --- |
| **GKE 控制面** | `$0.10/小时`（约 `$74.40/月`） | 免费层抵扣为 `$0` | 选 **Zonal 单可用区集群（`us-central1-a`）**，前 1 套集群控制面由 **GKE Free Tier** 100% 免除（账单中 `6.06h = HK$4.74` 已自动免除） |
| **GKE Worker 节点（standard · 默认）** | `e2-standard-2` Spot 约 **`HK$0.56/h`**（双节点算力） | 缩至 0 后算力 **`$0/h`** | `2 × e2-standard-2`（**4C / 16G**, `UBUNTU_CONTAINERD`），覆盖 Core + 任意单模块（含 Rook-Ceph） |
| **GKE Worker 节点（fullstack · 全栈）** | `n2-standard-4` Spot 约 **`HK$1.92/h`**（双节点算力） | 缩至 0 后算力 **`$0/h`** | `2 × n2-standard-4`（**8C / 32G**, `UBUNTU_CONTAINERD`，避开 `E2_CPUS=8` 与 `k8s-mgr` 碰撞），实测 7 层稳态工作集 **`17.4 / 26.45 GiB`** |
| **托管 Prometheus（GMP · 隐性刺客 #1）** | 按百万样本计费 | 缩至 0 后停止写入 | 两日实测误被默认开启产生 **`HK$2.63`**；`scripts/up_gke.sh` 已默认加 **`--no-enable-managed-prometheus`**，使用集群内开源 Prometheus 即可 100% 省去 |
| **Network Intelligence Center（隐性刺客 #2）** | 按在线资源小时附加遥测费 | 停机/删群后归零 | 两日实测曾打开拓扑/分析器产生 **`HK$4.20`**（`1.54+1.54+1.12`）；实验期间避免常驻开启即可省去 |
| **L7 负载均衡** | Forwarding Rule 约 **`$0.025/小时`（`~$18/月`）** | **若未 `--detach-lb` 会继续计费** | 休眠/销毁前先删 `Gateway` / `HTTPRoute` / `Ingress` / `LoadBalancer` Service，防止孤儿转发规则 |
| **公网 IPv4** | 临时/未绑定静态 IPv4 约 **`$0.005/小时`** | 停机后临时 IP 自动释放 | 绝不保留无用静态 IPv4 |
| **GCE 云盘 / PVC** | `pd-standard` 约 **`$0.04/GiB·月`**（`~HK$0.31/天` / 30GB） | **是！磁盘仍静态计费** | 若结算账号首块免费 30GB 盘已被其他项目占用，`k8s-mgr` 30GB 系统盘在停机态仍按约 `HK$0.31/天` 计费（72 天仅 `~HK$22.5`）；彻底退役时删盘归零 |
| **Artifact Registry** | 每结算账号每月 **前 `0.5 GiB` 免费** | 免费额度内 **`$0`** | 当前 `kube-forge` 仓仅约 **`37.3 MB`**（`0.036 GiB`），远低于 `0.5 GiB` 阈值 |
| **管理节点 `k8s-mgr`** | `e2-medium` 仅在 `RUNNING` 计费 | 停机后算力与临时 IP **`$0/h`** | 工具、`jenkins_home` 与 `kuboard_data` 保留在系统盘 |

> **关键财务边界三区分（防误判）**：
> 1. **暂停（`pause_lab.sh`）vs 销毁（`down_gke.sh` + `cleanup_gcp_api.py --apply`）**：0 节点暂停只把**节点算力**降为 `$0/h`，PVC 与 `k8s-mgr` 30GB 盘（及未卸下的 LB）**仍会按月产生少量静态存储费**；只有删除云盘/LB 才是彻底归零。
> 2. **标价毛额 vs Free Tier 自动免除 vs 赠金抵扣**：结算控制台 `Live costs by SKU` 页面**不含迎新/开发者促销赠金**；两天 4 轮实验毛额约 `HK$48` → Free Tier 减免后净额 `HK$23.69`（含共用账号下旧项目 `us-sc-compute-engine` 背景杂费 `~HK$3.7`）→ 由 `$300` 迎新赠金（剩余 `~HK$2,327`）全额抵扣，信用卡实付 **`HK$0.00`**。
> 3. **预算告警（Budget Alert）vs 真正停机限制**：`k8s-learn-budget-guard`（`HKD 200/月`）**只发邮件提醒，绝不会自动关机**；真实停机必须由本机执行 `pause_lab.sh` 或先只读巡检 `python scripts/cleanup_gcp_api.py --project=k8s-learn-shy`，再显式确认执行 `python scripts/cleanup_gcp_api.py --apply --project=k8s-learn-shy --yes`。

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
