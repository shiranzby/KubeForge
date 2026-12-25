# 第 06 册：三层微服务架构设计、探针 QoS 与东西向治理

> **导航**：← 上一册：[第 05 册：GKE 集群创建、节点池运维与日常集群管理](./05-GKE集群创建_节点池运维与日常集群管理.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 07 册：南北向流量网关 GCE Ingress 与 Gateway API 金丝雀发布](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) →
>
> **KubeForge 全链路位置**：**第 6 站（业务核心三层微服务）** · 上一站：[05 GKE 集群](./05-GKE集群创建_节点池运维与日常集群管理.md) → 本站产出：Nginx → Go API → Redis 全栈 Helm 应用与零信任隔离 → 下一站：[07 流量网关与金丝雀](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md)
>
> **初学者同步搭档（强烈推荐！）**：本册对象一下子变多（Deployment、StatefulSet、DaemonSet、ConfigMap、Secret、HPA、PDB、NetworkPolicy），建议立刻同时打开 [**第 12 册：Kuboard 可视化面板部署、GKE 接入与图形化运维实战**](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)（`http://127.0.0.1:10088`），边看彩色拓扑卡片边敲命令，理解速度翻 3 倍！
>
> **本册对应闸门**：`G4`–`G7`（生产级微服务架构、服务发现、弹性伸缩与微隔离） · **预计学习时长**：120–150 分钟 · **包含标注图**：23 张（含 5 张脱敏实拍标注截图、真实控制台/终端标注图、字段与结构拆解图及原理/SOP 图解）
> **本册学完你能独立做到**：用生活类比秒懂 K8s **8 大核心对象**、逐行读懂本项目真实 **三层微服务（Nginx 前端 UID `101` → Go API `v2.2.0` UID `10001` → Redis 7.2 StatefulSet UID `999`）** 的源码与 Helm 模板、在本机跑通 `5/5 PASS` Go 单元测试、用 CoreDNS 验证服务发现、讲清 `startupProbe / livenessProbe / readinessProbe` 隔离原则（防级联重启雪崩！）、掌握 QoS 驱逐优先级与 HPA 压测扩缩容，并实测 **`NetworkPolicy` 零信任 Redis 隔离**。
>
> > **本章最低集群规格与断档恢复**：`standard` 档（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`）。若昨天已休眠或删集群，今天一条命令无缝续学：`bash scripts/resume_lab.sh --chapter 06`（有休眠集群则 2 分钟扩回 2 台节点保留全部对象；无则自动按 `standard` 重建）。
> >
> > **`kubeadm ↔ GKE` 核心对照**：本地 `kubeadm` 靠手装 Flannel/Calico 才生效 `NetworkPolicy`，GKE 则需建集群时显式加 `--enable-network-policy`（或 Dataplane V2），否则策略对象虽能创建但**不会拦截任何包**；存储方面 `standard-rwo` 替代了本地 NFS/Longhorn，而 `Deployment / StatefulSet / Probe / QoS / HPA` 等核心对象行为 100% 一致。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册部署三层微服务并演练探针隔离、HPA、PDB 与零信任 `NetworkPolicy`。

| 类别 | 仓库路径 / 镜像 | 固定版本 / 标签 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **三层 Helm Chart** | `deploy/helm/kube-forge/` | `chart 0.2.0` / `app v2.2.0` | [Chart.yaml](../deploy/helm/kube-forge/Chart.yaml) · [values.yaml](../deploy/helm/kube-forge/values.yaml) |
| **独立 HPA / PDB 清单** | `deploy/base/hpa.yaml` · `deploy/base/pdb.yaml` | `2..5 / CPU 70%` · `minAvailable: 1` | [hpa.yaml](../deploy/base/hpa.yaml) · [pdb.yaml](../deploy/base/pdb.yaml) |
| **零信任网络策略** | `deploy/networkpolicy/zero-trust-kubeforge.yaml` | 仅 Go 可连 Redis `:6379` | [zero-trust-kubeforge.yaml](../deploy/networkpolicy/zero-trust-kubeforge.yaml) |
| **RBAC ServiceAccount** | `deploy/rbac/01-serviceaccounts.yaml` | `kubeforge-app-sa` | [01-serviceaccounts.yaml](../deploy/rbac/01-serviceaccounts.yaml) |
| **Go 后端源码** | `app-go/`（`go.mod` 为 `kube-forge-lab`） | Go `1.23` / `v2.2.0` | [github.com/shiranzby/KubeForge](https://github.com/shiranzby/KubeForge) · [app-go/go.mod](../app-go/go.mod) |
| **核心运行镜像** | `redis` / `nginx` / `alpine` | `7.2-alpine` / `1.27-alpine` / `3.20` | [Docker Hub Redis](https://hub.docker.com/_/redis) · [Nginx](https://hub.docker.com/_/nginx) · [Alpine](https://hub.docker.com/_/alpine) |
| **隔离测试镜像** | `busybox` | `1.36` | [Docker Hub BusyBox](https://hub.docker.com/_/busybox) |

---

## 一、零基础入门：8 个 K8s 核心对象大白话速记（别被名词吓到！）


![零基础秒懂 8 大核心 K8s 对象公寓类比图](../docs/images/06g_eight_k8s_objects_apartment_map.png)

> **图解导读**：把 K8s 想成一栋精装公寓——`Namespace` 是楼栋、`Deployment` 是物业经理、`Pod` 是随时可能重建的出租屋、`Service` 是固定门牌号、`CM/Secret` 是水电卡与钥匙、`NetPolicy` 是门禁刷卡。掌握这 8 个对象已覆盖 85% 的日常工作！

学 K8s 最怕一上来被 8 个英文单词劝退。先用一栋“现代物流园”的生活类比一次记全：

| K8s 核心对象 | 生活类比 | 一句话职责 | 本项目里的真实代表 |
| --- | --- | --- | --- |
| **`Pod`** | **集装箱 / 合租单间** | K8s 最小调度单位，里面可放 1 个或多个容器（共享 IP、同生共死） | `kubeforge-go-65b6b99f74-fkj7j` |
| **`ReplicaSet`** | **班长** | 死盯着点名：要求 2 个相同 Pod，少 1 个立刻补、多 1 个立刻裁 | `kubeforge-go-65b6b99f74` |
| **`Deployment`** | **排长** | 管**无状态**应用的发布升级与回滚——背后自动创建新旧 `ReplicaSet` 平滑交接 | `kubeforge-frontend`、`kubeforge-go` |
| **`StatefulSet`** | **编号公寓管家** | 管**有状态**组件：固定门牌号（`redis-0`）、有序启停、可绑专属存储卷 PVC | `kubeforge-redis`、`loki`、`alertmanager` |
| **`DaemonSet`** | **每栋楼标配门卫** | 集群里**每台节点必跑正好 1 个**（新加一台节点自动补上 1 个！） | `alloy`（日志采集）、`node-exporter` |
| **`Service`** | **前台总机号码** | 给随时会漂移换 IP 的 Pod 提供固定虚拟 IP（`ClusterIP`）与固定域名 | `kubeforge-frontend`、`kubeforge-go`、`kubeforge-redis` |
| **`ConfigMap`** | **墙上公共记事本** | 存放**非敏感**配置文件（改配置不用重新打镜像！） | `kubeforge-frontend-nginx`、`kubeforge-redis-conf` |
| **`Secret`** | **密码保险箱** | 存放密码/令牌（**警示：默认在 etcd 里只是 Base64 编码，绝非加密！**） | `kubeforge-redis-secret` |

```mermaid
flowchart TB
    SVC["Service: kubeforge-go (前台总机 10.30.7.54:80)"] --> RS
    DEP["Deployment: kubeforge-go (排长, 管升级回滚)"] --> RS["ReplicaSet: ...65b6b99f74 (班长, 维持 2 个)"]
    RS --> P1["Pod 1 (集装箱, 10.20.0.x)"]
    RS --> P2["Pod 2 (集装箱, 10.20.1.x)"]
    CM["ConfigMap (记事本)"] -. "挂载配置文件" .-> FE["frontend Deployment (Nginx)"]
    SEC["Secret (保险箱, Base64!)"] -. "secretKeyRef 注入 env" .-> P1
    SEC -. "secretKeyRef 注入 env" .-> P2
    STS["StatefulSet: kubeforge-redis (编号公寓 redis-0)"] --> R0["Pod: kubeforge-redis-0"]
    DS["DaemonSet: alloy (每节点 1 个门卫)"] --> A1["节点 1 alloy"]
    DS --> A2["节点 2 alloy"]
```

---

## 二、三层微服务架构全景与真实红框截图导读

### 2.1 三层微服务架构全景图（告别“只跑一个 Nginx”的玩具项目！）

本项目全部清单编排在 [`deploy/helm/kube-forge/`](../deploy/helm/kube-forge/)（`Chart.yaml` 定义了 `version: 0.2.0`、`appVersion: "v2.2.0"`，且 **`values.yaml` 中的 `image.tag: "v2.2.0"` 保持一致**，部署含 Redis 与故障演练开关的 Go 服务）：

```mermaid
flowchart LR
    U["用户 / Gateway API"] --> FE["Tier 1: kubeforge-frontend (Nginx x2, UID 101)"]
    FE -- "GET /" --> STATIC["静态首页 & /healthz"]
    FE -- "proxy_pass /api/ + X-Request-ID" --> API["Tier 2: kubeforge-go (Go v2.2.0 x2..5 HPA, UID 10001)"]
    API -- "RESP2 TCP 6379 + Secret 密码" --> REDIS["Tier 3: kubeforge-redis (StatefulSet x1, UID 999)"]
    PROM["Prometheus (monitoring ns)"] -- "GET /metrics (15s)" --> API
    ALLOY["Alloy DaemonSet (logging ns)"] -- "采集 JSON stdout 日志" --> API
    NETPOL["NetworkPolicy: 仅放行 app=kubeforge-go 访问 6379"] -.-> REDIS
```

![三层微服务跨双 Worker 反亲和分布、NetworkPolicy 与端口拓扑](../docs/images/06n_3tier_pod_placement_topology.png)

**看图导览与操作要点**：

- **① 双 Worker 软反亲和打散**：`kubeforge-frontend`（UID `101`）与 `kubeforge-go v2.2.0`（UID `10001`）均保持 2 副本分散在 `worker-node-1` 与 `worker-node-2` 上，单个 Spot 节点波动不影响在线服务；`kubeforge-redis-0`（UID `999`）为单副本 StatefulSet。
- **② 端口与 Service 链路严格收敛**：南北向流量先经 `svc/kubeforge-frontend:80 -> 8080`，`/api/` 再反代至 `svc/kubeforge-go:80 -> 8080`，数据层仅暴露集群内 `TCP 6379` 且不绑公网 IP。
- **③ 最小权限与 DaemonSet 底座**：三层均关闭默认 API Token（`automountServiceAccountToken: false`），并由每节点 1 份的 `calico-node` 执行 `kubeforge-redis-only-from-go` 零信任微隔离。

### 2.2 真实红框截图 ①：Tier 1 前端页面（区分 V1 静态镜像 vs Helm 反代模板）

![KubeForge 在线 Web 页面标注图](../docs/images/06a_kubeforge_live_web_annotated.png)

红框 `① → ② → ③` 逐项学习：

1. **红框 ①（`Tier 1 Nginx 前端（UID 101 非 root，反代 /api/ 到 Go API）`）**：这是你通过端口转发或网关打开 `/` 看到的深色卡片页面。**如实说明**：截图中展示的是基础镜像 [`app-v1-nginx/default.conf`](../app-v1-nginx/default.conf) 打出来的 `V1 • Nginx Web Workload` 界面（该文件里的 `location /api/` 是注释模板）；而在第 3 节用 Helm 部署三层微服务时，[`templates/frontend.yaml`](../deploy/helm/kube-forge/templates/frontend.yaml) 会用 `ConfigMap kubeforge-frontend-nginx` **无痛覆盖**容器内 `/etc/nginx/conf.d/default.conf`，立刻激活 `/api/` → `http://kubeforge-go:80/api/` 反向代理，不需要重打镜像！
2. **红框 ②（`展示当前镜像版本与 Git SHA`）**：页面直接显示 **`v1.0.0` · Git SHA: `init100`**——这就是第 04 册构建期 `--build-arg` + `sed` 注入的价值：发版后肉眼刷新一下网页，马上知道流量打到了哪个版本！
3. **红框 ③（`探针端点 /healthz（与 /readyz 分离）`）**：前端同样提供轻量 `/healthz`（进程存活）和 `/readyz`（就绪状态），并且特意关闭 `access_log off`，避免 K8s 每 5 秒探测把业务日志刷屏淹没。

### 2.3 真实红框截图 ②：工作负载全局视角（看清 `StatefulSet` 与 `DaemonSet`！）

**执行环境**：`[GCP 网页控制台点击路径]`
`Kubernetes Engine → 工作负载`

![GKE 工作负载列表 StatefulSet 与 DaemonSet 标注图](../docs/images/06b_gke_kubeforge_workloads_annotated.png)

红框 `① → ② → ③` 逐项学习：

1. **红框 ①（`下拉筛选 kubeforge / monitoring / argocd`）**：点顶部 **`命名空间`** 下拉框！全集群跑着几十个工作负载，学会按 `kubeforge`（业务）、`monitoring`（监控）、`logging`（日志）、`argocd`（发布）筛选，视野瞬间清爽。
2. **红框 ②（`StatefulSet（有状态：alertmanager / loki / redis）`）**：框出的是 `monitoring` 命名空间里的 `alertmanager-kube-prom-stack-kube-prome-alertmanager`（类型为 **`Stateful Set`**、`1/1 OK`）。下面 `argocd` 里也能看到 `argocd-application-controller`（同样是 `Stateful Set`）。切到 `kubeforge` 筛选后，你会看到同样类型为 **`Stateful Set`** 的 `kubeforge-redis`！
3. **红框 ③（`DaemonSet：每台节点必跑 1 个 Alloy 日志采集`）**：框出的是 `logging` 命名空间里的 **`alloy`**，类型 **`Daemon Set`**，Pod 列写着 **`2/2 OK`**——因为我们正好有 2 台 GKE 节点！未来节点池扩到 3 台，`alloy` 会自动变 **`3/3`**，完全不用你手改副本数。

### 2.4 真实红框截图 ③：Deployment 详情页与 CPU/内存 红绿点解读！

**执行环境**：`[GCP 网页控制台点击路径]`
`工作负载 → 命名空间选 kubeforge → 点击 kubeforge-go`

![GKE kubeforge-go Deployment 详情与探针资源标注图](../docs/images/06c_gke_pod_detail_probes_annotated.png)

红框 `① → ② → ③ → ④` 逐项学习：

1. **红框 ①（`一键复制 kubectl 诊断命令`）**：右上角 **`kubectl`** 下拉按钮，点一下就能复制 `describe`、`logs`、`exec` 等现成命令（非常适合刚背不全参数的新手）。
2. **红框 ②（`排障必点：事件 / 日志 / 修订历史 / 调节 HPA`）**：八大选项卡 `概览 | 详情 | 可观测性 | 调节 | 修订历史记录 | 事件 | 日志 | 应用错误（0 个）`——改版回滚点「修订历史记录」，查 `HPA` 伸缩点「调节」，查重启原因点「事件」和「日志」。
3. **红框 ③（`实时 CPU / 内存（红点=limit 绿点=request）`）**：**初学者最容易看糊涂的细节！** 这张图显示的是 `kubeforge-go` **两个副本加起来的聚合总值**（对比 `values.yaml` 里的单 Pod 配置）：
   - CPU 图：红点（`limit`）=`0.3` 核（`2 × 150m`），绿点（`request`）=`0.05` 核（`2 × 25m`），蓝线实耗接近 `0`（极省资源！）。
   - 内存图：红点（`limit`）=`128MiB`（`2 × 64Mi`），绿点（`request`）=`64MiB`（`2 × 32Mi`），蓝线实耗仅 ~`10MiB` 左右！
4. **红框 ④（`标签 app=kubeforge-go 与 version=v2.2.0`）**：**K8s 靠标签（Label）认亲！** `Service`、`HPA`、`PDB`、`ServiceMonitor` 和 `NetworkPolicy` 全都是通过匹配 **`app: kubeforge-go`** 找到它的；而 `version: v2.2.0` 则用来区分新旧发布版本（第 07 册金丝雀灰度会用到）。

![【云端实拍标注】GCP 控制台 kubeforge Deployment 详情与实时 CPU/内存曲线（v2.2.0）](../docs/images/06j_real_kubeforge_go_detail.png)

- **实拍核验（`Kubernetes Engine → 工作负载 → kubeforge`）**：标签清晰标注 `app: kubeforge-go`、`app.kubernetes.io/managed-by: Helm` 与 `version: v2.2.0`，下方 `水平 Pod 自动扩缩器` 状态为 `OK`，有效修订版本 `2`（`kubeforge-8659cf99b6`）保持 `2/2` 就绪。
- **点击复核重点**：顶部 CPU / 内存实时曲线直观对照红线（`limit`）、绿线（`request`）与蓝线实耗；切到「修订历史记录」可随时回滚，切到「事件」排查重启与拉镜像报错。
- **配套关系说明**：紧跟其后的 `06j` **字段与结构拆解图**是对上方实拍截图的补充，重点拆解环境变量 `secretKeyRef`、三探针与 `preStop` 及实时 JSON 日志检索位置。

![字段与结构拆解图 — kubeforge-go 工作负载详情页：环境变量、探针、事件与实时日志](../docs/images/06j_gke_workload_detail_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- **① 核对环境变量与 `Secret` 引用**：当前仓库 `values.yaml` 已将镜像默认设为 `v2.2.0` 且 `ENABLE_DEBUG_FAULT="false"`，`REDIS_PASSWORD` 通过 `secretKeyRef` 按键注入而非明文写入清单。
- **② 逐项核对三探针与 `preStop`**：确认 `startupProbe` 与 `livenessProbe` 仅访问 `/healthz:8080`、`readinessProbe` 访问 `/readyz:8080`，并配 `preStop: sleep 5` 保障滚动发版平滑摘流。
- **③ 排障先看 `Events` 再看 `Live Logs`**：Pod 卡住或探针失败第一时间看 `Events` 选项卡；定位业务慢请求或 5xx 时在 JSON 日志里直接检索 `request_id` 与 `trace_id`。

---

## 三、Go 微服务源码导读 & 本机零成本单元测试（`5/5 PASS`）

### 3.1 零依赖 Redis RESP2 客户端（[`app-go/internal/redisclient/client.go`](../app-go/internal/redisclient/client.go)）

- 直接使用 Go 标准库 `net.DialTimeout` 手写极简 **RESP2 协议**（支持 `AUTH`、`PING`、`GET`、`SET`、`INCR`），**零第三方 SDK 依赖**，编译出来镜像才 `6.7 MB`！
- 强制注入 `1500ms` 拨号与读写超时（`conn.SetDeadline`），防止下游 Redis 卡顿把上游 Go 协程池活活拖死。

### 3.2 生产级微服务必备的 5 个工程设计（[`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go)）

1. **优雅停机（Graceful Shutdown）**：监听 `SIGINT` / `SIGTERM`，先置 `readyFlag=false` 主动摘流等待 `5s`（配合 `preStop: sleep 5` 与 `terminationGracePeriodSeconds: 60`），再调用 `srv.Shutdown(ctx)` 留出最多 `40s` 排空在途请求，彻底消除滚动升级 `502 Bad Gateway`。
2. **`X-Request-ID` 全链路追踪**：前端 Nginx 注入 `$request_id` → Go 服务中间件 `withObservability` 原样回写响应头，并塞进每一条 JSON 日志，排障时拿一个 ID 就能串起前后端日志！
3. **三探针职责彻底分离**：
   - `/healthz`（`livenessProbe` + `startupProbe`）：**只返回 `200 ok`，绝不连 Redis！**
   - `/readyz`（`readinessProbe`）：当 `REDIS_REQUIRED=true` 时主动 `redis.Ping()`，一旦断开立刻返 **`503 Service Unavailable`**！
4. **低基数 Prometheus 指标（避免内存爆炸！）**：暴露 `/metrics`，注册 **6 个核心指标**——`kubeforge_http_requests_total{method,route,status}`、`kubeforge_http_request_duration_seconds{method,route}`、`kubeforge_http_in_flight_requests`、`kubeforge_dependency_calls_total{target,outcome}`、`kubeforge_llm_requests_total{outcome}`、`kubeforge_app_info{version,git_sha}`。**面试加分点：绝不把 `request_id` 或用户 ID 放进 Prometheus 标签！**
5. **受控故障注入接口 `POST /debug/fault`**：源码与 `values.yaml` 默认均关闭 **`ENABLE_DEBUG_FAULT=false`**（返回 `403 Forbidden`，安全默认！），仅在第 10 册混沌演练时通过 `--set env.enableDebugFault=true` 显式打开，才支持注入延迟（`delay_ms`）、错误率（`error_pct`）、摘流（`ready: false`）与内存泄漏（`alloc_mb`）！

### 3.3 在本机跑通全部 5 个 Go 单元测试（零云费用！）

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 先确认本机 Go 版本 >= 1.23：`go version`
cd "<你的仓库路径>\k8s-learn-gcp\app-go"
# 如拉依赖超时可加代理（不需要则注释掉）：
$env:HTTP_PROXY="http://127.0.0.1:7890"
$env:HTTPS_PROXY="http://127.0.0.1:7890"
go test -v ./...
```

实测标准输出（`5/5 PASS`！）：

```text
=== RUN   TestHealthAndReady
--- PASS: TestHealthAndReady (0.00s)
=== RUN   TestItemsMemoryFallbackAndPost
--- PASS: TestItemsMemoryFallbackAndPost (0.03s)
=== RUN   TestDebugFaultDisabledByDefault
--- PASS: TestDebugFaultDisabledByDefault (0.00s)
=== RUN   TestReadyzFailsWhenRequiredRedisUnreachable
--- PASS: TestReadyzFailsWhenRequiredRedisUnreachable (0.00s)
PASS
ok  github.com/shiranzby/kube-forge-lab/app-go/cmd/server
=== RUN   TestRedisClientRoundTrip
--- PASS: TestRedisClientRoundTrip (0.00s)
PASS
ok  github.com/shiranzby/kube-forge-lab/app-go/internal/redisclient
```

> **仓库与 Go Module 路径说明**：本课程 GitHub 仓库已统一为 [`github.com/shiranzby/KubeForge`](https://github.com/shiranzby/KubeForge)，而 [`app-go/go.mod`](../app-go/go.mod) 为保持导入兼容仍沿用 `module github.com/shiranzby/kube-forge-lab/app-go`，因此 `go test` 输出中显示该路径属正常现象。
>
> 特别看第 4 个测试 **`TestReadyzFailsWhenRequiredRedisUnreachable`**——我们甚至不用起真集群，在笔记本上就能把“Redis 挂了 → `/readyz` 返 `503` 而 `/healthz` 保持 `200`”的核心契约验证死！

---

## 四、Helm 三层模板逐行掰开讲（100% 对照真实仓库 YAML）

### 4.1 `values.yaml` 核心旋钮速查（[`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml)）

```mermaid
flowchart LR
    V1["values.yaml: image / env / resources"] --> T1["templates/app.yaml<br/>Deploy + Svc + ServiceMonitor"]
    V2["values.yaml: autoscaling / pdb / networkPolicy"] --> T1B["templates/app.yaml<br/>HPA + PDB + NetPol"]
    V3["values.yaml: frontend.*"] --> T2["templates/frontend.yaml<br/>Nginx ConfigMap + Deploy + Svc"]
    V4["values.yaml: redis.*"] --> T3["templates/redis.yaml<br/>Secret + StatefulSet + NetPol"]
    V5["values.yaml: serviceAccount.*"] --> T4["templates/serviceaccount-rbac.yaml<br/>kubeforge-app-sa"]
```

| 字段 | 默认值 | 大白话作用 |
| --- | --- | --- |
| `replicaCount` | `2` | Go API 默认 2 副本防单点 |
| `image.tag` | `"v2.2.0"` | 与 `Chart.yaml` 的 `appVersion` 对齐，拉最新含 Redis 与完整探针版 |
| `serviceAccount.automountServiceAccountToken` | `false` | 最小权限加固：业务 Pod 不调 K8s API，禁挂默认 Token |
| `env.enableDebugFault` | `"false"` | 默认安全关闭；仅第 10 册混沌演练显式传入 `--set env.enableDebugFault=true` |
| `env.redisRequired` | `"true"` | 开启后 `/readyz` 会校验 `redis.Ping()` |
| `resources.requests / limits` | `25m/32Mi` vs `150m/64Mi` | 决定 QoS 为 `Burstable` 且成为 HPA 分母 |
| `autoscaling` | `2..5`，CPU `70%` | 超过 `25m × 70% = 17.5m` 即触发扩容 |
| `pdb.minAvailable` | `1` | 维护驱逐期间至少留 1 个可用副本 |
| `networkPolicy.enabled` | `true` | 同时下发 Go 入站放行和 Redis 零信任隔离策略 |
| `ingress.enabled` | `false` | **防扣费关键！** 用 Gateway API 时必须关掉，免得多出一台 `$18/月` GCE L7 负载均衡！ |
| `serviceMonitor.interval` | `15s` | 匹配 Prometheus 栈 `release: kube-prom-stack` 标签自动抓 `/metrics` |

### 4.2 Tier 1 前端模板（[`templates/frontend.yaml`](../deploy/helm/kube-forge/templates/frontend.yaml)）

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: kubeforge-frontend-nginx
data:
  default.conf: |
    server {
      listen 8080;
      location /api/ {
        proxy_pass http://kubeforge-go:80/api/;          # 通过 CoreDNS 短域名反代给 Tier 2 Go Service！
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;      # 生成唯一追踪 ID 传给 Go 后端
        proxy_connect_timeout 3s;                       # 后端卡死 3s 快速失败，别堆积连接
        proxy_read_timeout 10s;
      }
    }
```

**关键挂载技巧**：`frontend.yaml` 的容器 `securityContext` 设了 `runAsNonRoot: true` + `runAsUser: 101`（匹配 Nginx 镜像 `USER nginx`），并通过 `volumeMounts` 的 **`subPath: default.conf`** 只精准替换 `/etc/nginx/conf.d/default.conf` 这一个文件（不冲掉同目录下其他文件）。*小提示：使用 `subPath` 挂载 ConfigMap 时，修改 ConfigMap 后 K8s 不会自动热更新容器内文件，必须执行 `kubectl rollout restart deployment/kubeforge-frontend`！*

### 4.3 Tier 2 Go API 模板（[`templates/app.yaml`](../deploy/helm/kube-forge/templates/app.yaml)）

```yaml
      serviceAccountName: kubeforge-app-sa
      automountServiceAccountToken: false         # 就算黑客突破容器，也偷不到 K8s API Token！
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001                          # 纯数字 UID，kubelet 可直接校验
      containers:
        - name: app
          image: "us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0"
          env:
            - name: REDIS_ADDR
              value: "kubeforge-redis:6379"       # 同命名空间内直接用短域名
            - name: REDIS_REQUIRED
              value: "true"
            - name: REDIS_PASSWORD
              valueFrom:
                secretKeyRef:                     # 从 Secret 按键引用，绝不把密码明文写进 Deployment！
                  name: kubeforge-redis-secret
                  key: redis-password
          startupProbe:
            httpGet: { path: /healthz, port: http }
            failureThreshold: 12                  # 最长 12 × 5s = 60s 慢启动保护期
            periodSeconds: 5
          livenessProbe:
            httpGet: { path: /healthz, port: http }  # 绝不耦合 Redis！防雪崩重启
            initialDelaySeconds: 5
            periodSeconds: 10
            failureThreshold: 3                   # 连续失败 3 次（~30s）才会重启容器
          readinessProbe:
            httpGet: { path: /readyz, port: http }   # 内部 Ping Redis，断连返 503 只摘流不杀 Pod！
            initialDelaySeconds: 3
            periodSeconds: 5
            failureThreshold: 3
```

### 4.4 Tier 3 Redis 模板（[`templates/redis.yaml`](../deploy/helm/kube-forge/templates/redis.yaml)）

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: kubeforge-redis-conf
data:
  redis.conf: |
    appendonly yes                  # 开启 AOF 持久化（但注意下面实验版挂的是 emptyDir）
    maxmemory 64mb                  # 限制 Redis 堆内存 64MB，留出空间防突破容器 limits 96Mi 触发 OOMKilled！
    maxmemory-policy allkeys-lru    # 内存满了按最近最少使用自动淘汰老 Key
    protected-mode yes              # 开启保护模式，必须带密码才能连
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: kubeforge-redis
spec:
  serviceName: kubeforge-redis
  replicas: 1
  template:
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 999              # redis 官方镜像自带用户 redis (UID 999)
        fsGroup: 999                # 确保存储卷目录属组可写
      containers:
        - name: redis
          image: redis:7.2-alpine
          command: ["sh", "-c", "exec redis-server /etc/redis/redis.conf --requirepass \"$REDIS_PASSWORD\""]
          # 注意 exec！让 redis-server 顶替 sh 成为容器 PID 1，直接收到 SIGTERM 优雅落盘！
          livenessProbe:
            tcpSocket: { port: redis }     # 只查 6379 端口是否还听着
          readinessProbe:
            exec:
              command: ["sh", "-c", "redis-cli -a \"$REDIS_PASSWORD\" --no-auth-warning ping | grep -q PONG"]
          volumeMounts:
            - { name: redis-conf, mountPath: /etc/redis/redis.conf, subPath: redis.conf }
            - { name: redis-data, mountPath: /data }
      volumes:
        - name: redis-data
          emptyDir: {}              # 【诚实说明】实验环境用 emptyDir 省盘钱；Pod 重建会清空数据！
                                    # 生产环境应改为 volumeClaimTemplates 申请 standard-rwo PVC！
```

> **好细节赞叹**：`redis.yaml` 里 `maxmemory 64mb` **故意小于** 容器 `limits.memory: 96Mi`！这样业务写爆内存时 Redis 会优雅按 LRU 淘汰老 Key，而不是直接被 Linux 内核 `OOMKilled (Exit 137)` 打死重启！另外实验环境用 `emptyDir: {}` 是为了零残留省磁盘费，面试被问到记得补一句：“**生产必须用 `StatefulSet.spec.volumeClaimTemplates` 动态申请持久盘 PVC（例如 `standard-rwo`），并配合主从哨兵或 Memorystore 托管 Redis！**”

---

## 五、手把手部署三层微服务、端到端验真与 CoreDNS 发现

### 5.1 Helm 一键部署三层微服务（先预检再真装！）

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp

# 1. 创建命名空间并下发第 03 册的 RBAC ServiceAccount（包含 kubeforge-app-sa）
#    [真实踩坑提示] Helm 所有权冲突：若预先用 kubectl apply 创建了 ServiceAccount kubeforge-app-sa，
#    它缺少 app.kubernetes.io/managed-by: Helm 标签，直接执行 helm upgrade --install kubeforge 会被阻断！
#    因此下面必须显式加 --set serviceAccount.create=false（或改用 Helm 全权托管前先删除手工预建对象）。
kubectl create namespace kubeforge --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deploy/rbac/01-serviceaccounts.yaml

# 2. 【好习惯】Helm 语法检查 + 渲染预览（不改集群，肉眼检查 YAML！）
helm lint deploy/helm/kube-forge
helm template kubeforge-go deploy/helm/kube-forge \
  --set image.tag=v2.2.0 \
  --set serviceAccount.create=false | head -n 60

# 3. 正式部署！显式传入你自己的 GCP PROJECT_ID 与 REGION 避免拉取默认作者仓报 403，并用 --set 注入强密码！
PROJECT_ID="${GCP_PROJECT:-k8s-learn-shy}"
REGION="${GCP_REGION:-us-central1}"
helm upgrade --install kubeforge-go deploy/helm/kube-forge \
  -n kubeforge \
  --set image.repository="${REGION}-docker.pkg.dev/${PROJECT_ID}/kube-forge/kubeforge-go" \
  --set image.tag=v2.2.0 \
  --set frontend.image.repository="${REGION}-docker.pkg.dev/${PROJECT_ID}/kube-forge/kubeforge-nginx" \
  --set serviceAccount.create=false \
  --set redis.auth.defaultPassword="<替换为你的实验强密码>" \
  --wait --timeout 5m

# 4. 一眼总览全部三层资源！
kubectl -n kubeforge get deploy,sts,pods,svc,endpointslices,cm,secret,hpa,pdb,networkpolicy
```

![Helm 四步发布与回滚闭环：template -> lint -> upgrade -> rollback](../docs/images/06q_helm_release_upgrade_flow.png)

**看图导览与操作要点**：

- **① 上线前先过离线门禁**：每次改完 Chart 或 `values.yaml`，依次执行 `helm template`（核对展开后的 `v2.2.0` 标签、端口与探针）和 `helm lint`（确保 `0 failed`），把低级 YAML 错误拦在集群外。
- **② 幂等升级并加 `--wait` 验真**：使用 `helm upgrade --install kubeforge-go` 搭配 `--wait --timeout 5m`，并用 `--set` 动态注入 Redis 密码，杜绝把密码硬编码提交进 Git。
- **③ 异常秒级回滚并回写 Git**：若探针或 `/api/items` 验收失败，立刻执行 `helm rollback kubeforge-go <prev_rev> -n kubeforge` 止血，再回仓库修正 Chart 闭环重发。

### 5.2 实测标准输出逐列判读（摘自 `evidence/14-v2-resources.txt`、`15-` 与 `17-`）

下表展示早期 V2 实测快照（`evidence/14-v2-resources.txt`，升级 `v2.1.0/v2.2.0` 后会额外多出 `kubeforge-frontend` 和 `kubeforge-redis`）：

```text
NAME                                 READY   STATUS    RESTARTS   AGE
pod/kubeforge-go-65b6b99f74-fkj7j    1/1     Running   0          28s
pod/kubeforge-go-65b6b99f74-hzchj    1/1     Running   0          28s

NAME                    TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE
service/kubeforge-go    ClusterIP   10.30.7.54     <none>        80/TCP    28s

NAME                                               REFERENCE                 TARGETS       MINPODS   MAXPODS   REPLICAS   AGE
horizontalpodautoscaler.autoscaling/kubeforge-go   Deployment/kubeforge-go   cpu: 0%/70%   2         5         2          28s

NAME                                      MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
poddisruptionbudget.policy/kubeforge-go   1               N/A               1                     28s

NAME                                                      POD-SELECTOR       AGE
networkpolicy.networking.k8s.io/kubeforge-go-allow-http   app=kubeforge-go   28s
```

![KubeForge V2 核心资源全景实测输出解读](../docs/images/06f_hpa_v2_resources_evidence_annotated.png)

逐列判读要点：
- **`SERVICE CLUSTER-IP`**：`10.30.7.54`，正好落在第 02 册的 `gke-services`（`10.30.0.0/20`）网段！`EXTERNAL-IP` 为 `<none>` 说明只在集群内访问，安全不暴露公网。
- **`HPA TARGETS`**：`cpu: 0%/70%`（空闲实测常在 `0%–1% / 70%`），如果显示 **`<unknown>/70%`** 则是漏配 `requests.cpu` 或 `metrics-server` 异常！
- **`PDB ALLOWED DISRUPTIONS`**：当前 2 个副本、`MIN AVAILABLE = 1`，所以此刻**最多同时允许驱逐 `1` 个 Pod**（变成 `0` 时 `drain` 会被拦下护盘！）。

### 5.3 验证「前端 Nginx → Go API → Redis」全链路与 `X-Request-ID`

![【集群实拍标注】KubeForge 前端应用实时响应页面（V1 Nginx Web Workload）](../docs/images/06i_real_app_ui.png)

- **实拍核验**：当前截图记录的是 V1 `Nginx Web Workload` 基线界面（构建版本 `v1.0.0`、Git SHA `init100`），底部已标出启用 `/healthz` 探针与 Prometheus 指标采集。
- **点击与接口核对**：从 V1 切到 Helm 三层版本（`v2.2.0`）后，用下方 `curl` 命令核验 `/api/items` 经过 Nginx 反代直连 Go 与 Redis，确认响应头带回 `X-Request-ID`。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，完整呈现 V2.2.0 三层联动页面中的 Redis 计数、`Trace ID` 透传与 AI 诊断面板分区。

![字段与结构拆解图 — KubeForge 业务前端实时页面（V2.2.0 全链路联动）](../docs/images/06i_kubeforge_live_app_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- **① 确认探针状态与 Redis 共享计数**：打开经 Helm 反代激活的前端入口后，核对 `/healthz` 与 `/readyz` 均为绿色健康状态，且连刷 `/api/items` 时 `backend` 固定为 `"redis"`、`visits` 全局严格 `+1`。
- **② 核对 `Trace ID` 全链路透传**：Nginx 会自动生成 `X-Request-ID` 传给 Go API，`kubeforge-go v2.2.0` 的 `withObservability` 中间件同时回写 `X-Trace-ID`（兼容 W3C `traceparent` 与 `sw8`）并落入 JSON 日志。
- **③ 认识内置 AI 诊断入口**：前端可联动 `POST /api/ai/diagnose` 接口提交异常 Pod 与 Events；未接入本地 Ollama 时会自动降级为 `offline-rules` 规则引擎兜底，不报错不阻塞。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 启动本地端口转发到前端 Nginx Service（注意转的是 frontend，不是直接打 go！）
# 注：统一使用 18086 端口（已在 scripts/tunnel_helper.ps1 默认映射，避免与第 21 册 SkyWalking UI :18088 冲突！）
kubectl -n kubeforge port-forward svc/kubeforge-frontend 18086:80 >/tmp/pf-fe.log 2>&1 &
PF_PID=$!
sleep 2

# 2. 连续请求 3 次 /api/items（经过 Nginx 反代 → Go API → Redis INCR 全局计数器！）
curl -s http://127.0.0.1:18086/ | grep "KubeForge"
curl -s http://127.0.0.1:18086/api/items | jq .
curl -s http://127.0.0.1:18086/api/items | jq '{backend, visits}'
curl -s -X POST http://127.0.0.1:18086/api/items \
  -H "Content-Type: application/json" \
  -d '{"name":"gateway-api","status":"programmed"}' | jq .

# 3. 检查响应头 X-Request-ID 是否从 Nginx 透传给了 Go 并原样返回！
curl -sI http://127.0.0.1:18086/api/items | grep -i x-request-id

# 4. 顺手看一眼 /metrics 与 JSON 结构化日志（配合后面第 09 册 Loki / Prometheus）
kill $PF_PID 2>/dev/null || true
kubectl -n kubeforge logs -l app=kubeforge-go --tail=5
```

**核心验收判据**：
- `backend` 必须返回 **`"redis"`**（而不是 `"memory"` 或 `"memory-fallback"`！）。
- `visits` 每次请求严格 `+1`（`1 → 2 → 3`），哪怕流量轮询打到不同 `kubeforge-go` 副本，计数器依然全局共享递增！
- `POST /api/items` 返回 `201 Created`，再 `GET` 能读到刚写入的 `"gateway-api"`。
- JSON 日志真实格式参考（摘自 `evidence/17-v2-json-logs.txt`）：
  ```json
  {"git_sha":"gitops200","latency_ms":0,"level":"info","method":"GET","path":"/api/items","request_id":"d09a9715422549b7","status":200,"timestamp":"2026-12-22T15:10:14.339538766Z","version":"v2.0.0"}
  ```
- Prometheus `/metrics` 真实格式参考（摘自 `evidence/15-v2-http-metrics.txt`，同时还会有 `kubeforge_http_requests_total` 等业务 RED 指标）：
  ```text
  go_goroutines 11
  go_info{version="go1.23.12"} 1
  go_memstats_alloc_bytes 211392
  ```

### 5.4 Service 四大类型速查 & `EndpointSlice` 流量分发原理

初学者经常困惑：“访问 `http://kubeforge-go:80`，请求到底是怎么精准找到那 2 个 Pod 的？”答案就在 **`EndpointSlice`（端点切片）**——K8s 背后会自动维护一张“当前所有通过了 `readinessProbe` 的健康 Pod IP 名单”，`kube-proxy` 只把流量转发给这张名单上的 IP！

| Service 类型 | 生活类比 | 谁能访问？ | 本项目用法 |
| --- | --- | --- | --- |
| **`ClusterIP`（默认）** | **公司内部短号** | 仅集群内部 Pod 可访问（最安全！） | `kubeforge-frontend` / `kubeforge-go` / `kubeforge-redis` |
| **`NodePort`** | **每台宿主机开个固定小窗** | 节点 IP + `30000–32767` 高位端口 | 仅调试/老式方案，生产慎开公网 |
| **`LoadBalancer`** | **云端自动买台公网 LB** | 公网直连（注意：GKE 上每个约 `$18/月`！） | 慎用！多微服务应共用 Gateway API / Ingress |
| **`ExternalName`** | **通讯录别名跳转** | 把内部 Service 名解析到外部域名（CNAME） | 对接 Cloud SQL / 外部 SaaS |
| **Headless（`clusterIP: None`）** | **跳过总机直查分机表** | 返回每个 Pod 真实 IP（常配 `StatefulSet`） | 多副本 Redis/Kafka 选主直连 |

![【云端实拍标注】GCP 控制台 kubeforge Service ClusterIP 10.30.11.103 与跨双节点 Pod 端点](../docs/images/06k_real_kubeforge_go_svc_endpoints.png)

- **实拍核验（`网关、服务和入站流量 → 服务 → kubeforge`）**：现场 `ClusterIP` 为 `10.30.11.103`，标签带 `app: kubeforge-go` 与 `app.kubernetes.io/managed-by: Helm`，同时关联 `kubeforge`（`2/2 OK`）与 `kubeforge-go`（`2/2 OK`）共 **4 个就绪 Pod**。
- **跨双节点分布核查**：下方端点表可见 `10.20.0.25`、`10.20.1.34`、`10.20.0.69`（及滚动列表内的第 4 个跨节点副本）分布在两个 Worker 节点上且 `重启次数` 均为 `0`。
- **配套关系说明**：紧跟其后的 **字段与结构拆解图**是对上方实拍截图的补充，专门拆解 `Selector` 失配出现 `<none>` 端点时的排障路径。

![字段与结构拆解图 — Service 与 Endpoints 绑定排查页：选择器失配导致 <none> 排障](../docs/images/06k_service_endpoints_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- **① 第一眼盯紧 `Endpoints` 是否为 `<none>`**：只要列表出现 `<none>`，就说明当前没有任何健康 Pod 被纳入转发名单，流量打到 `ClusterIP` 必然超时或报 502。
- **② 逐字符比对 `Selector` 与 Pod 标签**：最常见失配原因是 Service 写了 `app=kubeforge-api` 而 Pod 实际挂着 `app=kubeforge-go`；执行 `kubectl get pods --show-labels` 一眼抓出拼写差异。
- **③ 区分“标签错”与“探针未就绪”**：若标签完全一致却依然 `<none>`，说明 Pod 的 `readinessProbe`（`/readyz`）返回 `503` 被自动摘流；修正后 `EndpointSlice` 会在数秒内自动回填 IP。

### 5.5 CoreDNS 服务发现与 `Secret` Base64 安全验证

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 启动一个临时调试 Pod 测 CoreDNS 完整 FQDN 解析
kubectl -n kubeforge run net-debug --rm -it --restart=Never --image=busybox:1.36 -- sh
```

**执行环境**：`[Pod 容器内调试终端]`（`/ #`）

```sh
# 完整域名格式：<Service名>.<Namespace>.svc.cluster.local
nslookup kubeforge-go.kubeforge.svc.cluster.local
nslookup kubeforge-redis.kubeforge.svc.cluster.local
# 退出后 --rm 会自动销毁这个临时 Pod！
exit
```

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 验证安全加固：kubeforge-go 容器内确实没有挂载默认 K8s API Token！
GO_POD=$(kubectl -n kubeforge get pod -l app=kubeforge-go -o jsonpath='{.items[0].metadata.name}')
kubectl -n kubeforge exec "$GO_POD" -- ls -la /var/run/secrets/kubernetes.io/serviceaccount 2>&1 || true
# 预期：No such file or directory（说明 automountServiceAccountToken: false 生效！）

# 2. 亲眼戳破“Secret 等于加密”的初学者误区！
kubectl -n kubeforge get secret kubeforge-redis-secret \
  -o jsonpath='{.data.redis-password}' | base64 -d; echo ""
```

> **必考安全认知**：Kubernetes `Secret` 默认存进 `etcd` 时只是 **Base64 编码**（任何会 `base64 -d` 的人一秒还原明文！）。生产环境必须叠加三层防御：① **RBAC 最小权限**（严禁普通研发读取 Secret）；② 开启 GKE **Application-layer Secrets Encryption（Cloud KMS 信封加密 etcd）**；③ 用 **External Secrets Operator / GCP Secret Manager** 集中轮换托管。

![【云端实拍标注】GCP 控制台全集群 ConfigMap 与 Secret 配置清单（按非系统对象过滤）](../docs/images/06m_real_configmaps_secrets.png)

- **实拍核验（`Kubernetes 资源 → Secret 和 ConfigMap`）**：开启过滤条件 `是系统对象: False` 后，可直观看到配置按命名空间严格隔离——`monitoring` 集中存放 `alertmanager-kube-prom-stack-*` 告警 Secrets，`argocd` 集中存放 `argocd-cm`、`argocd-initial-admin-secret`、`argocd-rbac-cm`、`argocd-redis` 等对象。
- **点击复核重点**：点击列表上方「命名空间」下拉框切到 `kubeforge`，即可核对 `kubeforge-frontend-nginx`、`kubeforge-redis-conf` 与 `kubeforge-redis-secret`；切记网页圆点脱敏不代表已加密。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，重点标示 `redis-secret` 脱敏字段、`secretKeyRef` 环境变量注入与 `subPath` 不热更新注意事项。

![字段与结构拆解图 — ConfigMap 与 Secret 挂载界面：redis-secret 脱敏与环境变量注入](../docs/images/06m_configmap_secret_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- **① 分清明文记事本与脱敏保险箱**：`kubeforge-frontend-nginx`、`kubeforge-redis-conf` 属于 `ConfigMap`；`kubeforge-redis-secret` 属于 `Opaque Secret`，界面默认圆点脱敏显示，切记这只是防窥而非加密。
- **② 牢记 `subPath` 与 `env` 都不热更新**：修改 `subPath` 挂载的 ConfigMap 或轮换 `secretKeyRef` 密码后，必须同步执行 `kubectl rollout restart` 重启相关工作负载，避免新旧密码不一致报 `auth failed`。
- **③ 严禁把真密码写入 Git**：仓库 `values.yaml` 中的占位密码仅作实验说明，部署时务必通过 `--set` 覆盖，生产环境叠加 Cloud KMS 加密 etcd 与 External Secrets 托管。

---

## 六、三探针生死分离、QoS 驱逐优先级与 HPA 压测实战

### 6.1 为什么 `livenessProbe` 绝对不能去 Ping Redis？（级联雪崩重启图解！）

生活类比：你是餐厅主厨（`kubeforge-go`），今天煤气供应商（`Redis`）断气 10 秒钟：
- **`readinessProbe`（就绪探针 = 门外翻牌“暂停接客”）**：发现没气，先挂出「暂停营业」牌子（K8s 把你从 `EndpointSlice` 摘流），等气来了自动翻回「营业」。**全程零重启！**
- **`livenessProbe`（存活探针 = 叫救护车把主厨抬走换新人）**：**如果傻乎乎把 `redis.Ping()` 放进 `livenessProbe`**，断气 30 秒后 K8s 以为主厨晕倒了，把所有 Pod 全部杀掉重启！新主厨上来还是没气，30 秒后又全杀一遍——**全军陷入“级联重启风暴（Restart Storm）”**，哪怕 Redis 恢复了，启动瞬间的建连风暴还会再把 Redis 打死一遍！
- **`startupProbe`（启动探针 = 给新手厨师 60 秒热锅时间）**：在它第一次通过前，暂缓执行 `liveness`/`readiness`，防止慢启动应用还没热完身就被 `liveness` 误杀。

```mermaid
stateDiagram-v2
    [*] --> StartupProbe: 容器启动 (/healthz, 最长 12x5s=60s)
    StartupProbe --> Running: 首次返回 200 OK
    Running --> Ready: readinessProbe /readyz 返 200 (接入流量)
    Ready --> NotReady: Redis 断连 /readyz 返 503 (摘流但绝不重启!)
    NotReady --> Ready: Redis 恢复 (自动恢复接流)
    Running --> Restarting: livenessProbe /healthz 连续失败 3 次 (进程真死锁才重启!)
    Restarting --> StartupProbe: kubelet 重建容器
```

![三探针生死分离状态机图解](../docs/images/06d_three_probes_lifecycle.png)

三探针核心参数对照表：

| 字段 | 含义 | 本项目 `kubeforge-go` 配置 |
| --- | --- | --- |
| `initialDelaySeconds` | 启动后再等几秒开始第一次探测 | `liveness: 5s` / `readiness: 3s` |
| `periodSeconds` | 每隔几秒探一次 | `startup: 5s` / `liveness: 10s` / `readiness: 5s` |
| `timeoutSeconds` | 单次探测超几秒算失败（默认 `1s`） | 默认 `1s`（生产慢接口建议调 `2–3s`） |
| `failureThreshold` | 连续失败几次才判定不健康 | `startup: 12` / `liveness: 3` / `readiness: 3` |
| `successThreshold` | 失败后连续成功几次才恢复（liveness 必为 `1`） | 默认 `1` |

![三探针与 preStop 四阶段生命周期协同与避坑卡片](../docs/images/06o_3probes_lifecycle_step_guide.png)

**看图导览与操作要点**：

- **① 慢启动靠 `startupProbe` 护航**：在首次 `/healthz` 返回 `200` 前暂缓执行其他两类探针，最多给足 `12×5s = 60s` 热身期，避免把 `liveness` 的延迟时间被迫拉太长。
- **② 摘流与重启彻底解耦**：`readinessProbe`（`/readyz`）负责检测 Redis 断连后 `503` 摘流但不杀 Pod；`livenessProbe`（`/healthz`）绝不连 Redis，防止下游抖动引发全站级联重启。
- **③ 发版靠 `preStop` 消除 `502`**：滚动更新时 `preStop: sleep 5` 先等 `kube-proxy` 与网关摘完端点，再给 Go 服务留足 `40s` 优雅排空在途请求（总宽限 `60s`）。

**亲眼见证「`/readyz` 摘流但绝不重启 Pod」实验（面试王牌演示！）**：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 0. 因为 values.yaml 默认安全关闭 ENABLE_DEBUG_FAULT="false"，演练前先显式开启（不改其他参数）！
helm upgrade kubeforge-go deploy/helm/kube-forge -n kubeforge --reuse-values \
  --set env.enableDebugFault="true" --wait --timeout 3m

# 1. 先记录当前 2 个健康端点 IP 和 RESTARTS=0
kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=kubeforge-go
kubectl -n kubeforge get pods -l app=kubeforge-go

# 2. 通过端口转发调用实验开关，模拟其中 1 个 Pod 下游依赖故障（ready: false）
kubectl -n kubeforge port-forward svc/kubeforge-go 18080:80 >/tmp/pf-go.log 2>&1 &
PF_GO=$!
sleep 2
curl -fsS -X POST http://127.0.0.1:18080/debug/fault \
  -H "Content-Type: application/json" -d '{"ready":false}'

# 3. 等待 15 秒后观察：1 个 Pod 变为 0/1 Running，EndpointSlice 自动摘掉它的 IP，但 RESTARTS 仍是 0！
sleep 15
kubectl -n kubeforge get pods -l app=kubeforge-go
kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=kubeforge-go

# 4. 恢复就绪（如 port-forward 刚好连到已摘流 Pod，直接对那个 Pod 执行 exec 或 port-forward）
UNREADY_POD=$(kubectl -n kubeforge get pods -l app=kubeforge-go \
  -o jsonpath='{range .items[?(@.status.containerStatuses[0].ready==false)]}{.metadata.name}{"\n"}{end}' | head -n 1)
if [ -n "$UNREADY_POD" ]; then
  kill $PF_GO 2>/dev/null || true
  kubectl -n kubeforge port-forward "pod/${UNREADY_POD}" 18080:8080 >/tmp/pf-go.log 2>&1 &
  PF_GO=$!
  sleep 2
  curl -fsS -X POST http://127.0.0.1:18080/debug/fault \
    -H "Content-Type: application/json" -d '{"ready":true}'
fi
kill $PF_GO 2>/dev/null || true

# 5. 【安全习惯】演练结束后立刻关闭故障注入开关，恢复默认安全态！
helm upgrade kubeforge-go deploy/helm/kube-forge -n kubeforge --reuse-values \
  --set env.enableDebugFault="false" --wait --timeout 3m
```

> **提示**：这个小实验直接戳中“为什么摘流后通过 `Service` 反倒连不上那个不健康 Pod 了，必须改 `port-forward pod/<POD_NAME>` 才能把它救回来”——这就是 `Service` 靠 `EndpointSlice` 自动隔离故障副本的最佳证明！

### 6.2 `requests / limits`、CPU 节流 vs `OOMKilled` 与三大 QoS 类别

> **独立参考清单**：若不使用 Helm，也可直接查看仓库里拆分出的生产示例 [`deploy/base/hpa.yaml`](../deploy/base/hpa.yaml) 与 [`deploy/base/pdb.yaml`](../deploy/base/pdb.yaml)。

- **CPU 是「可压缩资源」**：容器跑超了 `limits.cpu`（`150m`），**不会被杀**，只会被 Linux CFS 调度器限速变慢（请求延迟飙升）。
- **内存是「不可压缩资源」**：容器吃超了 `limits.memory`（`64Mi`），Linux 内核直接发出 `SIGKILL` 处决（状态 **`OOMKilled`，退出码 `Exit 137`**！）。

| QoS 服务质量类别 | 触发条件 | 节点内存快爆时，谁先被驱逐（Evict）？ |
| --- | --- | --- |
| **`BestEffort`** | **所有容器**都没写 `requests` 和 `limits` | **第 1 个被杀！**（最惨） |
| **`Burstable`** | 只写了部分，或 **`requests < limits`**（本项目 `kubeforge-go`：`25m/32Mi` vs `150m/64Mi`） | **第 2 个被杀**（按超支比例排序） |
| **`Guaranteed`** | **每个容器**都写了 CPU+内存 且 **`requests == limits`** | **最后才被杀**（核心数据库推荐） |

![QoS 三类驱逐优先级与 requests/limits 对照矩阵](../docs/images/06e_qos_requests_limits_matrix.png)

快速查看某个 Pod 实际拿到了哪种 QoS：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
kubectl -n kubeforge get pods -o custom-columns="NAME:.metadata.name,QOS:.status.qosClass"
```

![K8s 三大 QoS 类别对照：判定规则、资源配置与驱逐顺序](../docs/images/06p_qos_classes_matrix.png)

**看图导览与操作要点**：

- **① 一秒背熟驱逐顺序**：节点内存压力触发时，kubelet 严格按照 `BestEffort`（未配资源）-> `Burstable`（`requests < limits`）-> `Guaranteed`（`requests == limits`）的顺序驱逐。
- **② 对号入座看本项目**：`kubeforge-go`（`25m/32Mi` vs `150m/64Mi`）、`frontend` 与 `redis` 均处于 `Burstable` 档，兼顾弹性与基础保障；生产核心数据库可升至 `Guaranteed`。
- **③ 牢记 CPU 与内存超限差异**：CPU 跑超 `150m` 只会被 CFS 节流变慢；内存冲破 `64Mi` 会直接 `OOMKilled`（退出码 `137`），因此 Redis 故意将 `maxmemory 64mb` 压在 `96Mi` 上限之内。

### 6.3 实操：并发压测让 HPA 自动从 `2` 副本扩到 `5` 副本！

![【云端实拍标注】GCP 控制台 kubeforge Deployment 滚动更新策略与公网 Ingress 注解详情](../docs/images/06l_real_kubeforge_go_hpa.png)

- **实拍核验（`Deployment 详情 → 详情` 标签页）**：确认更新策略为 `Rolling update`（`Max unavailable: 25%`、`Max surge: 25%`）、`终止宽限期: 60s`、`标签选择器: app = kubeforge-go` 及 `meta.helm.sh/release-name: kubeforge` 归属清晰。
- **公网入口注解核查**：`field.cattle.io/publicEndpoints` 已自动回填公网入口 `34.67.193.3:80`（`hostname: kubeforge.local`, `path: /api`），可用来交叉核对流量入口是否准确指向目标服务。
- **配套关系说明**：紧跟其后的 **字段与结构拆解图**是对上方实拍截图的补充，专门展示 `调节` 视图下 HPA `2..5` 副本与 CPU `70%` 目标利用率的扩缩容曲线。

![字段与结构拆解图 — HPA 2..5 扩缩容曲线与 CPU/Memory 目标利用率控制台](../docs/images/06l_hpa_autoscaler_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：

- **① 牢记分母是 `requests.cpu`**：`kubeforge-go` 配了 `requests.cpu: 25m` 与目标 `70%`，单 Pod 实耗超过 `17.5m` 就触发扩容；若漏配 `requests.cpu`，`TARGETS` 会永久卡在 `<unknown>/70%`。
- **② 区分启用策略与观测维度**：本项目 `values.yaml` 仅启用了 **CPU `70%`** 自动扩容（压测时 `2 -> 4 -> 5`），Memory（稳态约 `10Mi / 32Mi`）在本图中仅作观察参考，避免内存波动引发误扩。
- **③ 停压后耐心等 `300s` 冷却窗口**：HPA 默认自带 5 分钟防抖稳定窗口，压测结束不会秒缩，待确认负载持续低于阈值后再稳稳缩回 `minReplicas: 2`。

> 需要开 **2 个 SSH 终端** 登录 `k8s-mgr`，一个当仪表盘看数字跳动，一个放压测炮弹！

**执行环境**：`[管理机 k8s-mgr 终端 A]`（盯住 HPA 与 Pod 变化）

```bash
kubectl -n kubeforge get hpa kubeforge-go -w
```

**执行环境**：`[管理机 k8s-mgr 终端 B]`（并发打 `/api/items`，持续 120 秒）

```bash
kubectl -n kubeforge run load-gen --rm -i --restart=Never --image=busybox:1.36 -- \
  sh -c 'for i in $(seq 1 4); do (while true; do wget -q -O- http://kubeforge-go/api/items >/dev/null; done) & done; sleep 120'
```

回切 **`终端 A`** 观察真实现象：
- 初始：`cpu: 1%/70%`，`MINPODS 2`，`MAXPODS 5`，`REPLICAS 2`。
- 约 30–60 秒后：CPU 百分比突破 `70%`（例如跳到 `140%/70%`），**`REPLICAS` 自动从 `2 → 4 → 5`**！
- **面试必考追问**：*HPA 计算 CPU 利用率百分比的**分母**是 `limits.cpu` 还是 `requests.cpu`？*
  **答：永远是 `requests.cpu`！** 本例 `requests.cpu: 25m`，只要单 Pod 实耗超过 `25m × 70% = 17.5m` 就立刻触发扩容！（如果 `requests.cpu` 设太大，HPA 一辈子都扩不起来。）
- 压测结束后约 **5 分钟**（默认 `stabilizationWindowSeconds: 300`，防止流量抖动来回震荡缩扩），`REPLICAS` 会稳稳缩回 `2`。

---

## 七、零信任 `NetworkPolicy` 东西向微隔离实测验收


![Redis 零信任 NetworkPolicy 正反双测终端验证](../docs/images/06h_networkpolicy_redis_allow_deny_terminal.png)

> **图解导读**：写完 `NetworkPolicy` 不能只看 `apply` 成功——必须同时做**正测（`app=kubeforge-go` 连接 `6379` 显示 `open`）**与**反测（`app=kubeforge-frontend` 连接超时 `timed out`）**，并确认建集群时开启了 Calico（否则策略静默不生效！）。

### 7.1 生活类比：小区单元门禁卡（默认全通 → 白名单锁门！）

> **独立零信任清单**：除 Helm 模板外，仓库亦提供可直接 `kubectl apply` 的独立微隔离策略 [`deploy/networkpolicy/zero-trust-kubeforge.yaml`](../deploy/networkpolicy/zero-trust-kubeforge.yaml)。

K8s 集群默认是“全小区随便串门”——就算前端 Nginx 被黑客攻破，他都能在容器里直接 `nc kubeforge-redis 6379` 撞密码偷数据库！[`templates/redis.yaml`](../deploy/helm/kube-forge/templates/redis.yaml) 下发的 **`kubeforge-redis-only-from-go`** 就是给 Redis 楼栋装上电子门禁：

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: kubeforge-redis-only-from-go
  namespace: kubeforge
spec:
  podSelector:                              # 门禁装在谁门口？→ 锁住 app=kubeforge-redis 的 Pod！
    matchLabels:
      app: kubeforge-redis
  policyTypes:
    - Ingress                               # 只锁“进门”；没写 Egress 表示默认不锁“出门”
  ingress:
    - from:                                 # 白名单：只有挂着 app=kubeforge-go 工牌的 Pod 才能刷卡进门！
        - podSelector:
            matchLabels:
              app: kubeforge-go
      ports:
        - protocol: TCP
          port: 6379                        # 就算持白名单工牌，也只开放 Redis 6379 这一扇门
```

> **前置硬要求**：GKE Standard 必须启用了 **`--enable-network-policy`**（已写入 [`scripts/up_gke.sh`](../scripts/up_gke.sh)）或 `--enable-dataplane-v2`！否则策略对象照样能创建成功，但**底层不会拦住任何一个包**！

### 7.2 正反例实测：拦截 `frontend` 标签，放行 `go` 标签！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 查看策略规则与命中标签
kubectl -n kubeforge describe networkpolicy kubeforge-redis-only-from-go

# 2. 【反例测试】假装是被攻破的 frontend / 普通 busybox（无授权标签）直连 Redis 6379 → 必须超时被拦截！
kubectl -n kubeforge run np-test-blocked --rm -it --restart=Never \
  --labels="app=kubeforge-frontend" --image=busybox:1.36 -- \
  nc -zv -w 3 kubeforge-redis 6379

# 3. 【正例测试】模拟挂有 app=kubeforge-go 标签的 Pod 连接 Redis 6379 → 必须立刻 open 连通！
kubectl -n kubeforge run np-test-allowed --rm -it --restart=Never \
  --labels="app=kubeforge-go" --image=busybox:1.36 -- \
  nc -zv -w 3 kubeforge-redis 6379
```

预期实测验收判据：
- **`np-test-blocked`**：`nc: kubeforge-redis (10.30.x.x:6379): Operation timed out` [通过] **零信任拦截成功！**
- **`np-test-allowed`**：`kubeforge-redis (10.30.x.x:6379) open` [通过] **白名单业务放行成功！**

![NetworkPolicy 零信任验证 4 步 SOP：阻断 frontend 越权，放行 go 直连](../docs/images/06r_netpol_debug_step_guide.png)

**看图导览与操作要点**：

- **① 先查底层插件是否真开启**：执行 `gcloud container clusters describe` 确认 `networkPolicy.enabled=True`（或 Dataplane V2），否则策略对象虽能 `apply` 成功却完全不会丢包。
- **② 反例与正例必须双测过关**：同时看到 `app=kubeforge-frontend` 探测 `6379` 显示 `Operation timed out`，且 `app=kubeforge-go` 显示 `open`，才证明既拦住了越权又没误伤业务。
- **③ 用完 `--rm` 即焚不留垃圾**：临时 `busybox:1.36` 调试 Pod 加上 `--rm --restart=Never` 自动清理；若后续新增 `Egress` 规则，切记同步放行 `kube-system` 的 `UDP/TCP 53` DNS 端口。

> **进阶生产坑点（锁 `Egress` 出站必加 DNS 规则！）**：
> 如果哪天你在 `policyTypes` 里加上了 **`Egress`**（限制 Pod 主动外连），**就连 CoreDNS 解析域名（`kube-system` 的 UDP/TCP `53` 端口）都会瞬间被切断！** 锁出站时必须加一条放行：
> ```yaml
> - to:
>     - namespaceSelector:
>         matchLabels:
>           kubernetes.io/metadata.name: kube-system
>   ports:
>     - { protocol: UDP, port: 53 }
>     - { protocol: TCP, port: 53 }
> ```

### 7.3 补充：`templates/app.yaml` 里的 `kubeforge-go-allow-http` 与 `ServiceMonitor`

细心读过仓库模板的同学会发现，Chart 里除了锁 Redis 的策略，还同时下发了两条配套对象：

1. **`NetworkPolicy/kubeforge-go-allow-http`**：只放行入站 TCP `8080` 到 `app=kubeforge-go`（供前端 Nginx、Gateway 健康检查及 Prometheus `/metrics` 抓指标进来，拦截其他莫名其妙的扫描端口）。
2. **`ServiceMonitor/kubeforge-go`**：打上标签 **`release: kube-prom-stack`**，告诉第 09 册的 Prometheus Operator“每隔 **`15s`** 自动过来抓一次 `http` 端口的 `/metrics`！”（如果你部署时发现 Prometheus 没抓到指标，99% 就是这个 `release` 标签对不上！）

---

## 八、GUI（GCP 控制台 + Kuboard）↔ CLI 三视角对照表

| 操作场景 | GCP GKE 控制台 | Kuboard v3（[第 12 册](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)） | 等价终端命令（`[管理机 k8s-mgr 终端 A]`） |
| --- | --- | --- | --- |
| 筛选查看三层工作负载 | `工作负载` → 下拉选 `kubeforge`（图 `06b` ①） | 顶部切换命名空间 `kubeforge` | `kubectl -n kubeforge get deploy,sts,ds,pods` |
| 核对 CPU/内存 request vs limit | `kubeforge-go` → 图 `06c` ③（红点/绿点总和） | 工作负载详情 → 容器配置 | `kubectl -n kubeforge get pods -o custom-columns=...` |
| 查 HPA 副本伸缩状态 | `kubeforge-go` → `调节` 选项卡（图 `06c` ②） | 工作负载详情 → `伸缩` | `kubectl -n kubeforge get hpa kubeforge-go -w` |
| 查看 `ConfigMap` / `Secret` | `对象浏览器` | `配置中心 → ConfigMap / Secret` | `kubectl -n kubeforge get cm,secret` |
| 查看结构化 JSON 日志 | `kubeforge-go` → `日志` | Pod 右侧 `追踪日志` | `kubectl -n kubeforge logs -l app=kubeforge-go --tail=20` |
| 进容器验证 Token / CoreDNS | Cloud Shell | Pod 右侧 `终端`（一键 bash/sh） | `kubectl -n kubeforge exec -it "$GO_POD" -- sh` |
| 检查 `NetworkPolicy` 规则 | —（YAML 查看） | `网络 → NetworkPolicy` | `kubectl -n kubeforge describe networkpolicy kubeforge-redis-only-from-go` |

---

## 九、新手急救箱 & 一键回滚 / 卸载命令

### 9.1 本册 Top-7 新手常见报错急救表

| 报错现象 | 真实原因 | 立刻这样修 |
| --- | --- | --- |
| `/api/items` 返回 `503 redis unavailable` 或 `redis auth failed` | Pod 里的 `REDIS_PASSWORD` 与 Redis 启动密码不一致，或 Secret 改动后没重启 Pod | 核对 `secret/kubeforge-redis-secret` 解码值；执行 `kubectl -n kubeforge rollout restart deploy/kubeforge-go sts/kubeforge-redis` |
| `np-test-blocked` 居然连上了 `open`！ | GKE 集群创建时漏加 `--enable-network-policy` 或 `--enable-dataplane-v2` | 执行 `gcloud container clusters describe k8s-learn-gke --zone=us-central1-a --format="value(networkPolicy.enabled,addonsConfig.networkPolicyConfig.disabled)"` 确认是否启用 |
| `kubeforge-go` 一直是 `0/1 Running`（没重启但不接流） | `readinessProbe` `/readyz` 返 `503`（Redis 没起好或 `readyFlag` 被 `/debug/fault` 关掉了） | `kubectl describe pod` 看 `Readiness probe failed` 具体报错；查 `kubeforge-redis-0` 是否 `1/1` |
| `HPA` `TARGETS` 一直显示 `<unknown>/70%` | 容器漏配 `resources.requests.cpu`，或 `metrics-server` 异常 | 补齐 `requests.cpu`；查 `kubectl top pods -n kubeforge` 验证指标采集正常 |
| 改了 `ConfigMap kubeforge-frontend-nginx`，Nginx 配置没生效 | `subPath: default.conf` 挂载**不支持**自动热更新 | 跑 `kubectl -n kubeforge rollout restart deploy/kubeforge-frontend` |
| `go test` 在本机报网络超时下载不动模块 | 没开本地代理下载 `prometheus/client_golang` | 先设 `$env:HTTP_PROXY="http://127.0.0.1:7890"; $env:HTTPS_PROXY="..."` |
| `curl` 访问 `kubeforge-frontend` 却拿不到最新修改的 `visits` | Redis 配的是实验用 `emptyDir`，Pod 重建后计数器归零 | 正常实验行为；生产需换 `volumeClaimTemplates` PVC 持久化 |

### 9.2 一键回滚与清理命令

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 回滚 1：Helm 发布出问题了？查看历史版本并 1 秒钟回滚到上一个好版本！
helm history kubeforge-go -n kubeforge
# helm rollback kubeforge-go 1 -n kubeforge

# 回滚 2：如果忘了关压测或端口转发，顺手清理掉
kubectl -n kubeforge delete pod load-gen np-test-blocked np-test-allowed net-debug --ignore-not-found
pkill -f "port-forward svc/kubeforge-frontend" 2>/dev/null || true

# 回滚 3：彻底卸载本次 Helm Release（保留 kubeforge 命名空间与 RBAC）
# helm uninstall kubeforge-go -n kubeforge
```

---

## 十、本册自检清单

- [ ] 能用生活类比秒答 `Pod / ReplicaSet / Deployment / StatefulSet / DaemonSet / Service / ConfigMap / Secret` 的区别。
- [ ] 在本机 `app-go/` 跑通 `go test -v ./...` 看到 **`5/5 PASS`**。
- [ ] 已验证 `kubeforge-frontend` → `kubeforge-go (v2.2.0)` → `kubeforge-redis` 全链路 `backend: "redis"`、`visits` 全局自增与 `X-Request-ID` 透传。
- [ ] 能脱口说出为什么绝对不能把 `redis.Ping()` 塞进 `livenessProbe`（雪崩重启风险）。
- [ ] 能看懂图 `06c` 上红点（limit 总和）与绿点（request 总和），并说清 QoS 三类驱逐顺序。
- [ ] 亲眼见证压测让 HPA `REPLICAS` 从 `2` 扩到 `5`，并记住分母是 **`requests.cpu`** 而非 `limits.cpu`。
- [ ] 亲手通过 `np-test-blocked` 超时拦截与 `np-test-allowed` `open` 放行，验收了零信任 `NetworkPolicy`（且知道锁 `Egress` 必须放行 DNS `53`）。

---

## 本章高频面试真题与深挖追问

### Q1. 为什么 `livenessProbe` 绝对不能去检查 Redis 或 MySQL 等外部依赖？
**标准答法**：`livenessProbe` 失败会触发 kubelet 杀掉并重启容器；`readinessProbe` 失败只会把 Pod 从 `EndpointSlice` 摘流而不重启。若将 `redis.Ping()` 放进 `livenessProbe`，一旦 Redis 短暂抖动 30 秒，所有 `kubeforge-go` 副本会被同时重启，恢复瞬间的建连风暴又会打死 Redis，形成全站级联重启风暴（Restart Storm）。因此本项目 `/healthz` 只检查进程自身存活，`/readyz` 才检查 Redis 并在断连时返回 `503`。

> **面试官连环追问**：那如果一个微服务本身启动特别慢（比如加载 2GB JVM 缓存要 50 秒），怎么防止还没启动完就被 `livenessProbe` 误杀？
> 回答要点：引入 **`startupProbe`**（如 `failureThreshold: 12, periodSeconds: 5` 给足 60 秒启动窗口），在 `startupProbe` 首次返回 `200` 之前，kubelet 不会执行 `livenessProbe` 和 `readinessProbe`；这样既不用把 `liveness` 的 `initialDelaySeconds` 拉得很长拖慢故障发现，也不会误杀慢启动实例。

### Q2. Pod 的三种 QoS 类别是怎么判定的？节点内存告急时谁先被驱逐？
**标准答法**：按 kubelet 判定规则分为三档——`Guaranteed`（所有容器都设了 CPU+内存的 `requests` 和 `limits` 且严格相等）、`Burstable`（部分配置或 `requests < limits`，如 `kubeforge-go` 的 `25m/32Mi` vs `150m/64Mi`）、`BestEffort`（所有容器均未配置 `requests`/`limits`）。节点发生内存压力时，驱逐顺序严格是 **`BestEffort → Burstable（按内存超支比例）→ Guaranteed`**。

> **面试官连环追问**：容器跑超了 `limits.cpu` 和跑超了 `limits.memory` 的后果有什么本质区别？
> 回答要点：CPU 是**可压缩资源**，超限不会被杀，只会被 Linux CFS 调度器节流限速（表现为 P95/P99 延迟飙升）；内存是**不可压缩资源**，超限会直接被内核 OOM Killer 发送 `SIGKILL`（信号 9）处决，状态为 `OOMKilled`、退出码 **`137`**（`128 + 9`）。

### Q3. HPA 自动扩缩容计算 CPU 利用率的百分比分母是 `requests.cpu` 还是 `limits.cpu`？
**标准答法**：永远是 **`requests.cpu`**。本项目 `kubeforge-go` 的 `requests.cpu` 为 `25m`、目标值 `70%`，意味着单 Pod 实耗超过 **`17.5m`** 就会触发扩容（从 2 扩到最多 5）。如果容器漏配 `requests.cpu`，HPA 的 `TARGETS` 列会永久显示 `<unknown>/70%` 无法工作。

> **面试官连环追问**：为什么流量压测刚停下来时，HPA 不会立刻把副本数从 5 缩回 2？
> 回答要点：HPA 默认内置 **`stabilizationWindowSeconds: 300`**（5 分钟缩容冷却防抖窗口），避免业务流量在阈值边缘锯齿波动导致 Pod 反复创建销毁（Thrashing）。在生产环境还可在 `behavior.scaleDown` 中进一步调大冷却时间或限制每分钟最大缩容比例。

### Q4. 使用 `subPath` 挂载 `ConfigMap` 替换 `/etc/nginx/conf.d/default.conf` 有什么优点和暗坑？
**标准答法**：优点是可以精准只替换单个配置文件而不覆盖同目录下的其他默认文件；暗坑是 **K8s 不会自动热更新通过 `subPath` 挂载的 `ConfigMap`**（底层依赖 bind mount inode）。修改 `kubeforge-frontend-nginx` 后必须执行 `kubectl rollout restart deploy/kubeforge-frontend` 才会生效。

> **面试官连环追问**：在生产 GitOps 场景中，怎么让修改 ConfigMap 后自动触发 Deployment 滚动更新？
> 回答要点：常见有两种做法——① 在 Pod Template 的 `metadata.annotations` 里写入 ConfigMap 内容哈希（Helm `sha256sum` 函数），每次内容变化哈希跟着变，自动触发滚动更新；② 部署开源组件 `Reloader` 监听 ConfigMap/Secret 变更并自动滚动重启关联工作负载。

### Q5. 为什么 `kubeforge-redis` 里故意把 `maxmemory 64mb` 设得比容器 `limits.memory: 96Mi` 小？
**标准答法**：留出 `32Mi` 的进程栈、AOF 缓冲区与共享库安全余量。配合 `maxmemory-policy allkeys-lru`，当缓存写满 64MB 时 Redis 会优雅淘汰最近最少使用的老 Key，而不是直接冲破 96Mi 容器上限被 Linux 内核 `OOMKilled` 强杀导致缓存雪崩。同时启动命令使用 `exec redis-server` 让它成为 PID 1，直接接收 `SIGTERM` 优雅退出。

> **面试官连环追问**：本项目实验环境 `kubeforge-redis` 用了 `emptyDir: {}`，如果上生产必须做哪 3 项改造？
> 回答要点：① 将 `emptyDir` 替换为 `StatefulSet.spec.volumeClaimTemplates` 动态申请持久盘 PVC（如 `standard-rwo`）；② 从单副本升级为主从 + Sentinel 哨兵或 Redis Cluster（或直接采用云托管 Memorystore for Redis）；③ 配合 Headless Service 与反亲和性规则打散至不同节点/可用区。

### Q6. 给 Pod 配置 `NetworkPolicy` 限制 `Egress` 出站流量时，新手最容易踩什么致命坑？
**标准答法**：只放行了目标数据库端口却忘了放行 **CoreDNS 解析流量（`kube-system` 命名空间的 UDP/TCP `53` 端口）**。一旦启用 `policyTypes: [Egress]`，默认拒绝所有未声明的出站连接，导致连 `kubeforge-redis` 域名都解析失败，全链路雪崩。

> **面试官连环追问**：我在 GKE 上成功 `kubectl apply` 了 `kubeforge-redis-only-from-go`，为什么反例测试 `np-test-blocked` 居然还是能连上 6379？
> 回答要点：99% 是因为创建 GKE 集群时**漏加了 `--enable-network-policy` 或 `--enable-dataplane-v2`**。K8s API Server 只负责保存 `NetworkPolicy` 对象本身，真正下发 iptables/eBPF 规则需要底层 CNI 支持；没有启用插件时策略处于“只存档不执法”的空壳状态。

### Q7. 为什么 K8s 里的 `Secret` 绝不能等同于“加密存储”？生产该怎么加固？
**标准答法**：`Secret` 默认存进 `etcd` 时仅做了 **Base64 编码**，任何拥有 `get secret` 权限的人一行 `base64 -d` 即可还原明文。生产加固需要三层纵深防御：① RBAC 最小权限（严禁普通研发读取 Secret）；② 开启云厂商 **Application-layer Secrets Encryption（Cloud KMS 信封加密 etcd）**；③ 引入 External Secrets Operator 对接 GCP Secret Manager 实现外部集中轮换。

> **面试官连环追问**：本项目的 Go 业务容器还额外配置了 `automountServiceAccountToken: false`，它是防什么攻击的？
> 回答要点：普通微服务并不调用 `kube-apiserver`。关闭默认挂载 JWT Token 可以防止容器一旦遭遇 RCE 漏洞被攻破时，攻击者顺手盗取 `/var/run/secrets/kubernetes.io/serviceaccount/token` 横向枚举集群资源或尝试提权。

### Q8. `PDB（PodDisruptionBudget）` 配了 `minAvailable: 1`，是不是就再也不怕 Spot 节点被抢占了？
**标准答法**：**不是！** PDB 只保护**自愿干扰（Voluntary Disruption）**，如运维执行 `kubectl drain` 节点维护或 GKE 升级排空节点；它**无法阻止非自愿中断（Involuntary Disruption）**，包括 GCP 回收 Spot 抢占式实例、宿主机断电或内核 OOMKilled。

> **面试官连环追问**：既然 PDB 防不住 Spot 回收，那生产环境用 Spot 跑业务怎么提高可用性？
> 回答要点：① 至少 2 副本并配 `podAntiAffinity` / `topologySpreadConstraints` 跨节点甚至跨可用区打散；② 混合节点池（按量节点承载核心底座 + Spot 承载无状态弹性副本）；③ 服务实现优雅停机（响应 `SIGTERM` 排空在途请求）配合云端 Readiness Gate 快速摘流。

---

> **主线串联提示（`GET /api/items` 实验主线 `T08`）**：第 `06–10` 册用同一条 `GET /api/items` 请求串起全链路——本册确认稳定版 `track: stable` 的三探针与 `kubeforge.io/monitor: "true"` 标签 → 第 `07` 册验证 `90/10` 灰度与隔离故障覆盖层 `deploy/gateway/03-canary-fault-overlay.yaml` → 第 `08` 册核对镜像 Digest 与 GitOps 回退 → 第 `09` 册双版本独立采集与 `20x` 燃烧率告警 → 第 `10` 册盲测止损与复盘。

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学（保留 100% 集群对象进度，算力归 `$0/h`）**：`bash scripts/pause_lab.sh --detach-lb`（清理收费 LB/Gateway/Ingress、节点池缩至 `0` 台、停机 `k8s-mgr`，保留 `etcd` 与 `kuboard_data` / `jenkins_home` 卷；次日 2 分钟恢复）。
> - **跨周超过 3 天不用（彻底归零防隐性账单）**：`bash scripts/down_gke.sh`（逆序清理 Argo App → GW/Ingress/Svc → `sts loki` → `pvc` → 删集群），再运行只读巡检 `python scripts/cleanup_gcp_api.py --project=<PROJECT_ID>`，确认后加 `--apply --project=<PROJECT_ID> --yes` 清理。

---

> **导航**：← 上一册：[第 05 册：GKE 集群创建、节点池运维与日常集群管理](./05-GKE集群创建_节点池运维与日常集群管理.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 07 册：南北向流量网关 GCE Ingress 与 Gateway API 金丝雀发布](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) →
>
> **KubeForge 全链路位置**：**第 6 站（业务核心三层微服务）** · 上一站：[05 GKE 集群](./05-GKE集群创建_节点池运维与日常集群管理.md) → 本站产出：Nginx → Go API → Redis 全栈 Helm 应用与零信任隔离 → 下一站：[07 流量网关与金丝雀](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md)
