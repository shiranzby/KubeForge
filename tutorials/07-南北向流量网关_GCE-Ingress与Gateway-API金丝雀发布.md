# 第 07 册：南北向流量网关 GCE Ingress 与 Gateway API 金丝雀发布

> **导航**：← 上一册：[第 06 册：三层微服务架构设计、探针 QoS 与东西向治理](./06-三层微服务架构设计_探针QoS与东西向治理.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 08 册：CI/CD 持续交付演进 从 Jenkins 直连到 Helm 与 Argo CD GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) →
>
> **KubeForge 全链路位置**：**第 7 站（南北向入口现代化）** · 上一站：[06 三层微服务](./06-三层微服务架构设计_探针QoS与东西向治理.md) → 本站产出：GCE Ingress 与 Gateway API `90/10` 灰度入口 → 下一站：[08 CI/CD 与 GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md)
>
> **本册对应闸门**：`G1`–`G4`（GCE Ingress 经典入口）→ **V3 增强**（Gateway API 金丝雀发布与 `HealthCheckPolicy`） · **预计学习时长**：100–130 分钟
> **本册包含**：**22 张标注图**（5 张新增脱敏实拍标注截图 + 3 张真实 GCP/GKE 控制台红框标注截图 + 14 张字段与结构拆解图 / 拓扑 / 矩阵 / 灰度与排障 SOP 图解） + 五代流量入口生活类比图 + `deploy/base/v1-nginx.yaml` 与 `deploy/gateway/*` 逐行精讲 + 真实 `k8s-learn-shy` 命令行输出逐列判读 + 两大真实踩坑（Regional Gateway `Unknown` 与重复 `$18/月` 负载均衡费）+ GUI ↔ CLI 双视角对照 + 新手急救箱与秒级回滚命令。
> **本册学完你能独立做到**：用大白话讲清 K8s 南北向流量五代演进（`ClusterIP → NodePort → LoadBalancer → Ingress → Gateway API`）、画清 GKE **Container-Native NEG（直连 Pod IP）** 与 `READINESS GATES` 的完整链路、独立排查 GCE Ingress `502` / `Empty reply` 预热机制、零失误部署 **Gateway API + `90%/10%` 权重金丝雀 + `X-Canary: always` 请求头精准灰度 + `/readyz` `HealthCheckPolicy`**，并能在故障爆发时 3 秒内切回稳定版而不重建任何 Pod。
>
> > **本章最低集群规格与断档恢复**：`standard` 档（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`）。断档续学执行：`bash scripts/resume_lab.sh --chapter 07`。
> >
> > **`kubeadm ↔ GKE` 核心对照**：本地 `kubeadm` 需靠 MetalLB + 自建 NGINX Ingress 才能暴露 L7 流量且多走一次 `NodePort` 转发；GKE VPC-Native 集群自带 **Container-Native NEG 直连 Pod IP** 与托管 Envoy `Gateway API`（注意别留旧 `Ingress` 并存，省一份 `~$18/月` LB 费）。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册部署经典 GCE Ingress 与新一代 Gateway API `90/10` 金丝雀发布。

| 类别 | 仓库路径 / 组件 | 版本 / 说明 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **V1 基础与 Ingress** | `deploy/base/v1-nginx.yaml` | `kubeforge-nginx:v1.0.0` | [v1-nginx.yaml](../deploy/base/v1-nginx.yaml) |
| **Gateway 主入口** | `deploy/gateway/gateway-api.yaml` | `gke-l7-global-external-managed` | [gateway-api.yaml](../deploy/gateway/gateway-api.yaml) |
| **金丝雀与三规则路由** | `deploy/gateway/02-httproute-canary.yaml` | `v2.2.0` + `tier: backend-go` | [02-httproute-canary.yaml](../deploy/gateway/02-httproute-canary.yaml) |
| **全三服务健康检查策略** | `deploy/gateway/03-healthcheck-policy.yaml` | 覆盖 `go` / `canary` / `frontend` | [03-healthcheck-policy.yaml](../deploy/gateway/03-healthcheck-policy.yaml) |
| **实测输出证据** | `evidence/03` · `04` · `14` · `32` | 历史实测留档 | [03](../evidence/03-v1-deploy.txt) · [04](../evidence/04-v1-http.txt) · [14](../evidence/14-v2-resources.txt) · [32](../evidence/32-wi-and-canary-live.txt) |
| **调试镜像与规范** | `curlimages/curl:8.10.1` · Gateway API | `v1` 正式版规范 | [Docker Hub curl](https://hub.docker.com/r/curlimages/curl) · [Gateway API 官网](https://gateway-api.sigs.k8s.io/) |

---

## 一、零基础大白话导读：外网用户是怎么找到集群里某个 Pod 的？

### 1.1 生活类比：一栋写字楼的「五代接待系统」

第 06 册我们把前端 Nginx（`kubeforge-frontend`）、后端 Go API（`kubeforge-go`）和数据库缓存 Redis（`kubeforge-redis`）部署进了 GKE 集群。此时它们彼此在集群内部互访叫**东西向流量**（同事在楼里串门）。现在的问题是：**公网上的用户浏览器怎么把请求送进来？**——这叫**南北向流量**（大楼正门接待外部访客）。

如果把你的 K8s 集群想象成一栋封闭的 20 层写字楼，Pod 就是随时会搬工位、甚至离职换人的打工人（IP 每次重启都会变），那么 K8s 流量入口的五代演进就是这样：

1. **`ClusterIP`（内部分机号）**：只给楼内员工互拨使用，大马路上的访客根本打不进来。
2. **`NodePort`（每层楼侧门开个奇葩窗口 `30000–32767`）**：访客得记住「IP + 31234」这种反人类端口，还没有域名、没有 HTTPS 证书，而且从侧门进去还要保安二次转送（多一跳延迟）。
3. **`LoadBalancer`（每个部门自己建一扇豪华旋转门）**：确实好进来了，但 **10 个微服务就要买 10 个云端公网 LB 和 10 个公网 IP，每个月账单直接翻 10 倍！**
4. **`Ingress`（整栋楼统一建 1 个前台大厅）**：所有访客都从同一个公网 IP 进来，前台按域名（`Host`）和路径（`/api`、`/`）指路，**省下 9 个 LB 的钱**。缺点是：前台规则表太简陋，想做「10% 访客去新窗口试试」或「持 VIP 卡的人必去新窗口」，每家云厂商只能往这张表上贴满五花八门的私有便利贴（`annotations`），换朵云就全作废。
5. **`Gateway API`（现代智能园区总控 + 分权接待处）**：Kubernetes 官方推出的下一代网关标准！直接把职责拆成三层角色：**物业基建组管 `GatewayClass`**（选哪家网关产品）、**运维 SRE 管 `Gateway`**（开几号门、监听 80/443 与 TLS 证书）、**业务开发管 `HTTPRoute`**（原生写明 `weight: 90/10` 灰度权重、`headers: X-Canary: always` 请求头路由，跨云通用）。

```mermaid
flowchart TB
    G1["第 1 代 ClusterIP<br/>仅内网互调 · 外网不可达"] --> G2["第 2 代 NodePort<br/>节点开 30000-32767 · 难记且多一跳"]
    G2 --> G3["第 3 代 LoadBalancer<br/>L4 公网入口 · 1 服务 = 1 个 LB 费"]
    G3 --> G4["第 4 代 Ingress (L7)<br/>多服务共享 1 个 LB · 靠非标注解扩功能"]
    G4 --> G5["第 5 代 Gateway API (L4/L7)<br/>角色解耦 · 原生权重灰度与 Header 匹配"]
```

### 1.2 五代入口核心参数与成本一表通

用一张「洋葱式外网→Pod 路径对比图」一眼看清每一代网关多走了几跳：

```mermaid
flowchart TD
    L1["1. ClusterIP：仅集群内 Pod 互访 (无外网入口)"]
    L2["2. NodePort：公网 -> Node:30000-32767 -> kube-proxy -> Pod (多一跳且端口丑)"]
    L3["3. LoadBalancer：公网 -> 云 L4 LB (1 服务 1 个 LB 费) -> NodePort -> Pod"]
    L4["4. Ingress：公网 -> 共享 L7 LB (靠非标注解扩灰度) -> NEG -> Pod"]
    L5["5. Gateway API：公网 -> Envoy L7 LB (原生权重+Header) -> NEG 直连 Pod IP"]
    L1 --> L2 --> L3 --> L4 --> L5
```

| 代际 | 资源对象 | 协议层 | 外网可达 | 共享公网 IP | 原生灰度能力 | 云端 LB 月费（GCP 参考） | 适用场景 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `Service (ClusterIP)` | L4 TCP/UDP | 否 | — | 无 | `$0` | Redis、内部 API 等纯东西向服务 |
| 2 | `Service (NodePort)` | L4 TCP/UDP | 需放开防火墙 | 复用节点 IP | 无 | `$0`（不推荐公网） | 临时调试、自建物理机底层入口 |
| 3 | `Service (LoadBalancer)` | L4 TCP/UDP | 是 | 否（1:1 独占） | 无 | 约 `$18/个/月` 起 | 非 HTTP 协议（MQTT、游戏 TCP、SSH） |
| 4 | **`Ingress`** | L7 HTTP/HTTPS | 是 | 是（多服务共享） | 仅靠非标注解 | 约 `$18/个/月` 起 | 存量项目、简单按 Host/Path 转发 |
| 5 | **`Gateway API`** | L4/L7 全能 | 是 | 是（多路由共享） | **原生权重/Header/Method** | 约 `$18/个/月` 起 | **新建云原生生产项目首选（本册主线）** |

> **新手防踩坑提示**：千万不要觉得 `Gateway API` 出来后 `ClusterIP` 就没用了！**它们是搭档关系**：`Gateway` / `HTTPRoute` 负责把公网流量领进大楼，最终转发目标依然是集群内部稳定的 `ClusterIP` Service（如 `kubeforge-frontend`、`kubeforge-go`、`kubeforge-go-canary`）。

### 1.3 真实红框截图手把手导航 ①：GKE「网关、服务和入站流量」总览

**执行环境**：`[网页控制台点击路径]`
`GCP 控制台 → 左上角导航菜单 → Kubernetes Engine → 网关、服务和入站流量`（地址栏含 `kubernetes/discovery`）

![GKE 网关与服务标注图](../docs/images/08_gke_gateways_services_annotated.png)

红框逐项学习（对照这张真实截图建立空间感）：

1. **红框 ①（五大核心选项卡：`网关` / `路由` / `服务` / `政策` / `Ingress`）**：
   - 点 **「网关」**：查看 `kubeforge-gateway` 分配到的公网 VIP、状态是否为 `PROGRAMMED`；
   - 点 **「路由」**：查看 `kubeforge-route` 是否成功挂载到网关（`Attached Routes`）；
   - 点 **「服务」**：查看集群里所有 `ClusterIP` 与后端 Pod 绑定数（也就是截图当前所在页）；
   - 点 **「政策」**：查看我们后面要部署的 GKE 专有 `HealthCheckPolicy`（`/readyz` 探针）；
   - 点 **「Ingress」**：对比旧版 `kubeforge-ingress`（使用 Gateway API 后应确认已删掉，避免双倍计费）。
2. **红框 ②（Service `端点数` 与 `pod` 列）**：
   - **排障第一眼就看这两列！** 正常服务如 `alloy` 会显示绿色 `OK`、`10.30.13.107`、pod `2/2`；`argocd-server` 显示 `10.30.8.118`、`1/1`；`argocd-redis` 显示 `10.30.14.185`、`1/1`。
   - **顺带认识一个新手常问的现象**：图中 `alertmanager-operated` 和 `argocd-application-controller` 的「端点数」显示 **`无`**，但右侧 `pod` 列却是正常的 **`1/1`**！这不是故障——它们是给 `StatefulSet` 用的 **Headless Service（`clusterIP: None`）**，故意不分配虚拟 IP，而是直接把 Pod IP 解析进集群 DNS！

![【云端实拍标注】GCP 控制台服务与入站流量列表（fault-broken-svc 0/0 对比 harbor 与 argocd）](../docs/images/07h_real_gke_gateways_vip.png)

- **实拍核验（`网关、服务和入站流量 → 服务`）**：现场清晰对照出经典陷阱——`fault-broken-svc`（`10.30.7.36`）状态列虽显示绿色 `OK`，但 `pod` 列却是 **`0/0`**；下方 `harbor`、`harbor-core`、`harbor-database`、`harbor-registry` 等业务服务与 `argocd-*` 均保持 `1/1` 健康在线。
- **点击复核重点**：排查入口故障时切勿只看绿色 `OK`，先扫 `pod` 列揪出 `0/0` 空端点，再切顶部「网关」选项卡核验公网 VIP 与 `Attached Routes`。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，拆解「网关」选项卡的 VIP、`PROGRAMMED` 状态与旧 Ingress 清理核对字段。

![字段与结构拆解图 — GKE 网关与入口列表页](../docs/images/07h_gke_gateways_list_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读，切到「网关」选项卡核对公网入口）**：
1. **先盯公网 VIP 与状态**：`kubeforge-gateway` 使用 `gke-l7-global-external-managed`，拿到公网 VIP（示例 `107.178.254.165`）且附加 `1 HTTPRoute` 才算就绪。
2. **认出 `regional` 未分配反例**：若看到 VIP 为空、`Pending / 缺子网`，说明误用了区域级网关且漏建 `REGIONAL_MANAGED_PROXY` 子网。
3. **顺手清点旧版 Ingress**：切换右侧「Ingress」选项卡确认旧入口已归零，避免与 Gateway 并存白交一份 `~$18/月` LB 费。

### 1.4 GUI ↔ CLI 双视角对照 & 本节急救提示

| 你在 GCP 网页上点什么 | 等价 `[管理机 k8s-mgr 终端 A]` 命令 | 说明 |
| --- | --- | --- |
| 选项卡「网关」 | `kubectl -n kubeforge get gateway` | 看 VIP 与 `PROGRAMMED` 状态 |
| 选项卡「路由」 | `kubectl -n kubeforge get httproute` | 看绑定到哪个网关及匹配主机名 |
| 选项卡「服务」 | `kubectl get svc -A` | 看全部命名空间 ClusterIP 与端口 |
| 选项卡「政策」 | `kubectl -n kubeforge get healthcheckpolicy` | 看云端定制健康检查策略 |
| 选项卡「Ingress」 | `kubectl -n kubeforge get ingress` | 检查是否还有残留旧版 Ingress |

> **新手急救提示**：如果在 GCP 网页「网关、服务和入站流量」页啥都看不到，先看截图顶部两个下拉框 **`集群`** 和 **`命名空间`** 是否选错了，以及过滤条件里是否留了残留搜索词。默认 `是系统对象：False` 会帮我们隐藏掉 `kube-system` 的底层噪声，排障时保持开启最清爽！

---

## 二、GKE 独有核心机制：Container-Native Load Balancing（NEG 直连 Pod）

### 2.1 大白话导读与生活类比：快递「站转站」vs「无人机直飞阳台」

传统 Kubernetes 云端负载均衡（包括早年其他云的默认模式）走的是 **NodePort 转发**：
- 公网请求先砸到某一台节点 `node-1` 的 `:31234` 端口；
- `node-1` 上的 `kube-proxy`（iptables）一看：“哎呀，目标 Pod 其实住在 `node-2`！”；
- 于是再跨节点打包转发（顺带做一次 SNAT 改写源 IP）送到 `node-2` 的 Pod 上。
这就好比快递明明要送到你家阳台，却要先在小区门口中转站卸货、换三轮车、绕两栋楼再送上来——**多一跳延迟、源 IP 容易丢失、节点 CPU 白干活**。

而在 **GKE（VPC-Native 集群）** 里，默认开启了黑科技 **Container-Native Load Balancing（容器原生负载均衡）**：
- GKE 把你每个 Pod 的真实内网 IP（例如 `10.20.0.15:8080`、`10.20.1.14:8080`）直接注册进 GCP 的 **NEG（Network Endpoint Group，网络端点组）**；
- 云端 L7 负载均衡器（Envoy / Google Front End）直接越过 `kube-proxy` 和 `NodePort`，**把流量点对点直打到目标 Pod 的网卡上！**

```mermaid
flowchart LR
    subgraph EXT["公网外部"]
        C["用户浏览器 / curl"]
    end
    subgraph GCP["GCP 托管全球 L7 负载均衡 (gkegw1-...-kubeforge-gateway)"]
        FR["Forwarding Rule<br/>VIP: 107.178.254.165:80"]
        UM["URL Map + Target HTTP Proxy<br/>(解析 /api、X-Canary、90/10 权重)"]
        BS["Backend Service<br/>(挂载 HealthCheck /readyz)"]
    end
    subgraph GKE["GKE 集群 k8s-learn-gke (VPC-Native)"]
        NEG["Zonal NEG (SNEG)<br/>直接登记所有健康 Pod IP:8080"]
        P1["Pod 1: 10.20.0.15:8080<br/>READINESS GATES: 1/1"]
        P2["Pod 2: 10.20.1.14:8080<br/>READINESS GATES: 1/1"]
    end
    C --> FR --> UM --> BS --> NEG
    NEG -- "直连 Pod IP! 跳过 kube-proxy/NodePort" --> P1
    NEG -- "直连 Pod IP! 跳过 kube-proxy/NodePort" --> P2
```

![传统 NodePort 二跳转发 vs GKE Container-Native NEG 直连链路](../docs/images/07d_nodeport_vs_gke_neg_datapath.png)

![公网 LB 到 Cloud Armor/SSL 再经 Zonal NEG 直连双 Worker Pod 拓扑](../docs/images/07m_lb_to_pod_neg_topology.png)

**看图导览与操作要点**（把云端入口到 Pod 网卡的一跳看透）：
1. **对比两套转发路径**：GKE VPC-Native 启用 Zonal NEG 后跳过 `NodePort` 与 `kube-proxy`，直接把流量送到两台 Worker 的 Pod IP `:8080`。
2. **看清健康检查源网段**：云端 `GoogleHC` 从 `130.211.0.0/22` 和 `35.191.0.0/16` 直探 `:8080`，防火墙一旦误删就会全员判红。
3. **理解零宕机滚更锁**：底部的 `ReadinessGate 1/1` 会等到新 Pod 在 NEG 中变绿，才放行淘汰老 Pod，避免发版瞬间 `502`。

### 2.2 真实红框截图手把手导航 ②：GCP 云端负载均衡与 NEG 后端列表

**执行环境**：`[网页控制台点击路径]`
`GCP 控制台 → 导航菜单 → 网络服务 → 负载均衡`（`net-services/loadbalancing/list/loadBalancers`）

![GCP 负载均衡与 NEG 标注图](../docs/images/07c_gcp_loadbalancer_neg_annotated.png)

红框逐项学习：

1. **红框 ①（四大视图标签：`负载均衡器` / `后端` / `前端` / `服务负载均衡政策`）**：
   - 点 **「后端」**：能亲眼看到 GKE 自动生成的一组组 `NEG`（以及每个 `Pod IP:8080` 的健康状态是绿灯还是红灯！）；
   - 点 **「前端」**：能看到分配给 Gateway 的公网静态/临时 VIP 地址与协议端口（HTTP `:80`）；
   - 点 **「服务负载均衡政策」**：查看挂载的健康检查、超时与会话保持等策略。
2. **红框 ②（GKE Gateway 自动创建的外部 L7 HTTP 负载均衡）**：
   - 看它的真实命名格式：**`gkegw1-2z00-kubeforge-kubeforge-gateway-fmi2sl3i4obx（GKE 代管）`**，类型为 **应用（L7） / 外部 / HTTP**！
   - **铁律提醒**：凡是名字以 `gkegw1-...` 或 `k8s2-...` 开头、标着「GKE 代管」的负载均衡，**绝对不要在网页上手工点删除或乱改后端！** 它归 K8s 控制器接管——你删了它，控制器可能几秒后重新拉起或者让状态彻底错乱。要清理必须回到 `kubectl delete gateway` 或 `kubectl delete ingress`！

![【云端实拍标注】GCP 控制台运行期外部网络负载均衡与健康目标池（2 条外部 TCP LB）](../docs/images/07i_real_cloud_lb_neg.png)

- **实拍核验（`网络服务 → 负载均衡 → 负载均衡器`）**：运行期现场可见 `us-central1` 区域下 **2 条外部 TCP 网络负载均衡（直通式目标池）**，每条后端均显示绿灯 `1 个目标池 (2 个实例)`。
- **生命周期铁律**：由 K8s `Service(type=LoadBalancer)`、`Ingress` 或 `Gateway` 拉起的云端负载均衡，必须回到集群内用 `kubectl delete` 销毁；直接删集群容易遗留孤儿转发规则持续计费。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，拆解 L7 `gkegw1-*` 外部 HTTP 负载均衡挂载 Zonal NEG 的后端详情字段。

![字段与结构拆解图 — GCP Cloud Load Balancing 后端服务详情页](../docs/images/07i_cloud_lb_frontend_backend_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读，点进 GKE 代管 LB 详情页只读排查）**：
1. **确认是 `Zonal NEG` 而非实例组**：后端直接挂 `k8s1-*-neg`（`HTTP :8080`），说明已走容器原生直连，延迟更低且保留源 IP。
2. **紧盯健康比率与 P95 延迟**：切流期间同时观察 `Healthy 2/2` 与后端延迟柱图，若骤降为 `0/2` 立即下钻查探针或防火墙。
3. **坚持只读原则**：遇到 `gkegw1-*` 标记只看不改，任何删除回收一律回到终端执行 `kubectl delete gateway`。

### 2.3 真实红框截图手把手导航 ③：Service 端点明细与 `0/0` 经典故障！

**执行环境**：`[网页控制台点击路径]`
`GCP 控制台 → Kubernetes Engine → 网关、服务和入站流量 → 服务`

![GKE 网关明细与零端点故障标注图](../docs/images/07b_gke_gateway_detail_annotated.png)

红框逐项学习（注意看第 3 个红框里藏着一个**极其阴险的新手陷阱**！）：

1. **红框 ①（五大核心选项卡）**：再次确认你可以在同一个页面内无缝在 `网关 / 路由 / 服务 / 政策 / Ingress` 之间切换排查。
2. **红框 ②（ClusterIP 与后端 Pod 就绪数）**：正常的服务（如 `argocd-server`、`alloy`）会稳定显示 `1/1` 或 `2/2`，代表 `EndpointSlice` 里确实有健康 Pod IP。
3. **红框 ③（`fault-broken-svc`：`0/0` 端点 — Selector 错配经典症状！）**：
   - **睁大眼睛看这一行！** 它的状态列居然还写着绿色的 **`OK`**（ClusterIP `10.30.14.128`，注：截图演练批次为 `10.30.14.128`，后续第 10 册命令行证据批次为 `10.30.14.124`，因为每次重建临时 Service 会动态分配不同 IP）！
   - **为什么控制台还显示 `OK` 却完全不通？** 因为控制台的 `OK` 只表示「Service 这个名片对象创建成功了」，**真正的死穴在 `pod` 列的 `0/0`**——它的 `selector` 写错了（`app: wrong-selector-label`），一个 Pod 也没匹配上！公网流量哪怕进来了，也会直接撞上 `502` 或 `no healthy upstream`！

### 2.4 在终端验证 NEG 注解与 `READINESS GATES`

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 查看 Service 上是否被 GKE 自动注入了 NEG 注解
kubectl -n kubeforge get svc kubeforge-go kubeforge-frontend \
  -o jsonpath='{range .items[*]}{.metadata.name}{" => "}{.metadata.annotations.cloud\.google\.com/neg}{"\n"}{end}'

# 2. 查看 GKE 自动创建的 ServiceNetworkEndpointGroup (SNEG) 对象！
kubectl -n kubeforge get servicenetworkendpointgroup

# 3. 观察 Pod 的 READINESS GATES（绑定 Ingress/Gateway 后会变成 1/1）
kubectl -n kubeforge get pods -o wide

# 4. 从云端视角直接检查自动生成的 NEG 列表（项目 ID 替换为你的）
gcloud compute network-endpoint-groups list --project=k8s-learn-shy
```

**参数与字段逐行掰开讲**：
- `cloud.google.com/neg: {"ingress":true}`：告诉 GKE 控制器「给这个 Service 维护一个 Zonal NEG，不要走 NodePort 绕路」。
- `servicenetworkendpointgroup`（简称 `SNEG`）：在 K8s 里直接映射 GCP 云端 NEG 的 CRD 资源，后面第 08 册的 **Argo CD 拓扑图里你还会亲眼看到它**！
- `READINESS GATES: 1/1`（对应 Pod 条件 `cloud.google.com/load-balancer-neg-ready`）：**零宕机发布神器！** 滚动升级时，即使新 Pod 容器已经 `Running`，GKE 也会死死等 GCP 云端负载均衡的健康检查确认「新 Pod 已经在 NEG 里变为 HEALTHY」，才放行去关闭老 Pod——彻底避免新旧交替时的短暂 `502`！

### 2.5 GUI ↔ CLI 双视角对照 & 本节急救提示

| GCP 控制台操作 | 等价 `[管理机 k8s-mgr 终端 A]` 命令 |
| --- | --- |
| 网络服务 → 负载均衡 → 列表 | `gcloud compute forwarding-rules list --project=k8s-learn-shy` |
| 负载均衡 → 后端 | `gcloud compute backend-services list --project=k8s-learn-shy` |
| 负载均衡 → 健康检查配置 | `gcloud compute health-checks list --project=k8s-learn-shy` |
| 查看某 Service 是否绑定后端 Pod | `kubectl -n kubeforge get endpointslice -l kubernetes.io/service-name=kubeforge-go` |

> **新手急救提示**：如果你发现 Pod 长时间卡在 `Running` 却不是 `Ready`，或者 `READINESS GATES` 一直是 `0/1`，立刻执行 `kubectl -n kubeforge describe pod <Pod名>` 看底部的 `Conditions` 与 `Events`：常见原因是云端防火墙误删了 GCP 健康检查网段 **`130.211.0.0/22` 和 `35.191.0.0/16`**（放通 TCP `8080` 入向，详见第 02 册）。

---

## 三、V1 经典实战：GCE Ingress 部署、YAML 逐行拆解与 `502` 预热排查


![GKE Global Gateway / Ingress 创建前 5 分钟 502 预热时间线](../docs/images/07g_ingress_502_warmup_timeline.png)

> **图解导读**：刚 `apply` 完看到 VIP 但请求报 `502/404` 属正常预热（全球 Envoy URLMap 下发 + NEG 探针通常需要 **2–5 分钟**），超过 8 分钟仍异常再排查 `HealthCheckPolicy` 端口是否误填 `80`（应填容器真实端口 `8080`）以及防火墙是否放行 `130.211.0.0/22`、`35.191.0.0/16`。

### 3.1 大白话导读：先学会走老路（Ingress），才能秒懂新路（Gateway API）有多香

虽然本套教程主线推荐 Gateway API，但在面试和存量公司项目里 **GCE Ingress 依然随处可见**。我们先用 [`deploy/base/v1-nginx.yaml`](../deploy/base/v1-nginx.yaml) 完整跑通一次传统 GCE Ingress，并亲眼解读实测输出与 `502` 预热现象。

### 3.2 `deploy/base/v1-nginx.yaml` 核心段落逐行掰开讲

以下节选自仓库真实文件 [`deploy/base/v1-nginx.yaml`](../deploy/base/v1-nginx.yaml)（省略前面 `Namespace` 声明）：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubeforge-web                    # V1 独立演示用 Nginx 工作负载名
  namespace: kubeforge                   # 固定放到 kubeforge 业务命名空间
  labels:
    app: kubeforge-web
    version: v1.0.0
spec:
  replicas: 2                            # 2 副本跨节点分布，避免单点故障
  selector:
    matchLabels:
      app: kubeforge-web                 # 必须与下面 template.metadata.labels 完全一致！
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1                        # 升级时最多多起 1 个新 Pod
      maxUnavailable: 0                  # 升级全程保持至少 2 个健康 Pod（零停机！）
  template:
    metadata:
      labels:
        app: kubeforge-web
        version: v1.0.0
    spec:
      securityContext:
        runAsNonRoot: true               # 安全基线：禁止以 root 启动容器
        runAsUser: 101                   # 官方非特权 nginx 用户 UID
      containers:
        - name: web
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.0
          imagePullPolicy: IfNotPresent  # 节点已有同 Tag 镜像时不重复拉取，提速启动
          ports:
            - name: http                 # 命名端口！Service targetPort 可直接引用 "http"
              containerPort: 8080        # 非 root 用户不能绑 80，所以改监听 8080
          livenessProbe:
            httpGet:
              path: /healthz             # 存活探针：挂了就重启容器
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /readyz              # 就绪探针：没就绪不接流量
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m                   # 调度预留：0.025 核
              memory: 32Mi               # 调度预留：32 MiB
            limits:
              cpu: 100m                  # 上限：0.1 核
              memory: 64Mi               # 超出会被内核 OOMKilled！
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: kubeforge-ingress
  namespace: kubeforge
spec:
  ingressClassName: "gce"                # 新标准字段！替代已废弃注解 kubernetes.io/ingress.class
  rules:
    - http:                              # 没写 host 表示匹配任意域名或直接用公网 IP 访问
        paths:
          - path: /
            pathType: Prefix             # 前缀匹配：/、/index.html、/api 都命中这里
            backend:
              service:
                name: kubeforge-web      # 转发给上面的 ClusterIP Service
                port:
                  number: 80             # Service 对外暴露的端口（会再映射到容器 8080）
```

> **为什么缩进错 2 个空格就会报错？** YAML 靠空格对齐表示父子层级（**绝不能用 Tab 键！**）。比如 `port:` 必须缩进在 `service:` 下面，`number: 80` 又在 `port:` 下面。新手每次手改后养成先跑 `kubectl apply --dry-run=client -f xxx.yaml` 的好习惯。

### 3.3 手把手部署 GCE Ingress 并做健康检查

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp

# 1. 客户端预检 + 正式应用 V1 Nginx 与 GCE Ingress
kubectl apply --dry-run=client -f deploy/base/v1-nginx.yaml
kubectl apply -f deploy/base/v1-nginx.yaml

# 2. 盯住 Ingress 分配公网 IP（约 1~3 分钟；拿到 IP 后按 Ctrl+C 退出 -w 监视）
kubectl -n kubeforge get ingress kubeforge-ingress -w
```

**执行环境**：`[管理机 k8s-mgr 终端 A]`（拿到 `ADDRESS` 后执行）

```bash
# 3. 把公网 IP 存入环境变量并检查详细事件与后端健康状态
INGRESS_IP="$(kubectl -n kubeforge get ingress kubeforge-ingress -o jsonpath='{.status.loadBalancer.ingress[0].ip}')"
echo "GCE Ingress IP: ${INGRESS_IP}"
kubectl -n kubeforge describe ingress kubeforge-ingress

# 4. 容忍 LB 预热窗口：失败自动每 10 秒重试，最多 10 次
curl -fsS --retry 10 --retry-delay 10 --max-time 10 "http://${INGRESS_IP}/" | grep -E "v1\.0|SHA"
```

如果你习惯在自己电脑的 Windows PowerShell 里测试公网 IP，可以这样敲：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# PowerShell 中 curl 是 Invoke-WebRequest 的别名，务必显式使用 curl.exe！
$INGRESS_IP = kubectl -n kubeforge get ingress kubeforge-ingress `
  -o jsonpath='{.status.loadBalancer.ingress[0].ip}';
Write-Host "GCE Ingress IP: $INGRESS_IP";
curl.exe -fsS --max-time 10 "http://$INGRESS_IP/" | Select-String -Pattern "v1\.0|SHA"
```

### 3.4 实测标准输出逐列判读（摘自 [`evidence/03-v1-deploy.txt`](../evidence/03-v1-deploy.txt) 与 [`04-v1-http.txt`](../evidence/04-v1-http.txt)）

真实部署输出（[`evidence/03-v1-deploy.txt`](../evidence/03-v1-deploy.txt)）：

```text
NAME                                 READY   STATUS      RESTARTS   AGE     IP           NODE                                        NOMINATED NODE   READINESS GATES
pod/kubeforge-web-6788777884-pkxh4   1/1     Running     0          16s     10.20.1.14   gke-k8s-learn-gke-spot-pool-fe91e0ef-wf9q   <none>           <none>
pod/kubeforge-web-6788777884-vb8bq   1/1     Running     0          8s      10.20.0.15   gke-k8s-learn-gke-spot-pool-fe91e0ef-1q4t   <none>           <none>
pod/kubeforge-web-dbc654dbc-dh8zt    0/1     Completed   0          3m26s   10.20.0.14   gke-k8s-learn-gke-spot-pool-fe91e0ef-1q4t   <none>           <none>

NAME                    TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE    SELECTOR
service/kubeforge-web   ClusterIP   10.30.13.169   <none>        80/TCP    8m3s   app=kubeforge-web

NAME                            READY   UP-TO-DATE   AVAILABLE   AGE    CONTAINERS   IMAGES                                                                       SELECTOR
deployment.apps/kubeforge-web   2/2     2            2           8m3s   web          us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.0   app=kubeforge-web

NAME                                       DESIRED   CURRENT   READY   AGE     CONTAINERS   IMAGES                                                                       SELECTOR
replicaset.apps/kubeforge-web-6788777884   2         2         2       8m3s    web          us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.0   app=kubeforge-web,pod-template-hash=6788777884
replicaset.apps/kubeforge-web-dbc654dbc    0         0         0       3m36s   web          us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.1   app=kubeforge-web,pod-template-hash=dbc654dbc

NAME                                          CLASS   HOSTS   ADDRESS           PORTS   AGE
ingress.networking.k8s.io/kubeforge-ingress   gce     *       107.178.254.165   80      8m3s
```

**逐列掰开判读（新手看这张表就再也不怕长输出了）**：

| 对象 / 列名 | 实测值 | 含义解释 |
| --- | --- | --- |
| `pod/...-pkxh4` / `NODE` | `...wf9q` 与 `...1q4t` | 2 个副本自动**打散调度在两台不同 Spot 节点**，一台被 GCP 回收另一台仍在线！ |
| `pod/...-dh8zt` / `STATUS` | `0/1 Completed` | 这是刚回滚下线的旧版本 `v1.0.1` Pod 正在优雅退场的瞬间，很快就会消失 |
| `service/kubeforge-web` / `EXTERNAL-IP` | `<none>` | `ClusterIP` 类型本来就没有外网 IP，外网流量由下面的 Ingress 负责 |
| `replicaset/...-dbc654dbc` | `DESIRED 0 / CURRENT 0` | 旧版本 `v1.0.1` 的 ReplicaSet 被留作「历史快照」，随时支持秒回滚 |
| `ingress` / `CLASS` | `gce` | 由 GKE 内置 GCE Ingress 控制器接管 |
| `ingress` / `HOSTS` | `*` | 没绑域名，匹配所有 Host 请求 |
| `ingress` / `ADDRESS` | `107.178.254.165` | GCP 自动分配的公网外部 IPv4（`PORTS: 80` 表示未开 HTTPS） |

随后请求 `http://107.178.254.165/` 验证（节选自 [`evidence/04-v1-http.txt`](../evidence/04-v1-http.txt)）：
- 页面 HTML 核心返回：`构建版本：v1.0.0 · Git SHA：init100`
- 探针路径 `/healthz` 返回 `ok`，`/readyz` 返回 `ready`。

### 3.5 真实踩坑与 `502` / `Empty reply` 三步排障法

在本次 GKE 实测中，我们把 `kubeforge-web` 从 `v1.0.0` 滚升到 `v1.0.1` 后立刻 `curl http://107.178.254.165/`，一度撞见：
```text
curl: (52) Empty reply from server
```
几分钟后重试，立刻恢复并返回 `构建版本：v1.0.1 · Git SHA：roll101`！

**原因与三步黄金排查**：
1. **LB 全球收敛窗口（3~5 分钟）**：刚拿到 `ADDRESS` IP 不代表全网边缘节点已经学到路由规则。**不要急着删集群重来！** 先执行 `kubectl -n kubeforge describe ingress kubeforge-ingress` 看底部的 `backends` 字段：
   - `"k8s1-...": "Unknown"` → 还在预热初始化，喝口水再等 1~2 分钟；
   - `"k8s1-...": "UNHEALTHY"` → 真有问题！查容器端口、探针路径（如果 `/` 返回 `302` 重定向或 `404`，GCP 默认健康检查会判死！），以及 VPC 防火墙是否放行 `130.211.0.0/22` 与 `35.191.0.0/16`；
   - `"k8s1-...": "HEALTHY"` → 真正就绪！
2. **健康检查路径不匹配**：旧版 GCE Ingress 默认拿 `readinessProbe` 路径探测后端；如果业务改了路径，必须在 `BackendConfig` CRD 或新版 Gateway `HealthCheckPolicy` 中显式指明。
3. **成本红线——为什么我们 `values.yaml` 把 `ingress.enabled` 设成 `false`？**
   翻看仓库 [`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml) 第 41–48 行：
   ```yaml
   # Set ingress.enabled=false when using Gateway API (deploy/gateway/gateway-api.yaml)
   # to avoid provisioning a duplicate $18/mo GCE L7 Load Balancer.
   # To practice legacy GCE Ingress, override with: --set ingress.enabled=true
   ingress:
     enabled: false
     className: "gce"
     path: /
   ```
   **这就是真金白银的工程纪律！** 当我们切换到 Gateway API 时，如果不把 Helm Chart 里的 `ingress.enabled` 关掉，Argo CD / Helm 会默默再给你拉起一个旧版 GCE L7 Ingress 负载均衡——**两个 LB 同时挂着，白白多交一份约 `$18/月` 的 Forwarding Rule 费用**！将来哪天你想单独复习旧版 Ingress，只需临时加 `--set ingress.enabled=true` 即可。

![误开 Helm Ingress + 手建 Gateway 双 LB 多烧 $18/月 根因与防呆检查流](../docs/images/07p_duplicate_lb_cost_flow.png)

**看图导览与操作要点**（三步防呆把外部 LB 锁死在 1 条规则）：
1. **看懂踩坑源头**：`values.yaml` 若留着 `ingress.enabled: true`，叠加手建 Gateway 会同时生成两套 LB，账单翻倍还挤爆 `4/4` 公网 IP 配额。
2. **源码与 CLI 双核对**：先将 `ingress.enabled` 固化为 `false`，再用 `gcloud compute forwarding-rules list` 确认在线规则数严格符合预期。
3. **下课收尾归零**：离开实验前先删 Gateway/Route 等 60 秒，再跑 `pause_lab.sh --detach-lb`，彻底杜绝隔夜孤儿转发规则扣费。

### 3.6 本节一键回滚 / 清理命令

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 进入下一节 Gateway API 前，务必删掉旧版 GCE Ingress 避免重复计费！
kubectl -n kubeforge delete ingress kubeforge-ingress kubeforge-go-ingress --ignore-not-found

# 确认云端只剩下预期数量的转发规则
gcloud compute forwarding-rules list --project=k8s-learn-shy
```

---

## 四、V3 现代化网关：Gateway API 全套部署与 90/10 金丝雀发布

### 4.1 真实踩坑实录：为什么 `regional` 一直卡在 `Unknown`？

初次编写 `deploy/gateway/gateway-api.yaml` 时，我们选了看起来很像区域集群标准的 `gke-l7-regional-external-managed`。结果现实直接给我们上了一课——看真实证据 [`evidence/14-v2-resources.txt`](../evidence/14-v2-resources.txt) 的最后 5 行：

```text
NAME                                                  CLASS                              ADDRESS   PROGRAMMED   AGE
gateway.gateway.networking.k8s.io/kubeforge-gateway   gke-l7-regional-external-managed             Unknown      15s

NAME                                                  HOSTNAMES   AGE
httproute.gateway.networking.k8s.io/kubeforge-route               16s
```

等了很久 `ADDRESS` 依然是空的、`PROGRAMMED` 依然是 **`Unknown`**！
- **根本原因**：GKE 的 **Regional（区域级）** Envoy 托管网关强制要求你先在 `k8s-learn-vpc` 中额外规划并创建一个 `purpose=REGIONAL_MANAGED_PROXY`（`role=ACTIVE`）的**代理专用子网（Proxy-only Subnet）**，缺了它控制器根本建不出负载均衡器。
- **最简彻底解法**：切换到 **`gke-l7-global-external-managed`（全球外部 Envoy L7 网关）**！它**不需要额外创建 Proxy-only 子网**，开箱即得全球 Anycast 公网 VIP（实测 `107.178.254.165`），同时原生支持权重金丝雀、Header 路由与 `HealthCheckPolicy`！

### 4.2 先查看当前集群支持哪些 `GatewayClass`

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 查看 GKE 预装的 GatewayClass 列表（对应「物业基建组」提供的网关产品目录）
kubectl get gatewayclass
```

常见选项速查：
- **`gke-l7-global-external-managed`**：**本项目选用**。全球外部 L7 Envoy 网关，免代理子网，支持权重分流/Header 匹配/URL 重写。
- `gke-l7-regional-external-managed`：区域级外部网关（数据驻留有合规要求时用，**必须先建 Proxy-only Subnet**）。
- `gke-l7-rilb`：内部 L7 负载均衡网关（只限 VPC 内网微服务互调，同样需 Proxy-only Subnet）。

### 4.3 真实 YAML 逐行掰开讲（100% 对照仓库 `deploy/gateway/` 三件套）

#### 文件 1：[`deploy/gateway/gateway-api.yaml`](../deploy/gateway/gateway-api.yaml)（SRE 管入口门面）

```yaml
apiVersion: gateway.networking.k8s.io/v1    # Gateway API 稳定 GA 版（v1）
kind: Gateway
metadata:
  name: kubeforge-gateway
  namespace: kubeforge
spec:
  gatewayClassName: gke-l7-global-external-managed  # 全球 Envoy 托管网关（免 proxy-only 子网！）
  listeners:
    - name: http                            # 监听器名称（可挂多组，比如再加一个 https）
      protocol: HTTP                        # 协议类型：HTTP / HTTPS
      port: 80                              # 公网监听端口
---
# 初始单路由（部署第 2 个文件 02-httproute-canary.yaml 后会被金丝雀三规则覆盖！）
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: kubeforge-route
  namespace: kubeforge
spec:
  parentRefs:
    - name: kubeforge-gateway               # 绑定到上面的 Gateway（同命名空间可省 namespace）
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: kubeforge-go
          port: 80
```

#### 文件 2：[`deploy/gateway/02-httproute-canary.yaml`](../deploy/gateway/02-httproute-canary.yaml)（金丝雀部署 + 三层路由规则）

> **当前仓库版本说明**：现行清单已同步升级为 **`kubeforge-go:v2.2.0`** 并新增标签 **`tier: backend-go`**（供第 06 册 `NetworkPolicy` 统一放行金丝雀副本访问 Redis），同时 `03-healthcheck-policy.yaml` 已覆盖全部 3 个 Service（`kubeforge-go` / `kubeforge-go-canary` / `kubeforge-frontend`）。下方摘录与 `curl` 样本保留早期 `v2.1.0-canary` 实测证据（见 [`evidence/32-wi-and-canary-live.txt`](../evidence/32-wi-and-canary-live.txt)），方便对照原始输出判读。

先看金丝雀 Deployment 里的关键安全与识别字段：
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubeforge-go-canary
  namespace: kubeforge
  labels:
    app: kubeforge-go-canary
    track: canary                           # 标识发布轨道：canary 金丝雀 vs stable 稳定版
spec:
  replicas: 1                               # 灰度期先起 1 个副本验证，省钱又控爆炸半径
  selector:
    matchLabels:
      app: kubeforge-go-canary
  template:
    metadata:
      labels:
        app: kubeforge-go-canary
        track: canary
        version: v2.1.0-canary              # 第 09 册 Alloy 会把这个标签采进 Loki 日志！
    spec:
      serviceAccountName: kubeforge-app-sa
      automountServiceAccountToken: false   # 安全加固：不给业务 Pod 挂载 API Token
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001                    # 与 Go Dockerfile 匹配的固定非特权 UID
      containers:
        - name: app
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.1.0
          env:
            - name: APP_VERSION
              value: "v2.1.0-canary"        # 刻意覆盖环境变量，方便 curl 一眼分辨命中了哪个版！
            - name: GIT_SHA
              value: "canary10"
            - name: ENABLE_DEBUG_FAULT
              value: "true"                 # 实验环境开启 /debug/fault 注入接口，生产必须设 "false"！
          ports:
            - name: http
              containerPort: 8080
          livenessProbe:
            httpGet: { path: /healthz, port: http }
            initialDelaySeconds: 5
            periodSeconds: 10
          readinessProbe:
            httpGet: { path: /readyz, port: http }
            initialDelaySeconds: 3
            periodSeconds: 5
          resources:
            requests: { cpu: 25m, memory: 32Mi }
            limits:   { cpu: 150m, memory: 64Mi }
```

再看同文件下半段的 **HTTPRoute 三条匹配规则（优先级从高到低！）**：
```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: kubeforge-route
  namespace: kubeforge
spec:
  parentRefs:
    - name: kubeforge-gateway
  rules:
    # 规则 1（最具体，优先级最高）：路径为 /api 且请求头带 X-Canary: always → 100% 进金丝雀！
    - matches:
        - path:
            type: PathPrefix
            value: /api
          headers:
            - name: X-Canary
              value: "always"
      backendRefs:
        - name: kubeforge-go-canary
          port: 80
    # 规则 2（次具体）：普通 /api 流量 → 90% 稳定版 + 10% 金丝雀按权重分配！
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: kubeforge-go
          port: 80
          weight: 90                        # 相对权重：90 / (90+10) = 90%
        - name: kubeforge-go-canary
          port: 80
          weight: 10                        # 相对权重：10 / (90+10) = 10%
    # 规则 3（兜底最短前缀）：其他所有路径 / → 转发给 Nginx 前端！
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: kubeforge-frontend
          port: 80
```

> **Gateway API 匹配顺序铁律**：即使你把规则 3 写在规则 1 前面，Gateway API 规范依然保证**更具体的规则先匹配**——`最长 Path 前缀` > `带 Header 条件` > `兜底 /`。不过按「最严格放最上面」来写，人类排查时最不容易看走眼！

![HTTPRoute 金丝雀三层分流规则逐行解剖](../docs/images/07e_gateway_httproute_canary_anatomy.png)

![【云端实拍标注】GCP 控制台负载均衡前端 IP 与转发规则明细（34.67.193.3:80-443）](../docs/images/07j_real_httproute_canary.png)

- **实拍核验（`网络服务 → 负载均衡 → 前端`）**：逐条列出运行期前端转发规则——`34.135.226.74:80-31400` 与 **`34.67.193.3:80-443`**（均为 `区域级 (us-central1)`、IPv4、TCP、高级网络层级），与第 06 册 Pod 注解中回填的 `34.67.193.3` 完全吻合。
- **防漏扣复核**：每多留一条未随 `kubectl delete gateway/ingress/svc` 回收的前端转发规则，删集群后仍可能继续计费；切回「负载均衡器」确认条数符合预期。
- **配套关系说明**：紧跟其后的 **字段与结构拆解图**是对上方实拍截图的补充，专门解剖 Gateway API `HTTPRoute` 的 `90/10` 权重与 `X-Canary` Header 分流规则字段。

![字段与结构拆解图 — HTTPRoute 90/10 权重分流详情与 v1/v2 后端权重切换界面](../docs/images/07j_httproute_canary_yaml_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读，在控制台「路由」详情页核对分流与权重）**：
1. **先确认 `Attached: True`**：若挂载失败，优先查 `parentRefs` 网关名拼写与跨命名空间 `ReferenceGrant` 授权。
2. **对照三条优先级规则**：规则 1（`/api` + `X-Canary: always`）必进金丝雀，规则 2 走 `90/10` 相对权重，规则 3 兜底 `/` 给 Nginx 前端。
3. **秒切权重不重建 Pod**：把 `weight` 改成 `100/0` 即可 3 秒止血；若启用了 Argo CD `selfHeal`，记得先暂停自愈或同步提交 Git。

#### 文件 3：[`deploy/gateway/03-healthcheck-policy.yaml`](../deploy/gateway/03-healthcheck-policy.yaml)（云端 NEG 精准探活 `/readyz`）

```yaml
apiVersion: networking.gke.io/v1            # GKE 扩展策略 CRD
kind: HealthCheckPolicy
metadata:
  name: kubeforge-go-hc
  namespace: kubeforge
spec:
  default:
    checkIntervalSec: 10                    # 每 10 秒让 GoogleHC 探测一次 Pod
    timeoutSec: 5                           # 单次探测超过 5 秒算失败
    healthyThreshold: 1                     # 连续成功 1 次即恢复接流
    unhealthyThreshold: 2                   # 连续失败 2 次（约 20 秒）立刻从 NEG 摘除该 Pod！
    config:
      type: HTTP
      httpHealthCheck:
        port: 8080                          # 直探容器真实端口（NEG 直连 Pod IP，不是 Service 的 80！）
        requestPath: /readyz                # 关键：探 /readyz 而非 "/"！Redis 挂掉时自动摘流
  targetRef:
    group: ""                               # 核心 API 组（Service 的 apiVersion 是 v1，所以 group 留空串）
    kind: Service
    name: kubeforge-go                      # 绑定到稳定版后端 Service
```

> **已对齐生产最佳实践！**：现行仓库 [`deploy/gateway/03-healthcheck-policy.yaml`](../deploy/gateway/03-healthcheck-policy.yaml) **已同时为全部 3 个服务下发 `HealthCheckPolicy`**：`kubeforge-go`（`/readyz:8080`）、`kubeforge-go-canary`（`/readyz:8080`）与 `kubeforge-frontend`（`/healthz:8080`），确保金丝雀或前端任意副本异常时约 20 秒自动从 NEG 摘流（历史 Loki 日志截图中看到的 `GoogleHC/1.0` 探测 `/` 源于更早期未补齐策略的实测快照）。

![【云端实拍标注】GCP 控制台节点健康检查（双 LB 共享 HTTP /healthz :10256）](../docs/images/07k_real_healthchecks_green.png)

- **实拍核验（`Compute Engine → 健康检查`）**：全局旧版节点健康检查 `k8s-327e597eb665143f-node` 使用 **`HTTP /healthz :10256`** 协议端口，并被上方两条外部 LB 共同引用，用来判断整台 Worker 节点是否存活。
- **对比 NEG 应用级探针**：节点级 `:10256` 只管节点本身，无法感知单业务 Pod 的 Redis 断连；Gateway API 需额外部署下方 `HealthCheckPolicy`（直探 Pod 端口 `:8080/readyz`）实现精准摘流。
- **配套关系说明**：紧跟其后的 **字段与结构拆解图**是对上方实拍截图的补充，对照展示云端 `HealthCheckPolicy` `/readyz` 与容器 `/healthz` 的字段分工。

![字段与结构拆解图 — 健康检查策略 HealthCheckPolicy 配置页与探针绿灯核验](../docs/images/07k_neg_healthcheck_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读，一次分清云端 `/readyz` 与容器 `/healthz`）**：
1. **严守容器端口 `8080`**：NEG 绕过 Service ClusterIP 直连非 root Pod，`httpHealthCheck.port` 误写 `80` 会导致后端全红。
2. **看懂双探针分工**：容器 `livenessProbe` 探 `/healthz`（卡死才重启），`HealthCheckPolicy` 探 `/readyz`（Redis 断开约 20 秒自动从 LB 摘流）。
3. **别漏金丝雀 Service**：核对 `kubeforge-go` 双绿灯后，生产环境务必给 `kubeforge-go-canary` 也补绑一份同名规则策略。

### 4.4 一键部署 Gateway 三件套（含终端分工）

前提：第 06 册的三层微服务（`kubeforge-frontend`、`kubeforge-go`、`kubeforge-redis`）已在 `kubeforge` 命名空间健康运行。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp

# 1. 清理旧版 Ingress（省一份 ~$18/月 的 LB 费）
kubectl -n kubeforge delete ingress kubeforge-ingress kubeforge-go-ingress --ignore-not-found

# 2. 部署全球 Envoy Gateway + 金丝雀 Deployment & 三规则 HTTPRoute + HealthCheckPolicy
kubectl apply -f deploy/gateway/gateway-api.yaml
kubectl apply -f deploy/gateway/02-httproute-canary.yaml
kubectl apply -f deploy/gateway/03-healthcheck-policy.yaml

# 3. 检查全部对象是否创建成功与金丝雀 Pod 就绪
kubectl -n kubeforge get gateway,httproute,healthcheckpolicy,deploy

# 4. 实时盯住 Gateway 变为 PROGRAMMED=True（一般 2~4 分钟；按 Ctrl+C 退出 -w）
kubectl -n kubeforge get gateway kubeforge-gateway -w
```

同时可以开第二个终端窗口观察云端 SNEG 与事件收敛进度：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 查看 Gateway 最新事件与分配的地址（最后 25 行最关键）
kubectl -n kubeforge describe gateway kubeforge-gateway | tail -n 25

# 查看 HTTPRoute 是否成功附加到 Gateway（关注 Attached 和 Accepted 两个 Condition！）
kubectl -n kubeforge describe httproute kubeforge-route | tail -n 30

# 查看 HealthCheckPolicy 是否成功绑定到 Service kubeforge-go
kubectl -n kubeforge describe healthcheckpolicy kubeforge-go-hc
```

### 4.5 实测验证：请求头精准灰度 + 90/10 权重分流 `curl` 循环！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 自动提取 Gateway 公网 VIP（如 107.178.254.165）
GW_IP="$(kubectl -n kubeforge get gateway kubeforge-gateway -o jsonpath='{.status.addresses[0].value}')"
echo "Gateway VIP: ${GW_IP}"

# 2. 验证 "/" 路径命中了 Nginx 前端网页
curl -fsS --retry 6 --retry-delay 10 "http://${GW_IP}/" | grep -E "KubeForge|v1\.0"

# 3. 【验证 1】Header 精准灰度：连续 5 次带 X-Canary: always，必须 100% 命中金丝雀！
echo "=== X-Canary: always (expect 5/5 v2.1.0-canary) ==="
for i in $(seq 1 5); do
  curl -fsS -H "X-Canary: always" "http://${GW_IP}/api/items" | jq -c '{version, git_sha}'
done

# 4. 【验证 2】90/10 权重随机分流：连打 30 次统计各版本命中次数！
echo "=== Default /api weight split (expect ~27 stable / ~3 canary) ==="
for i in $(seq 1 30); do
  curl -fsS "http://${GW_IP}/api/items" | jq -r '.version'
done | sort | uniq -c
```

**常用命令参数逐个掰开讲**：
- `curl -fsS`：`-f` 遇到 HTTP 4xx/5xx 返回非零退出码（不静默放过错误）；`-s` 隐藏进度条噪声；`-S` 真正失败时把报错原因打出来。
- `-H "X-Canary: always"`：在 HTTP 请求头里塞入自定义键值对，供 Gateway 规则 1 精确匹配。
- `jq -c '{version, git_sha}'`：`-c` 压缩成紧凑单行输出；`{version, git_sha}` 只提取 JSON 里的版本和 Commit SHA，一眼看出有没有打中 `canary10`。
- `sort | uniq -c`：`uniq -c` 只能统计**相邻**重复行，所以前面**必须先 `sort` 排序**！否则统计结果会碎成 30 行。

**预期输出判读**：
```text
=== X-Canary: always (expect 5/5 v2.1.0-canary) ===
{"version":"v2.1.0-canary","git_sha":"canary10"}
{"version":"v2.1.0-canary","git_sha":"canary10"}
{"version":"v2.1.0-canary","git_sha":"canary10"}
{"version":"v2.1.0-canary","git_sha":"canary10"}
{"version":"v2.1.0-canary","git_sha":"canary10"}
=== Default /api weight split (expect ~27 stable / ~3 canary) ===
     26 v2.1.0
      4 v2.1.0-canary
```
（小样本随机分流每次跑可能出现 `24/6`、`27/3`、`29/1`，都符合 90/10 二项分布！想更接近 90:10 可以把 `seq 1 30` 改成 `seq 1 100`。）

**顺带在 Pod 内做一次内部连通性对比验证**（绕过公网网关直接测东西向 Nginx 反代）：

**执行环境**：`[管理机 k8s-mgr 终端（拉起临时调试容器）]`

```bash
# 从管理机进入某个前端 Nginx Pod 或临时 curl 容器（用完即删）
kubectl -n kubeforge run net-check --rm -it --image=curlimages/curl:8.10.1 --restart=Never -- sh
# 进入容器内提示符后执行：
curl -fsS http://kubeforge-go/readyz
curl -fsS -H "X-Canary: always" http://kubeforge-go-canary/api/items
exit
```

你也可以在本机 Windows PowerShell 里体验 Header 灰度请求：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$GW_IP = "<YOUR_GATEWAY_IP>"  # 替换为你的实际 Gateway VIP（实测示例：107.178.254.165）
1..5 | ForEach-Object {
  curl.exe -fsS -H "X-Canary: always" "http://$GW_IP/api/items"
}
```

> **联动彩蛋（与第 09 册呼应）**：现在去 Grafana `Explore → Loki` 查 `{namespace="kubeforge"} | json`，你就能看到刚刚用 `X-Canary: always` 打进去的请求日志里带着 **`"version": "v2.1.0-canary"`** 和 **`"git_sha": "canary10"`**（第 09 册真实截图已捕获！）。

### 4.6 进阶实战：为 `Gateway` 挂载 HTTPS / TLS 证书（443 终结）

若你拥有自有域名（例如 `kubeforge.example.com` 并把 A 记录指到 `GW_IP`），实验阶段可用自签证书演练 TLS Terminate（**生产环境请改为 cert-manager + Let's Encrypt 或 Google-managed Certificate，绝不把私钥提交进 Git！**）：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 在 /tmp 生成临时 30 天自签证书（私钥严禁写入仓库目录！）
openssl req -x509 -nodes -days 30 -newkey rsa:2048 \
  -keyout /tmp/tls.key -out /tmp/tls.crt \
  -subj "/CN=kubeforge.local"

# 2. 创建标准 K8s TLS Secret，并立刻销毁 /tmp 里的明文私钥
kubectl -n kubeforge create secret tls kubeforge-tls \
  --cert=/tmp/tls.crt --key=/tmp/tls.key
rm -f /tmp/tls.key /tmp/tls.crt

# 3. 接着在 Gateway.spec.listeners 下新增 443 HTTPS 监听器（示例片段）：
#    - name: https
#      protocol: HTTPS
#      port: 443
#      tls:
#        mode: Terminate
#        certificateRefs:
#          - name: kubeforge-tls
#
# 4. 用 curl -k（仅自签实验跳过 CA 校验）验证：
#    curl -kfsS "https://${GW_IP}/api/items" | jq .
```

![【云端实拍标注】GCP 控制台 Certificate Manager SSL 证书管理页（零托管证书残余）](../docs/images/07l_real_ssl_certificates.png)

- **实拍核验（`安全 → Certificate Manager → 经典证书`）**：实验现场显示 `尚未创建任何 SSL 证书`，因为本套教学链路统一走 HTTP（无自有域名），销毁后也不存在托管证书残余对象。
- **生产启用路径**：若绑定自定义域名上线 HTTPS 443，可在 `Gateway` 或 `Ingress` 挂载 Google-managed SSL 证书，再回到本页盯紧 `PROVISIONING → ACTIVE` 状态流转。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，完整列出证书签发 15–60 分钟等待窗口与 `FAILED_NOT_VISIBLE` 排障字段。

![字段与结构拆解图 — Google-managed SSL 证书签发状态监测页](../docs/images/07l_ingress_ssl_cert_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读，跟踪生产托管证书从签发到上线）**：
1. **正常等待窗口为 15–60 分钟**：看到 `PROVISIONING` 不必反复重建，先用 `dig` 确认域名 A 记录已正确指向 Gateway 公网 VIP。
2. **秒识 `FAILED_NOT_VISIBLE`**：若 DNS 未生效、套了 CDN 代理或证书未挂到转发规则，状态会转红停滞。
3. **私钥安全红线**：演练自签证书创建 `kubeforge-tls` Secret 后立即删除 `/tmp/tls.key`，严禁将私钥提交进 Git 仓库。

### 4.7 本节一键金丝雀回滚命令

**如果金丝雀 `v2.1.0-canary` 在监控大盘上 5xx 错误率飙升，只需 3 秒止血（无需重启任何 Pod！）：**

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 方法 A：直接用 JSON Patch 秒切权重 100% 回稳定版（最应急、零延迟！）
kubectl -n kubeforge patch httproute kubeforge-route --type='json' \
  -p='[{"op":"replace","path":"/spec/rules/1/backendRefs/0/weight","value":100},{"op":"replace","path":"/spec/rules/1/backendRefs/1/weight","value":0}]'

# 方法 B（更规范，配合 GitOps）：修改 deploy/gateway/02-httproute-canary.yaml 的 weight 后 apply
# 随后再慢条斯理排查金丝雀 Pod 日志，验证修复后再把 weight 调回 10！
```

![90/10 金丝雀灰度从 0% -> 10% -> 50% -> 100% 及秒级回滚 4 步 SOP](../docs/images/07o_canary_rollout_step_guide.png)

**看图导览与操作要点**（按 ① → ④ 渐进放量，异常 3 秒回退）：
1. **先 `0%` 暗测再 `10%` 放量**：先用 `X-Canary: always` 验证 5/5 命中 `canary10`，再放 10% 真实流量观察延迟与 5xx 曲线。
2. **扩量同步补副本**：推到 `50/50` 与 `0/100` 前先扩容金丝雀副本，防止单 Pod 承接过半流量被打满。
3. **回滚保留排障现场**：直接 `patch` 权重回 `100/0` 秒级止血，切勿慌乱删除报错 Pod，留着现场看日志与指标定位根因。

---

## 五、Ingress vs Gateway API 面试对比、GUI ↔ CLI 总对照与新手急救箱

### 5.1 传统 Ingress vs Gateway API 面试一表通

| 维度 | Ingress (`networking.k8s.io/v1`) | Gateway API (`gateway.networking.k8s.io/v1`) |
| --- | --- | --- |
| **角色分工** | 开发和运维全挤在 1 个 YAML，改条路径可能误删证书 | **平台组**管 `GatewayClass` · **SRE** 管 `Gateway` · **业务**管 `HTTPRoute` |
| **权重金丝雀** | 靠厂商私有注解（如 Nginx canary 注解），不通用 | **原生一等公民字段 `backendRefs[].weight`** |
| **Header / Query 匹配** | 注解五花八门，换控制器全废 | **原生 `matches[].headers`**，跨云可移植 |
| **健康检查定制** | GCE 需额外 `BackendConfig` CRD | **GKE `HealthCheckPolicy` 精准绑到 `Service`** |
| **跨命名空间路由** | 支持极弱且易越权 | **`allowedRoutes` + `ReferenceGrant` 显式授权** |
| **平滑迁移策略** | 迁移期可与 Gateway 双跑切 DNS | 出问题秒切回稳定版或旧 VIP |

![GCE Ingress vs Global Gateway API vs Regional Gateway 选型矩阵](../docs/images/07f_gateway_vs_ingress_matrix.png)

![传统 Ingress vs 新一代 Gateway API 四大核心维度对照矩阵](../docs/images/07n_ingress_vs_gateway_matrix.png)

**看图导览与操作要点**（面试高频题按这张双栏图逐条作答）：
1. **抓牢三大架构代差**：Gateway API 用三层角色解耦取代大杂烩单文件，用 `allowedRoutes` + `ReferenceGrant` 解决跨命名空间越权。
2. **强调原生可移植能力**：`weight` 权重与 `matches[].headers` 均是官方 GA 字段，摆脱厂商私有注解方言，跨云可直接复用。
3. **补上成本与策略细节**：结合 `HealthCheckPolicy` 定制 `/readyz:8080`，并在迁移后把 Helm `ingress.enabled` 关为 `false`。

### 5.2 新手急救箱（高频 6 大报错与秒解）

| 报错 / 症状 | 90% 根因 | 一键排查 / 修复命令 |
| --- | --- | --- |
| `Gateway ADDRESS` 空、`PROGRAMMED: Unknown` | 误用 `gke-l7-regional-external-managed` 但缺 Proxy-only 子网 | 改为 `gke-l7-global-external-managed` 并重新 `kubectl apply` |
| `HTTPRoute` 显示 `Attached Routes: 0` | `parentRefs[].name` 拼错或跨命名空间未配 `ReferenceGrant` | `kubectl -n kubeforge describe httproute kubeforge-route` 看 `Conditions` |
| `curl` 返回 `502` / `fault filter abort` / `Empty reply` | ① LB 还在预热（等 3~5 分钟）；② 后端 `0/0` 端点；③ 健康检查失败 | `kubectl -n kubeforge get endpointslice` + `gcloud compute backend-services get-health ...` |
| `X-Canary: always` 依然返回 `v2.1.0` | ① 请求没带头或拼写大小写错误；② `kubeforge-go-canary` 未就绪 | `curl -i -H "X-Canary: always"` 看响应，再查 `kubectl -n kubeforge get pods -l track=canary` |
| `GCP 账单突然多了一份 ~$18/月 LB` | Gateway 和旧 GCE Ingress 同时存在（或忘了关 `ingress.enabled`） | `kubectl get ingress -A` 删除多余 Ingress；核对 `values.yaml` 中 `ingress.enabled: false` |
| `HealthCheckPolicy` 无效 | `targetRef.name` 写错，或 `httpHealthCheck.port` 误写成 Service `80`（NEG 要写容器端口 `8080`！） | `kubectl -n kubeforge describe healthcheckpolicy kubeforge-go-hc` |

![新手高频网关 502 / 503 / 404 / <pending> 四大故障定位卡片](../docs/images/07q_502_bad_gateway_triage_guide.png)

**看图导览与操作要点**（遇错按四张卡片对号入座，3 分钟定性）：
1. **先排 `502` 与 `503`**：`502` 优先查 3–5 分钟预热、`port: 8080` 与 GoogleHC 防火墙；`503` 优先查 `EndpointSlice` 是否 `0/0`。
2. **再查 `404` 路由挂载**：确认 `HTTPRoute` 的 `Accepted` 与 `ResolvedRefs` 均为 `True`，且 Path 前缀/Header 匹配无误。
3. **最后解 `<pending>`**：核对是否误用 `regional` 缺代理子网，或因残留旧 LB 导致外部 IP 配额满额。

### 5.3 实验结束防扣费清理顺序

> **Gateway API vs Ingress 生命周期提醒**：不论是传统 `Ingress`（`k8s2-*`）还是 `Gateway`（`gkegw1-*`）及 `LoadBalancer Service`，它们创建的外部转发规则（如实拍的 `34.67.193.3:80-443`）与后端健康检查都**独立于 GKE 计算节点存在**。**务必先删 K8s 网关/Ingress 对象并等待约 60 秒让控制器回收，再删集群**，否则会留下孤儿规则持续按小时扣费（第 11 册另有 API 级兜底清扫脚本）。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 务必先删除 K8s 网关对象，等 ~60 秒让 GKE 控制器回收云端 LB/NEG/Forwarding Rule，再删集群！
kubectl -n kubeforge delete httproute kubeforge-route --ignore-not-found
kubectl -n kubeforge delete healthcheckpolicy kubeforge-go-hc --ignore-not-found
kubectl -n kubeforge delete gateway kubeforge-gateway --ignore-not-found
kubectl -n kubeforge delete ingress --all

# 确认云端转发规则已归零（否则会残留孤儿计费项！详见第 11 册）
gcloud compute forwarding-rules list --project=k8s-learn-shy
```

---

## 六、本册自检清单

- [ ] 能用写字楼接待系统类比讲清 `ClusterIP → NodePort → LoadBalancer → Ingress → Gateway API` 五代演进。
- [ ] 能画出 GKE Container-Native LB（NEG 直连 Pod IP）链路，并说明 `READINESS GATES` 如何保障零宕机滚更。
- [ ] 看 `网关、服务和入站流量` 控制台时，不会被 `fault-broken-svc` 的绿色 `OK` 骗到，知道第一眼盯 `pod` 列（`0/0` 即 Selector 错配）。
- [ ] 牢记为什么 `values.yaml` 中 `ingress.enabled: false`（避免和 Gateway API 并存多付一份 `~$18/月` LB 费用）。
- [ ] 知道为什么 `gke-l7-global-external-managed` 开箱即用，而 `regional` 缺代理子网会一直 `Unknown`。
- [ ] 能独立完成 `X-Canary: always` 精准灰度、`90/10` 权重验证以及 3 秒不重建 Pod 的权重回滚。
- [ ] 理解 `HealthCheckPolicy` 的 `port: 8080` 和 `requestPath: /readyz` 含义，并记得生产环境也给金丝雀 Service 绑一份！

---

## 本章高频面试真题与深挖追问

### Q1. Gateway API 相比传统 Ingress 解决了哪些本质痛点？
**标准答法**：传统 Ingress 把 TLS 证书、监听端口与业务路由全挤在 1 个 YAML 里，且缺乏标准化的灰度/Header/权重字段，各厂商只能堆非标注解（`annotations`）。Gateway API 实现了**三层角色解耦**（基建管 `GatewayClass`、SRE 管 `Gateway`、业务管 `HTTPRoute`），原生标准化支持 `backendRefs[].weight` 权重分流、`matches[].headers` 请求头灰度与 `ReferenceGrant` 跨命名空间授权，跨云可移植。

> **面试官连环追问**：如果 `HTTPRoute` 把规则 3（`PathPrefix: /`）写在规则 1（`/api` + `X-Canary: always`）前面，流量会被规则 3 全截走吗？
> 回答要点：**不会。** Gateway API 规范强制按规则特异性排序匹配——`最长 Path 前缀` > `带 Header/Method 附加条件` > `兜底最短前缀 /`，不过团队约定仍应把最严格规则放最上方提升可读性。

### Q2. 什么是 GKE 的 Container-Native Load Balancing（NEG）？它比传统 `NodePort` 强在哪？
**标准答法**：传统云端 LB 先把请求砸向任意节点 `NodePort`，再由 `kube-proxy` 做跨节点 iptables/IPVS 二跳与 SNAT 转发，增加延迟且可能丢失源 IP。VPC-Native 集群启用 NEG（`cloud.google.com/neg: {"ingress":true}`）后，GKE 直接将健康 Pod 的真实内网 IP:8080 注册进 GCP Zonal NEG，云端 Envoy L7 LB **点对点直连 Pod 网卡**，跳过 `NodePort` 与 `kube-proxy`。

> **面试官连环追问**：Pod 上的 `READINESS GATES`（`cloud.google.com/load-balancer-neg-ready`）在滚动更新时起到什么关键作用？
> 回答要点：没有 Readiness Gate 时，容器刚过 K8s 本地探针就会杀老 Pod，但此时云端 LB 健康检查可能还没刷新完成，导致发版瞬间报 `502`。Readiness Gate 会阻塞滚动更新进度，直到 GCP 云端 LB 确认新 Pod 在 NEG 中真正变为 `HEALTHY`，才放行淘汰老 Pod。

### Q3. 为什么选用 `gke-l7-global-external-managed` 而不是 `regional`？
**标准答法**：在本次实测（[`evidence/14-v2-resources.txt`](../evidence/14-v2-resources.txt)）中，`gke-l7-regional-external-managed` 因 VPC 缺少 **`purpose=REGIONAL_MANAGED_PROXY`** 的代理专用子网，长期卡在 `ADDRESS` 为空、`PROGRAMMED: Unknown`。改用 `gke-l7-global-external-managed` 后无需额外代理子网，开箱分配全球 Anycast VIP 并完整支持金丝雀权重与 Header 路由。

> **面试官连环追问**：什么企业合规场景下必须用 `regional` 甚至 `gke-l7-rilb`？
> 回答要点：金融/医疗/政务等要求流量数据驻留不出指定地理区域时选用 `regional`（提前创建 `REGIONAL_MANAGED_PROXY` 子网）；仅限 VPC 内网跨服务调用的微服务网关则选用 `gke-l7-rilb`（内部 L7 LB）。

### Q4. 金丝雀发布时 `kubeforge-go-canary` 突然 5xx 飙升，怎么做到 3 秒止血？
**标准答法**：无需重启或删除任何 Pod，直接执行 `kubectl -n kubeforge patch httproute kubeforge-route --type='json'` 将普通 `/api` 规则中稳定版与金丝雀权重从 `90/10` 瞬时切为 **`100/0`**，流量秒级全部回到稳定版，再从容排查金丝雀日志与 `request_id`。

> **面试官连环追问**：如果同时开启了 Argo CD `selfHeal: true`，你手工 `patch httproute` 后会发生什么？
> 回答要点：Argo CD 检测到 `HTTPRoute` 与 Git 里的 `90/10` 不一致，会在几秒内把它自动拉回 `90/10`！因此 GitOps 托管的网关在应急止血时要**先暂停 `selfHeal`**（或直接提交 Git PR 将 `weight` 改回 `100/0`），确保止血状态稳固。

### Q5. `HealthCheckPolicy` 配置里 `httpHealthCheck.port` 应该写 Service 的 `80` 还是容器的 `8080`？为什么？
**标准答法**：必须写容器真实监听端口 **`8080`**，路径写 **`/readyz`**。因为 GKE Container-Native NEG 是绕过 `Service ClusterIP` 直接探活 Pod IP 的；如果误写成 `80`，非 root 容器监听在 `8080`，会导致全部后端被 GoogleHC 判定 `UNHEALTHY`。

> **面试官连环追问**：VPC 防火墙不小心删掉了 Google 健康检查网段，会产生什么现象？
> 回答要点：GCP 健康检查器来源 IP 固定在 **`130.211.0.0/22`** 和 **`35.191.0.0/16`**。若入向防火墙未放通这两段到 TCP `8080`，哪怕 Pod 自身 `1/1 Running`，云端 LB 后端也会全部判红 `UNHEALTHY`，公网访问直接报 `502` / `fault filter abort`。

### Q6. 为什么切换到 Gateway API 后，必须在 Helm `values.yaml` 里把 `ingress.enabled` 设为 `false`？
**标准答法**：防重复计费！如果 `ingress.enabled` 仍为 `true`，Helm/Argo CD 会默默再拉起一台独立的 GCE L7 Ingress 负载均衡，和 `kubeforge-gateway` 并存，白白多交一份约 **`$18/月`** 的 Forwarding Rule 费用。

> **面试官连环追问**：下课执行 `down_gke.sh` 时，为什么不能直接 `gcloud container clusters delete`？
> 回答要点：直接删集群时控制器可能来不及回调 GCP API 回收外部转发规则与 NEG，留下计费孤儿。必须先删 `gateway,httproute,ingress,svc --all` 并等待控制器异步回收，再通过 `gcloud compute forwarding-rules list` 确认清零。

### Q7. GCP 控制台的 Service 列表里 `fault-broken-svc` 显示绿灯 `OK`，为什么公网和内网访问全失败？
**标准答法**：控制台的 `OK` 只表示 Service 这个虚拟对象（分配了 ClusterIP）成功创建，真正的死穴要看 **`pod` 列是否为 `0/0`** 以及 `EndpointSlice` 是否为空（`<unset>`）。通常是 `spec.selector` 与 Pod 标签拼写不匹配所致。

> **面试官连环追问**：为什么同页里 `argocd-application-controller` 的「端点数」列也显示 `无`，但它却不是故障？
> 回答要点：那是给 `StatefulSet` 配套的 **Headless Service（`clusterIP: None`）**，故意不分配虚拟 ClusterIP，而是在 CoreDNS 中直接返回各个 Pod 的真实 IP 记录；因此核验时要同时看 `pod` 列（正常为 `1/1`）。

---

> **隔离故障开关与退役迁移说明（`T03 / T14`）**：
> - `deploy/gateway/02-httproute-canary.yaml` 现已与稳定版对齐为安全默认值（`ENABLE_DEBUG_FAULT: "false"`、`REDIS_REQUIRED: "true"`），并补齐 `kubeforge.io/monitor: "true"` 与 `track: canary` 监控发现标签。做混沌演练时请单独施加 **`deploy/gateway/03-canary-fault-overlay.yaml`**，演练完毕立即重 apply `02-httproute-canary.yaml` 复位。
> - 社区 `kubernetes/ingress-nginx` 已宣布于 2026-03 退役（见第 19 册历史对照），新项目推荐主线统一使用本册 **Gateway API**。

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学**：**本册网关规则最吃钱（约 `$0.025/h ≈ $18/月`）！** 务必加 `--detach-lb` 执行 `bash scripts/pause_lab.sh --detach-lb`，删掉收费 LB/Gateway/Ingress 并把节点缩 `0` 停 `k8s-mgr`，保留全部集群对象；次日 2 分钟唤醒并重 apply 网关 YAML。
> - **跨周超过 3 天不用**：执行 `bash scripts/down_gke.sh` 逆序销毁集群与网关，再用 `python scripts/cleanup_gcp_api.py --project=<PROJECT_ID>` 只读巡检（需执行清理时加 `--apply --project=<PROJECT_ID> --yes`）确认 Forwarding Rule 与静态 IP 严格归 `0`。

---

> **导航**：← 上一册：[第 06 册：三层微服务架构设计、探针 QoS 与东西向治理](./06-三层微服务架构设计_探针QoS与东西向治理.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 08 册：CI/CD 持续交付演进 从 Jenkins 直连到 Helm 与 Argo CD GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) →
>
> **KubeForge 全链路位置**：**第 7 站（南北向入口现代化）** · 上一站：[06 三层微服务](./06-三层微服务架构设计_探针QoS与东西向治理.md) → 本站产出：GCE Ingress 与 Gateway API `90/10` 灰度入口 → 下一站：[08 CI/CD 与 GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md)
