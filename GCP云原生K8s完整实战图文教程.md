# GCP 云原生 Kubernetes 与 SRE 完整实战课程总目录（`k8s-learn`）

> **课程定位**：基于真实搭建并验证过的 **GCP `k8s-learn-shy`（GKE `1.36.6-gke.1146000`）+ Kuboard `v3.5.2.9`** 编写的 **24 册零基础友好、手把手实操图文 SRE 教材**。
> **核心升级**：全套 **24 册均包含大白话类比 + 参数/YAML/输出逐行精讲 + 真实踩坑避雷 + 519 张去重高清架构图、字段拆解图与 111 张脱敏红框实拍标注图**（覆盖 GCP 控制台、Jenkins、Argo CD、Prometheus、Alertmanager、Grafana RED/Loki、Rook-Ceph、RabbitMQ/Kafka UI、Harbor/Rancher、Tekton、Kiali/NGINX Canary、Kibana、SkyWalking/Pinpoint、Open WebUI、Kuboard v3 与门户全流程）。
> **当前云端状态**：`k8s-learn-gke` 销毁中/已销毁、`k8s-mgr` 按 [cost-and-destroy.md](./docs/cost-and-destroy.md) 停机（`TERMINATED`）、零孤儿负载均衡/IP/PVC 残留（每次学习按第 11 册 4 步 SOP 开机复原，学完即关）。

---

## 一、终端提示符与初学者阅读约定（敲命令前必看“在哪里敲”！）

为了避免“把 Linux bash 命令敲进 Windows PowerShell”导致语法报错，全套 24 册教程中**每一段代码块**都严格标注了执行环境：

| 标记 | 实际位置与提示符 | 换行符 / 串联符注意 |
| --- | --- | --- |
| **`[本机 Windows PowerShell]`** | 你自己电脑上的 PowerShell 5.1 | 换行用反引号 `` ` ``；多条命令用 `;` 分隔（**不支持 `&&` / `||`**） |
| **`[管理机 k8s-mgr 终端]`** | SSH 登录后 `<VM_USER>@k8s-mgr:~/k8s-learn-gcp$` | 换行用 `\`；支持 `&&` / `||`；从 Windows 拷贝 `.sh` 前先执行 `sed -i 's/\r$//'` |
| **`[Pod 容器内调试终端]`** | `kubectl exec` 或 `kubectl run --rm -it` 进入的 `/ #` | 通常是极简 `busybox` / `alpine` `sh` 环境（**无 `bash`**，注意切 `sh`） |
| **`[GCP 网页控制台点击路径]`** | 已登录 GCP 学习账号的浏览器窗口（`<YOUR_GCP_EMAIL>`） | 每次操作先确认左上角项目选择器写着 **`k8s-learn`** |
| **`[本地隧道 Web 控制台]`** | 见下方第 3 节 `SSH -L` 隧道命令 | Kuboard `10088` / Jenkins `8080` / Grafana `13000` / Go API `18080` / Argo CD `18443` / 前端 `18086` / Kafka UI `18082` 等 |

---

## 二、全套 24 册分册导航（先看第 00 册总架构，再 01 → 12 核心通关，13 → 22 企业拔高，23 册面试宝典！）

> **在线交互体验**：前往门户 **[系统架构](#arch)** 查看动态七层全景沙盘，前往 **[集群规格](#sizing)** 查看节点拓扑分配与配额测算器，或在阅读任意分册时点击顶栏「弹出架构沙盘」弹窗查阅。下表图数为各册引用的独立 PNG 数量（第 00 册复用 7 张跨册全景图，全套去重共 **`519`** 张）。

| 册数 | 分册文档（点击直达） | 核心实操内容 | 独立图数 | 架构层级与里程碑 | 预计时长 |
| --- | --- | --- | :---: | --- | --- |
| **00** | [第 00 册：企业级云原生全栈项目总架构设计（KubeForge）](./tutorials/00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md) | **7 层总架构全景图、24 大组件边界表、5 大数据流、9 大 ADR 选型、GCP 配额核算、三方云对照与 30 天路线图** | 26 | `总纲` | 35m |
| **01** | [第 01 册：GCP 账号赠金、CLI 初始化与防扣费体系](./tutorials/01-GCP账号赠金_CLI初始化与防扣费体系.md) | 赠金核验（`HK$2,351.09`+`HK$783.73`）、`gcloud` 代理与多配置、建项目、启 8 大 API、200 HKD 预算护栏、SKU 账单审计 | 24 | `L1 · 云底座` | 60–90m |
| **02** | [第 02 册：VPC 网络规划、子网 CIDR 与防火墙实战](./tutorials/02-VPC网络规划_子网CIDR与防火墙实战.md) | 自定义 VPC、三段 CIDR 算容量、Private Google Access、最小暴露防火墙、IAP 无公网 SSH 登录、路由与排障 | 23 | `L1 · 网络底座` | 60m |
| **03** | [第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战](./tutorials/03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) | GCP IAM vs K8s RBAC、**真实踩坑（`serviceAccountUser` & 拉镜像 `403`）**、禁挂 Token、`Role/ClusterRole`、`can-i --as`、Workload Identity、Kuboard 只读验权 | 22 | `L1 · 权限治理` | 90m |
| **04** | [第 04 册：管理机 `k8s-mgr` 搭建与 Artifact Registry 镜像工程](./tutorials/04-管理机k8s-mgr搭建与ArtifactRegistry镜像工程.md) | 建 `e2-medium`、SSH `-L` 加密隧道、装齐工具链、AR 免密认证、非 root/多阶段 Dockerfile、Trivy 门禁、`v2.1.0` Digest 追踪 | 24 | `L5 · 制品供应链` | 90–120m |
| **05** | [第 05 册：GKE 集群创建、节点池运维与日常集群管理](./tutorials/05-GKE集群创建_节点池运维与日常集群管理.md) | Zonal vs Regional vs Autopilot、建 GKE 1.36 Spot（含 NetworkPolicy/WorkloadPool）、`kubeconfig`、`cordon/drain/uncordon`、污点与配额 | 24 | `L1 · 集群底座` | 90m |
| **06** | [第 06 册：三层微服务架构设计、探针 QoS 与东西向治理](./tutorials/06-三层微服务架构设计_探针QoS与东西向治理.md) | **Nginx → Go → Redis** 源码导读、Go 单元测试、CoreDNS、Secret、三探针隔离、QoS、HPA 压测、`NetworkPolicy` 零信任、实时网页验真 | 23 | `L3 · 微服务核心` | 120m |
| **07** | [第 07 册：南北向流量网关 GCE Ingress 与 Gateway API 金丝雀发布](./tutorials/07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) | 五代入口演进、GKE NEG 与 `READINESS GATES`、Ingress `502` 排查、**Gateway API `90/10` 金丝雀 + Header 灰度 + `HealthCheckPolicy`** | 22 | `L4 · 入口网关` | 90–120m |
| **08** | [第 08 册：CI/CD 持续交付演进 从 Jenkins 直连到 Helm 与 Argo CD GitOps](./tutorials/08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) | Jenkins 5 阶段绿灯流水线、`Jenkinsfile.v1` vs `v2`、Helm 全套管理、Argo CD `--server-side` 解决 262KB CRD、集群内 `git-server`、漂移 `OutOfSync` 与自愈 | 24 | `L5 · 持续交付` | 120m |
| **09** | [第 09 册：SRE 可观测性全栈 Prometheus 告警、Grafana 与 Loki 日志联动](./tutorials/09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) | `kube-prometheus-stack`、`ServiceMonitor`、**PromQL 曲线实测**、Alertmanager 告警/静默、**Grafana `256Mi -> 512Mi` 防 OOM 实录**、Loki 5Gi PVC 与 LogQL | 24 | `L6 · 监控日志` | 120m |
| **10** | [第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册](./tutorials/10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) | 5 分钟通用排障决策树、**6 大故障注入与实测截图**（`ImagePullBackOff`、`OOMKilled`、`5xx` 飙升曲线）、9 段式 Postmortem 模板 | 20 | `L6 · 稳定性排障` | 90–120m |
| **11** | [第 11 册：云资源生命周期、日常启停 SOP、零残留销毁与面试通关指南](./tutorials/11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md) | 4 步启停 SOP、6 条残留巡检命令、GKE 销毁与空盘验真、Terraform IaC 对照、V1/V2 简历模板、**20 道高频面试真题满分答法** | 21 | `FinOps · 收官` | 60m |
| **12** | [第 12 册：Kuboard v3 可视化面板部署、GKE 接入与图形化运维实战](./tutorials/12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) | 部署 Kuboard `v3.5.2.9`（避开 Chrome **`10080`** 拦截改用 **`10088`**）、RBAC 双 SA + **Token 模式 `:443` 避坑**、纯鼠标建服务实验、`viewer` 403 实测、多集群与 20 行 GUI↔`kubectl` 总表 | 24 | `L5 · 可视化运维` | 90m |
| **13** | [第 13 册：容器网络 CNI 深度剖析 Flannel 与 Calico 原理对比及 GKE 网络实战](./tutorials/13-容器网络CNI深度剖析_Flannel与Calico原理对比及GKE网络实战.md) | Flannel VXLAN (`flannel.1` / UDP 8472) vs Calico IPIP/BGP vs GKE VPC-Native 别名 IP、Kind 3 节点对照实测 | 17 | `L2 · 容器网络` | 90m |
| **14** | [第 14 册：云原生分布式存储 Rook 架构深度解析与对接 Ceph 全栈持久化实战](./tutorials/14-云原生分布式存储_Rook架构深度解析与对接Ceph全栈持久化实战.md) | `UBUNTU_CONTAINERD` 裸盘（3×20GB `sdb/sdc`）、Rook Operator、`HEALTH_OK`、RBD/CephFS/RGW 三大存储类与 Ceph Dashboard | 20 | `L2 · 分布式存储` | 120m |
| **15** | [第 15 册：有状态中间件容器化 Helm 进阶与 RabbitMQ / ZooKeeper / Kafka 高可用集群实战](./tutorials/15-有状态中间件容器化_Helm进阶与RabbitMQ-ZooKeeper-Kafka高可用集群实战.md) | RabbitMQ 3 节点 Erlang 集群（探针与 StatefulSet 避坑）、ZooKeeper + Kafka 3-Broker（`unset KAFKA_PORT`）与 KRaft 对照 | 21 | `L3 · 有状态中间件` | 120m |
| **16** | [第 16 册：Kubernetes 扩展机制 Operator 架构原理与自定义控制器实战](./tutorials/16-Kubernetes扩展机制_Operator架构原理与自定义控制器实战.md) | `ServiceHealthCheck` (`shc`) CRD + 纯 Go 标准库控制器、15s 调谐循环、`Healthy`/`Degraded` 实测 | 17 | `L3 · 控制面扩展` | 105m |
| **17** | [第 17 册：企业级镜像仓库与多集群治理 Harbor 私有仓与 Rancher 管理平台实战](./tutorials/17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md) | Harbor + Trivy 漏洞扫描与 `kubeforge` 项目、cert-manager + Rancher `v2.13+/v2.16+`（GKE `1.36`）多集群治理（对比 AR 与 Kuboard） | 24 | `L5 · 仓库与多集群` | 105m |
| **18** | [第 18 册：云原生 CI/CD 流水线引擎 Tekton 架构与声明式持续集成实战](./tutorials/18-云原生CICD流水线引擎_Tekton架构与声明式持续集成实战.md) | Tekton Pipelines + Dashboard + Kaniko 无特权构建、`PipelineRun` 全绿与 Webhook 就绪竞态避坑 | 20 | `L5 · Serverless CI` | 90m |
| **19** | [第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战](./tutorials/19-微服务流量治理进阶_Ingress-Header灰度发布与Istio服务网格全链路实战.md) | NGINX Ingress `X-Canary`/Cookie/权重分流、4 IP 配额下 Istio `ClusterIP` 网关、`STRICT mTLS`、熔断与 Kiali 拓扑 | 21 | `L4 · 流量与网格` | 120m |
| **20** | [第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战](./tutorials/20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md) | Filebeat → Kafka 削峰 → Logstash → Elasticsearch 8.15 → Kibana 8.15（与第 09 册 Loki 双轨对照） | 20 | `L6 · 全文日志` | 120m |
| **21** | [第 21 册：微服务全链路监控 APM SkyWalking 与 Pinpoint 追踪体系对比及实战](./tutorials/21-微服务全链路监控APM_SkyWalking与Pinpoint追踪体系对比及实战.md) | SkyWalking 9.7 OAP/UI 跨服务 Trace 与 Pinpoint 2.5 HBase ServerMap、OTel `traceparent`/`sw8` 统一关联 | 23 | `L6 · 链路追踪` | 105m |
| **22** | [第 22 册：云原生 AI 与大模型工程化 Kubernetes 部署 LLM 推理服务与弹性扩缩实战](./tutorials/22-云原生AI与大模型工程化_Kubernetes部署LLM推理服务与弹性扩缩实战.md) | Ollama `qwen2.5:0.5b` CPU 实测 + Open WebUI + `/api/ai/diagnose` 故障处方 + GPU `vLLM`/KEDA 生产蓝图 | 20 | `L7 · AIOps` | 105m |
| **23** | [第 23 册：云原生与 SRE 企业级项目面试通关宝典：简历包装、架构深挖与百题实战](./tutorials/23-云原生与SRE企业级项目面试通关宝典_简历包装_架构深挖与百题实战.md) | 三档岗位 STAR 简历模板、1/3/5 分钟白板演讲逐字稿、FinOps 成本防线与 **105 道跨 8 大领域连环追问真题** | 22 | `求职通关` | 150m |

---

## 三、初学者必存：一条命令打通全部 7 个本地安全 Web 控制台（SSH `-L` 加密隧道）

所有后台 Web 面板（Kuboard、Jenkins、Grafana、Argo CD、Prometheus、Alertmanager）**均零公网暴露**，只绑定在 `k8s-mgr` 本机回环 `127.0.0.1`。每次开机学习时在 **`[本机 Windows PowerShell（终端 A，保持别关！）]`** 执行：

```powershell
# 1. 查询 k8s-mgr 最新临时公网 IP（每次关机重开会变）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)"

# 2. 一条命令同时建立 7 个加密端口转发（-N 会安静停留，不是卡死！）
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

| 本地浏览器访问地址 | 对应控制台 | 所在分册 | 说明 |
| --- | --- | --- | --- |
| `http://127.0.0.1:10088` | **Kuboard v3** | 第 12 册 | 注意用 **`10088`**（Chrome 拦截 `10080`！） |
| `http://127.0.0.1:8080` | **Jenkins LTS** | 第 08 册 | 运行于 `k8s-mgr` Docker 卷 `jenkins_home` |
| `http://127.0.0.1:13000` | **Grafana** | 第 09/10 册 | 需先在 `k8s-mgr` 启动 `port-forward svc/kube-prom-stack-grafana 13000:80` |
| `http://127.0.0.1:18080` | **Go 核心 API (`kubeforge-go`)** | 第 06/22 册 | `port-forward svc/kubeforge-go 18080:80`（含 `/api/ai/diagnose` 与 `/metrics`） |
| `https://127.0.0.1:18443` | **Argo CD** | 第 08 册 | `port-forward svc/argocd-server 18443:443`（GitOps UI） |
| `http://127.0.0.1:18086` | **前端代理 (`kubeforge-frontend`)** | 第 06/07 册 | 可选端口转发前端页面入口 |
| `http://127.0.0.1:18082` | **Kafka UI** | 第 15 册 | 可选端口转发观察 Topic `kubeforge-logs` 与 Consumer Lag |
| `http://127.0.0.1:19090` | **Prometheus** | 第 09 册 | 需先在 `k8s-mgr` 启动 `port-forward svc/kube-prom-stack-kube-prome-prometheus 19090:9090` |
| `http://127.0.0.1:19093` | **Alertmanager** | 第 09 册 | 需先在 `k8s-mgr` 启动 `port-forward svc/kube-prom-stack-kube-prome-alertmanager 19093:9093` |

---

## 四、七层企业级云原生全栈总架构全景图（`KubeForge`）

> 推荐搭配在线交互沙盘（点击顶栏「系统架构」或在正文内 [点击弹出七层全景沙盘](#pano-modal:all)）与 **[第 00 册总架构蓝图](./tutorials/00-企业级云原生全栈项目总架构设计_技术全景与演进蓝图.md)** 阅读。

![KubeForge 七层企业级云原生全栈总架构全景图](./docs/images/00_master_architecture_panorama.png)

<details>
<summary><b>展开查看：核心 V1–V3 精简拓扑 Mermaid（彩色）</b></summary>

```mermaid
flowchart TB
    classDef core fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef app fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef obs fill:#0b2b36,stroke:#06b6d4,stroke-width:2px,color:#cffafe
    USER["公网用户 / 压测"]:::core --> GW["Gateway API (90/10 · NEG)"]:::core
    GW -- "/" --> FE["Tier 1: Nginx ×2 (UID 101)"]:::app
    GW -- "/api" --> API["Tier 2: Go v2.2.0 ×2~5 HPA"]:::app
    FE --> API --> REDIS["Tier 3: Redis StatefulSet"]:::app
    MGR["k8s-mgr (Jenkins + Kuboard :10088)"]:::core --> AR["Artifact Registry"]:::core
    MGR -.-> GIT["GitOps 仓"]:::core -.-> ARGO["Argo CD v3.6.7"]:::core -.-> API
    PROM["Prometheus + Alertmanager + Grafana"]:::obs --> API
    ALLOY["Alloy → Loki (5Gi PVC)"]:::obs --> PROM
```

</details>

---

## 五、全套 核心 Web UI 红框箭头标注图索引（全书共 519 张图解与实拍图，含 111 张脱敏实拍）

全部原图（`docs/images/raw/`）与红框箭头标注图（`docs/images/`）均采自你的真实 `k8s-learn-shy` 控制台与集群运行态 Web UI：

| 所属分册 | 数量 | 标注图文件（点击预览） | 核心标注内容 |
| --- | :---: | --- | --- |
| **第 01 册** | 4 | [01_billing_overview](./docs/images/01_billing_overview_annotated.png)、[01b_billing_credits](./docs/images/01b_billing_credits_annotated.png)、[01c_apis_enabled](./docs/images/01c_apis_enabled_annotated.png)、[02_billing_budgets](./docs/images/02_billing_budgets_annotated.png) | 结算实付 `$0.00`、迎新+月度赠金、8 大已启用 API、200 HKD 预算护栏 |
| **第 02 册** | 3 | [03_vpc_network](./docs/images/03_vpc_network_annotated.png)、[02b_vpc_subnet_details](./docs/images/02b_vpc_subnet_details_annotated.png)、[02c_vpc_firewall_rules](./docs/images/02c_vpc_firewall_rules_annotated.png) | 自定义 VPC、主/次子网 CIDR 详情与 Private Google Access、最小暴露防火墙 |
| **第 03 册** | 3 | [03a_iam_principals](./docs/images/03a_iam_principals_annotated.png)、[03b_iam_service_accounts](./docs/images/03b_iam_service_accounts_annotated.png)、[03c_kuboard_rbac_view](./docs/images/03c_kuboard_rbac_view_annotated.png) | 项目 IAM 主体与最小权限、服务账号列表、Kuboard RBAC 只读身份直观验证 |
| **第 04 册** | 3 | [04_artifact_registry](./docs/images/04_artifact_registry_annotated.png)、[04b_ar_image_digests](./docs/images/04b_ar_image_digests_annotated.png)、[05_gce_instances](./docs/images/05_gce_instances_annotated.png) | Artifact Registry 仓库、`v2.1.0`/`v2.0.0` `sha256` Digest、`k8s-mgr` 管理机 |
| **第 05 册** | 3 | [06_gke_clusters](./docs/images/06_gke_clusters_annotated.png)、[05b_gke_cluster_details](./docs/images/05b_gke_cluster_details_annotated.png)、[05c_gke_nodes_pools](./docs/images/05c_gke_nodes_pools_annotated.png) | GKE 集群列表、集群详情（网络策略/Workload Pool/Gateway）、Spot 节点池 |
| **第 06 册** | 3 | [06a_kubeforge_live_web](./docs/images/06a_kubeforge_live_web_annotated.png)、[06b_gke_kubeforge_workloads](./docs/images/06b_gke_kubeforge_workloads_annotated.png)、[06c_gke_pod_detail_probes](./docs/images/06c_gke_pod_detail_probes_annotated.png) | 三层微服务真实公网页面、GKE 工作负载清单、Pod 详情与三探针配置 |
| **第 07 册** | 3 | [08_gke_gateways_services](./docs/images/08_gke_gateways_services_annotated.png)、[07b_gke_gateway_detail](./docs/images/07b_gke_gateway_detail_annotated.png)、[07c_gcp_loadbalancer_neg](./docs/images/07c_gcp_loadbalancer_neg_annotated.png) | 网关/路由/服务总览、`kubeforge-gateway` 与端点健康状态、GCE L7 LB + NEG 后端 |
| **第 08 册** | 4 | [07_gke_workloads](./docs/images/07_gke_workloads_annotated.png)、[08a_jenkins_pipeline_stage](./docs/images/08a_jenkins_pipeline_stage_annotated.png)、[08b_argocd_synced_topology](./docs/images/08b_argocd_synced_topology_annotated.png)、[08c_argocd_outofsync_drift](./docs/images/08c_argocd_outofsync_drift_annotated.png) | 绿灯工作负载、Jenkins 5 阶段绿灯 Build `#1`、Argo CD `Synced/Healthy` 拓扑、`OutOfSync (1)` 漂移实测 |
| **第 09 册** | 5 | [09a_prometheus_targets](./docs/images/09a_prometheus_targets_annotated.png)、[09b_prometheus_graph_alerts](./docs/images/09b_prometheus_graph_alerts_annotated.png)、[09c_alertmanager_firing_silence](./docs/images/09c_alertmanager_firing_silence_annotated.png)、[09d_grafana_red_dashboard](./docs/images/09d_grafana_red_dashboard_annotated.png)、[09e_grafana_loki_explore](./docs/images/09e_grafana_loki_explore_annotated.png) | Targets `2/2 UP`、PromQL 状态码曲线、Alertmanager 告警/静默、Grafana RED 看板、Loki LogQL JSON 日志 |
| **第 10 册** | 3 | [10a_fault_pods_ui](./docs/images/10a_fault_pods_ui_annotated.png)、[10b_fault_events_describe](./docs/images/10b_fault_events_describe_annotated.png)、[10c_fault_grafana_5xx_spike](./docs/images/10c_fault_grafana_5xx_spike_annotated.png) | 故障 Pod 红警现场、`ImagePullBackOff` 事件流、Grafana `5xx` `~38%` 飙升与恢复曲线 |
| **第 11 册** | 2 | [09_cleanup_verified](./docs/images/09_cleanup_verified_annotated.png)、[11b_cleanup_gke_empty_disks](./docs/images/11b_cleanup_gke_empty_disks_annotated.png) | 管理机 `TERMINATED` 验真、GKE 列表清零验真 |
| **第 12 册** | 8 | [12a_kuboard_login](./docs/images/12a_kuboard_login_annotated.png)、[12b2_kuboard_port443_pitfall](./docs/images/12b2_kuboard_port443_pitfall_annotated.png)、[12b_kuboard_add_cluster](./docs/images/12b_kuboard_add_cluster_annotated.png)、[12b3_kuboard_select_identity](./docs/images/12b3_kuboard_select_identity_annotated.png)、[12c_kuboard_cluster_overview](./docs/images/12c_kuboard_cluster_overview_annotated.png)、[12d_kuboard_kubeforge_workloads](./docs/images/12d_kuboard_kubeforge_workloads_annotated.png)、[12e_kuboard_scale_and_yaml](./docs/images/12e_kuboard_scale_and_yaml_annotated.png)、[12f_kuboard_logs_web_terminal](./docs/images/12f_kuboard_logs_web_terminal_annotated.png) | 登录、`X509KeyPair` & `:443` 双踩坑、Token 正确导入、Admin/Viewer 身份选择、集群概览、工作负载、`Pod/Node IP` 与伸缩/YAML、文件浏览器/日志/Web 终端 |

---

## 六、全仓库代码与清单地图

```text
k8s-learn-gcp/
├─ GCP云原生K8s完整实战图文教程.md           # 本总目录 + 7 端口隧道速查 + Top-30 命令
├─ README.md                                 # 仓库门面说明
├─ tutorials/                                # 24 册零基础手把手实操图文分册教材
├─ app-v1-nginx/                             # V1 Nginx 非 root 容器化 + /api/ 反代模板
├─ app-go/                                   # V2 Go API + 零依赖 Redis 客户端 + 单元测试
├─ deploy/
│  ├─ base/                                  # V1 直连清单 & 故障演练清单
│  ├─ rbac/                                  # ServiceAccount / Role / ClusterRole / Workload Identity
│  ├─ helm/kube-forge/                       # 三层微服务 Helm Chart（含 NetPol/HPA/PDB/ServiceMonitor）
│  ├─ gateway/                               # Gateway API、90/10 金丝雀 HTTPRoute、HealthCheckPolicy
│  ├─ kuboard/                               # Kuboard admin/viewer RBAC ServiceAccount + Token Secret
│  └─ argocd-git/                            # 集群内演示用 git-server（alpine:3.20 + git-daemon）
├─ jenkins/                                  # Jenkinsfile.v1（直连）vs Jenkinsfile.v2（GitOps）
├─ argocd/                                   # Argo CD Application 声明（支持 GitHub 与集群内 git-server）
├─ monitoring/                               # prom-stack 值文件（Grafana 512Mi 防 OOM）、告警规则、看板 JSON
├─ logging/                                  # Loki（5Gi PVC）与 Alloy 日志采集配置
├─ infra/terraform/                          # VPC / AR / GKE 等价 Terraform IaC 模板
├─ scripts/                                  # up_gke / down_gke / start_kuboard / gen_kuboard_kubeconfig /
│                                            # setup_argocd_gitops_demo / cleanup_gcp_api / 截图与红框标注脚本
├─ evidence/                                 # 32 份编号实测输出证据（含 06b/双 22 补充，共 33 个文件）
└─ docs/                                     # architecture / artifacts-and-manifests / kubeadm-to-cloud-migration / g0-env-check / cost-and-destroy / postmortems / images(519 图)
```

---

## 七、Top-30 高频云原生 / SRE 命令极速速查表

| 类别 | 高频命令 | 一句话用途 |
| --- | --- | --- |
| **gcloud 配置** | `gcloud config configurations activate k8s-learn` | 切换至隔离的 `k8s-learn` 配置集 |
| **gcloud 启停** | `gcloud compute instances start/stop k8s-mgr --zone=us-central1-a --project=k8s-learn-shy` | 启停管理机 `k8s-mgr` |
| **gcloud IP** | `gcloud compute instances describe k8s-mgr --zone=us-central1-a --format="get(networkInterfaces[0].accessConfigs[0].natIP)"` | 查管理机最新临时公网 IP |
| **gcloud 集群** | `gcloud container clusters get-credentials k8s-learn-gke --zone=us-central1-a --project=k8s-learn-shy` | 生成/更新本地 `~/.kube/config` |
| **gcloud 巡检** | `gcloud compute forwarding-rules list --project=k8s-learn-shy` | 排查孤儿负载均衡（`$18/月` 杀手） |
| **gcloud 镜像** | `gcloud artifacts docker images list us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge --include-tags` | 查仓库真实 Tag 与 `sha256` Digest |
| **gcloud 权限** | `gcloud projects add-iam-policy-binding k8s-learn-shy --member="serviceAccount:..." --role="roles/artifactregistry.reader"` | 授镜像只读权 |
| **Kuboard 启动** | `bash ~/k8s-learn-gcp/scripts/start_kuboard.sh` | 在 `k8s-mgr` 启动 Kuboard v3（`127.0.0.1:10088`） |
| **Kuboard 验权** | `bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh` | 创建双 RBAC SA 并打印带 `:443` 的 ApiServer 地址 |
| **kubectl 上下文** | `kubectl config set-context --current --namespace=kubeforge` | 设置当前默认命名空间 |
| **kubectl 节点** | `kubectl get nodes -o wide` / `kubectl top nodes` | 看节点 IP/内核/运行时与 CPU/内存 |
| **kubectl 维护** | `kubectl cordon <node>` / `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data` | 平滑封锁与驱逐节点 Pod |
| **kubectl 恢复** | `kubectl uncordon <node>` | 恢复节点可调度 |
| **kubectl 排障** | `kubectl get events -A --sort-by=.lastTimestamp \| tail -n 30` | 全局看最新异常事件 |
| **kubectl 详情** | `kubectl describe pod <pod> -n kubeforge` | 查调度、探针、拉镜像报错 |
| **kubectl 日志** | `kubectl logs <pod> -n kubeforge --previous` | 看上一次崩溃容器临死前的日志 |
| **kubectl 端点** | `kubectl get endpointslices -l kubernetes.io/service-name=<svc> -n kubeforge` | 排查 Service selector 错配 |
| **kubectl 验权** | `kubectl auth can-i get secrets -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer` | 无密钥模拟 RBAC 验权 |
| **kubectl 发版** | `kubectl -n kubeforge rollout status deploy/kubeforge-go --timeout=180s` | 等待滚动发布完成 |
| **kubectl 回滚** | `kubectl -n kubeforge rollout undo deploy/kubeforge-go` | 秒级回滚至前一 ReplicaSet |
| **kubectl 转发** | `kubectl -n monitoring port-forward svc/kube-prom-stack-grafana 13000:80` | 安全映射集群内部服务 |
| **kubectl SSA** | `kubectl apply --server-side --force-conflicts -f ...` | 绕过 262KB CRD 注解上限 |
| **kubectl API** | `kubectl explain httproute.spec.rules.backendRefs` | 现场离线查 YAML 字段定义 |
| **Helm 校验** | `helm lint deploy/helm/kube-forge` | 静态检查 Chart 语法 |
| **Helm 预演** | `helm template kubeforge-go deploy/helm/kube-forge -n kubeforge` | 渲染检查真实生成的 YAML |
| **Helm 部署** | `helm upgrade --install kubeforge-go deploy/helm/kube-forge -n kubeforge --atomic --wait` | 幂等安装/升级并失败自动回滚 |
| **Argo CD 登录** | `argocd login 127.0.0.1:18443 --username admin --insecure` | 登录 Argo CD CLI |
| **Argo CD 同步** | `argocd app get kubeforge-go` / `argocd app sync kubeforge-go` | 查漂移状态与手动同步 |
| **Trivy 扫描** | `trivy image --exit-code 1 --severity HIGH,CRITICAL <image>` | 安全扫描硬门禁 |
| **Go 单元测试** | `go test -v ./...` | 本机零费用验证后端与 Redis 逻辑 |

---

## 八、配套台账与复盘文档

- [g0-env-check.md](./docs/g0-env-check.md) — 实测版本矩阵与环境基线
- [architecture.md](./docs/architecture.md) — 七层物理落位、三档弹性规格与生态兼容声明
- [artifacts-and-manifests.md](./docs/artifacts-and-manifests.md) — 全仓库 YAML / Helm / 脚本 / 制品总索引
- [kubeadm-to-cloud-migration.md](./docs/kubeadm-to-cloud-migration.md) — 本地 `kubeadm` 迁移公有云 GKE 实战对照指南
- [cost-and-destroy.md](./docs/cost-and-destroy.md) — 赠金核对与全量零残留销毁记录
- [01-three-core-faults.md](./docs/postmortems/01-three-core-faults.md) — 三类核心故障详细复盘
- [evidence/](./evidence/) — 32 份编号实测输出证据（目录共 33 个脱敏终端文件，覆盖 `01–32`）
