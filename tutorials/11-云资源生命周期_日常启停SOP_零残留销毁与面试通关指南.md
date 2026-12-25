# 第 11 册：云资源生命周期、日常启停 SOP、零残留销毁与面试通关指南

> **导航**：← 上一册：[第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 12 册：Kuboard v3 可视化面板部署、GKE 接入与图形化运维实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) →
>
> **KubeForge 全链路位置**：**第 11 站（成本闭环与面试收口）** · 上一站：[10 混沌演练](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) → 本站产出：日常启停 SOP、`$0` 零残留验真、Terraform 与 20 道面试真题 → 下一站：[12 Kuboard 可视化运维](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)
>
> **本册对应闸门**：`G8`（成本审计与零残留销毁 + 简历投递与面试收口） · **预计学习时长**：90–120 分钟 *(注：`G8` 为本课程内部里程碑验收编号，非 Kubernetes 术语)*
> **本册包含**：**21 张图文图解**（5 张新增脱敏实拍标注截图 + 2 张关停验真红框标注图 + 4 张流程/对比/终端实证图 + 10 张字段与结构拆解图/SOP/拓扑/面试演示图） + 完整日常 4 步开机复原 SOP（含 **8 核心 + 12 可选 = 20 端口一键 SSH 隧道** + Kuboard v3 `:10088` 刷新 Token） + 完整 4 步零残留关停 SOP（`down_gke.sh` & `cleanup_gcp_api.py`） + 6 条隐性计费巡检命令 + Terraform HCL 全量逐行精讲 + V1/V2/V3 简历模板 + **20 道高频云原生 SRE 面试真题满分答法** + 5 分钟面试演示逐字稿。
> **本册学完你能独立做到**：每次上课 5 分钟满血复原包含 GKE / Jenkins / Kuboard v3 / Grafana / Prometheus / Alertmanager / Argo CD 的全套实验环境，每次下课 4 分钟彻底归零计算与负载均衡账单，用 Terraform 声明式复刻云底座，并自信通过实习/校招云原生 SRE 技术面！
>
> > **本章最低集群规格与断档恢复**：按操作阶段动态匹配——日常仅练销毁审计/Terraform `validate` 用 `minimal`（`k8s-mgr` 仅 `$0.02/h`，GKE `$0/h`）；完整跑启停闭环用 `standard`（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`）。断档续学执行：`bash scripts/resume_lab.sh --chapter 11`。
> >
> > **`kubeadm ↔ GKE` 核心对照**：本地 VMware 跑 `kubeadm` 下课只需“挂起/关机虚拟机”即可归零；公有云 GKE 的计费项分散在 **计算节点 + L7 Forwarding Rule（`$18/月`）+ 动态 PVC 云盘 + 静态 IPv4** 四处，必须严格执行 **Mode A（隔夜 0 节点休眠）/ Mode B（跨周逆序销毁）/ Mode C（永久退役）** 才能做到真正 `$0.00` 闲置！

### 本册资产、工具与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **启停与销毁脚本** | [`scripts/up_gke.sh`](../scripts/up_gke.sh) · [`scripts/pause_lab.sh`](../scripts/pause_lab.sh) · [`scripts/resume_lab.sh`](../scripts/resume_lab.sh) · [`scripts/down_gke.sh`](../scripts/down_gke.sh) | 默认 `default-pool` + `UBUNTU_CONTAINERD`（`standard` 4C/16G / `fullstack` 8C/32G） | 仓库脚本 |
| **API 扫雷与隧道脚本** | [`scripts/cleanup_gcp_api.py`](../scripts/cleanup_gcp_api.py) · [`scripts/tunnel_helper.ps1`](../scripts/tunnel_helper.ps1) · [`scripts/start_port_forwards.sh`](../scripts/start_port_forwards.sh) | 11 类孤儿 LB/IP/盘清理 + **8 核心 + 12 可选 = 20 端口**隧道与幂等后台 `port-forward` | 仓库脚本 |
| **Kuboard 恢复脚本** | [`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh) · [`scripts/gen_kuboard_kubeconfig.sh`](../scripts/gen_kuboard_kubeconfig.sh) | `:10088` 容器拉起 + 刷新 `:443` 静态 Token | 仓库脚本 |
| **IaC 与成本台账** | [`infra/terraform/main.tf`](../infra/terraform/main.tf) · [`docs/cost-and-destroy.md`](../docs/cost-and-destroy.md) | 声明式 VPC/GKE 蓝图 + 零残留验真台账 | 仓库清单 |
| **实测证据文件** | [`evidence/01-nodes.txt`](../evidence/01-nodes.txt) · [`evidence/14-v2-resources.txt`](../evidence/14-v2-resources.txt) | 早期 `spot-pool`/`COS` 历史节点快照与 V2 资源实证 | 仓库证据 |
| **CLI 与 Provider** | `gcloud` CLI · `hashicorp/google` (`~> 6.0`, Terraform `>= 1.6.0`) | GCP 管理命令行与 Terraform 官方 Provider | [Google Cloud SDK](https://cloud.google.com/sdk/docs/install) · [Terraform Google Provider](https://registry.terraform.io/providers/hashicorp/google/latest) |

---

> **初学者学习顺序提示**：如果你正在从第 01 册按顺序往后学，**建议先保留集群去学完 [第 12 册：Kuboard 可视化面板](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)**（可直接用现成集群体验拓扑视图），**最后再回到本册执行彻底销毁**！每天学完先用本机 `bash scripts/pause_lab.sh` 休眠即可省钱。

## 一、零基础大白话导读：为什么“删集群”比“建集群”更见功力？

### 1.1 生活类比：退酒店房不仅要退房卡，还得退掉车位和迷你吧！

把你租用的 GCP 云资源想象成一套出差住的酒店套房：
- **计算节点（GKE Spot 节点 / `k8s-mgr`）** = 房间房费（按小时算钱，关停/删掉就停表）。
- **L7 负载均衡 Forwarding Rule（约 `$18/月`）** = 你另租的地下固定车位——**哪怕你把酒店套房退了，忘了退车位它照样每月扣费！**
- **Loki 5Gi 动态云盘 PVC** = 你租的额外储物柜——**不提前解绑删掉就会变成“孤儿盘”默默吃赠金！**
- **静态公网 IPv4（`$0.005/小时`）** = 保留的专属电话专线。

这就是为什么本项目设计了**全生命周期状态机**：平时停机归 `$0.00/h`，学习时按 SOP 一键唤醒，下课时严格“先退车位和储物柜，再退房，最后抄表确认全是 `0`”！

```mermaid
flowchart LR
    IDLE["关停态 ($0/h 闲置)<br/>GKE=0 | k8s-mgr=TERMINATED<br/>FWD=0 | StaticIP=0 | PVC=0"]
    START["第 1~2 步: 唤醒管理机<br/>start k8s-mgr + 8 核心端口 SSH 隧道"]
    UP["第 3~4 步: 重建集群与面板<br/>up_gke.sh + Jenkins + Kuboard :10088<br/>+ gen_kuboard_kubeconfig.sh 刷新 Token"]
    WORK["实操与演练中<br/>(Spot 节点 + 预算护栏 HKD 200)"]
    TEARDOWN["第 1~3 步: 逆序拆除<br/>删 ArgoCD App → GW/Svc → sts loki → pvc<br/>→ sleep 35 → 删 GKE → stop k8s-mgr"]
    AUDIT["第 4 步: 6 命令/API 全量巡检<br/>确认 ForwardingRule / Disk / IP 全清零"]

    IDLE --> START --> UP --> WORK --> TEARDOWN --> AUDIT --> IDLE
```

![KubeForge 三模式生命周期决策图](../docs/images/11c_three_mode_lifecycle_decision.png)

![Mode A 隔夜 0 节点休眠 vs Mode B 跨周彻底销毁保留态物理资源对比拓扑](../docs/images/11m_pause_vs_destroy_topology.png)

**看图导览与操作要点**：
- 对照左右两栏选对关停模式：1–3 天内续学走左侧 **Mode A**（`pause_lab.sh --detach-lb`），保留 Zonal 控制面 `etcd` 全部进度且算力费 `$0/h`；停超 3 天走右侧 **Mode B** 彻底销毁，终态最干净。
- 留意左下角磁盘提醒：`Mode A` 休眠时未删的 `PVC` 仍按月折旧（如 `5Gi` Loki 约 `$0.20/月`、`3×20Gi rook-osd-*` 约 `$2.40/月`），且检测到活跃 `CephCluster` 时脚本会默认退出码 `2` 拦截防丢数据。
- 牢记底部红线提示：**必须在本地 Git Bash / WSL 执行 `pause_lab.sh`**，不要在 `k8s-mgr` SSH 会话内运行，否则停机瞬间会直接断连。

### 1.2 终端提示符阅读约定

| 标记 | 实际执行位置 | 语法注意 |
| --- | --- | --- |
| **`[本机 Windows PowerShell]`** | 你自己电脑的 PowerShell 5.1 | 换行用反引号 `` ` ``；多条串联用 `;`（不支持 `&&`） |
| **`[管理机 k8s-mgr 终端 A]`** | 长期驻留 `ssh -L` 隧道的窗口（或 SSH 终端 1） | 保持打开不要关，负责打通 8 个核心本地端口（`-WithOptionalPorts` 可达 20 个） |
| **`[管理机 k8s-mgr 终端 B]`** | SSH 新开的第二个操作窗口 | 换行用 `\`；支持 `&&` / `||`；从 Windows 拷贝 `.sh` 前执行 `sed -i 's/\r$//'` |
| **`[网页控制台点击路径]`** | Chrome 浏览器（`k8s-learn` 项目） | 先确认顶部项目选择器写着 **`k8s-learn`** |

---

## 二、关停验真红框截图手把手导航（`$0/h` 闲置铁证！）

在交付本教程前，我们已严格执行零残留关停与全量 API 巡检（完整台账见 [`docs/cost-and-destroy.md`](../docs/cost-and-destroy.md)）：本月（2026/12/1–12/22）产生费用 `$5.21` − 赠金抵扣 `$5.21` = **实付 `$0.00`**！

### 2.1 Compute Engine 控制台关停验真

**执行环境**：`[网页控制台点击路径]` → Compute Engine → `虚拟机实例`

![Compute Engine k8s-mgr 已停止与磁盘入口红框标注图](../docs/images/09_cleanup_verified_annotated.png)

红框逐项核对：
1. **红框 ①（`k8s-mgr` 灰色停止状态）**：`us-central1-a` 里的两台 GKE Spot 节点已随集群彻底销毁；管理机 `k8s-mgr` 呈灰色停止图标（`TERMINATED`），SSH 按钮灰化，**CPU / 内存 / 临时公网 IP 费用全部归 `$0.00`**！
2. **红框 ②（右侧 `⋮` 一键启动菜单）**：下次学习时点开此菜单选 **「启动」(Start)**（或直接敲下节 PowerShell 命令），20 秒恢复全部预装工具（`docker`、`kubectl`、`helm`、`trivy`、`argocd`、`jenkins`、`kuboard`）。
3. **红框 ③（左侧「存储 → 磁盘」入口）**：点击此处可人工二次复核，除 `k8s-mgr` 的 30GB 系统盘外（约 `$1.20/月`，赠金全覆盖），**无任何 Loki 或业务孤儿 PVC 云盘残留**。

### 2.2 GKE 集群列表空态与零闲置费用核查

**执行环境**：`[网页控制台点击路径]` → Kubernetes Engine → `集群`

![GKE 集群列表空态与零闲置费用核查标注图](../docs/images/11b_cleanup_gke_empty_disks_annotated.png)

红框逐项核对（实测 `$0/h` 闲置铁证！）：
1. **红框 ①（确认项目为 `k8s-learn`）**：核查空列表时务必先看顶部项目选择器是否写着 **`k8s-learn`**（`k8s-learn-shy`），避免误看成别的空项目导致虚假安心。
2. **红框 ②（已清空：`k8s-learn-gke` 彻底销毁 `$0` 闲置）**：主区域出现 Kubernetes Engine 空态欢迎卡片（仅显示「创建 / 部署容器 / 参阅快速入门」引导按钮），左侧「所有舰队」也显示「当前项目中无舰队」——证明 **`k8s-learn-gke` 已被彻底删除，而非仅仅把节点缩到 `0`**！
3. **红框 ③（下次学习入口）**：顶部 **`+ 创建`** 按钮可用于控制台新建集群；但为保证 VPC 次要网段、Spot、Gateway API 与 Workload Identity 参数 **100% 一致可复现**，日常推荐按第 3 节执行 `bash ~/k8s-learn-gcp/scripts/up_gke.sh --mode=standard` 一键重建。

### 2.3 GCP 云原生资源计费规则与隐性大坑对照表

> 核验依据：[`docs/cost-and-destroy.md`](../docs/cost-and-destroy.md)（迎新赠金 `HK$2,351.09 / HK$2,351.17` + Google Developer Program 月度赠金 `HK$783.73 / HK$783.73`，预算护栏 `k8s-learn-budget-guard = HKD 200 / 月`）。

| 资源类别 | 正常计费规则（参考价） | 最容易踩的隐性扣费坑 | 本项目省钱 / 零残留策略 |
| --- | --- | --- | --- |
| **GKE 控制面** | `$0.10/小时`（约 `$74.40/月`） | 误建 Regional 多可用区集群不免控制面费 | 选 **Zonal 单可用区（`us-central1-a`）**，用 GKE Free Tier 全额抵扣 |
| **GKE Worker 节点** | `e2-standard-2` 按量 `~$0.067/小时` | 学完忘了删集群，只关笔记本电脑照样 24h 计费 | 使用 **Spot 抢占式节点**（`~$0.02/小时`/台），下课**直接删集群** |
| **L7 负载均衡（头号杀手）** | Forwarding Rule `~$0.025/小时`（**约 `$18/月`/条**） | 删集群前没先删 `Gateway/Ingress/Svc`，留下孤儿转发规则 | `down_gke.sh` 先删 `gateway,httproute,ingress,svc --all` + `cleanup_gcp_api.py` 兜底扫雷 |
| **公网 IPv4 地址** | 运行中临时 IPv4 或闲置静态 IPv4 均 **`$0.005/小时`** | 申请了静态 IP 忘了释放 | 绝不留闲置静态 IPv4；停掉 `k8s-mgr` 后临时 IP 自动释放归 `$0.00` |
| **GCE 云盘 / 动态 PVC** | `pd-standard` 约 `$0.04/GiB·月` | 忘了先解绑 `statefulset loki`，导致 `5Gi` 云盘变孤儿盘 | 下课先删 `sts loki` 再删 `pvc --all`；平时只留 `k8s-mgr` 30GB 系统盘（`~$1.20/月`，赠金覆盖） |
| **Artifact Registry** | 每结算账号每月 **前 `0.5 GiB` 免费** | 反复 push 大镜像未清旧 Tag 超免费额度 | 精简多阶段 Alpine 镜像，合计远低于 `0.5 GiB`，永久 `$0.00` |
| **管理节点 `k8s-mgr`** | `e2-medium` 仅 `RUNNING` 时计费 | 没执行 `stop`，放着空转一整月 | 停机（`TERMINATED`）后 CPU/内存/公网 IP 全归 **`$0.00`**，工具与卷完整保留 |

![FinOps 月度成本对比矩阵](../docs/images/11d_finops_monthly_cost_matrix.png)

---

## 三、日常学习 4 步开机复原 SOP（约 5 分钟满血复活！）

> **总览**：因为我们**销毁了 GKE 集群，但保留了 `k8s-mgr` 系统盘**，所以 Docker 里的镜像缓存、Jenkins 历史任务和 Kuboard `kuboard_data` 卷都完好无损；每次开课只需：① 启动 `k8s-mgr` → ② **一条命令打通 8 个核心 SSH 隧道端口（可选加 `-WithOptionalPorts` 再开 12 个）** → ③ 跑 `up_gke.sh --mode=standard` 建集群 → ④ 拉起 Jenkins / Kuboard + `start_port_forwards.sh` 并 **刷新 Kuboard 的新 GKE Token**！

### 第 1 步：启动管理机 `k8s-mgr` 并查询最新临时公网 IP

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 启动 k8s-mgr 虚拟机（约 20 秒进入 RUNNING）
gcloud compute instances start k8s-mgr --zone=us-central1-a --project=k8s-learn-shy

# 2. 动态获取本次分配的最新临时公网 IP（每次 stop/start 后 IP 可能会变！）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)"
Write-Host "最新 k8s-mgr 公网 IP: $MGR_IP"
```

- **常见踩坑**：如果你把旧 IP 死写在 SSH 命令里，重新开机后会一直 `Connection timed out`——**每次必须先查 `$MGR_IP`！**

### 第 2 步：一条 PowerShell 命令打通全部 8 个核心 SSH 隧道端口！（推荐直接跑 `scripts/tunnel_helper.ps1`）

**执行环境**：`[本机 Windows PowerShell（终端 A，打开后最小化保持别关！）]`

```powershell
# 推荐直接调用仓库脚本（默认 8 核心端口；加 -WithOptionalPorts 可一次性打通 20 个端口！）
powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User "<VM_USER>" -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn"

# 或手动执行等价 SSH 命令：
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N `
  -L 8080:127.0.0.1:8080 `
  -L 10088:127.0.0.1:10088 `
  -L 13000:127.0.0.1:13000 `
  -L 18080:127.0.0.1:18080 `
  -L 18086:127.0.0.1:18086 `
  -L 18443:127.0.0.1:18443 `
  -L 19090:127.0.0.1:19090 `
  -L 19093:127.0.0.1:19093 `
  "<VM_USER>@${MGR_IP}"
```

**8 个核心隧道端口用途速查表（`k8s-mgr` 端可用 `bash scripts/start_port_forwards.sh` 一键后台拉起 6 条集群转发！）**：

| 本地端口 | 对应服务 | 远端监听来源 | 浏览器访问地址 | 避坑提醒 |
| --- | --- | --- | --- | --- |
| **`8080`** | **Jenkins LTS** | Docker `-p 127.0.0.1:8080:8080` | `http://127.0.0.1:8080` | 见第 04/08 册 |
| **`10088`** | **Kuboard v3** | Docker `-p 127.0.0.1:10088:80` | `http://127.0.0.1:10088` | **故意避开 Chrome 封禁的 `10080`！** |
| **`13000`** | **Grafana** | `kubectl port-forward 13000:80` | `http://127.0.0.1:13000` | 登录密码见 [`monitoring/prom-stack-values.yaml`](../monitoring/prom-stack-values.yaml) |
| **`18080`** | **Go API (`kubeforge-go`)** | `kubectl port-forward 18080:80` | `http://127.0.0.1:18080` | 调试 `/api/items`、`/metrics`、`/debug/fault` |
| **`18086`** | **前端 (`kubeforge-frontend`)** | `kubectl port-forward 18086:80` | `http://127.0.0.1:18086` | Nginx 反向代理全站界面 |
| **`18443`** | **Argo CD Server** | `kubectl port-forward 18443:443` | `https://127.0.0.1:18443` | 自签名证书点“继续前往” |
| **`19090`** | **Prometheus** | `kubectl port-forward 19090:9090` | `http://127.0.0.1:19090` | 查 Targets / Alerts / PromQL |
| **`19093`** | **Alertmanager** | `kubectl port-forward 19093:9093` | `http://127.0.0.1:19093` | 查抑制与新建 Silence |

> **可选 12 个扩展实验端口（`-WithOptionalPorts`）**：`17000` Ceph Dashboard · `15672` RabbitMQ UI · `18082` Kafka UI · `18085` Harbor · `18444` Rancher · `19097` Tekton UI · `20001` Kiali · `15601` Kibana · `18088` SkyWalking · `18089` Pinpoint · `18090` Open WebUI · `11434` Ollama API。
>
> **新手防呆**：加上 `-N` 参数后终端 A 会安安静静光标闪烁，**不是卡死了！** 这是 SSH 正在后台加密搬运 8 个核心端口（或 20 个全量端口）的流量。再新开一个 PowerShell 登录 `ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" "<VM_USER>@${MGR_IP}"` 作为 **管理机终端 B** 敲下面两步！

### 第 3 步：重建 GKE 1.36 Spot 集群（`scripts/up_gke.sh --mode=standard` 逐行精讲）

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
sed -i 's/\r$//' ~/k8s-learn-gcp/scripts/up_gke.sh
bash ~/k8s-learn-gcp/scripts/up_gke.sh
```

**[`scripts/up_gke.sh`](../scripts/up_gke.sh) `--mode=standard` 核心参数逐行拆解（若单独复制执行，请先定义顶部 3 个变量！）**：

```bash
# 如需脱离脚本单独执行以下 gcloud 命令，请先显式声明环境参数：
PROJECT_ID="k8s-learn-shy"
ZONE="us-central1-a"
CLUSTER="k8s-learn-gke"

gcloud container clusters create "${CLUSTER}" \
  --project="${PROJECT_ID}" \
  --zone="${ZONE}" \                                    # Zonal 单可用区！享每月 $74.40 控制面免费额度
  --network="k8s-learn-vpc" \                           # 绑定自定义 VPC，不污染 default 网络
  --subnetwork="k8s-learn-subnet" \
  --enable-ip-alias \                                   # 开启 VPC-Native（Pod 拿到真实 VPC 别名 IP，支持 NEG！）
  --cluster-secondary-range-name="gke-pods" \           # 10.20.0.0/16 Pod 网段
  --services-secondary-range-name="gke-services" \      # 10.30.0.0/20 Service 网段
  --gateway-api=standard \                              # 原生启用 Gateway API CRD 与控制器
  --enable-network-policy \                             # 开启 Calico/Dataplane 网络策略（否则 NetworkPolicy 不生效！）
  --workload-pool="${PROJECT_ID}.svc.id.goog" \         # 开启 Workload Identity Federation 无私钥身份映射
  --image-type="UBUNTU_CONTAINERD" \                    # 现行默认 Ubuntu 镜像（兼容第 14 册 Rook-Ceph rbd/ceph 内核模块）
  --machine-type="e2-standard-2" \                      # 2 vCPU / 8 GB 内存，2 台共 4C/16G（fullstack 档用 n2-standard-4）
  --disk-type="pd-standard" --disk-size="30" \          # 普通 HDD 系统盘 + 30GB 够用又省钱
  --num-nodes=2 \
  --spot                                                # 抢占式 Spot 节点，省 60%~91% 成本！
```

**历史实测正常输出判读**（摘自 [`evidence/01-nodes.txt`](../evidence/01-nodes.txt)）：

```text
NAME                                        STATUS   ROLES    AGE     VERSION               INTERNAL-IP   EXTERNAL-IP     OS-IMAGE                             KERNEL-VERSION      CONTAINER-RUNTIME
gke-k8s-learn-gke-spot-pool-fe91e0ef-1q4t   Ready    <none>   8m58s   v1.36.6-gke.1146000   10.10.0.4     35.222.54.239   Container-Optimized OS from Google   6.12.114+ (amd64)   containerd://2.2.7
gke-k8s-learn-gke-spot-pool-fe91e0ef-wf9q   Ready    <none>   8m58s   v1.36.6-gke.1146000   10.10.0.5     34.55.242.185   Container-Optimized OS from Google   6.12.114+ (amd64)   containerd://2.2.7
```

> **节点池名称与镜像版本演进说明**：上方 `evidence/01-nodes.txt` 保留的是早期 V1/V2 实测快照（独立 `spot-pool` + 默认 `COS` `Container-Optimized OS from Google` / `6.12.114+`）；**当前仓库 [`scripts/up_gke.sh`](../scripts/up_gke.sh)** 为兼容第 14 册 Rook-Ceph，默认创建的是 **`default-pool` + `UBUNTU_CONTAINERD`（`Ubuntu 24.04.5 LTS` / `6.8.0-1066-gke`）**，`standard` 档为 `2×e2-standard-2` Spot（4C/16G），`fullstack` 档为 `2×n2-standard-4` Spot（8C/32G）。

### 第 4 步：恢复 Jenkins + Kuboard v3 `:10088` + 刷新 Kuboard 静态 Token！

> **Day-2 高频真坑预警！** 每次销毁再重建 GKE 后，**新的集群 API Server 公网 IP、CA 证书和 ServiceAccount Token 全都彻底换新！** Jenkins 和 Kuboard 容器本身虽然因为 `--restart=unless-stopped` 自动活过来了，但 **Kuboard 里的旧 `k8s-learn-gke` 会变红断连，必须重跑 `gen_kuboard_kubeconfig.sh` 刷新！**

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 4a. 确认 Jenkins 已自动启动，若未运行则拉起
sudo docker start jenkins 2>/dev/null || true
sudo docker ps --filter "name=jenkins" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 4b. 确保 Kuboard v3 在 127.0.0.1:10088 正常运行（幂等脚本）
sed -i 's/\r$//' ~/k8s-learn-gcp/scripts/start_kuboard.sh
bash ~/k8s-learn-gcp/scripts/start_kuboard.sh

# 4c. 【每次重建 GKE 必做！】重建 RBAC SA/Secret，自动补齐 :443 并生成新静态 Token
sed -i 's/\r$//' ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh
bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh

# 4d. 查看新 API Server 地址与 admin Token，粘贴更新到 Kuboard（http://127.0.0.1:10088 → Token 模式）
grep 'server:' /tmp/kuboard-gke.kubeconfig
kubectl -n kuboard get secret kuboard-admin-token -o jsonpath='{.data.token}' | base64 -d; echo ""

# 4e. 按需恢复全部业务栈 / 监控栈 / 日志栈 / GitOps
#     bash ~/k8s-learn-gcp/scripts/deploy_and_verify.sh
#     bash ~/k8s-learn-gcp/scripts/finish_v2_verify.sh
#     bash ~/k8s-learn-gcp/scripts/setup_argocd_gitops_demo.sh
```

**`gen_kuboard_kubeconfig.sh` 实测正常输出判读**：

```text
=== 3. Verify static kubeconfigs work without gke-gcloud-auth-plugin ===
Admin kubeconfig OK (*/* allowed)
Viewer kubeconfig: get pods=yes, delete deployments=no

Standalone kubeconfigs generated (mode 600, NOT in git):
  Admin : /tmp/kuboard-gke.kubeconfig
  Viewer: /tmp/kuboard-gke-viewer.kubeconfig
APISERVER: https://34.122.254.195:443
```

- 切记：**安全规范**！终端打印出来的 `kuboard-admin-token` JWT **只复制到你自己的浏览器里**，严禁截图发群、贴进公开笔记或 `git add` 进仓库！

![每次开始学习与下课关停 2 分钟肌肉记忆检查卡片](../docs/images/11o_daily_class_begin_end_step.png)

**看图导览与操作要点**：
- 把上半排蓝卡当成开课清单：每次 `start k8s-mgr` 后先重查最新临时 `$MGR_IP` 再打通 8 核心端口 SSH 隧道（`-WithOptionalPorts` 可达 20 端口）；若重建了集群，务必重跑 `gen_kuboard_kubeconfig.sh` 刷新 `:443` 地址与 Token。
- 把下半排黄/绿卡当成下课底线：先按间隔选定 Mode A（`pause_lab.sh --detach-lb`）或 Mode B（`down_gke.sh` + `stop k8s-mgr`），再花 60 秒核验残留归零。
- 养成口诀肌肉记忆：「先查 IP 再开隧道，重建集群必刷 Token；先卸 LB/PVC 再关机，扫完全零才合盖」。

---

## 四、下课 4 步零残留关停 SOP（约 4 分钟，彻底归零 `$0/h`！）

### 4.1 为什么要严格按「4 层逆序」销毁？

如果直接运行 `gcloud container clusters delete` 删集群，控制器往往来不及向 GCP Compute Engine API 逐个回收外部资源，从而留下 **“孤儿资源”持续扣钱**：
1. **先删 Argo CD `Application`（`kubeforge-go`）**：如果不断开 Argo CD 的 `selfHeal`，你删完 Gateway/Service 它会拼命给你重建回来！
2. **再删 `gateway, httproute, ingress, svc --all`**：释放云端 L7 Forwarding Rule（`$18/月`）、URL Map、Backend Service、Health Check 和 Zonal NEG。
3. **先删 `statefulset loki`，再删 `pvc --all`**：**必须先解绑 Pod！** 因为如果 `loki-0` 还挂载着 `storage-loki-0`，PVC 会因为 `kubernetes.io/pvc-protection` finalizer 永远卡在 `Terminating` 删不掉！
4. **`sleep 35` 等待 GCP 异步释放完成，最后才删 GKE 集群并停止 `k8s-mgr`！**

![零残留销毁严格逆序链：从 Argo CD / LB 到裸盘与 API 二次兜底](../docs/images/11l_cleanup_dependency_order_flow.png)

**看图导览与操作要点**：
- 上半行是集群内释放阶段（对齐 `scripts/down_gke.sh`）：必须先删 `argocd/kubeforge-go` 断开 `selfHeal`，再删 `kubeforge`、`ingress-nginx`、`istio-system` 下的 LB/Service 回收约 `$18/月` 的转发规则。
- 第 3 步先删 `sts/loki` 与 `cephcluster` 再删 `logging`/`ai-llm`/`harbor` PVC，解开 `kubernetes.io/pvc-protection` 锁，避免永久卡在 `Terminating`。
- 下半行完成 `sleep 35` 异步回收、卸载 `rook-osd-*` 裸盘、删集群并停 `k8s-mgr`，最后跑 `cleanup_gcp_api.py` 扫雷确保 11 类资源与孤儿盘终态全为 `[]`。

### 4.2 路径 A（日常推荐）：在 `k8s-mgr` 跑 `scripts/down_gke.sh`

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
sed -i 's/\r$//' ~/k8s-learn-gcp/scripts/down_gke.sh
bash ~/k8s-learn-gcp/scripts/down_gke.sh
exit
```

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 停掉 k8s-mgr 虚拟机，彻底归零 CPU / 内存 / 公网 IP 费用！
gcloud compute instances stop k8s-mgr --zone=us-central1-a --project=k8s-learn-shy
```

**[`scripts/down_gke.sh`](../scripts/down_gke.sh) 核心顺序逐行核对（以下为骨架摘录；如需单独执行请先设置顶部 3 个变量，完整脚本含 `ingress-nginx`/`istio-system` LB 与 `ai-llm`/`harbor`/`rook-ceph` 裸盘及 PVC 清理）**：

```bash
PROJECT_ID="k8s-learn-shy"
ZONE="us-central1-a"
CLUSTER="k8s-learn-gke"

kubectl -n argocd delete application kubeforge-go --ignore-not-found || true
kubectl -n kubeforge delete gateway,httproute,ingress,svc --all --ignore-not-found || true
kubectl -n logging delete statefulset loki --ignore-not-found || true
kubectl -n logging delete pvc --all --ignore-not-found || true
sleep 35
gcloud container clusters delete "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT_ID}" --quiet
```

### 4.3 路径 B（强力扫雷兜底）：本机跑 `scripts/cleanup_gcp_api.py`

当你忘记在 `k8s-mgr` 提前跑 `down_gke.sh`，或者怀疑上一次销毁中途断网漏了某些 GCP 负载均衡/磁盘对象时，直接在本机用官方 REST API 做**全量 11 类孤儿资源扫雷 + 停机 + 终态盘点**：

> **前置说明**：[`scripts/cleanup_gcp_api.py`](../scripts/cleanup_gcp_api.py) 读取本机 `%APPDATA%\gcloud\application_default_credentials.json`（需先跑过 `gcloud auth application-default login`），**已支持 `--project <PROJECT_ID>` / `GCP_PROJECT` 环境变量**（未指定时自动回退至 `gcloud config get-value project`），并**自动读取 `HTTPS_PROXY` / `HTTP_PROXY` 或 `gcloud config` 代理配置**访问 Google APIs！

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 如本地需走代理访问 Google APIs，先显式设置 HTTPS_PROXY（按你本机代理端口调整）：
$env:HTTPS_PROXY = "http://127.0.0.1:7890"
python "<YOUR_REPO_DIR>\scripts\cleanup_gcp_api.py" --project k8s-learn-shy
```

**本次实验结束后的全量 API 实测输出**（逐字摘自 [`docs/cost-and-destroy.md`](../docs/cost-and-destroy.md)）：

```text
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

![零残留销毁终态盘点实测](../docs/images/11f_cleanup_zero_residue_terminal.png)

**逐行安心判读**：
- `CLUSTERS: []`：GKE 控制面与 2 台 Spot 节点全灭。
- `INSTANCES: [('k8s-mgr', 'TERMINATED')]`：唯一留存的管理机已关机。
- `DISKS: [('k8s-mgr', '30', 1)]`：在清理掉 **3 块 `rook-osd-1..3`（20GB/块）裸盘 + 3 块动态 `pvc-*` 云盘**后，唯一留存 `k8s-mgr` 30GB 系统盘且处于 `users=1` 正常绑定态（无未挂载孤儿 PVC 盘！）。
- `GLOBAL_FWD_RULES` / `REGIONAL_FWD_RULES` / `GLOBAL_ADDRS` / `REGIONAL_ADDRS`：**全部空列表 `[]`**！

### 4.4 `cleanup_gcp_api.py` 清扫的 11 类孤儿网络资源逐项解释

为什么脚本除了删 `forwardingRules` 外，还要按依赖逆序清扫下面整整 11 类 GCP 对象？因为在 GCP 网络模型里，**下游资源被上游引用时无法删除，必须按“入口 → 代理 → 路由 → 后端 → 健康检查 → NEG”剥洋葱**：

```mermaid
flowchart TD
    F1["① Global / Regional ForwardingRule<br/>(公网 VIP 入口 · 约 $18/月/条，最先删!)"] --> F2["② TargetHttpProxy / TargetHttpsProxy<br/>(终止 HTTP/HTTPS 并转交路由)"]
    F2 --> F3["③ Global UrlMap<br/>(Gateway/Ingress 域名与路径路由表)"]
    F3 --> F4["④ Global / Regional BackendService<br/>(汇总后端容量与健康检查引用)"]
    F4 --> F5["⑤ Global HealthCheck / Zonal NEG<br/>(/readyz 探测器与直连 Pod IP 端点组)"]
    F5 -. "全部解绑后即可释放" .-> F6["附带清理: 闲置 Static IP + 未挂载 pvc-* / rook-osd-* 孤儿盘"]
```

| 序号 | API 扫雷对象 | 大白话作用 | 残留后果 |
| --- | --- | --- | --- |
| 1–2 | `global` / `regional forwardingRules` | 公网 L7/L4 负载均衡入口（含公网 VIP） | **直接扣费！** 约 `$18/月`/条 |
| 3–4 | `global targetHttpProxies` / `targetHttpsProxies` | 终止 HTTP/HTTPS 并转交给 URL Map | 阻塞删除 URL Map 与 SSL 证书 |
| 5 | `global urlMaps` | Gateway/Ingress 的路径路由规则表 | 阻塞删除 Backend Service |
| 6–7 | `global` / `regional backendServices` | 汇总后端容量与健康检查策略 | 阻塞删除 Health Check 与 NEG |
| 8 | `global healthChecks` | `HealthCheckPolicy` 生成的 `/readyz` 探测器 | 配置脏残留，影响后续同名重建 |
| 9 | `zonal NEGs` | 直连 Pod IP 的 Network Endpoint Group | 残留旧子网引用，可能导致子网删不掉 |
| 10–11 | `regional` / `global addresses` | 保留的静态外网 IPv4 地址 | **直接扣费！** `$0.005/小时` |

> **附注**：脚本还专门加了防误删护栏——扫描磁盘时判断 `if name != VM and not users:`，确保**绝不会误删 `k8s-mgr` 的 30GB 系统盘**，只清理已解绑的孤儿 `pvc-*` 数据盘！

---

## 五、6 条 GCP 隐性计费残留审计命令（GUI ↔ CLI 双对照）

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$P = "k8s-learn-shy"

# 1. GKE 集群：必须 0 项（控制台：Kubernetes Engine -> 集群）
gcloud container clusters list --project=$P

# 2. GCE 虚拟机：应仅有 k8s-mgr 且 STATUS=TERMINATED（控制台：Compute Engine -> 虚拟机实例）
gcloud compute instances list --project=$P

# 3. L7/L4 转发规则：必须 0 项！孤儿规则约 $18/月/条（控制台：网络服务 -> 负载均衡）
gcloud compute forwarding-rules list --project=$P

# 4. 静态公网 IPv4 地址：必须 0 项！约 $0.005/小时（控制台：VPC 网络 -> IP 地址）
gcloud compute addresses list --project=$P

# 5. 所有持久磁盘：应仅有 k8s-mgr 30GB 一块盘且 users 有值（控制台：Compute Engine -> 磁盘）
gcloud compute disks list --project=$P

# 6. 磁盘快照：防止自动快照策略悄悄吃钱（控制台：Compute Engine -> 快照）
gcloud compute snapshots list --project=$P
```

### 5.1 预期健康输出样本逐列判读

```text
# 命令 1 / 3 / 4 / 6 预期输出：
Listed 0 items.

# 命令 2 预期输出（k8s-mgr 停机态）：
NAME     ZONE           MACHINE_TYPE  PREEMPTIBLE  INTERNAL_IP  EXTERNAL_IP  STATUS
k8s-mgr  us-central1-a  e2-medium                  10.10.0.2                 TERMINATED

# 命令 5 预期输出（仅留 k8s-mgr 系统盘，无 pvc-* 孤儿盘）：
NAME     LOCATION       LOCATION_SCOPE  SIZE_GB  TYPE         STATUS
k8s-mgr  us-central1-a  zone            30       pd-standard  READY
```

- **看懂这 3 列就放心了**：① `EXTERNAL_IP` 为空 + `STATUS=TERMINATED`（无 IP 与计算费）；② `disks list` 里**绝对不能出现 `pvc-...` 行**；③ 其余 4 条命令必须是 **`Listed 0 items.`**！

![【云端实拍标注】GCP 控制台销毁后磁盘验真（仅余 k8s-mgr 30GB 系统盘）](../docs/images/11g_real_disks_only_mgr.png)

- **实拍核验（`Compute Engine → 存储 → 磁盘`）**：此前创建的 **3 块 `rook-osd-1..3`（20GB）与 3 块动态 `pvc-*` 磁盘均已彻底清空**，整表仅剩唯一行 **`k8s-mgr`**（`标准永久磁盘`、`30 GB`、`us-central1-a`、使用者 `k8s-mgr`、快照时间表 `无`）。
- **点击复核重点**：同时切到左侧「快照」确认无残留快照计费；确保 `k8s-mgr` 处于 `TERMINATED` 关停态，只留极低成本工具盘折旧。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，重点拆解 `cleanup_gcp_api.py` 的 `name != 'k8s-mgr' and not users` 白名单护栏字段。

![字段与结构拆解图 — Compute Engine 磁盘列表页排查未挂载孤儿 PVC / OSD 云盘](../docs/images/11g_gcp_disks_orphan_check_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- 进入磁盘页先核对顶部或 URL 的 `project=k8s-learn-shy`，避免误看空项目；左侧顺手复核「快照」页为空。
- 重点盯紧表格「使用者 (`users`)」列：正常关停后应**仅留 `k8s-mgr` 30GB 系统盘且 `users=1`**；凡出现 `pvc-*` 或 `rook-osd-*` 且未挂载，立即删除防按月扣费。
- 若使用 `cleanup_gcp_api.py` 扫雷，脚本内置 `name != 'k8s-mgr' and not users` 白名单护栏，只清孤儿盘绝不误删管理机工具盘。

![【云端实拍标注】GCP 控制台销毁后负载均衡验真（0 个残余 LB，$0/h）](../docs/images/11h_real_lb_zero.png)

- **实拍核验（`网络服务 → 负载均衡`）**：销毁完成后页面进入纯净空态（仅剩「创建负载均衡器」引导按钮），证明 **0 个残余 LB 与 0 条孤儿转发规则（`$0/h`）**。
- **点击复核重点**：同时切到「前端」与「后端」选项卡复核全空，再回终端跑 `gcloud compute forwarding-rules list` 双重确认 `Listed 0 items.`。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，列出 4 层引用依赖逆序排查字段清单。

![字段与结构拆解图 — 网络服务负载均衡器页核验 0 条 Forwarding Rules 防 $18/月漏扣](../docs/images/11h_gcp_lb_forwarding_rules_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 确认顶部 KPI 显示 `Global` 与 `Regional` Forwarding Rules 双双归零（`0 条`）：每遗留 1 条孤儿 L7 规则即使删光集群也会按约 `$18/月` 持续扣费。
- 表格按 GCP 引用依赖逆序核查 4 个层级（转发规则 → 协议代理 → URL Map / 后端服务 → 健康检查 / Zonal NEG），遇上游引用卡住时直接跑 `cleanup_gcp_api.py` 剥洋葱清理。
- 网页复核后用 `gcloud compute forwarding-rules list --project=k8s-learn-shy` 做 CLI 双验真，看到 `Listed 0 items.` 才算彻底停表。

### 5.2 日常启停与销毁 GUI ↔ CLI 双视角对照表

| 生命周期动作 | GCP 网页控制台点击路径（GUI） | 等价命令（CLI） |
| --- | --- | --- |
| 开机唤醒管理机 | Compute Engine → `虚拟机实例` → `k8s-mgr` 右侧 `⋮` → `启动` | `gcloud compute instances start k8s-mgr --zone=us-central1-a --project=k8s-learn-shy` |
| 查最新临时公网 IP | `虚拟机实例` → 看 `外部 IP` 列 | `gcloud compute instances describe k8s-mgr --zone=us-central1-a --format="get(networkInterfaces[0].accessConfigs[0].natIP)"` |
| 重建 GKE 集群 | Kubernetes Engine → `+ 创建`（易漏参数！） | `bash ~/k8s-learn-gcp/scripts/up_gke.sh --mode=standard` |
| 检查 LB 是否清零 | 网络服务 → `负载均衡`（核查 `0` 条） | `gcloud compute forwarding-rules list --project=k8s-learn-shy` |
| 检查孤儿 PVC 盘 | Compute Engine → `存储 → 磁盘` | `gcloud compute disks list --project=k8s-learn-shy` |
| 检查本月实际花费 | 结算 → `报告 / 概览`（核对净额 `$0.00`） | 结合预算护栏 `k8s-learn-budget-guard`（`HKD 200`）邮件提醒 |
| 关停管理机归零 | `虚拟机实例` → `k8s-mgr` 右侧 `⋮` → `停止` | `gcloud compute instances stop k8s-mgr --zone=us-central1-a --project=k8s-learn-shy` |

![【云端实拍标注】GCP 控制台销毁后公网 IP 验真（0 外部 IPv4，仅余已停机 k8s-mgr 内网 IP）](../docs/images/11i_real_ext_ip_zero.png)

- **实拍核验（`VPC 网络 → IP 地址`）**：全表仅余 1 条 **`10.10.0.2`**（`内部`、`临时`、`IPv4`，使用者为已关机 `k8s-mgr`），**外部静态与临时公网 IPv4 严格归 `0`**。
- **点击复核重点**：切到「外部 IP 地址」标签复核空态；`k8s-mgr` 停机时临时公网 IP 自动释放，下次开机记得重查新 IP。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，标出重点筛选 `RESERVED` 静态外部地址的判断要点。

![字段与结构拆解图 — VPC 外部 IP 地址页确认无闲置 RESERVED 静态公网 IPv4](../docs/images/11i_gcp_ip_addresses_zero_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- 在「VPC 网络 → IP 地址」重点筛选类型为静态且状态为 `RESERVED` 的外部 IPv4：Global 与 Regional 必须全部为 `0 个`（闲置约 `$0.005/小时`）。
- 理解 `k8s-mgr` 临时 IP 的自动回收机制：停机后自动释放归 `$0/h`，但下次开机会分配新 IP，因此开课第 1 步务必重新执行 `describe` 查询。
- 若发现曾手工保留的静态地址不再绑定资源，勾选后点击「释放静态地址」或运行 `gcloud compute addresses delete` 立即归零。

![【云端实拍标注】GCP 控制台结算报告验真（HK$0.00 实付归零，含 -HK$13.81 赠金抵扣）](../docs/images/11j_real_billing_reports_zero.png)

- **实拍核验（`结算 → 报告`，账单号已脱敏为 `<BILLING_ACCT>`）**：统计周期 `2026/12/1 – 2026/12/23` 实付净额 **`HK$0.00`**（`包含 -HK$13.81 的节省金额`），全月预测 **`HK$0.00`**（`-HK$5.19` 节省），零超额支出。
- **点击复核重点**：销毁次日再打开报告确认无新增 Compute / LB 小时柱条，同时左侧核查「预算和上限」护栏持续启用。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，说明赠金勾选、预算阈值与按 SKU 复盘步骤。

![字段与结构拆解图 — 结算账单明细页：销毁后次日确认 $0.00 净支出与活跃 SKU 归零](../docs/images/11j_billing_zero_verify_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 账单统计存在 2–24 小时延迟，务必在**销毁次日**切到「结算 → 报告」并勾选「赠金」，核验本月总费用 `$5.21` 经赠金全额抵扣后实付净额为 **`$0.00`**。
- 左侧点「预算与提醒」确认 `k8s-learn-budget-guard = HKD 200 / 月` 护栏启用中，按 SKU 分组核查销毁次日柱形回落贴地、无 Compute / LB 新增小时费用。
- `k8s-mgr` 30GB 工具盘折旧（约 `$1.20/月`）与 `0.5 GiB` 免费额度内的 Artifact Registry 镜像均在赠金/免费额覆盖内，无需焦虑。

### 5.3 查出异常残留怎么办 & 新手启停急救箱

| 症状 / 卡点 | 真正原因 | 一招解决（复制即用） |
| --- | --- | --- |
| 发现孤儿 Forwarding Rule | `down_gke.sh` 中断或控制器异步延迟 | `gcloud compute forwarding-rules delete <NAME> --global --project=k8s-learn-shy --quiet`（区域级换 `--region=us-central1`） |
| 发现闲置静态 IP | 曾手工保留静态外网 IPv4 | `gcloud compute addresses delete <NAME> --region=us-central1 --project=k8s-learn-shy --quiet` |
| 发现 `pvc-*` 孤儿云盘 | 删集群前没先删 `sts loki` 与 `pvc` | 确认无需历史日志后：`gcloud compute disks delete <DISK_NAME> --zone=us-central1-a --project=k8s-learn-shy --quiet` |
| `kubectl delete pvc` 一直卡 `Terminating` | 仍有 Pod 挂载该 PVC（`pvc-protection` 锁） | 先 `kubectl -n logging delete statefulset loki`（等 Pod 消失），PVC 会秒删！ |
| `ssh -L` 报 `Connection timed out` | 重启 `k8s-mgr` 后临时公网 IP 变了 | 重新执行第 3 节 `$MGR_IP = gcloud compute instances describe ...` |
| `ssh -L` 报 `bind: Address already in use` | 上次隧道窗口没关，占着 `10088/13000` 等端口 | 关掉旧 PowerShell 窗口，或查占用进程 `netstat -ano \| findstr :10088` |
| 重建 GKE 后 Kuboard 里集群卡片变红 | 新集群 API Server IP、CA、Token 全换新了 | 在管理机重跑 `bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh`，粘贴新 `:443` 地址与 Token |
| `gcloud` 报错 `Reauthentication failed` | 登录凭据 TTL 过期 | 本机 PowerShell 执行 `gcloud auth login` + `gcloud auth application-default login` |
| `cleanup_gcp_api.py` 连不上 Google API | 本机代理端口不是默认 `7890` | 先检查本地代理端口并修改脚本内 `ProxyHandler` 字典 |
| `terraform apply` 报 `409 alreadyExists` | 与脚本建好的 `k8s-learn-vpc` 等重名 | 换沙箱变量前缀，或先用 `terraform import` 把现有资源纳管进 `tfstate` |
| **整个求职季结束，彻底退役全部资源** | 不再保留管理机工具与镜像仓库 | `gcloud compute instances delete k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --quiet; gcloud artifacts repositories delete kube-forge --location=us-central1 --project=k8s-learn-shy --quiet` |

> **Artifact Registry 免费额度提醒**：GCP 每个结算账号每月前 **`0.5 GiB`** 存储免费。本项目的精简 Alpine `kubeforge-nginx` 与 `kubeforge-go` 镜像合计远低于 `0.5 GiB`，只要定期清理废弃旧 Tag，长期保留成本为 **`$0.00`**！

---

## 六、Terraform IaC 基础设施即代码逐行导读（[`infra/terraform/main.tf`](../infra/terraform/main.tf)）

### 6.1 大白话类比：点控制台/跑脚本是“口头指挥施工”，Terraform 是“签字归档的建筑蓝图”

你用 `gcloud` 脚本连续执行两次 `create` 往往会报“资源已存在”，但 **Terraform 是声明式 + 幂等的**：你只管在 `.tf` 文件里写清“我最终要 1 个 VPC、1 个子网、1 个 GKE 集群”，它会自动对比云端真实状态（`terraform.tfstate`）和你的蓝图，算出 **只改差异部分（Diff Plan）**。

```mermaid
flowchart LR
    INIT["1. terraform init<br/>下载 hashicorp/google 插件"] --> VAL["2. terraform validate<br/>本地语法与引用校验"]
    VAL --> PLAN["3. terraform plan<br/>只读预演 diff (零改动!)"]
    PLAN --> APPLY["4. terraform apply<br/>经人工确认后按依赖建资源"]
    APPLY --> DESTROY["5. terraform destroy<br/>按逆序一键销毁全部托管资源"]
```

![Terraform IaC 声明式基础设施工作流与依赖图](../docs/images/11e_terraform_iac_state_flow.png)

### 6.2 `infra/terraform/main.tf` 全量 93 行逐段精讲

```hcl
terraform {
  required_version = ">= 1.6.0"                # 锁定最低 CLI 版本，防团队语法不一致
  required_providers {
    google = {
      source  = "hashicorp/google"             # 官方 GCP Provider 插件源
      version = "~> 6.0"                       # 只允许 6.x 小版本升级，锁住破坏性主版本变更
    }
  }
}

variable "project_id" {
  type    = string
  default = "k8s-learn-shy"                    # 练习时可用 -var="project_id=xxx" 覆盖
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "zone" {
  type    = string
  default = "us-central1-a"
}

provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

# ① 自定义 VPC（拒绝 default 自动子网污染）
resource "google_compute_network" "vpc" {
  name                    = "k8s-learn-vpc"
  auto_create_subnetworks = false              # 【关键】禁用自动模式，手动精确规划 CIDR
}

# ② 子网 + Private Google Access + 两组次要网段（隐式依赖 vpc.id！）
resource "google_compute_subnetwork" "subnet" {
  name                     = "k8s-learn-subnet"
  ip_cidr_range            = "10.10.0.0/20"    # 节点主网段：4,092 可用 IP
  region                   = var.region
  network                  = google_compute_network.vpc.id
  private_ip_google_access = true              # 节点无公网 IP 也能内网拉 Artifact Registry 镜像

  secondary_ip_range {
    range_name    = "gke-pods"
    ip_cidr_range = "10.20.0.0/16"             # Pod 别名 IP 池（支撑约 256 个节点）
  }
  secondary_ip_range {
    range_name    = "gke-services"
    ip_cidr_range = "10.30.0.0/20"             # Service ClusterIP 池（4,096 个服务）
  }
}

# ③ OCI 容器镜像仓库
resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "kube-forge"
  format        = "DOCKER"
  description   = "KubeForge OCI container registry"
}

# ④ GKE 控制面（删除自带默认池，改由下方独立 Spot 池托管）
resource "google_container_cluster" "gke" {
  name                     = "k8s-learn-gke"
  location                 = var.zone          # 填 zone = Zonal 单可用区（享免费控制面！）
  network                  = google_compute_network.vpc.id
  subnetwork               = google_compute_subnetwork.subnet.id
  remove_default_node_pool = true              # 官方最佳实践：解耦控制面与节点池生命周期
  initial_node_count       = 1                 # 建集群时临时起 1 个再自动删掉
  deletion_protection      = false             # 【注意】实验环境关闭防误删锁，方便 destroy；生产务必 true！

  ip_allocation_policy {
    cluster_secondary_range_name  = "gke-pods"
    services_secondary_range_name = "gke-services"
  }

  gateway_api_config {
    channel = "CHANNEL_STANDARD"               # 原生开启 Gateway API 标准通道 CRD
  }
}

# ⑤ 独立抢占式 Spot 节点池（成本直降 60%~91%）
resource "google_container_node_pool" "spot_nodes" {
  name       = "spot-pool"
  location   = var.zone
  cluster    = google_container_cluster.gke.name
  node_count = 2

  node_config {
    spot         = true
    machine_type = "e2-standard-2"
    disk_size_gb = 30
    disk_type    = "pd-standard"
    oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    # 生产建议配合独立最小权限 service_account 字段，而非继续沿用 Compute 默认 SA
  }
}
```

### 6.3 标准四步命令与防踩坑提示

**执行环境**：`[管理机 k8s-mgr 终端 B]`（装好 `terraform` CLI 后操作）

```bash
cd ~/k8s-learn-gcp/infra/terraform
terraform init
terraform validate
terraform plan
# 仅在新建空环境（或先执行 terraform import 纳管已有 k8s-learn-vpc）后才运行 apply！
# terraform apply
# terraform destroy
```

![Terraform 声明式基础设施四步 SOP：init → import/plan → apply → destroy](../docs/images/11k_terraform_plan_apply_step.png)

**看图导览与操作要点**：
- 严格按 1→2→3→4 顺序操作：先 `init && validate` 做零云端改动校验，再对存量 `k8s-learn-vpc` 先 `import` 或换变量前缀后执行只读 `plan` 预演 diff。
- 第 3 步 `apply` 会按 `vpc → subnet → repo → gke → spot_nodes` 隐式依赖图自动建资源，控制面与独立 Spot 节点池生命周期彻底解耦。
- 第 4 步 `destroy` 仅限实验回收（`deletion_protection=false`），生产环境务必开启防误删锁并逐行审查计划输出。

> **防重名冲突警告**：当前项目已经存在脚本建好的 `k8s-learn-vpc` / `kube-forge`。直接 `terraform apply` 会报 `409 alreadyExists`！**正确做法**：要么改用新变量/前缀在沙箱测试，要么先用 `terraform import google_compute_network.vpc projects/k8s-learn-shy/global/networks/k8s-learn-vpc` 把存量资源纳管进 State！
>
> **面试必问 — `terraform.tfstate` 能不能进公开 Git？**
> **绝对不能！** `tfstate` 是蓝图与云端真实 ID 的账本，**可能含明文密码/密钥/Token**，且多人本地并行 `apply` 会互相覆盖踩坏状态。团队协作必须把 `tfstate` 放到**远程加密 Backend**（如 GCP Cloud Storage Bucket 开启 Versioning + Object Lock 状态锁）。

![本地 terraform.tfstate 风险 vs GCS 远程加密状态桶 + State Lock 生产规范对比](../docs/images/11n_tfstate_security_matrix.png)

**看图导览与操作要点**：
- 左侧红卡列清本地 `terraform.tfstate` 三大硬伤：可能含明文密钥/Token、无并发状态锁易互相覆盖、仅存单机盘易失忆变孤儿，务必写入 `.gitignore`。
- 右侧绿卡展示企业生产标准 `backend "gcs"`：桶级加密（可选 Cloud KMS CMEK）+ IAM 最小权限 + 原生 State Lock 并发锁 + Versioning 历史快照回滚。
- 面试被问到 CI/CD 如何安全跑 Terraform 时，直接点出「Git 只存 `.tf` 蓝图，CI 通过 Workload Identity 免私钥读写远程加密状态桶」。

---

## 七、可直接写进简历的 V1 / V2 / V3 项目表述模板

> **原则**：不写“企业级百万并发”等虚词！下面每一句话都能在本仓库 `evidence/`、`docs/`、`tutorials/` 中拿出硬证据！

### 版本 A：V1 可投递精简版（3 条 Bullet · 适合单页校招/实习简历）

- **项目名称**：基于 GKE 的 KubeForge 云原生持续交付与可观测平台（个人独立设计实现）
- **交付与安全**：使用 Docker 多阶段构建与非 root 加固构建 Nginx/Go OCI 镜像，接入 Trivy 漏洞扫描与 GCP Artifact Registry（OCI Labels + `sha256` Digest 追踪版本）；编写 Jenkins 流水线实现构建、推送、GKE 滚动更新与超时自动回滚。
- **可观测与排障**：部署 `kube-prometheus-stack`（4 条自定义 `PrometheusRule` + Alertmanager `inhibit_rules` 抑制）与 Loki（5Gi `standard-rwo` 动态 PVC）+ Alloy 低基数日志管道，实现 RED 指标到 `request_id` JSON 日志闭环；完成 `ImagePullBackOff`（区分 `NotFound` 与节点 SA `403`）、`OOMKilled (137)`（含 Grafana `256Mi→512Mi` 重启 ×4 修复）、空 `EndpointSlice` 复盘。
- **云网络与成本治理**：基于自定义 VPC（三段 CIDR 隔离）、最小暴露防火墙、`HKD 200` 预算护栏与自动化启停脚本完成 GKE 1.36 Spot 集群全生命周期治理及零孤儿资源销毁（Forwarding Rule / Static IP / 额外盘全为 `0`）。

### 版本 B：V2 + V3 进阶完整版（含三层微服务 / GitOps / Gateway API / Kuboard）

- **三层微服务与零信任**：将单服务重构为 **Nginx 反代 → Go API → Redis（Secret 鉴权 + NetworkPolicy 微隔离）**；拆离 `/healthz` 与依赖检查 `/readyz` 配合 GKE `HealthCheckPolicy` 实现下游故障摘流而不重启风暴；落地 `automountServiceAccountToken: false` 与最小权限 RBAC。
- **V1 → V2 GitOps 演进**：使用 Helm 封装全套清单，引入 Argo CD（使用 `--server-side --force-conflicts` 解决 K8s 1.36 CRD 注解超 262KB 限制），剥离 Jenkins 集群部署凭据，验证漂移检测（`OutOfSync → selfHeal`）与 `git revert` 声明式回滚。
- **V3 入口与可视化运维**：基于 `gke-l7-global-external-managed` Gateway API 实现 `X-Canary` 请求头灰度与 `90%/10%` 权重金丝雀分流；在集群外管理机部署 Kuboard v3（`127.0.0.1:10088` 隧道访问规避 Chrome `10080` 拦截），通过 `kuboard-admin` / 只读 `kuboard-viewer` 静态 SA Token（显式 `:443` 规避 `X509KeyPair` 报错）实现带外可视化运维。

---

## 八、20 道高频云原生 / SRE 面试真题满分答法（全锚定真实实验！）

1. **为什么先做 Jenkins 直连，再演进到 Argo CD GitOps？**
   答：三个真实工程痛点驱动——① Jenkins 持有集群部署凭据，攻击面太大；② 线上手工 `kubectl edit/scale` 造成不可见配置漂移；③ 回滚要翻历史构建号重跑。演进后 Jenkins 只做 CI 并改 Git `values.yaml`，集群凭据彻底剥离，Argo CD 负责收敛自愈，`git revert` 即可声明式回滚。
2. **如果 Deploy 同时开了 HPA 和 Argo CD `selfHeal: true`，副本数会打架吗？**
   答：**会！** HPA 把副本从 `2` 扩到 `4` 后，若 Git `values.yaml` 里仍硬编码 `replicas: 2`，Argo CD 会发现 `OutOfSync` 又缩回 `2` 造成震荡！**解法**：① 启用 HPA 时在 Argo CD `Application` 里配 `ignoreDifferences` 忽略 `/spec/replicas`；② 或直接从 Helm 模板的 `Deployment` 中去掉 `replicas` 字段（仅在 `!autoscaling.enabled` 时渲染）。
3. **接入 Kuboard v3 到 GKE 时遇到哪些坑？权限怎么做到最小化？**
   答：连踩 3 个坑——① Chrome 对 `10080` 报 `ERR_UNSAFE_PORT`，改绑 `127.0.0.1:10088` 走 SSH 隧道；② GKE 默认 `kubeconfig` 用 `gke-gcloud-auth-plugin` 容器内没有，改为 K8s 1.24+ 显式建 `ServiceAccount` + `Token Secret`；③ `KubeConfig` 选项卡硬编码要求 X509 客户端证书，报 `X509KeyPair` 失败，必须切到 **`Token` 选项卡**且在 GKE API Server 地址末尾显式补 **`:443`**。同时建 `kuboard-admin`（`cluster-admin`）和 `kuboard-viewer`（`view` 只读）两套身份防误删。
4. **GCP IAM 的 `serviceAccountUser` 和 `artifactregistry.reader` 有什么区别？为什么拉镜像报 `403`？**
   答：`iam.serviceAccountUser` 管“**谁能把某个服务账号挂到 VM/GKE 节点上启动它**”（如管理机或 CI 身份以某 SA 运行 GCE）；而 `artifactregistry.reader` 管“**该节点运行后有没有权从 Artifact Registry 拉镜像**”。我们新建项目时 GKE 节点池默认挂的 Compute 默认 SA 缺 `roles/artifactregistry.reader`，导致拉真实存在的 `v1.0.0` 也报 `ImagePullBackOff`（Event 为 `403 Forbidden: failed to fetch oauth token`），补最小只读权即恢复。
5. **同是 `ImagePullBackOff`，怎么 10 秒区分是 Tag 写错、没权限还是网络超时？**
   答：直接 `kubectl describe pod` 看 Event 底层错误码：`rpc error: code = NotFound` = Tag/仓库路径错；`403 Forbidden` = SA 缺读权或私仓缺 `imagePullSecret`；`i/o timeout` = VPC 防火墙 / `Private Google Access` / NAT 异常。
6. **`OOMKilled (137)`、`CPU Throttling` 和 `Node Eviction` 三者怎么区分？**
   答：`OOMKilled`（退出码 `128+9=137`）是单容器超自身 `limits.memory` 被内核 `SIGKILL` 杀掉；`CPU Throttling` 超 `limits.cpu` 不重启，只通过 CFS 限频拉高 P95/P99 延迟；`Eviction` 是整机内存/磁盘耗尽，kubelet 按 `BestEffort → Burstable → Guaranteed` 顺序驱逐 Pod。我也在监控栈里真实踩过 Grafana `256Mi` 重启 ×4 的 OOM，调至 `512Mi` 后根治。
7. **`livenessProbe` 和 `readinessProbe` 为什么绝不能写成一样？**
   答：如果把 Redis `Ping()` 写进 `livenessProbe`，Redis 抖动 10 秒会导致所有 Go Pod 同时被杀重启（雪崩重启风暴）。把 Redis 检查只放进 `/readyz` 后，依赖断开时 Pod 保持 `Running` 且 `RESTARTS=0`，仅变 `0/1` 并从 `EndpointSlice` 自动摘流，恢复后秒级接回。
8. **GKE 上配 Ingress / Gateway 时，`READINESS GATES` 和 NEG 是干什么的？**
   答：VPC-Native 模式下 GKE 创建 **Container-Native NEG（Network Endpoint Group）**，让云端 L7 负载均衡直连 Pod IP，省掉 kube-proxy 二次转发。Pod 上的 `cloud.google.com/load-balancer-neg-ready` 就是 Readiness Gate——保证滚动更新时新 Pod **真正通过了云端 LB 的 `/readyz` 探测**，才允许杀掉老 Pod，避免发布瞬间 502！
9. **为什么选 `gke-l7-global-external-managed` 而不是 `regional` GatewayClass？**
   答：`regional` Envoy 网关强依赖额外创建 `REGIONAL_MANAGED_PROXY` 代理专用子网，否则会一直卡在 `PROGRAMMED: Unknown`（见 `evidence/14-v2-resources.txt`！）；`global` 开箱即用直接分配全局公网 VIP 并支持权重与 Header 金丝雀分流。
10. **Gateway API 相比传统 Ingress 有什么本质升级？**
    答：角色职责解耦为 `GatewayClass`（基础设施方）/ `Gateway`（运维平台方）/ `HTTPRoute`（业务研发方），且原生标准化支持 **`weight` 权重金丝雀分流（`90/10`）、`X-Canary` Header 匹配、跨命名空间路由**，告别了各家 Ingress Controller 五花八门的非标注解。
11. **业务 Pod 为什么要配 `automountServiceAccountToken: false`？**
    答：普通前端/API 容器并不需要调用 `kube-apiserver`。关闭默认挂载 JWT Token，可防止容器一旦被 RCE 入侵，攻击者利用容器内 Token 横向枚举集群甚至提权。
12. **`ClusterRole` 搭配 `RoleBinding` 有什么实际工程意义？**
    答：权限模板复用！集群只需维护 1 份通用的 `ClusterRole`（例如 `view` 或研发调试模板），再分别在不同业务命名空间用 `RoleBinding` 引用它——绑定后权限**严格只局限在该 Namespace 内**，避免重复复制 50 份几乎相同的 `Role`。
13. **HPA 自动扩缩容计算 CPU 百分比的分母是 `requests` 还是 `limits`？**
    答：永远是 **`requests`**！比如 `requests.cpu=25m, target=70%`，实耗超过 `17.5m` 就触发扩容；如果忘了写 `requests`，HPA 会显示 `<unknown>/70%` 根本无法计算！
14. **PDB（PodDisruptionBudget）能防止 Spot 节点突然被回收或机房断电吗？**
    答：**不能！** PDB 只拦截**自愿干扰**（Voluntary Disruption，如 `kubectl drain` 节点维护或控制面滚动升级），无法阻止硬件宕机、Spot 抢占或内核 OOM 等非自愿中断。
15. **Loki 为什么绝不能把 `request_id`、`user_id` 或 IP 做成 Label？**
    答：Loki 采用“低基数索引 + 压缩日志块”设计，每个不同的 Label 组合都会创建一条独立的日志流（Stream）。高基数字段会引发 **Stream 爆炸** 瞬间撑爆内存与索引。正确做法是只给 `namespace/app/version/level` 建 Label，`request_id` 在查询期用 LogQL `| json` 动态解析过滤。
16. **Grafana `HTTP 5xx Error Ratio` 告警里为什么要加 `clamp_min(..., 0.001)`？如果注入 `error_pct=80` 为什么图上只显示 `~38%`？**
    答：第一，深夜零流量时分母 `rate()` 为 `0`，加 `clamp_min(..., 0.001)` 防止除零产生 `NaN` 让告警失效。第二，面板按 `[2m]` 滚动窗口计算速率，同一窗口里还混有首页 `/`、健康探测与控制接口的 `200` 响应，因此瞬时 80% 故障在 2 分钟均值上表现为 `~38%` 尖峰。
17. **Alertmanager 的 `Inhibition`（抑制）和 `Silence`（静默）区别是什么？**
    答：**抑制**是自动化因果规则（例如 `KubeForgeServiceNoEndpoints` 触发时自动压制下游 `KubeForgeHighErrorRate`，防告警风暴）；**静默**是人工按时间窗临时屏蔽告警（如计划内发版维护 30 分钟，告警仍记录但不半夜打电话）。
18. **K8s 1.36 安装 Argo CD 报 `annotations: Too long (262144 bytes)` 和 Loki `3.6` 报 `read-only file system` 分别怎么解？**
    答：前者用 `kubectl apply --server-side --force-conflicts`，由 API Server `managedFields` 接管差异，不再往 `last-applied-configuration` 塞整份 CRD；后者给 Loki 开启 `persistence.enabled: true`（5Gi `standard-rwo` 动态云盘 PVC）并保留 `lokiCanary` 开启通过 Chart 校验。
19. **Kubernetes `Secret` 存在 `etcd` 里默认安全吗？怎么加固？**
    答：**不安全**，默认仅是 Base64 编码的明文！加固三板斧：① RBAC 严禁普通角色 `get/list secrets`；② 云上开启 **etcd KMS 信封加密**（如 GCP Cloud KMS）；③ 接入外部密钥管理（Secret Manager + External Secrets Operator）。
20. **用 GCP 学完 K8s 后怎么保证不收天价账单？**
    答：建前设 `HKD 200` 预算护栏；运行期选 Zonal 集群（免控制面费）+ Spot 节点 + Standard 网络层；销毁时严格按 **`Argo CD App → Gateway/Ingress/Svc → sts loki → pvc --all → sleep 35 → 删集群 → stop k8s-mgr`** 逆序清理，最后跑 6 条 `gcloud` 命令或 `cleanup_gcp_api.py` 确认 Forwarding Rule、静态 IP 与多余磁盘全为 `0`。

---

## 本章高频面试真题与深挖追问

### Q1. 为什么在 GCP 学完 K8s 后“只删集群不删网关/PVC”还会收到高额账单？
**标准答法**：因为公有云计费是解耦的——L7 `Forwarding Rule`（约 **`$18/月`/条**）、`pd-standard` 动态云盘 PVC（`~$0.04/GiB·月`）以及闲置静态公网 IPv4（`$0.005/h`）都独立于 GKE 计算节点存在。本项目销毁时严格按 **`Argo CD App → Gateway/Ingress/Svc → sts loki → pvc --all → sleep 35 → 删集群 → stop k8s-mgr`** 四层逆序执行，并用 `cleanup_gcp_api.py` 扫雷确认 11 类资源全空。

> **面试官连环追问**：为什么 `kubectl delete pvc` 时常永久卡在 `Terminating` 状态删不掉？
> 回答要点：因为 K8s 内置了 **`kubernetes.io/pvc-protection`** Finalizer 防止误删正在被挂载的数据卷。必须先删除或缩容挂载它的 `StatefulSet`（如 `statefulset/loki`），待 Pod 完全退出后 PVC 才会秒级释放。

### Q2. 隔夜 0 节点休眠（Mode A）与跨周彻底销毁（Mode B）怎么选择？
**标准答法**：Zonal 单可用区 GKE 享每月 `$74.40` 控制面免费额度。连续学习（1–3 天）选 **Mode A（`pause_lab.sh --detach-lb`）**：删收费 LB 规则、节点池缩至 `0` 台、停管理机，**100% 保留 `etcd` 中的 Namespace/CRD/Helm/RBAC 进度**，次日 `resume_lab.sh` 2 分钟满血续学且算力费 `$0/h`；超过 3 天不用选 **Mode B（`down_gke.sh`）** 彻底销毁，仅保留 `k8s-mgr` 30GB 工具盘（`~$1.20/月` 赠金全覆盖）。

> **面试官连环追问**：如果隔夜休眠忘了加 `--detach-lb`，第二天起来账单会多出什么？
> 回答要点：虽然 Worker 节点缩成了 0 台，但挂着公网 VIP 的 `Gateway` / `Ingress` / `LoadBalancer` 转发规则依然每小时按 `~$0.025/h` 扣费（满月约 `$18`）。所以长于 12 小时的休眠务必带上 `--detach-lb`。

### Q3. 项目为什么设计为 `4C/16G`（`standard`）和 `8C/32G`（`fullstack`）两档弹性规格？
**标准答法**：FinOps 按需分档！全部 7 层 24 个组件同时在线的真实工作集也仅 `~22–26 GiB`（用 `8C/32G` `fullstack` 档即可）；日常分节学习只开 Core + 1–2 个模块，用 `2×e2-standard-2` Spot（`4C/16G`，`~$0.04/h`）已绰绰有余，比 `8C/32G`（`~$0.08/h`）省下约 **50%** 算力预算。且统一使用 `UBUNTU_CONTAINERD` 镜像，切入 Rook-Ceph 章节免重建集群。

> **面试官连环追问**：如果以后学完第 00–22 册核心与进阶实战准备迎接校招面试，怎么快速准备一套体系化的面试复习清单？
> 回答要点：先掌握本册上方 **§八 的 20 道高频核心真题** 与 §九 的 5 分钟演示逐字稿，再结合每册末尾的「本章高频面试真题与深挖追问」以及总目录 [GCP云原生K8s完整实战图文教程.md](../GCP云原生K8s完整实战图文教程.md) 中汇总的 **Vol 23 云原生 SRE 高频面试真题宝典** 路线图与 **[站内七层架构交互沙盘](#pano-modal:all)** 查漏补缺。

### Q4. `terraform.tfstate` 是什么？为什么绝对不能把它提交进公开 Git 仓库？
**标准答法**：`terraform.tfstate` 是 Terraform 记录“蓝图代码 ↔ 云端真实资源 ID/属性”的唯一状态账本，靠它计算增量 Diff。第一，里面**可能明文存储数据库密码、Token、私钥或证书内容**，传 Git 即严重泄密；第二，多人本地并发 `apply` 会互相覆盖损坏状态。生产团队必须迁移至**远程加密 Backend（如开启 Versioning + 对象锁的 GCS Bucket）**。

> **面试官连环追问**：项目已经用 `gcloud` 脚本建好了 `k8s-learn-vpc`，此时直接运行 `terraform apply` 会怎样？怎么安全纳管？
> 回答要点：会报 **`409 alreadyExists`** 冲突。正确做法是先执行 **`terraform import`**（例如 `terraform import google_compute_network.vpc projects/k8s-learn-shy/global/networks/k8s-learn-vpc`）把存量资源拉进 `tfstate`，再用 `terraform plan` 验证无破坏性变更后再继续声明式演进。

### Q5. `infra/terraform/main.tf` 里为什么专门设置 `remove_default_node_pool = true`？
**标准答法**：Terraform 官方 GCP 最佳实践！如果不解耦，以后每次修改节点池机型、磁盘大小或从按量切到 Spot，可能会触发整座 GKE **控制面集群被重建**（灾难级中断）。删除自带默认池、独立声明 `google_container_node_pool.spot_nodes` 后，可实现控制面与工作节点池生命周期彻底隔离。

> **面试官连环追问**：为什么实验环境把 `deletion_protection` 设成了 `false`，而生产必须设 `true`？
> 回答要点：为方便下课一键 `terraform destroy` 归零账单，实验集群需关闭防误删保护；但生产环境必须保持 `true`，防止有人手滑改错 `zone` 参数导致 Terraform 在 `apply` 时直接销毁整个生产集群！

### Q6. `cleanup_gcp_api.py` 除了删 `forwardingRules` 外，为什么还要依次扫 `targetHttpProxies → urlMaps → backendServices → healthChecks → zonal NEGs`？
**标准答法**：因为 GCP 网络资源存在严格的**引用依赖树**——上游对象仍在引用下游对象时，API 会拒绝删除下游资源（`resourceInUseByAnotherResource`）。脚本必须像剥洋葱一样按“入口规则 → 代理 → 路由表 → 后端服务 → 健康检查 → NEG”严格逆序清理，同时对 `k8s-mgr` 系统盘加白名单护栏（`name != VM and not users`），确保零误删、零残留。

> **面试官连环追问**：如果每次删集群再重建 GKE，第二天打开 Kuboard 发现集群变红断连怎么办？
> 回答要点：新建集群的 API Server 公网 IP、CA 证书与 ServiceAccount Token 全都换新了。只需在管理机重跑 `bash scripts/gen_kuboard_kubeconfig.sh` 重新生成带 `:443` 端口的地址与新 Token，贴进 Kuboard 即可 30 秒复活。

---

## 九、5 分钟项目演示逐字稿（录屏 / 面试投屏直接照读！）

时间配比：`30s + 60s + 60s + 60s + 60s + 30s = 5 分钟`

- **[0:00 – 0:30] 一句话定位（30s）**：“这是我独立在 GCP GKE 1.36 上设计并验真的云原生持续交付与可观测平台 **KubeForge**。它不是简单装组件，而是用 **33 份真实 `evidence/` 证据文件**回答四个工程问题：代码如何安全构建并追踪版本、发布失败怎么回滚、故障怎么用指标+日志交叉定位、以及为什么从 Jenkins 直连演进到 Argo CD GitOps。”
- **[0:30 – 1:30] 架构与数据流（60s · 切到总目录 Mermaid 图）**：“底层是自定义 VPC 三段无重叠 CIDR（节点 `/20`、Pod `/16`、Service `/20`），管理机 `k8s-mgr` 零公网业务暴露只走 SSH `-L` 加密隧道（8 核心 + 12 可选端口），集群外跑 Jenkins 与 Kuboard v3（`:10088`）。集群内跑 Nginx → Go API → Redis（Secret 鉴权 + NetworkPolicy 微隔离）三层微服务，入口从 GCE Ingress 演进至 Gateway API `90/10` 金丝雀分流并配 `HealthCheckPolicy /readyz`。”
- **[1:30 – 2:30] 我具体做了什么（60s · 切 `docs/images/` 与 `evidence/`）**：“全套代码、Helm、RBAC、Terraform 与 33 份实测证据都在仓库里：多阶段非 root 镜像 + Trivy 门禁 + Digest 追踪；`automountServiceAccountToken: false` 与双身份 RBAC；`kube-prometheus-stack`（4 条告警 + 抑制）+ Loki 5Gi PVC + Alloy 低基数 JSON 日志；以及预算护栏和零孤儿资源自动销毁脚本。”
- **[2:30 – 3:30] 最深故障故事（60s · 切 `10b` / `10c` 截图）**：“除了主动演练的 `OOMKilled (137)`、空 `EndpointSlice` 和 `error_pct=80` 飙升至 ~38% 后秒级自愈，我印象最深的是四个真实踩坑：节点 SA 缺 `artifactregistry.reader` 致拉镜像 `403`、Loki `3.6` 只读文件系统需挂动态 PVC、K8s 1.36 装 Argo CD CRD 超 262KB 需 `--server-side`，以及 Grafana `256Mi` 频繁 OOM 重启 ×4 后扩至 `512Mi` 根治。”
- **[3:30 – 4:30] 一次主动技术取舍（60s · 展示 `Jenkinsfile.v1` vs `v2`）**：“V1 我先用 Jenkins 直连，发现 CI 持有集群凭据、手工改线上会漂移、回滚靠翻构建号三个隐患；V2 我引入 Helm + Argo CD 剥离 Jenkins 部署权，开启 `selfHeal` 防止手工漂移，`git revert` 一键声明式回滚。”
- **[4:30 – 5:00] 局限与下一步（30s）**：“目前是单可用区 Zonal + Spot 实验集群（非多活生产高可用），Redis 也是单副本 `emptyDir`。下一步我会补齐多副本存储并用 Go `client-go` 重构第 10 册的 `ops-doctor.sh` 巡检工具。谢谢面试官，欢迎追问！”

![【GitHub 实拍标注】KubeForge 开源仓库主页（main 分支、42 Tags 与分层工程目录）](../docs/images/11p_real_github_repo.png)

- **实拍核验**：仓库 `main` 分支（`47 Commits`、`7cc09c5`）归档 **`42 Tags`** 里程碑基线，根目录分层清晰：`app-go`、`app-v1-nginx`、`argocd`、`deploy`、`docs`、`evidence`、`infra/terraform`、`jenkins`、`labs`、`logging`、`monitoring`、`operator`、`scripts`。
- **面试投屏要点**：共享屏幕时可直接从该主页一键点进 `evidence/`、`docs/postmortems/` 与 `jenkins/`，用公开提交历史与 Tag 佐证每个阶段演进。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，规划好 5 分钟演示各时间段的标签页切换节奏。

![字段与结构拆解图 — 面试共享屏幕 5 分钟演示路线：架构图 + 实证目录切换节奏](../docs/images/11p_interview_demo_5min_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 面试前提前关掉消息弹窗并排好 5 个标签页（总目录架构图 → `docs/images/` → `evidence/` → 故障截图 `10b/10c` → `Jenkinsfile.v1/v2`），每段只切 1 个页不慌乱。
- 前两分钟靠架构图和 `33 份` `evidence/` 讲清工程定位与硬核实现；第 `2:30` 主动亮出 4 个真实踩坑（SA `403`、Loki 只读 FS、CRD `262KB`、Grafana `256Mi→512Mi` OOM）最易赢得面试官共鸣。
- 收尾 `1:30` 重点讲透 `V1→V2` 凭据剥离取舍与 Zonal+Spot 实验边界，并准时留出追问时间，避免堆砌未经实证的虚词。

---

## 十、本册收口自检清单

- [ ] 下次开课能不看笔记，5 分钟内完成 `start k8s-mgr` → `tunnel_helper.ps1`（8 核心端口，可选 20） → `up_gke.sh --mode=standard` → Jenkins / Kuboard `:10088` + `start_port_forwards.sh` + `gen_kuboard_kubeconfig.sh` 刷新 Token。
- [ ] 下课能严格按 `Argo CD App → Gateway/Ingress/Svc → sts loki → pvc --all → sleep 35 → 删集群 → stop k8s-mgr` 销毁并跑完 6 条 `gcloud` 残留审计。
- [ ] 能脱稿讲清 `infra/terraform/main.tf` 的 5 大资源依赖关系以及为什么 `tfstate` 绝不能进公开 Git。
- [ ] 已挑出 3 条简历 bullet（含 V1/V2 证据路径），并能脱稿回答全部 20 道高频追问中的核心追问！
- [ ] 下一步打开 **第 12 册**，用 Kuboard v3 把前面第 05–10 册的每个对象亲眼在中文界面里过一遍！

---

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学（Mode A）**：`bash scripts/pause_lab.sh --detach-lb`（保留 `etcd` 全部集群进度、算力归 `$0/h`，次日 `resume_lab.sh --chapter 12` 2 分钟恢复；注意仍有静态盘费约 `HK$0.31/天` / 30GB）。
> - **跨周超过 3 天不用（Mode B）**：`bash scripts/down_gke.sh` + 先只读巡检 `python scripts/cleanup_gcp_api.py --project=<PROJECT_ID>`（默认零写入），确认清单后显式执行 `python scripts/cleanup_gcp_api.py --apply --project=<PROJECT_ID> --yes`，核验全部实验资源归零！

---

> **导航**：← 上一册：[第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 12 册：Kuboard v3 可视化面板部署、GKE 接入与图形化运维实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) →
>
> **KubeForge 全链路位置**：**第 11 站（成本闭环与面试收口）** · 上一站：[10 混沌演练](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) → 本站产出：日常启停 SOP、`$0` 零残留验真、Terraform 与 20 道面试真题 → 下一站：[12 Kuboard 可视化运维](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)
