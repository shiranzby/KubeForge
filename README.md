# KubeForge — Production-Grade Cloud-Native Kubernetes, SRE & AIOps Platform

<p align="center">
  <img src="./docs/images/00_master_architecture_panorama.png" alt="KubeForge 7-Layer Cloud-Native Architecture Panorama" width="100%" />
</p>

<p align="center">
  <img src="./docs/portal-preview.png" alt="KubeForge 在线互动课程与七层全景沙盘门户预览" width="100%" />
</p>

<p align="center">
  <a href="https://sre.shydev.cc.cd"><strong>在线互动课程与架构沙盘 (sre.shydev.cc.cd)</strong></a> ·
  <a href="./tutorials/00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md">总架构蓝图</a> ·
  <a href="./tutorials/23-云原生与SRE企业级项目面试通关宝典_简历包装_架构深挖与百题实战.md">面试通关宝典</a> ·
  <a href="./docs/architecture.md">弹性规格说明</a> ·
  <a href="./docs/artifacts-and-manifests.md">清单与制品总索引</a> ·
  <a href="./docs/kubeadm-to-cloud-migration.md">kubeadm 上云迁移指南</a> ·
  <a href="./LICENSE">MIT License</a>
</p>

**KubeForge** 是一套真正部署在 **Google Cloud GKE `1.36`** 上完成全链路实证的**七层企业级云原生与 SRE 全栈工程项目**，同时配套一套面向零基础初学者、本地 `kubeadm` 转公有云工程师以及求职进阶者的 **24 册体系化图文实战教程（22,529 行 · 519 张图解与脱敏红框实拍标注图 · 255 道去重结构化高频面试题库）**。

> **分层学习设计（必修极简 × 选修独立）**：
> - **P0 必修主线（14 册：`00–12`、`23`）**：每层固定唯一标准栈，新手线性通关零分叉。
> - **P1/P2 已实测同类与进阶选修（10 册：`13–22`）**：已完成 GKE `1.36` 真机验证与实拍，在门户目录与架构图支持一键按「必修 / 选修」筛选。
> - **规划中待实测选修扩展（`T11 / T19–T21 / T25–T32`）**：见 [docs/elective-roadmap-backlog.md](./docs/elective-roadmap-backlog.md)，不混入当前主线正文。

> **为什么做这个项目？**
> 网上不缺零散的 `kubectl` 命令碎片，缺的是把 **网络/存储底层 → 有状态中间件 → 自研 Go Operator → 双路线 CI/CD 与 GitOps → 流量灰度与服务网格 → 指标/双轨日志/双 APM → 大模型 AIOps 诊断 → 混沌故障复盘与 FinOps 弹性启停** 真正串成一个闭环、可运行、可观测、可压测、可写在简历上经得起连环追问的完整工程。

---

## 核心特性与工程指标

| 维度 | 工程落地 |
| --- | --- |
| **七层全栈架构** | L1 云底座与双层权限 → L2 CNI 网络与分布式存储 → L3 微服务/中间件/Operator → L4 网关与服务网格 → L5 CI/CD、制品仓与多集群治理 → L6 指标/双轨日志/双 APM → L7 LLM AIOps 诊断 |
| **24 个核心组件** | `GKE 1.36`、`VPC-Native`、`IAM + RBAC + Workload Identity`、`Flannel/Calico`、`Rook-Ceph`、`RabbitMQ 3-node`、`ZooKeeper + Kafka / KRaft`、`ServiceHealthCheck Go Operator`、`Harbor + Trivy`、`Artifact Registry`、`Kuboard v3`、`Rancher v2.13+/v2.16+`（GKE `1.36`）、`Jenkins LTS`、`Tekton + Kaniko`、`Argo CD`、`GCE Gateway API`、`NGINX Ingress Canary`、`Istio + Kiali`、`Prometheus + Alertmanager + Grafana`、`Alloy + Loki`、`ELFK`、`SkyWalking + Pinpoint`、`Ollama (qwen2.5:0.5b)`、`Open WebUI` |
| **真实 Go 微服务与自研 Operator** | `app-go/`（非 root `UID 10001`、`/healthz` `/readyz` `/api/architecture` `/api/items` `/api/ai/diagnose` `/debug/fault`、W3C `traceparent` + SkyWalking `sw8` 透传、单测全过）与 `operator/`（自定义 CRD `ServiceHealthCheck` + 15s 调谐控制器） |
| **科学三档弹性规格（实测精准匹配）** | 按真实工作集（全栈实测稳态 `17.4 / 26.45 GiB`，Profile 叠加预估上限 `24.2 GiB`）精细划分：**Minimal**（仅 `k8s-mgr`）· **Standard**（默认 `2 × e2-standard-2` **4C/16G** Spot `UBUNTU_CONTAINERD`，省 50% 算力）· **Full-Stack**（`2 × n2-standard-4` **8C/32G** Spot，避开 `E2_CPUS=8` 与 `k8s-mgr` 碰撞，24 组件同跑无浪费） |
| **隔夜休眠 & 零残留销毁** | 内置 `scripts/pause_lab.sh`（0 节点休眠保留 `etcd` 状态，算力 `$0/h`）、`scripts/resume_lab.sh --chapter NN`（次日 2 分钟唤醒）与 `scripts/down_gke.sh` + `scripts/cleanup_gcp_api.py`（跨周彻底归零） |
| **在线互动门户体验** | 支持 **Light / Dark / 独立纸质（Paper）三套阅读主题**、**页内 YAML 快览抽屉（Quick-View Drawer）**、**全站 `Ctrl+K` 毫秒级全文检索**（跨 24 册教程与面试题库）以及七层动态发光架构沙盘 |

---

## 三档弹性规格与启停工作流

```text
日常分节学习 (90% 章节) : bash scripts/up_gke.sh --mode=standard    # 2 x e2-standard-2 (4C / 16G, UBUNTU_CONTAINERD)
全栈 24 组件同时联调    : bash scripts/up_gke.sh --mode=fullstack   # 2 x n2-standard-4 (8C / 32G, UBUNTU_CONTAINERD)
下课隔夜休眠 (保留状态) : bash scripts/pause_lab.sh --detach-lb     # 节点池缩至 0 + 停 k8s-mgr，算力 $0/h
次日 2 分钟无缝唤醒     : bash scripts/resume_lab.sh --chapter 14   # 自动选档唤醒 + 输出 SSH 隧道
跨周彻底销毁 (先只读巡检) : python scripts/cleanup_gcp_api.py --project=<YOUR_PROJECT_ID>
确认执行清理 (防误删)     : bash scripts/down_gke.sh && python scripts/cleanup_gcp_api.py --apply --project=<YOUR_PROJECT_ID> --yes
```

本地 `kubeadm` 与公有云 `GKE` 迁移对照（详见 [docs/kubeadm-to-cloud-migration.md](./docs/kubeadm-to-cloud-migration.md)）：

<p align="center">
  <img src="./docs/images/00c_kubeadm_vs_gke_bridge.png" alt="本地 kubeadm 与公有云 GKE 迁移对照全景" width="100%" />
</p>

<p align="center">
  <img src="./docs/images/05d_hibernate_zero_node_flow.png" alt="隔夜 0 节点休眠与次日 2 分钟恢复闭环" width="100%" />
</p>

---

## 仓库目录结构

```text
KubeForge/
├── app-go/                 # Go 核心微服务 (v2.2.0: 观测/Trace/故障注入/LLM 诊断 API)
├── app-v1-nginx/           # Nginx 前端代理与灰度演示入口
├── operator/               # 自定义 Kubernetes Operator (ServiceHealthCheck CRD)
├── deploy/                 # Helm Chart (kube-forge)、Gateway API、RBAC、Kuboard 与 Argo CD Git 源
├── argocd/                 # Argo CD GitOps Application 清单
├── jenkins/                # Jenkins V1 -> V2 Declarative Pipeline
├── monitoring/             # kube-prometheus-stack values、告警规则与 Grafana RED 看板
├── logging/                # Loki + Alloy 低基数日志采集配置
├── labs/                   # 01-cni ~ 09-llm-aiops 企业级进阶模块化实验清单
├── infra/terraform/        # Terraform IaC 底座模板
├── scripts/                # up_gke / pause_lab / resume_lab / lab_profile / down_gke / cleanup / 渲染与校验脚本
├── evidence/               # 真实 GCP GKE 1.36 终端验证输出证据（已脱敏）
├── docs/                   # 架构/成本/基线文档、高清标注图与静态课程数据
├── tutorials/              # 24 册完整循序渐进实战图文教程 (00..23)
├── index.html              # 纯净雷达大屏门户（七层交互沙盘 + Light/Dark/纸质主题 + YAML 快览抽屉 + Ctrl+K 全文检索 + 面试题库）
```

---

## 24 册体系化实战目录

| 阶段 | 册号 | 核心主题 |
| --- | --- | --- |
| **总纲篇** | `00` | 七层企业级总架构、五大核心数据流、9 大 ADR、三档弹性规格与 `kubeadm ↔ GKE` 桥梁 |
| **云底座与权限篇** | `01–05` | 云账号与预算护栏、VPC 三段 CIDR 与 IAP、GCP IAM × K8s RBAC × Workload Identity、管理机与 AR 供应链、GKE 弹性节点池与 0 节点休眠恢复 |
| **SRE 核心闭环篇** | `06–12` | 三层微服务与三探针/QoS/HPA、GCE Ingress/NEG 与 Gateway API 灰度、Jenkins → Helm → Argo CD GitOps、Prometheus+Grafana+Loki、8 大混沌故障与 Postmortem、生命周期与 Terraform IaC、Kuboard v3 多集群管理 |
| **网络存储与中间件篇** | `13–15` | Flannel/Calico/VPC-Native CNI、Rook-Ceph (RBD/CephFS/RGW)、RabbitMQ 3 节点 HA 与 ZooKeeper+Kafka/KRaft |
| **扩展治理与流量网格篇** | `16–19` | Go CRD Operator、Harbor+Trivy 与 Rancher v2.13+/v2.16+（GKE `1.36`）、Tekton+Kaniko 无特权流水线、NGINX Ingress Header 灰度与 Istio/Kiali mTLS |
| **可观测、AIOps 与面试篇** | `20–23` | ELFK (`Filebeat→Kafka→Logstash→ES→Kibana`)、SkyWalking+Pinpoint 双 APM、Ollama+Open WebUI+vLLM GPU 蓝图、**独立《面试通关宝典（255 题库配套）》** |

---

## 四大读者快速入口

| 入口 | 适合人群 | 立即开始 | 是否需要云账号 / 依赖 |
| --- | --- | --- | --- |
| **1. 在线直接阅读** | 零门槛通读教程、查架构图、刷面试题库与第 10 册症状盲测 | 打开 [sre.shydev.cc.cd](https://sre.shydev.cc.cd) 或本地 `python -m http.server 8090` | **零依赖、零登录、`$0`** |
| **2. 零云凭据本地起步** | 想用自己的电脑从源码构建镜像、跑通 `GET /api/items` 与 Helm | `bash scripts/local_quickstart.sh --check-deps` → `--mode=docker` 或 `--mode=kind` | 仅需 Docker（或 `kind` + `helm`），无需 GCP |
| **3. GCP 赠金弹性上云** | 完整复现 GKE `1.36` + Gateway 灰度 + GitOps + Prometheus/Loki | 按第 `01–05` 册创建项目，`up_gke.sh`（默认禁用 GMP 双写省费） | 个人 GCP 项目（`.env.example` 配置） |
| **4. 选修扩展与参与贡献** | 进阶工程师 / 开源贡献者 | 查阅 [elective-roadmap-backlog.md](./docs/elective-roadmap-backlog.md) 并跑通下述 CI 门禁 | 无需云密钥即可跑全套单测与校验 |

---

## 本地快速运行与全套 CI 校验

```bash
# 0. 本地预览互动课程门户（无需构建，浏览器访问 http://127.0.0.1:8090）
python -m http.server 8090

# 1. 零云账号本地体验（Go API / kind Helm 部署）
bash scripts/local_quickstart.sh --check-deps
bash scripts/local_quickstart.sh --mode=docker

# 2. 运行 Go 核心微服务、Operator 与清理脚本防误删单元测试
(cd app-go && go test ./...)
(cd operator && go test ./...)
python scripts/test_cleanup_gcp_api.py

# 3. 跨文件 Helm/Gateway/ServiceMonitor/SLO 规则与负向变异门禁
python scripts/verify_manifests_and_rules.py

# 4. 校验全套教程完整性、图片引用、死链、零凭据/零 PII 泄漏
python scripts/verify_tutorials.py

# 5. 校验门户前端语法、DOM 契约与重新构建静态数据
node scripts/verify_portal.js
python scripts/build_portal_data.py
python scripts/build_interview_data.py
```

---

## 安全与脱敏说明

本仓库所有脚本、文档、实测输出与截图均已完成隐私脱敏（不含任何个人邮箱、结算账号 ID、组织 ID、API 密钥或真实公网凭据），可安全用于开源展示与本地复现。

## License

[MIT License](./LICENSE)
