# 第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战

> **导航**：← 上一册：[第 18 册：云原生 CI/CD 流水线引擎——Tekton 架构与声明式持续集成实战](./18-云原生CICD流水线引擎_Tekton架构与声明式持续集成实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md) →
>
> **KubeForge 全链路位置**：**第 19 站（L4 入口灰度与东西向服务网格）** · 本站产出：NGINX Ingress Canary 三级分流 + Istio `1.24.2` `STRICT mTLS` 服务网格与 Kiali 实时拓扑
>
> **推荐实验规格**：`<project-id>`（`us-central1-a`）· GKE **`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`，30 GiB 节点盘）** + `k8s-mgr` 管理机（`e2-medium`，1 公网 IP；注：历史 `evidence/27` 采集自旧重型规格，本册 `traffic` 模块仅需 `~1.8 GiB（工作集口径）` 内存，默认 `standard` 省约 78% 算力费，全栈 24 组件同跑选 `fullstack` `8C/32G`） · **配套脚本**：`bash ~/k8s-learn-gcp/scripts/lab_profile.sh up traffic` · **预计学习时长**：120 分钟
> **本册包含**：**21 张高清图解、实拍标注与字段结构拆解图（含 Kiali/Grafana/NGINX Canary 全栈实拍 4 张 + 历史 Kiali 实时灰度拓扑红框标注图 + `evidence/27` 与 `evidence/32` 实测 + 10 张字段与结构拆解/熔断与排障图）** + 真实证据 [`evidence/27-nginx-canary-istio.txt`](../evidence/27-nginx-canary-istio.txt) 全文判读 + 仓库清单（[`labs/06-traffic-istio-nginx/*`](../labs/06-traffic-istio-nginx/)）逐行精讲 + **3 大真实生产级硬坑**（`X-Canary: never` 为何漏入灰度、**GCP 区域 `4/4` 公网 IP 配额硬坑**与 **Kiali 默认指向 `prometheus.istio-system` DNS 失配排障**）+ Envoy `iptables` 劫持深潜 + GUI ↔ CLI 对照表 + 零残留清理与 7 道深挖追问面试真题。
> **本册学完你能独立做到**：讲清 NGINX Ingress Canary 三大注解优先级与 `canary-by-header-value` 的隐蔽陷阱；在 **GCP 4 IP 区域配额上限** 下正确部署 Istio `1.24.2`（`ClusterIP` 网关）；用白话和报文流画出 Envoy Sidecar `iptables` 透明劫持路径；独立配置 `PeerAuthentication STRICT mTLS`、`DestinationRule` 连接池/熔断与 `VirtualService` 灰度分流，并通过 Kiali 验证 `1.02 rps / 84.8% v1 / 15.2% v2 / 100.00% Success` 的真实东西向治理链路！

> **本章最低配置与断档恢复卡**
> - **最低推荐规格**：`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`），`traffic` Profile 内存占用仅 `~1.8 GiB（工作集口径）`（全栈 24 组件同跑切换 `fullstack` `8C/32G`）。
> - **断档一键续学**：`bash scripts/resume_lab.sh --chapter 19`（拉起 `k8s-mgr` 并唤醒/创建 `standard` 集群），再执行 `bash scripts/lab_profile.sh up traffic`（执行前会核查区域 IP **`4/4` 配额预检**，若已占满请先释放冗余 LB）。
> - **配额与清理硬提醒**：本册 `ingress-nginx` 会占用第 **`4/4`** 个区域公网 IPv4！部署 Istio 前务必加 `--set values.gateways.istio-ingressgateway.type=ClusterIP`，下课立刻运行 `lab_profile.sh down traffic` 清理 `kubeforge-mesh`、`ingress-nginx` 与第 4 个 IP（并同步卸载 `istio-system`）。

### 本章清单、脚本与上游版本速查表

| 类别 | 名称 / 仓库路径 | 固定版本 / 作用 | 官方链接 / 仓库跳转 |
| --- | --- | --- | --- |
| **NGINX Canary 清单** | `nginx-ingress-primary/canary.yaml` | 主入口 + Header/Cookie/Weight 灰度分支 | [primary.yaml](../labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml) · [canary.yaml](../labs/06-traffic-istio-nginx/nginx-ingress-canary.yaml) |
| **NGINX Helm Values** | `ingress-nginx-values.yaml` | `ingress-nginx` 控制器参数与 LB 规范 | [labs/06-traffic-istio-nginx/ingress-nginx-values.yaml](../labs/06-traffic-istio-nginx/ingress-nginx-values.yaml) |
| **Istio 网格核心清单** | `istio-kubeforge-mesh.yaml` | 注入开关、`STRICT mTLS`、`DR` 熔断、`VS` 80/20 | [labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml](../labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml) |
| **Istio 配额/网关/桥接** | `istio-profile-demo-clusterip.yaml` 等 | `ClusterIP` 网关、Ingress Gateway 与 Kiali-Prom 桥接 | [demo-clusterip.yaml](../labs/06-traffic-istio-nginx/istio-profile-demo-clusterip.yaml) · [gateway.yaml](../labs/06-traffic-istio-nginx/istio-ingress-gateway.yaml) · [kiali-bridge.yaml](../labs/06-traffic-istio-nginx/kiali-prometheus-bridge.yaml) |
| **脚本与证据** | `lab_profile.sh` / `evidence/27,32` | `up/down traffic`、双轮实测灰度回显 | [scripts/lab_profile.sh](../scripts/lab_profile.sh) · [evidence/27](../evidence/27-nginx-canary-istio.txt) · [evidence/32](../evidence/32-wi-and-canary-live.txt) |
| **上游 Helm / 工具** | `ingress-nginx` / Istio `1.24.2` | 注意：`ingress-nginx` 2026-03 宣布退役；Istio 1.24 已近 EOL | [ingress-nginx](https://github.com/kubernetes/ingress-nginx/releases) · [Istio 1.24.2](https://github.com/istio/istio/releases/tag/1.24.2) · [curlimages/curl:8.10.1](https://hub.docker.com/r/curlimages/curl) |

---

> **生态演进提醒（2026-03）**：社区 `kubernetes/ingress-nginx` 已于 **2026 年 3 月** 宣布退役维护。**新立项生产集群请优先选用 Kubernetes Gateway API（第 07 册）或 Envoy Gateway / Istio**；本册保留 NGINX Ingress Canary 实战用于理解存量企业维护与高频面试对比。

## 一、零基础大白话导读：为什么已有 Gateway API，还要学 NGINX 灰度与 Istio？

### 1.1 生活类比：机场「外大厅安检」vs「航站楼 VIP 加密廊桥」

第 07 册我们已经用 **GKE Gateway API** 打通了从公网进集群的 `90/10` 流量入口，但很多面试官和真实企业依然离不开 **NGINX Ingress** 与 **Istio Service Mesh**。用一座国际机场来类比这三者的分工，一秒就透彻：

- **南北向流量（机场正门安检大厅）**：解决「公网旅客怎么进入航站楼、VIP 客户怎么走优先通道、20% 旅客怎么抽样体验新闸机」。这是 **GCE Gateway API** 或 **NGINX Ingress Controller** 的主场（特别是国内私有云、IDC 物理机和大量存量 K8s 集群，NGINX Ingress 仍占主导地位）。
- **东西向流量（航站楼内部登机廊桥）**：旅客过了安检后，在 A 航站楼（`mesh-caller`）和 B 航站楼（`mesh-api`）之间来回穿梭。**如果只靠入口网关，内部服务之间还是“明文裸奔、没有熔断、报错也不知道是谁调谁”**！**Istio 服务网格** 给每个微服务 Pod 旁边悄悄配了一个全自动保镖（**Envoy Sidecar**），把每一次内部调用都升级成 **双向 TLS 加密 + 按比例灰度 + 自动熔断 + 实时拓扑可视化**，而且业务代码 **一行不用改**！

```mermaid
flowchart LR
    classDef north fill:#24193f,stroke:#8b5cf6,stroke-width:2px,color:#f3e8ff
    classDef east fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef sec fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef obs fill:#0b2b36,stroke:#06b6d4,stroke-width:2px,color:#cffafe

    USER["外部用户 / 测试请求<br/>(X-Canary / Cookie / 普通流量)"] --> LB["GCP Regional LB<br/>146.148.61.190 (第 4/4 个 IP!)"]:::north
    subgraph NS_CORE["南北向灰度区 (kubeforge)"]
        LB --> NGINX["ingress-nginx-controller<br/>(Primary + Canary 注解合并)"]:::north
        NGINX -- "默认 / never(?)" --> V1["kubeforge-go<br/>(v2.2.0 稳定版)"]:::north
        NGINX -- "Header always / 20% 权重" --> V2["kubeforge-go-canary<br/>(v2.2.0-canary)"]:::north
    end
    subgraph NS_MESH["东西向网格区 (kubeforge-mesh · STRICT mTLS)"]
        CALLER["mesh-caller<br/>(curl + Envoy Sidecar)"]:::east -- "mTLS 加密 1.02 rps" --> API_V1["mesh-api-v1<br/>(app + Envoy Sidecar · 80%)"]:::sec
        CALLER -- "mTLS 加密 / x-canary:always" --> API_V2["mesh-api-v2<br/>(app + Envoy Sidecar · 20%)"]:::sec
    end
    ISTIOD["istiod 控制面<br/>(xDS + CA 签发 SPIFFE 证书)"]:::obs -. "下发配置 & 证书" .-> CALLER
    ISTIOD -.-> API_V1
    ISTIOD -.-> API_V2
    PROM["Prometheus (istio-system)"]:::obs --> KIALI["Kiali :20001<br/>实时灰度与拓扑"]:::obs
    API_V1 -. "指标" .-> PROM
    API_V2 -. "指标" .-> PROM
```

### 1.2 三大流量治理方案全维度选型矩阵

| 对比维度 | **GKE Gateway API**（第 07 册） | **NGINX Ingress Canary**（本册上半场） | **Istio Service Mesh**（本册下半场） |
| --- | --- | --- | --- |
| **主要流量方向** | 南北向（公网 → 集群） | 南北向（公网 → 集群） | **东西向为主**（服务 ↔ 服务）+ 可选南北向 |
| **环境依赖** | 托管云原生（GKE 强支持） | 跨云/物理机通用事实标准 | 跨云通用（CNCF 毕业项目） |
| **灰度控制写法** | 原生 `HTTPRoute` YAML 字段 | 私有 `annotations`（换控制器失效） | 原生 `VirtualService` + `DestinationRule` |
| **mTLS 零信任加密** | 仅覆盖入口到网关/后端 | 仅终止公网 HTTPS（默认明文转后端） | **全链路 Pod ↔ Pod 自动 `STRICT mTLS`** |
| **连接池 / 熔断 / 重试** | 依赖云厂商扩展政策 | 能力有限（全局或粗粒度注解） | **精细 L7 熔断（`outlierDetection`）、重试、超时、故障注入** |
| **业务代码侵入性** | 零侵入 | 零侵入 | **零侵入**（Sidecar 自动注入） |
| **额外内存开销** | 无（托管数据面） | 仅 1~2 个控制器 Pod（~100–256 MiB） | 每个 Pod 多一个 `istio-proxy`（~50–120 MiB/Pod）+ `istiod` |
| **典型企业落地方案** | 公有云新建业务入口首选 | 存量 K8s / 私有云入门灰度首选 | **多语言微服务、金融/强合规零信任、复杂灰度演练** |

> **一句话记忆**：**入口分流靠 Gateway API / NGINX Ingress，内部互调的加密、灰度与熔断靠 Istio**。真实企业常常把两者串联——网关把流量接进大楼，Istio 管好楼内几百个微服务之间的每一次握手。

![GKE Gateway API vs NGINX Ingress vs Istio 全景选型指南](../docs/images/19g_ingress_vs_gatewayapi_vs_istio_guide.png)

> **红框 ①②③ 导读**：① **左列 GKE Gateway API**：公有云新建业务南北向入口首选，原生 `HTTPRoute` 无私有注解锁定；② **中列 NGINX Ingress Canary**：跨云/物理机存量事实标准，注意 Header 注解的 `never` 穿透陷阱；③ **右列 Istio Service Mesh**：聚焦东西向零信任 `STRICT mTLS`、精细连接池限流与熔断，零业务代码侵入。

### 1.3 本册实验的资源水位核算（先算账再部署！）

在默认推荐的 **`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`）** 节点池上（实际可分配约 `~11.8 GiB`），第 19 册 `traffic` 模块的实测开销非常轻量：

| 组件 | 命名空间 | 副本数 | 典型 CPU / 内存占用 | 是否占用公网 IP |
| --- | --- | :---: | --- | :---: |
| `ingress-nginx-controller` | `ingress-nginx` | 1 | `~100m / ~150 MiB` | **是（+1，达到 `4/4` 上限！）** |
| `istiod` | `istio-system` | 1 | `~100–500m / ~300–500 MiB` | 否（`ClusterIP`） |
| `istio-ingressgateway` | `istio-system` | 1 | `~50m / ~80 MiB` | **否（强制改 `ClusterIP`！）** |
| `istio-egressgateway` | `istio-system` | 1 | `~50m / ~80 MiB` | 否（`ClusterIP`） |
| `prometheus`（网格配套） | `istio-system` | 1 | `~100m / ~300 MiB` | 否（`ClusterIP`） |
| `kiali` | `istio-system` | 1 | `~50m / ~150 MiB` | 否（`ClusterIP`） |
| `mesh-api-v1/v2` + `mesh-caller` | `kubeforge-mesh` | 3 | 各含 `istio-proxy`，单 Pod `~80–150 MiB` | 否（`ClusterIP`） |

合计约 **`~1.8 GiB（工作集口径）` 内存请求**（峰值 `~2.5 GiB`），对 `standard`（`16 GiB RAM`）节点池来说轻松无压力——**真正的瓶颈不是内存，而是 GCP 的 4 个区域公网 IPv4 配额**（见第三章！）。

---

> [!TIP] **本地 `kubeadm` ↔ 公有云 `GKE` 迁移速查（LoadBalancer 暴露）**
> - 本地 `kubeadm` 创建 `type: LoadBalancer` Service 会一直卡在 **`EXTERNAL-IP <pending>`**，必须自装 **MetalLB** 并配置 `IPAddressPool` / `L2Advertisement`；
> - GKE 自动对接云端 Forwarding Rule 分配真实公网 IP，但务必严盯区域配额（如 `us-central1` 默认 **`4/4` 公网 IPv4 上限**），本册 `ingress-nginx` 占用第 4 个后 Istio 网关须改为 `ClusterIP`！

## 二、实战上半场：NGINX Ingress Canary 三大注解优先级与真实压测复盘

### 2.1 生活类比：火车站进站的三级优先通道

想象 `kubeforge-nginx-primary` 是开往 **旧版车厢（`v2.2.0`）** 的普通通道，`kubeforge-nginx-canary` 是开往 **新版试乘车厢（`v2.2.0-canary`）** 的体验通道。NGINX Ingress 控制器每次收到 `/api` 请求，都会严格按**“从 VIP 到抽奖”**的固定顺序判断把你送去哪节车厢：

```mermaid
flowchart TD
    REQ["收到 HTTP 请求: Host=kubeforge.local, Path=/api"] --> H{"① 检查请求头<br/>canary-by-header: X-Canary"}
    H -- "值匹配 canary-by-header-value<br/>(本例 = always)" --> C1["100% 路由至 Canary<br/>(kubeforge-go-canary)"]
    H -- "未命中" --> CK{"② 检查 Cookie<br/>canary-by-cookie: canary"}
    CK -- "canary=always" --> C1
    CK -- "canary=never" --> P1["100% 路由至 Primary<br/>(kubeforge-go)"]
    CK -- "缺失/其他值" --> W{"③ 按权重随机分流<br/>canary-weight: 20"}
    W -- "20% 概率" --> C1
    W -- "80% 概率" --> P1
```

| 优先级 | 注解名称 | 典型配置 | 命中效果 | 典型业务场景 |
| :---: | --- | --- | --- | --- |
| **1（最高）** | `canary-by-header` (+ `canary-by-header-value` / `pattern`) | `X-Canary: always` | 匹配则强制走 Canary（**小心下方 `never` 陷阱！**） | 内部研发/QA 定向验收、自动化冒烟测试 |
| **2（次高）** | `canary-by-cookie` | `canary=always` 或 `never` | 固定值 `always` 走 Canary、`never` 走 Primary | 前端浏览器内测开关、按会话灰度粘性 |
| **3（兜底）** | `canary-weight` (+ `canary-weight-total`，默认 `100`) | `"20"` | 无 Header/Cookie 强匹配时按比例随机分流 | 逐步放量（1% → 5% → 20% → 50% → 100%） |

> **关键规则（面试常考）**：
> 1. 同一 `Host + Path` 下，**Canary Ingress 必须配对一个已存在的 Primary Ingress**（同 `ingressClassName: nginx`、同 `host: kubeforge.local`、同 `path: /api`），且必须先声明 `nginx.ingress.kubernetes.io/canary: "true"`；
> 2. **Canary Ingress 不会生成第二套独立域名规则**，控制器会自动把它的后端规则“合并”进 Primary 的 `location /api` upstream 逻辑里；
> 3. **Cookie 注解仅认字面值 `"always"` 与 `"never"`**（其它值直接忽略并落入权重）；而 Header 注解的行为取决于你是否额外设置了 `canary-by-header-value`（下文真实踩坑带你亲眼看穿！）。

![NGINX Ingress Canary 三级优先级与 never 穿透流程图](../docs/images/19b_nginx_canary_priority_flowchart.png)

> **红框 ①②③ 导读**：① **红标 ①（`canary-by-header`）**：最高优先级，但一旦显式设置了 `canary-by-header-value: "always"`，传入 `never` 会因不匹配直接穿透；② **红标 ②（`canary-by-cookie`）**：仅认字面值 `always` 或 `never`，可作为逃生粘性兜底；③ **红标 ③（`canary-weight: "20"`）**：前两级均未命中时按概率抽奖分流（实测 25 次中 6 次进灰度）。

![NGINX Ingress Canary 注解优先级（Header > Cookie > Weight）决策全景流](../docs/images/19n_canary_precedence_header_cookie_weight.png)

**看图导览与操作要点**
- **沿着中轴自上而下判读**：请求先过 `Header`（①→②），未命中才落入 `Cookie`（③），最后才由 `Weight`（④）按 `80/20` 概率分流；
- **看懂红线穿透分支**：只要 YAML 里保留 `canary-by-header-value: "always"`，传入 `X-Canary: never` 就会被视为“未命中”并沿红线穿透到下方权重；
- **牢记左右出口差异**：`Cookie` 支持原生二元语义（`canary=never` 强回 `Primary`、`canary=always` 粘在 `Canary`），如需严格规则序请迁往 Gateway API 或 Istio `VirtualService`。

### 2.2 逐行精讲：Primary 与 Canary 真实清单

**清单 1：主版本入口** [`labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml`](../labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml)

```yaml
apiVersion: networking.k8s.io/v1        # 标准 K8s Ingress API
kind: Ingress
metadata:
  name: kubeforge-nginx-primary         # 主入口对象名
  namespace: kubeforge                  # 与 kubeforge-go / frontend 同命名空间
spec:
  ingressClassName: nginx               # 指定由 ingress-nginx 控制器接管（而非 GCE Ingress！）
  rules:
    - host: kubeforge.local             # 基于 Host 头路由（测试时可用 curl -H "Host: kubeforge.local"）
      http:
        paths:
          - path: /api                  # API 请求转发到稳定版 Go 后端
            pathType: Prefix
            backend:
              service:
                name: kubeforge-go      # 主版本 Service（v2.2.0）
                port:
                  number: 80
          - path: /                     # 根路径转发到 Nginx 前端
            pathType: Prefix
            backend:
              service:
                name: kubeforge-frontend
                port:
                  number: 80
```

**清单 2：金丝雀灰度入口** [`labs/06-traffic-istio-nginx/nginx-ingress-canary.yaml`](../labs/06-traffic-istio-nginx/nginx-ingress-canary.yaml)

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: kubeforge-nginx-canary
  namespace: kubeforge
  annotations:
    # 必须开启！告诉 ingress-nginx 这不是独立站点，而是同 Host+Path 的灰度分支
    nginx.ingress.kubernetes.io/canary: "true"
    # 优先级 1：按请求头路由（X-Canary: always -> 100% 进 canary）
    nginx.ingress.kubernetes.io/canary-by-header: "X-Canary"
    # [注意] 关键细节！一旦显式设置了 value="always"，controller 只把 "always" 视作强制 canary；
    #    传入 "never" 会因为不等于 "always" 而直接穿透到下面的 canary-weight: "20"！
    nginx.ingress.kubernetes.io/canary-by-header-value: "always"
    # 优先级 2：按 Cookie 路由（仅支持 canary=always / canary=never）
    nginx.ingress.kubernetes.io/canary-by-cookie: "canary"
    # 优先级 3：兜底权重分流（20% 普通流量进入 canary）
    nginx.ingress.kubernetes.io/canary-weight: "20"
spec:
  ingressClassName: nginx               # 必须与 primary 保持一致！
  rules:
    - host: kubeforge.local             # 必须与 primary 的 host 保持一致！
      http:
        paths:
          - path: /api                  # 仅灰度 /api，前端 / 保持不动
            pathType: Prefix
            backend:
              service:
                name: kubeforge-go-canary   # 金丝雀版本 Service（v2.2.0-canary）
                port:
                  number: 80
```

### 2.3 手把手部署与验证步骤

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 添加官方仓库并安装 ingress-nginx（会向 GCP 申请 1 个 Regional LoadBalancer 公网 IP！）
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx --force-update
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  -n ingress-nginx --create-namespace \
  --set controller.service.type=LoadBalancer \
  --wait

# 2. 部署 Primary 与 Canary 两条 Ingress
kubectl apply -f ~/k8s-learn-gcp/labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml
kubectl apply -f ~/k8s-learn-gcp/labs/06-traffic-istio-nginx/nginx-ingress-canary.yaml

# 3. 获取分配到的外部 LB IP（本轮实测为 146.148.61.190）
LB_IP=$(kubectl -n ingress-nginx get svc ingress-nginx-controller \
  -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
echo "NGINX_INGRESS_LB_IP=${LB_IP}"

# 4. 观察两条 Ingress 是否共用同一个 ADDRESS
kubectl -n kubeforge get ingress
```

> **提示**：你也可以直接运行仓库一键脚本 `bash ~/k8s-learn-gcp/scripts/lab_profile.sh up traffic` 自动完成上述第 1~2 步（它会提示你后续手工装 Istio 并应用网格 YAML）。

执行三组分流验证命令：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 测试 1：强制 Header 命中 Canary（预期 5/5 都是 v2.2.0-canary）
for i in 1 2 3 4 5; do
  curl -s -H "Host: kubeforge.local" -H "X-Canary: always" \
    "http://${LB_IP}/api/items" | jq -r '.version'
done

# 测试 2：传入 X-Canary: never（观察本轮注解组合的真实行为！）
for i in 1 2 3 4 5; do
  curl -s -H "Host: kubeforge.local" -H "X-Canary: never" \
    "http://${LB_IP}/api/items" | jq -r '.version'
done

# 测试 3：普通流量 25 次，统计版本分布（预期 ~80% v2.2.0 / ~20% v2.2.0-canary）
for i in $(seq 1 25); do
  curl -s -H "Host: kubeforge.local" "http://${LB_IP}/api/items" | jq -r '.version'
done | sort | uniq -c
```

### 2.4 真实 GCP LB `146.148.61.190` 实测证据判读

以下输出摘自真实云上证据 [`evidence/27-nginx-canary-istio.txt`](../evidence/27-nginx-canary-istio.txt)：

![evidence/27 NGINX Canary 三组实测 curl 输出标注](../docs/images/19d_live_canary_curl_19_6_evidence_annotated.png)

> **红框 ①②③ 导读**：① **红框 ①（Test 1：`always`）**：`5/5` 全部精确返回 `v2.2.0-canary`；② **红框 ②（Test 2：`never` 穿透现场）**：5 次里竟然有 2 次漏入 `v2.2.0-canary`，直接印证了 `canary-by-header-value: "always"` 导致的穿透陷阱；③ **红框 ③/④（Test 3 概率分布与共享 LB）**：`19` 次稳版 / `6` 次灰度符合二项分布（`+0.5σ`），Primary 与 Canary 共用同一个 `146.148.61.190` 外部 IP。

```text
NGINX_INGRESS_LB_IP=146.148.61.190
External LB ready on attempt 1: http://146.148.61.190
--- Test 1: X-Canary: always (expect 100% v2.2.0-canary) ---
v2.2.0-canary
v2.2.0-canary
v2.2.0-canary
v2.2.0-canary
v2.2.0-canary
--- Test 2: X-Canary: never (expect 100% v2.2.0 stable) ---
v2.2.0
v2.2.0
v2.2.0-canary
v2.2.0
v2.2.0-canary
--- Test 3: Regular 25 requests (expect ~80/20 split) ---
     19 v2.2.0
      6 v2.2.0-canary
--- Check ingress-nginx pods & ingresses ---
NAME                                           READY   STATUS    RESTARTS   AGE
pod/ingress-nginx-controller-84ff9977b-m9n4b   1/1     Running   0          3m6s

NAME                                         TYPE           CLUSTER-IP    EXTERNAL-IP      PORT(S)                      AGE
service/ingress-nginx-controller             LoadBalancer   10.30.1.165   146.148.61.190   80:30630/TCP,443:30769/TCP   3m6s
service/ingress-nginx-controller-admission   ClusterIP      10.30.8.205   <none>           443/TCP                      3m6s
NAME                      CLASS   HOSTS             ADDRESS          PORTS   AGE
kubeforge-nginx-canary    nginx   kubeforge.local   146.148.61.190   80      2m13s
kubeforge-nginx-primary   nginx   kubeforge.local   146.148.61.190   80      2m13s
```

逐项硬核核验：

1. **Test 1（`X-Canary: always`）**：**5 / 5（100%）** 精准命中 `v2.2.0-canary` —— 说明 `canary-by-header` 优先级与目标 Service 绑定完全正确。
2. **Test 3（25 次普通流量）**：实测 **19 次 `v2.2.0`（76%） / 6 次 `v2.2.0-canary`（24%）**。数学验算：在 `n=25, p=0.2` 的二项分布下，期望值是 `5` 次，标准差 `σ = √(25×0.2×0.8) = 2` 次，`6` 次距离期望值仅 `+0.5σ`，属于完全健康的随机权重分流！
3. **共享地址**：`kubeforge-nginx-canary` 与 `kubeforge-nginx-primary` 的 `ADDRESS` 均为 **`146.148.61.190`**，证明只创建了 1 台云端 LoadBalancer。

![【集群实拍标注】NGINX Ingress Canary 权重与 X-Canary Header 灰度实测（34.67.193.3）](../docs/images/19l_real_nginx_canary_verify.png)

**实拍点按与核验要点（对齐 [`evidence/32-wi-and-canary-live.txt`](../evidence/32-wi-and-canary-live.txt)）**
- **为什么 IP 与权重和上一节 `146.148.61.190` 不同？**：这两组记录来自 **两次独立的集群重建轮次**——上一节 `evidence/27` 为早期轮次临时 LB IP **`146.148.61.190`**（配置权重 **`20%`**，25 次命中 6 次），本实拍 `19l` 与 `evidence/32` 为后续全栈复测轮次重新分配的临时 LB IP **`34.67.193.3`**（配置权重 **`10%`**，`canary10`），两次均为动态 ephemeral IP，销毁重建后都会重新分配。
- **核验双 Ingress 共享 IP**：`kubectl -n kubeforge get ingress` 显示 `kubeforge-nginx-canary` 与 `kubeforge-nginx-primary` 共同绑定 `34.67.193.3`（`Host: kubeforge.local`），证明仅占用 1 个 LoadBalancer IP；
- **常规流量按权重分流**：连续发起 10 次普通请求，第 1 次命中 `canary10`（`backend=memory`），其余 9 次命中 `v3-enterprise`（`backend=redis`），精准贴合 `10%` 小样本分布；
- **Header 强制灰度 5/5 命中**：携带 `-H 'X-Canary: always'` 的 5 次请求 **5/5** 全部落入 `canary10`（`backend=memory`）；下方**字段与结构拆解图**补充对比 `never` 穿透陷阱与 `Cookie` 优先级。

![NGINX Ingress Header / Cookie / Weight 灰度切流与 curl 对比（字段与结构拆解图）](../docs/images/19l_nginx_canary_headers_test_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**
- **先核顶部三张 KPI 卡**：对照 `evidence/27` 实测结果，`always` 5/5 全进灰度、`never` 3/2 发生穿透、普通 25 次流量为 `19 v2.2.0 / 6 v2.2.0-canary`；
- **高亮行就是上线高危坑**：Test 2 行标红提醒切勿把 `X-Canary: never` 当作强制逃生开关（需先删除 `canary-by-header-value` 才生效）；
- **直接照抄底部 `curl` 命令验收**：每次切流同时带上 `Host: kubeforge.local` 并用 `Cookie: canary=never` 验证二元逃生逻辑。

### 2.5 真实踩坑深度复盘 #1：为什么 `X-Canary: never` 竟有 2 次落入 `v2.2.0-canary`？

我们故意保留了 `Test 2` 那段“不完美”的真实输出！**如果你在生产里把 `X-Canary: never` 当作“出故障 VIP 客户绝对逃生开关”，照着当前 YAML 上线就会直接翻车！**

**根本原因（看懂 `ingress-nginx` 控制器 Lua 分支逻辑）**：

- 当你 **只写** `canary-by-header: "X-Canary"`（**不写** `canary-by-header-value`）时，控制器进入默认布尔语义：
  - `"always"` → **强制 100% 进 Canary**
  - `"never"` → **强制 100% 回 Primary（直接跳过 Cookie 与 Weight！）**
  - 其它值 / 缺失 → 继续往下判 Cookie 与 Weight
- 当你 **同时写了** `canary-by-header-value: "always"` 时，控制器切换为“**自定义单值匹配模式**”：它只把 Header 精确等于 `"always"` 的请求送往 Canary；遇到 `"never"` 时，判断为「**不等于 `"always"`，视为未命中**」，于是**继续 fall-through（穿透）到下面的 `canary-by-cookie`（空）和 `canary-weight: "20"`**！因此大约 20% 的 `X-Canary: never` 请求（小样本 5 次里恰好随机中了 2 次）还是被丢进了 Canary！

**3 种严格精确匹配写法（按推荐程度排序）**：

**写法 A（最简修复 — 删除 `canary-by-header-value`，启用原生 `always`/`never` 语义）**：

```yaml
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-by-header: "X-Canary"
    # 删除 canary-by-header-value！这样 always -> 100% canary，never -> 100% primary（绝不落入 weight）
    nginx.ingress.kubernetes.io/canary-by-cookie: "canary"
    nginx.ingress.kubernetes.io/canary-weight: "20"
```

**写法 B（需要自定义值如 `beta`/`vip` 时，用正则 `canary-by-header-pattern` + 显式 Cookie/多分支配合）**：

> 注意：`canary-by-header-pattern` 同样是“命中进 Canary、不命中穿透权重”。如果业务强要求“带某个自定义头值 **绝对不进灰度**”，请使用 **写法 C** 或在 `canary-by-cookie: "canary"` 中下发 `canary=never`，或在 NGINX `configuration-snippet` 里显式拦截（部分受限集群禁用 snippet）。

**写法 C（生产终极推荐 — 改用 Istio `VirtualService` 或 Gateway API `HTTPRoute` 显式规则序）**：

```yaml
# 在 Istio VirtualService 中把 "never -> v1" 规则写在最前面，从根源杜绝穿透！
  http:
    - match:
        - headers:
            x-canary:
              exact: "never"
      route:
        - destination: { host: mesh-api, subset: v1 }
    - match:
        - headers:
            x-canary:
              exact: "always"
      route:
        - destination: { host: mesh-api, subset: v2 }
    - route:
        - destination: { host: mesh-api, subset: v1 }
          weight: 80
        - destination: { host: mesh-api, subset: v2 }
          weight: 20
```

**测试补充（Cookie 灰度命令行验真）**：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# Cookie=always 应 100% 进 canary；Cookie=never 应 100% 回 primary（即使同时设置了 header-value！）
curl -s -H "Host: kubeforge.local" -H "Cookie: canary=always" "http://${LB_IP}/api/items" | jq -r '.version'
curl -s -H "Host: kubeforge.local" -H "Cookie: canary=never"  "http://${LB_IP}/api/items" | jq -r '.version'
```

---

## 三、实战下半场硬坑预警：GCP 区域 4 IP 配额硬坑与 Istio `1.24.2` 部署

### 3.1 真实踩坑深度复盘 #2：`4/4` 区域公网 IP 配额锁死！

很多同学照着 Istio 官方文档敲完 `istioctl install --set profile=demo -y`，转头发现 `service/istio-ingressgateway` 永久停在 **`EXTERNAL-IP: <pending>`**，查事件一看报 GCP `QUOTA_EXCEEDED: Quota 'IN_USE_ADDRESSES' exceeded. Limit: 4.0 in region us-central1`。

让我们用第 00 册查到的真实配额算清这笔铁账：

| 占用对象 | 区域公网 IPv4 数量 | 累计占用 | 状态说明 |
| --- | :---: | :---: | --- |
| 管理机 `k8s-mgr` | **1** | 1 / 4 | `e2-medium` 临时公网 IP |
| GKE Worker 节点（`2` 台公有节点，`standard` 或 `fullstack` 同理） | **2** | 3 / 4 | 公有节点池每台节点 1 个临时 IP |
| `ingress-nginx-controller` LoadBalancer | **1** | **4 / 4** | **`146.148.61.190` — 配额已彻底吃满！** |
| 默认 `istio-ingressgateway` LoadBalancer | **+1** | **5 / 4 [禁止]** | **触发 `IN_USE_ADDRESSES` 硬拦截，永久 `<pending>`！** |

![GCP 区域公网 IP 4/4 配额硬坑与 ClusterIP 破局对照](../docs/images/19c_gcp_regional_ip_quota_4of4_pitfall.png)

> **红框 ①②③ 导读**：① **左列（4/4 配额账）**：`k8s-mgr (1)` + `GKE 节点 (2)` + `ingress-nginx LB (1)` 已经彻底吃满 `us-central1` 免费试用上限；② **中列（默认失败）**：按官方文档装 `demo` profile 会触发第 5 个 IP 申请并永久 `<pending>`；③ **右列（破局方案）**：加 `--set values.gateways.istio-ingressgateway.type=ClusterIP` 零阻塞省钱落地，同时列出生产外露三条正路。

> **零基础必懂的工程智慧**：
> 本实验里 **南北向入口** 已经交给 `ingress-nginx`（`146.148.61.190`）演示完成，**Istio 重点演示的是东西向服务网格（`mesh-caller → mesh-api`）**。因此安装 Istio `demo` profile 时，**必须** 传入 `--set values.gateways.istio-ingressgateway.type=ClusterIP`！这样既省下第 5 个公网 IP（绕开 4/4 配额死锁），又额外省掉约 `$18/月` 的云端 LB 费用！

**如果生产环境真的想让外部流量进 `istio-ingressgateway` 怎么办？**
1. 在 GCP 控制台 `IAM 和管理 → 配额` 申请提升 `IN_USE_ADDRESSES`（例如提到 8–16）；
2. 或开启 GKE **Private Nodes + Cloud NAT**，节点不再独占公网 IP，腾出配额给 LB；
3. 或保留 `istio-ingressgateway` 为 `ClusterIP` / `NodePort`，由前置网关（如 Gateway API / NGINX Ingress）统一反代进来。

![区域外部 IP 4/4 配额撞墙与 ClusterIP 修复四步 SOP](../docs/images/19o_ip_quota_4of4_clusterip_fix_step.png)

**看图导览与操作要点**
- **第 1–2 步先定位再算账**：先用 `describe svc istio-ingressgateway` 确认报错 `IN_USE_ADDRESSES exceeded`，再用 `gcloud compute addresses list` 核清 `1 + 2 + 1 = 4/4` 已满；
- **第 3 步一条参数破局**：安装 Istio `1.24.2` 时务必加上 `--set values.gateways.istio-ingressgateway.type=ClusterIP`，零提额跳过第 5 个公网 LB；
- **第 4 步验收并防遗留账单**：确认 `EXTERNAL-IP` 显示 `<none>`（省下约 `$18/月`），下课后执行 `lab_profile.sh down traffic` 释放第 4/4 个 IP。

### 3.2 安装 Istio `1.24.2`（`demo` profile + `ClusterIP`）与配套 Kiali/Prometheus

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 下载 Istio 1.24.2（Linux amd64）
cd ~/k8s-learn-gcp
curl -L https://istio.io/downloadIstio | ISTIO_VERSION=1.24.2 TARGET_ARCH=x86_64 sh -
export PATH="$PATH:$(pwd)/istio-1.24.2/bin"

# 2. 安装前环境预检（必做习惯！）
istioctl x precheck

# 3. 关键参数：使用 demo profile 并强制把 istio-ingressgateway 设为 ClusterIP，省下第 5 个公网 IP！
istioctl install --set profile=demo \
  --set values.gateways.istio-ingressgateway.type=ClusterIP \
  -y

# 4. 安装 Istio 官方 addons：Prometheus（采集网格指标）与 Kiali（拓扑可视化面板）
kubectl apply -f istio-1.24.2/samples/addons/prometheus.yaml
kubectl apply -f istio-1.24.2/samples/addons/kiali.yaml

# 5. 等待控制面与 Kiali 就绪
kubectl -n istio-system rollout status deploy/istiod --timeout=180s
kubectl -n istio-system rollout status deploy/kiali --timeout=180s
```

对照真实输出 [`evidence/27-nginx-canary-istio.txt`](../evidence/27-nginx-canary-istio.txt) 逐行检查：

```text
WARNING: Istio 1.24.0 may be out of support (EOL) already: see https://istio.io/latest/docs/releases/supported-releases/ for supported releases

- Processing resources for Istio core.
✔ Istio core installed ⛵️
- Processing resources for Istiod.
✔ Istiod installed [控制面]
- Processing resources for CNI, Egress gateways, Ingress gateways.
✔ Egress gateways installed [入口]
✔ CNI installed [代理]
✔ Ingress gateways installed [出口]
✔ Installation complete
```

> **版本坦诚说明**：安装器输出了一条 `WARNING: Istio 1.24.0 may be out of support (EOL) already` 提示（本轮验证日期为 `2026-12-22`，1.24 线已过官方维护窗）。**教学实验保持锁死 `1.24.2` 可复现全部 YAML**；若用于真实生产集群新建项目，请替换为当前 [Istio Supported Releases](https://istio.io/latest/docs/releases/supported-releases/) 维护中的 LTS 分支，并定期做金丝雀控制面升级（`istioctl install --set revision=canary`）。

检查 `istio-system` 运行态（对齐真实证据）：

```text
NAME                                        READY   STATUS    RESTARTS   AGE
pod/istio-egressgateway-dcfc487d8-5mjrm     1/1     Running   0          88s
pod/istio-ingressgateway-65fb558c56-q4rnx   1/1     Running   0          88s
pod/istiod-bbd5c7c9-lsh64                   1/1     Running   0          101s
pod/kiali-56dd7fcc6d-lqsz7                  1/1     Running   0          72s
pod/prometheus-bf574f5cb-tlmrw              2/2     Running   0          77s

NAME                           TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)                                        AGE
service/istio-egressgateway    ClusterIP   10.30.12.185   <none>        80/TCP,443/TCP                                 90s
service/istio-ingressgateway   ClusterIP   10.30.4.106    <none>        15021/TCP,80/TCP,443/TCP,31400/TCP,15443/TCP   89s
service/istiod                 ClusterIP   10.30.2.253    <none>        15010/TCP,15012/TCP,443/TCP,15014/TCP          101s
service/kiali                  ClusterIP   10.30.5.147    <none>        20001/TCP,9090/TCP                             72s
service/prometheus             ClusterIP   10.30.15.142   <none>        9090/TCP                                       77s
```

注意看两个极具含金量的细节：
- `service/istio-ingressgateway` 的 `TYPE` 稳稳显示 **`ClusterIP`**、`EXTERNAL-IP` 为 **`<none>`** —— 成功避开 GCP 4 IP 硬坑！
- `pod/prometheus` 之所以是 `2/2`（含 `prometheus` + `configmap-reload` sidecar），而 `istiod`、`kiali`、`ingressgateway` 都是 `1/1`，是因为 `istio-system` 命名空间**未**开启 Sidecar 注入（避免控制面套娃劫持自己！）。

---

## 四、Istio 服务网格内核深潜：Envoy Sidecar `iptables` 劫持、mTLS 与熔断

### 4.1 生活类比：每个工位门口的「隐形翻译官兼保镖」

当你在 `Namespace kubeforge-mesh` 上贴了标签 `istio-injection: enabled` 后，每当有新 Pod 创建，`istiod` 的 **Mutating Admission Webhook** 就会趁 Kubernetes 保存 Pod 对象前，自动往里塞进两个隐藏组件：
1. **InitContainer `istio-init`**（或开启 `istio-cni` 时由节点 CNI 代劳）：修改 Pod 网络命名空间里的 `iptables` 规则（设好“拦截网”）；
2. **Sidecar 容器 `istio-proxy`**（底层是 C++ 高性能代理 **Envoy**，以 **`UID 1337`** 运行）：接管所有进出业务容器的 TCP/HTTP 流量。

这就像公司给每位员工工位装了一道隐形安检门：**业务代码只管 `curl http://mesh-api:8080/`**，根本不知道对面是谁、有没有加密、该去 v1 还是 v2——门口的 Envoy 帮它把「加密握手、选版本、记指标、断路保护」全干完了！

### 4.2 `iptables` 流量劫持逐跳全流程（面试高频白板题！）

```text
  [mesh-caller Pod (同一网络命名空间 netns)]        [mesh-api-v1 Pod (同一网络命名空间 netns)]
  ┌─────────────────────────────────────────┐       ┌─────────────────────────────────────────┐
  │ 1. curl 容器 (app UID≠1337)             │       │ 6. app 容器 (:8080 明文HTTP接收!)       │
  │    请求 http://mesh-api:8080/           │       │    业务代码以为对方是直连明文           │
  └──────────────────┬──────────────────────┘       └──────────────────▲──────────────────────┘
                     │ 2. 出站流量命中 iptables                        │ 5. Envoy 解密 mTLS 后
                     │    ISTIO_OUTPUT (UID≠1337)                      │    经 loopback 发往 :8080
                     │    REDIRECT → 15001                             │
  ┌──────────────────▼──────────────────────┐       ┌──────────────────┴──────────────────────┐
  │ 3. Envoy (istio-proxy, UID=1337)        │       │ 4. 入站流量命中 iptables                │
  │    • 查 xDS 路由表: 80% v1 / 20% v2     │──────▶│    ISTIO_INBOUND → REDIRECT 15006       │
  │    • 查目标地址并做负载均衡             │ mTLS  │    • Envoy 校验证书(STRICT mTLS!)       │
  │    • 发起双向 TLS 握手 (带 SPIFFE 证书) │ 加密  │    • 上报 Prometheus 指标               │
  │    • 因 UID=1337，iptables 放行不死循环 │       │                                         │
  └─────────────────────────────────────────┘       └─────────────────────────────────────────┘
```

**面试必答 4 个精准数字**：
- **`15001`**：Envoy **出站（Outbound）** 拦截端口；
- **`15006`**：Envoy **入站（Inbound）** 拦截端口；
- **`15021`**：Envoy **健康检查** 端口（`istiod` 会改写 kubelet 探针走它或排除排除项）；
- **`UID 1337`**：`istio-proxy` 进程的固定用户 ID —— **`iptables` 规则里靠 `-m owner --uid-owner 1337 -j RETURN` 防止 Envoy 发出的包再次被自己劫持形成无限死循环！**

> **提示**：我们本轮安装的 `demo` profile 同时启用了 `istio-cni`（`✔ CNI installed`），它把“修改 Pod `iptables`”的权限从业务 Pod 的 `NET_ADMIN/NET_RAW` 特权 initContainer 收敛到了节点级 `DaemonSet`，**安全性比传统 `istio-init` 更高**，符合零信任最佳实践！

![Istio Envoy Sidecar iptables 劫持与 STRICT mTLS 数据面](../docs/images/19e_istio_envoy_iptables_mtls_datapath.png)

> **红框 ①②③ 导读**：① **红标 ①–③（出站 `mesh-caller`）**：业务容器发往 `mesh-api:8080` 的明文包被 `ISTIO_OUTPUT` 透明劫持到 Envoy **`15001`** 端口，Envoy 进程因 `UID 1337` 命中 `RETURN` 规则防止无限死循环；② **中间绿色连线（`STRICT mTLS`）**：两台 Envoy 使用 `istiod` 签发的 SPIFFE 短期证书完成双向 TLS 加密握手；③ **红标 ④–⑥（入站 `mesh-api-v1`）**：`ISTIO_INBOUND` 将密文导入 **`15006`** 解密验签后经 `loopback` 转交业务 `:8080`。

![Istio 1.24.2 控制面与双 Worker Envoy Sidecar 物理拓扑](../docs/images/19m_envoy_sidecar_2worker_topology.png)

**看图导览与操作要点**
- **看懂四列节点职责分工**：`k8s-mgr`（IP `#1/4`）只跑 `istioctl` 与 `:20001` 隧道，`worker-node-1/2`（IP `#2/#3`）承载控制面与业务双容器 Pod，`ingress-nginx` 占第 `#4/4` 个公网 IP；
- **核对 `READY` 容器数差异**：`istio-system` 未开注入故 `istiod` / `kiali` / 网关为 `1/1`（`prometheus` 自带 reload 为 `2/2`），`kubeforge-mesh` 业务 Pod 全为 `2/2`（业务 + Envoy）；
- **留意底部 `DaemonSet` 横条**：`istio-cni-node` 在节点级统一写入 `iptables` 劫持规则（`15001` 出站 / `15006` 入站 / `15021` 探针 / `UID 1337` 放行），避免业务 Pod 提权。

### 4.3 逐行精讲：[`labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml`](../labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml)

这份真实清单共包含 8 个核心对象，完整覆盖「自动注入 → 服务部署 → 零信任 mTLS → 熔断/连接池 → Header/权重路由」闭环：

```yaml
# ① 命名空间开启 Sidecar 自动注入开关
apiVersion: v1
kind: Namespace
metadata:
  name: kubeforge-mesh
  labels:
    istio-injection: enabled            # 关键标签！缺了它新建 Pod 会是 1/1 而非 2/2
---
# ② 业务后端 v1（稳定版）—— 注意与 v2 复用同一份镜像，靠 APP_VERSION 区分身份
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mesh-api-v1
  namespace: kubeforge-mesh
spec:
  replicas: 1
  selector:
    matchLabels: { app: mesh-api, version: v1 }
  template:
    metadata:
      labels: { app: mesh-api, version: v1 }  # version: v1 被下方 DestinationRule subset 引用！
    spec:
      containers:
        - name: app
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0
          env:
            - { name: APP_VERSION, value: "v1-stable" }
            - { name: ENABLE_DEBUG_FAULT, value: "false" }
          ports: [{ containerPort: 8080 }]
          resources:
            requests: { cpu: 25m, memory: 32Mi }
            limits: { cpu: 150m, memory: 64Mi }
---
# ③ 业务后端 v2（灰度版）
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mesh-api-v2
  namespace: kubeforge-mesh
spec:
  replicas: 1
  selector:
    matchLabels: { app: mesh-api, version: v2 }
  template:
    metadata:
      labels: { app: mesh-api, version: v2 }  # version: v2 对应 subset: v2
    spec:
      containers:
        - name: app
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0
          env:
            - { name: APP_VERSION, value: "v2-canary" }
            - { name: ENABLE_DEBUG_FAULT, value: "false" }
          ports: [{ containerPort: 8080 }]
          resources:
            requests: { cpu: 25m, memory: 32Mi }
            limits: { cpu: 150m, memory: 64Mi }
---
# ④ 统一逻辑 Service —— 只匹配 app: mesh-api（同时覆盖 v1 与 v2！）
apiVersion: v1
kind: Service
metadata:
  name: mesh-api
  namespace: kubeforge-mesh
  labels: { app: mesh-api }
spec:
  selector: { app: mesh-api }
  ports:
    - { name: http, port: 8080, targetPort: 8080 }  # [注意] 端口名必须以 http 开头，Istio 才识别 L7 HTTP 协议！
---
# ⑤ 持续流量发生器 —— 每秒调用一次 http://mesh-api:8080/（约 ~1 rps）
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mesh-caller
  namespace: kubeforge-mesh
spec:
  replicas: 1
  selector:
    matchLabels: { app: mesh-caller }
  template:
    metadata:
      labels: { app: mesh-caller }
    spec:
      containers:
        - name: curl
          image: curlimages/curl:8.10.1
          command: ["sh", "-c", "while true; do curl -s http://mesh-api:8080/ >/dev/null || true; sleep 1; done"]
---
# ⑥ 安全策略：命名空间内强制双向 TLS 加密，拒绝一切明文请求！
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default-strict-mtls
  namespace: kubeforge-mesh
spec:
  mtls:
    mode: STRICT                        # 可选：STRICT / PERMISSIVE / DISABLE
---
# ⑦ 目标规则：定义 v1/v2 子集 + 连接池防打爆 + 异常点熔断驱逐
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: mesh-api-dr
  namespace: kubeforge-mesh
spec:
  host: mesh-api                        # 对应 Service 短名（同命名空间）
  trafficPolicy:
    connectionPool:
      http:
        http1MaxPendingRequests: 50     # HTTP 等待队列上限 50，超过直接快速失败（返回 503 UO）防内存打爆
        maxRequestsPerConnection: 10    # 每条长连接最多 10 次请求后轮换，避免粘死单一扩容前的旧 Pod
    outlierDetection:
      consecutive5xxErrors: 3           # 连续 3 次 5xx 错误触发熔断判定
      interval: 10s                     # 每 10 秒做一次健康统计扫描
      baseEjectionTime: 30s             # 首次熔断驱逐 30 秒（再次故障按倍数递增：60s、90s…）
  subsets:
    - name: v1
      labels: { version: v1 }           # 精准筛选 Deployment mesh-api-v1
    - name: v2
      labels: { version: v2 }           # 精准筛选 Deployment mesh-api-v2
---
# ⑧ 虚拟服务：定义 L7 路由顺序（先 Header 精确匹配，再 80/20 权重分流！）
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: mesh-api-vs
  namespace: kubeforge-mesh
spec:
  hosts:
    - mesh-api                          # 匹配发往 mesh-api 的所有请求
  http:
    - match:
        - headers:
            x-canary:                   # Envoy HTTP/2 规范会将 Header 键名转小写，推荐写全小写！
              exact: "always"
      route:
        - destination:
            host: mesh-api
            subset: v2
    - route:
        - destination:
            host: mesh-api
            subset: v1
          weight: 80                    # 80% 流量走 v1
        - destination:
            host: mesh-api
            subset: v2
          weight: 20                    # 20% 流量走 v2（权重之和必须等于 100）
```

> **新手最易忽略的两个黄金细节**：
> 1. **`Service.spec.ports[0].name: http`**：Istio 默认依赖端口名前缀判断协议（`http`/`http2`/`grpc`/`tcp`）。如果写成 `name: web` 或不写名字，Istio 会退化成盲转 **TCP 四层协议**，此时 `VirtualService` 的 Header 匹配和 `80/20` HTTP 路由会静默失效，Kiali 也看不到 `% Success`！
> 2. **`VirtualService` 中的 `x-canary` 建议小写**：HTTP/1.1 头大小写不敏感，但 Istio 内部 / HTTP/2 规范要求匹配键尽量小写 `x-canary`，避免版本兼容坑。

![Istio PeerAuthentication + DestinationRule + VirtualService YAML 解剖](../docs/images/19f_virtualservice_destinationrule_anatomy.png)

> **红框 ①②③ 导读**：① **编号 ①（`PeerAuthentication`）**：命名空间级开启 `STRICT mTLS`，拒绝一切未注入 Sidecar 的明文直连；② **编号 ②（`DestinationRule` 韧性策略）**：连接池超 `50` 排队触发 `UO` 快速失败，连续 `3` 次 `5xx` 触发 `outlierDetection` 摘除坏实例 `30s`（全摘触发 `UH`）；③ **编号 ③–④（`subsets` 与 `VirtualService`）**：先匹配精确头 `x-canary: always` 走 `v2`，再按 `80/20` 分流——务必将 Service 端口名以 `http` 开头。

### 4.4 一键部署与三大硬核特性实测验证

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 部署全部网格资源
kubectl apply -f ~/k8s-learn-gcp/labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml

# 2. 等待三个工作负载全部就绪（注意 READY 列必须是 2/2！）
kubectl -n kubeforge-mesh rollout status deploy/mesh-api-v1 deploy/mesh-api-v2 deploy/mesh-caller --timeout=120s
kubectl -n kubeforge-mesh get pods
kubectl -n kubeforge-mesh get virtualservice,destinationrule,peerauthentication
```

对齐真实云端输出 [`evidence/27-nginx-canary-istio.txt`](../evidence/27-nginx-canary-istio.txt)：

```text
NAME                               READY   STATUS    RESTARTS   AGE
pod/mesh-api-v1-685dbbb8c9-j2bj7   2/2     Running   0          71s
pod/mesh-api-v2-5675d765fd-5pgqq   2/2     Running   0          71s
pod/mesh-caller-5f56ccfb88-sql9v   2/2     Running   0          69s

NAME                                             GATEWAYS   HOSTS          AGE
virtualservice.networking.istio.io/mesh-api-vs              ["mesh-api"]   68s

NAME                                              HOST       AGE
destinationrule.networking.istio.io/mesh-api-dr   mesh-api   68s

NAME                                                       MODE     AGE
peerauthentication.security.istio.io/default-strict-mtls   STRICT   69s
```

**附加实测实验（强烈建议亲手敲一遍，面试吹起来底气十足！）**：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 实验 A：在网格内通过 x-canary: always 精准命中 v2-canary（5/5 必中！）
CALLER=$(kubectl -n kubeforge-mesh get pod -l app=mesh-caller -o jsonpath='{.items[0].metadata.name}')
for i in 1 2 3 4 5; do
  kubectl -n kubeforge-mesh exec "$CALLER" -c curl -- \
    curl -s -H "x-canary: always" http://mesh-api:8080/
  echo
done

# 实验 B：验证 STRICT mTLS 真实生效！从“未注入 Sidecar”的 default 命名空间明文访问应被立即掐断！
kubectl -n default run plain-curl --rm -it --restart=Never --image=curlimages/curl:8.10.1 -- \
  curl -v --max-time 5 http://mesh-api.kubeforge-mesh.svc.cluster.local:8080/
# 预期结果：连接被重置（Recv failure: Connection reset by peer / exit code 56）！

# 实验 C：查看 Envoy 为 mesh-caller 动态生成的路由与证书身份
istioctl proxy-config routes "$CALLER.kubeforge-mesh" --name 8080
istioctl proxy-config secret "$CALLER.kubeforge-mesh" | grep default
```

> **mTLS 平滑迁移小贴士**：老项目上线 Istio 时切忌直接一把梭 `STRICT`！标准做法是先设 **`PERMISSIVE`**（同时接收明文和 mTLS），等 Kiali 上所有入站边全部亮起小锁图标（100% 注入完 Sidecar）后，再切换成 `STRICT`。

![Istio PeerAuthentication DISABLE vs PERMISSIVE vs STRICT 对比矩阵](../docs/images/19p_strict_vs_permissive_mtls_matrix.png)

**看图导览与操作要点**
- **横向对比三列安全边界**：`DISABLE` 纯明文裸奔仅限排查特例，`PERMISSIVE` 双栈兼容明文与 mTLS，`STRICT` 强校 SPIFFE 证书并直接拒绝明文直连；
- **遵循三阶段零断流迁移**：先开 `PERMISSIVE` 并分批重启工作负载注入 Sidecar，等 Kiali 所有边全部亮锁后再按命名空间切至 `STRICT`；
- **记住两个例外放行机制**：kubelet 健康探针经 `15021` Rewrite 自动放行，网格外 Prometheus 抓指标时可配 `portLevelMtls` 单独降级或直接接入网格。

![Istio outlierDetection 熔断器剔除异常实例与自动恢复四步验证 SOP](../docs/images/19q_outlier_circuit_breaker_step.png)

**看图导览与操作要点**
- **第 1 步先核 `mesh-api-dr` 基线**：确认 `connectionPool`（排队上限 `50`）与 `outlierDetection`（连续 `3` 次 `5xx`、`10s` 扫描、首次驱逐 `30s`）已生效；
- **第 2–3 步制造故障看摘除**：在测试沙箱对单一副本触发连续 `5xx`（或改用 `VirtualService` `fault.abort` 注入 500），观察 Envoy 日志里的 `503`/`UH` 与实例剔除状态；
- **第 4 步观察 `30s` 半开恢复**：撤回故障后等待超过 `baseEjectionTime`（`30s`），坏实例会自动重新入池，重复故障则按 `60s`/`90s` 退避冷却。

---

## 五、Kiali 实时灰度观测与红框标注图导读

### 5.1 安全打开 Kiali 控制台

Kiali 运行在 `istio-system` 命名空间且类型为 `ClusterIP`，绝不暴露公网。通过两步安全打通（也可直接使用 `powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User <VM_USER> -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn" -WithOptionalPorts` 一键拉起 `:20001` 等全部可选隧道）：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n istio-system port-forward --address 127.0.0.1 svc/kiali 20001:20001 >/tmp/pf-kiali.log 2>&1 &
```

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --format='value(networkInterfaces[0].accessConfigs[0].natIP)'
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N -L 20001:127.0.0.1:20001 "<VM_USER>@${MGR_IP}"
```

浏览器打开 **`http://127.0.0.1:20001/kiali`** → 左侧点 **`Traffic Graph`** → 顶部下拉框选择 **`Namespace: kubeforge-mesh`**、**`Traffic`**、**`Versioned app graph`**、时间窗 **`Last 1m`**。

### 5.2 真实 Kiali 流量拓扑截图：红框 ①→②→③ 导读

![Istio Kiali 实时灰度与流量拓扑](../docs/images/19a_istio_kiali_topology_annotated.png)

**红框 ①→②→③ 逐项精读**（完全对应真实采样窗口 `Dec 22, 08:49:25 PM ... 08:50:25 PM`）：

1. **红框 ①（调用源 `mesh-caller` — `latest`）**：
   - 图上 `mesh-caller` 紫标方框向右侧发出一条**实心绿线（`1.02 rps`）**指向三角形 Service 节点 `mesh-api`。
   - **它证明什么**：虽然 `mesh-caller` 代码里只是普通 `curl http://mesh-api:8080/`，但因注入了 Envoy Sidecar，所有流量指标都被自动采集上报到了 `istio-system/prometheus`，并经 **mTLS** 加密发往后端。
2. **红框 ②（`VirtualService` 实测 `80/20` 分流：`v1=84.8% / v2=15.2%`）**：
   - 三角形 `mesh-api` 旁挂有紫色分流徽章（代表绑定了 `VirtualService` + `DestinationRule`），向下劈成两条绿色箭头：
     - 上分支 → **`v1`**：**`0.87 rps` / `84.8%`**
     - 下分支 → **`v2`**：**`0.16 rps` / `15.2%`**
   - **细心读者会发现两个“数学小彩蛋”**（正好检验你的 SRE 数据直觉！）：
     - ① 为什么 `0.87 + 0.16 = 1.03`，而总流量写着 `1.02 rps`？那是 Prometheus `rate()` 函数窗口与两位小数四舍五入的正常误差；
     - ② 为什么配置写 `80/20`，图上却是 **`84.8% / 15.2%`**？因为在 `1.02 rps × 60s ≈ 61` 次请求的 1 分钟小样本里，Envoy 随机权重分流的标准误为 `SE = √(0.8×0.2/61) ≈ 5.1%`，`84.8%` 恰好落在均值 **1 个标准差以内**！把时间窗切到 `Last 10m` 或压测提高 QPS，比例就会稳稳收敛到 `80% / 20%`。
3. **红框 ③（右侧 `Current Graph` 面板：全链路 `1.02 rps · 100.00% 成功率 · 0 错误`）**：
   - 顶层摘要显示 `kubeforge-mesh [通过]`、`2 apps (3 versions)`（`mesh-caller` + `mesh-api` 的 v1/v2）、`1 service`、`3 edges`；
   - `Inbound` 选项卡清晰统计：`Total = 1.02`、`% Success = 100.00`、`% Error = 0.00`，下方状态柱全绿 **`OK`**（无 `3xx` / `4xx` / `5xx` / `NR` 无路由响应）。

> **排查神器提醒**：在 Kiali 顶部 **`Display`** 下拉框勾选 **`Security`**，每条边上还会出现一把“小锁图标”，直观证实全链路均处于 **`mTLS STRICT`** 加密态！勾选 **`Response Time (p95)`** 还能一眼发现是不是 `v2` 变慢了。

![【集群实拍标注】Kiali 真实排障现场（Prometheus 命名空间 DNS 失配 no such host）](../docs/images/19h_real_kiali_mtls_graph.png)

**实拍点按与排障要点（真实 GKE 联调踩坑！）**
- **还原报错根因**：Kiali（`istio-system`）默认请求 `http://prometheus.istio-system:9090/api/v1/query`，而本集群 Prometheus 位于 `monitoring` 命名空间，导致 `Traffic Graph` 弹窗报错 `lookup prometheus.istio-system on 10.30.0.10:53: no such host`；
- **标准修复写法**：通过 Helm 参数或 Kiali CR 配置 `external_services.prometheus.url: "http://kube-prom-stack-kube-prome-prometheus.monitoring:9090"`，重启 Kiali Pod 后即可恢复拓扑图；
- **与下图对照**：下方**字段与结构拆解图**展示修复后的 `mTLS` 小锁与 `85/15` 拓扑结构拆解，与本张排障实拍互补（也可对照上方已恢复的 `19a` 实时拓扑标注图）。

![Kiali Service Graph 拓扑、mTLS 小锁与 85/15 分流（字段与结构拆解图）](../docs/images/19h_kiali_service_graph_mtls_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**
- **先核地址与视图选择**：确认访问的是本地隧道 `http://127.0.0.1:20001`，左侧进入 `Traffic Graph` 并选择 `kubeforge-mesh` + `Versioned app graph`；
- **勾选 `Display -> Security` 验锁**：确认 `mesh-caller -> mesh-api -> v1/v2` 每条绿线均挂小锁图标，与 `STRICT mTLS` 策略相互印证；
- **对照底部摘要读懂分流误差**：`v1 84.8% (0.87 rps)` / `v2 15.2% (0.16 rps)` 与总 `1.02 rps` 均在 1 分钟小样本正常误差范围内，切 `Last 10m` 会更逼近 `80/20`。

![Kiali 流量动画、P95/P99 延迟分布与 100% 成功率面板（字段与结构拆解图）](../docs/images/19i_kiali_traffic_animation_rates_webui.png)

**字段与结构拆解图导读**
- **紧盯 `100.00%` 成功率基线**：放量灰度期间一旦 `% Error` 大于 `0.00%` 或流量动画出现红点，立刻用第六章 `patch vs` 命令将 `v2` 权重切回 `0`；
- **用 `P95 / P99` 捕获长尾慢请求**：均值容易掩盖局部卡顿，切换到 `Response Time (p95/p99)` 对比 `v1` 与 `v2` 尾延迟分布形态（图中柱高为形态示意）；
- **借助动画颜色秒辨状态码**：绿点代表 `2xx` 正常流，黄点代表 `3xx`/慢告警，红点代表 `4xx/5xx` 或 Envoy `NR`/`UH`/`UO` 异常。

![【集群实拍标注】Grafana kubeforge-mesh 命名空间实时网络带宽监控（25.4 kb/s RX / 40.7 kb/s TX）](../docs/images/19k_real_grafana_istio_mesh.png)

**实拍点按与核验要点（复用集群现有 kube-prom-stack Grafana）**
- **导航路径**：打开 Grafana `Dashboards -> Kubernetes / Networking / Namespace (Pods)`，将顶部变量 `namespace` 切至 **`kubeforge-mesh`**（时间窗 `Last 30 minutes`）；
- **实测带宽读数**：当前实时接收 **`25.4 kb/s`**、发送 **`40.7 kb/s`**，表格拆解到 3 个双容器 Pod（`mesh-api-v1` `8.88/14.4 kb/s`、`mesh-api-v2` `1.83/5.86 kb/s`、`mesh-caller` `12.7/13.4 kb/s`），丢包率均为 `0 p/s`；
- **与下图对照**：下方**字段与结构拆解图**拆解专门安装 Istio `addons/grafana.yaml` 后的 `Istio Mesh Dashboard` 面板维度。

![Istio Mesh Dashboard 深色监控大盘（字段与结构拆解图）](../docs/images/19k_istio_grafana_mesh_dashboard_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**
- **定位互补关系**：Kiali 擅长短窗口实时拓扑，`Grafana` 深色大盘适合拉长到 `15m/6h/24h` 跟踪发布前后 QPS、`4xx/5xx` 与周期峰谷（需另行 apply 官方 `addons/grafana.yaml`）；
- **拆分告警维度**：`4xx` 突增先查请求参数/权限，`5xx` 突增重点排查下游崩溃、超时或触发熔断（`UH`/`UO`）；
- **核验 `mTLS` 加密覆盖率**：通过 Prometheus 的 `connection_security_policy="mutual_tls"` 确认 `100%` 加密后，再执行生产 `STRICT` 收紧。

---

## 六、GUI ↔ CLI 运维对照总表（点鼠标 ↔ 敲命令行）

| 你在 Kiali / GCP 控制台做什么 | 等价 `[管理机 k8s-mgr 终端]` 命令 | 一句话用途 |
| --- | --- | --- |
| Kiali 查看网格命名空间注入状态 | `kubectl get ns -L istio-injection` | 检查哪些命名空间启用了自动注入 |
| Kiali `Workloads` 看是否双容器 | `kubectl -n kubeforge-mesh get pods` | 确认 `READY` 列是 `2/2` 而非 `1/1` |
| Kiali `Istio Config` 查校验红错 | `istioctl analyze -n kubeforge-mesh` | 一键体检配置语法、缺失 subset、端口命名 |
| Kiali `Traffic Graph` 看 xDS 是否同步 | `istioctl proxy-status` | 排查控制面 `istiod` → Envoy 是否 `SYNCED` |
| 查看 `VirtualService` 灰度权重 | `kubectl -n kubeforge-mesh get vs mesh-api-vs -o yaml` | 检查 `match` 顺序与 `weight` 之和 |
| 查看 `DestinationRule` 熔断参数 | `kubectl -n kubeforge-mesh get dr mesh-api-dr -o yaml` | 检查 `outlierDetection` 与 `subsets` |
| 查看 `PeerAuthentication` 模式 | `kubectl -n kubeforge-mesh get peerauthentication` | 确认是 `STRICT` 还是 `PERMISSIVE` |
| 抓 Envoy 实时访问日志与状态码 | `kubectl -n kubeforge-mesh logs deploy/mesh-api-v1 -c istio-proxy --tail=30` | 看 **`NR`/`UH`/`UO`** 等 Envoy 专属响应标志 |
| GCP 控制台「负载均衡」查 IP 数 | `gcloud compute forwarding-rules list --project=k8s-learn-shy` | 排查 `IN_USE_ADDRESSES` 4/4 配额瓶颈 |
| 动态把灰度从 20% 切回 0% 止血 | `kubectl -n kubeforge-mesh patch vs mesh-api-vs --type=json -p='[{"op":"replace","path":"/spec/http/1/route/0/weight","value":100},{"op":"replace","path":"/spec/http/1/route/1/weight","value":0}]'` | 3 秒零停机回滚 `v2` 全部权重到 `v1` |

![【集群实拍标注】Kiali Istio Config 配置校验全绿（default-strict-mtls / mesh-api-dr / mesh-api-vs）](../docs/images/19j_real_kiali_istio_valid.png)

**实拍点按与核验要点（对齐 `evidence/31` kubeforge-mesh）**
- **导航路径**：在 Kiali 左侧点击 **`Istio Config`**，顶部筛选 `Namespace: kubeforge-mesh`；
- **全绿校验结果**：`default-strict-mtls`（`PeerAuthentication`）、`mesh-api-dr`（`DestinationRule`）、`mesh-api-vs`（`VirtualService`）三份网格核心资源右侧 `Configuration` 列全部显示绿色对勾通过；
- **与下图对照**：下方**字段与结构拆解图**演示配置写错（如缺失 subset 或权重之和不为 100）时如何点开红叉定位 `KIA` 错误码。

![Kiali Istio Config 校验页排查红叉（字段与结构拆解图）](../docs/images/19j_kiali_istio_config_validation_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**
- **先看 `kubeforge-mesh` 三件套全绿**：进入左侧 `Istio Config` 后，正常应看到 `default-strict-mtls`、`mesh-api-dr`、`mesh-api-vs` 全部显示 `Valid / OK`；
- **点开红叉定位 `KIA` 错误码**：若误写不存在的 `subset: v3`、权重之和不等于 `100` 或漏改 `http` 端口名，页面会标红并直接高亮问题 YAML 行；
- **和 `istioctl analyze` 双重保险**：界面排查与 CLI 输出一一对应，建议把 `istioctl analyze -n kubeforge-mesh` 放进 CI 发布前检查防止 `503 NR` 故障上线。

---

## 七、生产级踩坑急救包（5 大高频故障速查表）

| 故障现象 | 常见根因 | 快速诊断命令 | 一键修复方案 |
| --- | --- | --- | --- |
| `istio-ingressgateway` 卡在 `EXTERNAL-IP: <pending>` | **GCP `IN_USE_ADDRESSES` 4/4 配额耗尽** | `kubectl -n istio-system describe svc istio-ingressgateway` | 重装时加 `--set values.gateways.istio-ingressgateway.type=ClusterIP` |
| 业务 Pod 只有 `1/1`，Kiali 里空空如也 | 命名空间漏贴 `istio-injection: enabled`，或先建 Pod 后贴标签 | `kubectl get ns kubeforge-mesh --show-labels` | 打标签后重启：`kubectl -n kubeforge-mesh rollout restart deploy` |
| NGINX Ingress `X-Canary: never` 仍偶发命中 canary | 同时写了 `canary-by-header-value: "always"` 导致不匹配时穿透到权重 | `kubectl -n kubeforge get ing kubeforge-nginx-canary -o yaml` | 删除 `canary-by-header-value` 使用内置 `always`/`never` 语义，或改用 Istio `VirtualService` |
| 请求报 `503` 且 Envoy 日志显示 **`NR`** / **`UH`** | `NR` = `VirtualService` 域名/subset 未对齐；`UH` = 无健康后端 Pod 或探针失败 | `istioctl analyze -n kubeforge-mesh` + 看 `-c istio-proxy` 日志 | 对齐 `DestinationRule.subsets` 与 Pod label，确保端口名以 `http` 开头 |
| 开启 `STRICT mTLS` 后外部监控/旧 Pod 报 `Connection reset` | 源端不在网格里（无 Envoy Sidecar），发出了明文 TCP 包 | `kubectl -n kubeforge-mesh logs <pod> -c istio-proxy` | 迁移期改为 `PERMISSIVE`；或给监控抓取端排除端口 / 接入网格 |

> **Bonus 读懂 Envoy 三个黄金响应标志（面试加分神技）**：
> - **`UO`（Upstream Overflow）**：触发了 `connectionPool` 连接池/等待队列上限保护（本例 `http1MaxPendingRequests: 50`）；
> - **`UH`（No Healthy Upstream）**：后端 Pod 全挂了，或被 `outlierDetection` 熔断踢出池了；
> - **`NR`（No Route Configured）**：请求 `Host` / 路径没匹配到任何 `VirtualService` 规则。

---

## 八、实验清理与零残留验真（保护 `4/4` 公网 IP 与赠金！）

**本册开了全项目唯一额外占用 Regional LoadBalancer 的组件（`ingress-nginx`）**，学完务必第一时间清理，把 IP 配额还回 `3/4`，并彻底卸载 Istio Webhook 以免影响后续实验命名空间：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 一键拆除 kubeforge-mesh 与 ingress-nginx（含 LoadBalancer 公网 IP；配合下方步骤同时清净 istio-system）
bash ~/k8s-learn-gcp/scripts/lab_profile.sh down traffic

# 2. 确认卸载 Istio 插件与控制面（含 Cluster 级 CRD / Webhook 与 istio-system 命名空间！）
kubectl delete -f ~/k8s-learn-gcp/istio-1.24.2/samples/addons/kiali.yaml --ignore-not-found
kubectl delete -f ~/k8s-learn-gcp/istio-1.24.2/samples/addons/prometheus.yaml --ignore-not-found
~/k8s-learn-gcp/istio-1.24.2/bin/istioctl uninstall --purge -y
kubectl delete ns istio-system --ignore-not-found

# 3. 零残留四连验真（重点看转发规则与公网地址清零！）
kubectl get mutatingwebhookconfigurations | grep istio || echo "OK: no istio mutating webhooks"
kubectl get validatingwebhookconfigurations | grep istio || echo "OK: no istio validating webhooks"
gcloud compute forwarding-rules list --project=k8s-learn-shy
gcloud compute addresses list --regions=us-central1 --project=k8s-learn-shy
```

> **提示**：清理 `ingress-nginx` 后，请等待约 30–60 秒再跑 `forwarding-rules list`，确认云端 LoadBalancer 转发规则完全消失，彻底避免 `$18/月` 孤儿账单！

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 省钱模式 | 适用场景 | 一键命令 | 保留状态与费用 |
| --- | --- | --- | --- |
| **模式 A：0 节点休眠** | 明天继续学第 20 册（间隔 `<3` 天） | `bash scripts/pause_lab.sh --detach-lb` | **本册必带 `--detach-lb`！** 清理收费的 `ingress-nginx` LB 转发规则（`$0.025/h`）并把节点缩至 0、停 `k8s-mgr`；次日 `bash scripts/resume_lab.sh --chapter 20` 恢复 |
| **模式 B：跨周彻底销毁** | 暂缓学习超过 3 天 | `bash scripts/lab_profile.sh down traffic && bash scripts/down_gke.sh` | 彻底回收第 4/4 个公网 IP、LB 转发规则、Istio Webhook 与 GKE 集群（详见第 11 册） |

---

## 本章高频面试真题与深挖追问

### Q1：NGINX Ingress Canary 的三个核心注解优先级是什么？如果同时配了 `canary-by-header-value: "always"` 和 `canary-weight: "20"`，传入 `X-Canary: never` 会发生什么？
**满分答法**：优先级固定为 **`canary-by-header` > `canary-by-cookie` > `canary-weight`**。关键陷阱在于：不设置 `canary-by-header-value` 时，`always` 走灰度、`never` 强制回主版本不穿透；一旦显式设置了 `canary-by-header-value: "always"`，控制器只认 `"always"` 匹配，传入 `"never"` 会被判为“未命中”并 **穿透到 `canary-weight: "20"`**（我们在 GCP `146.148.61.190` 实测 5 次请求里确实有 2 次落入 `v2.2.0-canary`）。根治方案是删除 `canary-by-header-value`，或迁移到规则顺序显式可控的 Gateway API `HTTPRoute` / Istio `VirtualService`。

> **面试官连环追问**：如果业务要求“只对包含特定租户前缀（如 `vip-*`）的请求进灰度，其他请求绝对走旧版”，用 NGINX Ingress 注解还能写出来吗？
> **追问满分答法**：单纯 `canary-by-header-pattern` 命中进灰度、不命中仍会穿透到 `canary-weight`（除非把 `canary-weight` 设死为 `"0"`！）。若同时需要“白名单必进 + 黑名单必不进 + 其余按 20% 抽样”，最干净的方案是迁移到 **Gateway API `HTTPRoute`** 或 **Istio `VirtualService`**，把黑名单 `never -> v1` 规则显式排在最前面。

### Q2：请画/口述 Istio Envoy Sidecar 是如何透明劫持 Pod 流量的？怎么防止死循环？
**满分答法**：通过命名空间 `istio-injection: enabled` 标签，由 `istiod` Admission Webhook 注入 `istio-proxy` 容器（运行 `UID 1337`）并通过 `istio-init` 或更安全的 `istio-cni` 在 Pod 网络命名空间写入 `iptables` 规则。出站业务流量被 `REDIRECT` 到 **`15001`**，入站外部流量被 `REDIRECT` 到 **`15006`**；而 Envoy 自己发起的连接因进程属主 **`--uid-owner 1337`** 命中 `RETURN` 规则被直接放行，彻底杜绝无限回环劫持。

> **面试官连环追问**：传统 `istio-init` 和 `istio-cni` 有什么安全区别？另外 Sidecar 模式每 Pod 多几十 MB 内存，社区推出了什么新架构？
> **追问满分答法**：`istio-init` 需要给每个业务 Pod 赋予特权 `NET_ADMIN`/`NET_RAW` 权限，违背最小权限原则；`istio-cni` 将改写 `iptables` 的职责收敛到节点级 DaemonSet，业务 Pod 零特权。针对 Sidecar 内存开销痛点，Istio 社区已推出 **Ambient Mesh**（无 Sidecar 模式），拆为节点级 L4 `ztunnel`（管 mTLS）与按需共享的 L7 `waypoint` 代理，显著降本。

### Q3：Istio 的 `VirtualService` 和 `DestinationRule` 有什么区别？为什么常说它们必须成对使用？
**满分答法**：`VirtualService` 管 **“路由去哪”**（L7 路径、Header 匹配、80/20 权重分流、超时重试、故障注入），可以把流量指向 `subset: v1/v2`；`DestinationRule` 管 **“到达之前怎么连”**（把 `subset` 映射成具体 Pod 标签选择器，并配置 `connectionPool` 连接池、负载均衡算法、`outlierDetection` 熔断和 TLS 策略）。先经过 `VirtualService` 选好逻辑目标，再应用 `DestinationRule` 的子集和韧性策略，两者职责解耦。

> **面试官连环追问**：配好了 `VirtualService` 的 Header 匹配和 `80/20` 权重，结果 100% 还是随机 `50/50` 且 Kiali 看不到 HTTP 成功率，最可能漏了什么？
> **追问满分答法**：90% 是因为目标 `Service.spec.ports[].name` 没有以 `http` / `http2` / `grpc` 开头（例如写成了 `web` 或留空），导致 Istio 无法识别 L7 协议而静默退化为 TCP 四层透传；另外也可用 `istioctl analyze -n kubeforge-mesh` 一键检查 `subset` 标签错配或 `VirtualService` 域名未对齐。

### Q4：Istio `outlierDetection` 是如何实现微服务熔断的？和连接池限流有什么区别？
**满分答法**：连接池（`connectionPool`，如 `http1MaxPendingRequests: 50`）是 **主动排队闸门**，保护上游/下游并发不被瞬间打爆（超限报 `UO`）；`outlierDetection`（本例连续 `3` 次 `5xx`、每 `10s` 扫描、首次驱逐 `30s`）是 **被动健康熔断（异常点检测）**，把坏实例从负载均衡池里暂时摘除，让流量只打到健康副本（若全部被摘除且未达 `maxEjectionPercent` 上限保护，则返回 `UH`），待隔离时间结束后自动半开重试恢复。

> **面试官连环追问**：在 Envoy 访问日志里看到 `503` 后分别跟着 `UO`、`UH`、`NR` 三个标志，你各自先查什么？
> **追问满分答法**：① **`UO`（Upstream Overflow）**：查 `connectionPool` 队列/最大连接数是否配得太小，或下游变慢堆积导致溢出；② **`UH`（No Healthy Upstream）**：查目标 Pod 是否 CrashLoop/未过探针，或全部副本被 `outlierDetection` 熔断踢出池；③ **`NR`（No Route Configured）**：查请求 `Host` 头与 `VirtualService.spec.hosts` / `Gateway` 绑定规则是否一致。

### Q5：`PeerAuthentication STRICT mTLS` 的底层身份从哪来？老集群怎么安全开启 mTLS？
**满分答法**：`istiod` 内置 CA 会通过 SDS（Secret Discovery Service）向每个 Sidecar 自动签发并轮转 **SPIFFE/X.509 短期证书**，身份格式如 `spiffe://cluster.local/ns/<namespace>/sa/<service-account>`，并结合 Kubernetes ServiceAccount Token 验真。老集群严禁直接切 `STRICT`（会导致未注入 Sidecar 的服务和监控立即断流），正确路径是：先全局开 **`PERMISSIVE`** 兼容明文与 mTLS → 分批注入 Sidecar → 在 Kiali 确认所有边均亮锁加密 → 最后按命名空间渐进切换为 **`STRICT`**。

> **面试官连环追问**：开启 `STRICT mTLS` 后，外部的 Prometheus 抓指标和 kubelet 健康探针为什么不会断？
> **追问满分答法**：kubelet 探针方面，`istiod` 会通过 **Probe Rewrite** 把 HTTP 探针重写为发往 Envoy 的 `15020/15021` 健康端口，避免明文被拦；Prometheus 方面，若不在网格内，可通过 `PeerAuthentication` 针对指标端口（如 `portLevelMtls`）单独设 `PERMISSIVE`/`DISABLE`，或让 Prometheus 接入网格携带 mTLS 证书抓取。

### Q6：在公有云做 Istio + NGINX 实验遇到区域 IP 配额耗尽（`IN_USE_ADDRESSES 4/4`），你怎么做架构取舍？
**满分答法**：先核清账单（如 GCP `us-central1`：`k8s-mgr 1 + GKE 节点 2 + ingress-nginx LB 1 = 4/4`）。如果实验目标是验证东西向服务网格，`istio-ingressgateway` 无需申请第二个公网 LB，安装时传入 `--set values.gateways.istio-ingressgateway.type=ClusterIP` 即可直接解阻塞且省下 `~$18/月`；若生产需对外暴露，则采用申请提额、GKE Private Nodes + Cloud NAT（释放节点公网 IP），或统一前置单入口网关收敛 LB 数量。

> **面试官连环追问**：如果后续把 `ingress-nginx` 卸载并改用 `istio-ingressgateway` 作为唯一公网入口，还需要额外修改什么资源？
> **追问满分答法**：① 将 `istio-ingressgateway` Service 类型改回 `LoadBalancer`；② 新建 Istio **`Gateway`** CR 绑定 `80/443` 端口与 TLS 证书 Secret；③ 在业务 `VirtualService` 的 `spec.gateways` 字段挂载该 `Gateway`（同时保留 `mesh` 以兼顾东西向调用！）。

### Q7：Kiali 图上配置了 `80/20` 分流，为什么实测 1 分钟窗口显示 `84.8% v1 / 15.2% v2` 且 `0.87 + 0.16 = 1.03 ≠ 1.02 rps`？
**满分答法**：两者都是正常的统计与采样现象：① 在 `1.02 rps × 60s ≈ 61` 次小样本请求里，Envoy 随机权重分流的标准误约为 **`SE = √(0.8×0.2/61) ≈ 5.1%`**，`84.8%` 距离理论 `80%` 仅差不到 1 个标准差，拉长窗口到 `Last 10m` 或提高 QPS 就会稳步收敛至 `80/20`；② `0.87 + 0.16 = 1.03` 与总值 `1.02` 的 `0.01` 差异来自 Prometheus `rate()` 窗口插值与两位小数四舍五入。

> **面试官连环追问**：如何在生产金丝雀发布时，不等人类肉眼盯 Kiali，就能发现新版本 `v2` 错误率飙升并自动回滚到 `0%`？
> **追问满分答法**：可叠加渐进式交付控制器（如 **Flagger** 或 **Argo Rollouts**），对接 Prometheus 指标模板（如 `5xx` 成功率 `< 99%` 或 `P99 > 200ms` 持续 2 个窗口），自动按 `5% -> 20% -> 50% -> 100%` 步进改写 Istio `VirtualService` 权重，一旦指标越界立即 3 秒把 `v2` 权重切回 `0%` 止血。

---

## 十、本册毕业自检清单

- [ ] 能脱稿说出 NGINX Ingress Canary 三大注解优先级，并解释 `X-Canary: never` 的穿透坑与精确修复写法；
- [ ] 能算清 `k8s-mgr (1) + GKE 节点 (2) + ingress-nginx LB (1) = 4/4` 配额账，掌握 `ClusterIP` 网关破局法；
- [ ] 能讲清 Envoy `15001` / `15006` / `UID 1337` 防回环原理及 `istio-cni` 相比特权 `istio-init` 的安全优势；
- [ ] 能独立读懂 `PeerAuthentication`、`DestinationRule`（连接池 + `outlierDetection`）和 `VirtualService`；
- [ ] 能对着 Kiali `1.02 rps / 84.8% v1 / 15.2% v2 / 100.00% Success` 解释小样本随机误差并完成 `lab_profile.sh down traffic` 清理。

> **下一站预告**：流量已经加密可控地跑起来了，但每天上千万条微服务 JSON 日志怎么抗住双十一级别的流量风暴不压垮搜索引擎？下一站进入 **[第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md)**，亲手把 **Filebeat → Kafka → Logstash → Elasticsearch 8.15 → Kibana 8.15** 削峰日志管道搭通，并与第 09 册 Loki 来一场硬核双轨大对决！
>
> **导航**：← 上一册：[第 18 册：云原生 CI/CD 流水线引擎——Tekton 架构与声明式持续集成实战](./18-云原生CICD流水线引擎_Tekton架构与声明式持续集成实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md) →
