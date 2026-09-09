# 第 16 册：Kubernetes 扩展机制——Operator 架构原理与自定义控制器实战

> **导航**：← 上一册：[第 15 册：有状态中间件容器化：Helm 进阶与 RabbitMQ / ZooKeeper / Kafka 高可用集群实战](./15-有状态中间件容器化_Helm进阶与RabbitMQ-ZooKeeper-Kafka高可用集群实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 17 册：企业级镜像仓库与多集群治理——Harbor 私有仓与 Rancher 管理平台实战](./17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md) →
>
> **KubeForge 全链路位置**：**第 16 站（V4 企业级全栈进阶 · K8s 控制面扩展）** → 上一站：第 15 册（RabbitMQ / Kafka / ZooKeeper 企业级消息队列实战） → 本站产出：手写零外部依赖纯 Go `ServiceHealthCheck` CRD + Operator 控制器 + 最小权限 RBAC 闭环 → 下一站：[第 17 册：Harbor 私有仓与 Rancher 多集群治理](./17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md)
>
> **云端推荐环境**：**`standard`（`2 × e2-standard-2 Spot`，4 vCPU / 16 GiB RAM，`UBUNTU_CONTAINERD`，`Ubuntu 24.04.5 LTS` / 内核 `6.8.0-1066-gke`）**（*注：早期初版全量验证曾用 `fullstack` `2 × n2-standard-4` 8C/32G 环境；本册纯 Go Operator 实际仅占 `16–64 MiB`，`standard` 绰绰有余！*）
> **对应真实仓库资产**：[`operator/crd-servicehealthcheck.yaml`](../operator/crd-servicehealthcheck.yaml) · [`operator/deploy-operator.yaml`](../operator/deploy-operator.yaml) · [`operator/sample-shc.yaml`](../operator/sample-shc.yaml) · [`operator/main.go`](../operator/main.go) · [`operator/main_test.go`](../operator/main_test.go) · [`operator/Dockerfile`](../operator/Dockerfile) · [`operator/go.mod`](../operator/go.mod) · [`evidence/24-operator-crd.txt`](../evidence/24-operator-crd.txt)
> **预计学习时长**：90–120 分钟 · **本册包含**：**17 张高清实测与架构图**（实测红框图 + 调谐循环 + CRD/CR/日志/Argo CD 导览 + RBAC 与运行拓扑 + SSRF 纵深防御 + 子资源防死循环 + 源码走读 + 故障注入证据 + 成熟度/框架对照矩阵 + 4 步实战 SOP）+ 3 幅架构/时序图 + 全部 Go/YAML 逐行精讲 + 本地零成本 `go test` 验证 + 双副本 `port-forward` 真实踩坑深度拆解 + 6 道高频面试真题与追问。
> **本册学完你能独立做到**：彻底讲清 CRD / CR / Controller / Operator / Reconcile Loop 的协作机制；从零部署纯 Go 标准库控制器并理解 `status` 子资源与最小权限 RBAC；看懂 `kubeforge-shc-operator` 真实调谐日志；精准解释“为什么单 Pod 注入 `ready=false` 时 Service 级 `ServiceHealthCheck` 仍显示 `Healthy 200`”。
>
> ### 本章最低配置与断档恢复卡
>
> | 项目 | 本章推荐 | 说明 |
> | --- | --- | --- |
> | **最低集群档位** | **`standard`（`2×e2-standard-2 Spot`，4C/16G，`UBUNTU_CONTAINERD`）** | 单元测试 `go test ./...` 在本机 **`$0`** 秒跑；云端 Operator 实占仅 **`~0.1 GiB`**（`requests: 10m/16Mi`），`standard`（约 `$0.04/h`）即可轻松承载。 |
> | **断档一键恢复** | `bash scripts/resume_lab.sh --chapter 16` | 自动启动 `k8s-mgr` 并唤醒/创建 `standard` 集群。 |
> | **一键部署闭环** | 先 `sudo docker build` & `sudo docker push` `kubeforge-operator:v1.0.0`，再执行 `bash scripts/lab_profile.sh up operator` | 按「构建推送镜像 → CRD → Operator Deployment → 示例 CR」正确顺序部署，避免首次拉镜像报 `ImagePullBackOff`！ |

### 本册资产、镜像与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **Operator 源码与单测** | [`operator/main.go`](../operator/main.go) · [`operator/main_test.go`](../operator/main_test.go) · [`operator/go.mod`](../operator/go.mod) · [`operator/Dockerfile`](../operator/Dockerfile) | 零依赖纯 Go 1.23 标准库（含 SSRF `DialContext` 防护与 Token 热重读） | 仓库源码 |
| **CRD 与部署清单** | [`operator/crd-servicehealthcheck.yaml`](../operator/crd-servicehealthcheck.yaml) · [`operator/deploy-operator.yaml`](../operator/deploy-operator.yaml) · [`operator/sample-shc.yaml`](../operator/sample-shc.yaml) | `v1alpha1`、`subresources.status`、单命名空间最小权限 Role | 仓库清单 |
| **联动业务与 GitOps** | [`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml) · [`deploy/helm/kube-forge/templates/app.yaml`](../deploy/helm/kube-forge/templates/app.yaml) · [`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go) · [`argocd/operator-application.yaml`](../argocd/operator-application.yaml) | 双副本摘流验证与 Argo CD GitOps 纳管 Operator 清单 | 仓库清单 |
| **辅助脚本与证据** | [`scripts/lab_profile.sh`](../scripts/lab_profile.sh) · [`evidence/24-operator-crd.txt`](../evidence/24-operator-crd.txt) | 一键部署 `operator` profile 与 4 轮调谐真实日志 | 仓库脚本/证据 |
| **构建基础镜像** | `golang:1.23-alpine` | 第 1 阶段静态交叉编译（`CGO_ENABLED=0`） | [Docker Hub: golang](https://hub.docker.com/_/golang) |
| **运行时基础镜像** | `alpine:3.20` | 第 2 阶段超轻量运行层（`USER 10002`） | [Docker Hub: alpine](https://hub.docker.com/_/alpine) |

---

## 一、零基础大白话导读：为什么 K8s 必须有 Operator？

### 1.1 生活类比：从「一次性装修工人」到「24 小时驻场物业管家」

假设你开了一家 24 小时营业的精品咖啡店（你的生产业务系统），里面有咖啡机、制冰机、收银台和数据库：

| 角色对比 | 现实生活类比 | K8s 对应技术 | 遇到半夜突发故障时会怎样？ |
| --- | --- | --- | --- |
| **手工 `kubectl apply`** | 你自己拿扳手逐台装设备 | 原生 YAML 清单 | 设备坏了必须半夜电话叫你起床修 |
| **Helm Chart** | **一次性装修工人**：按图纸把所有设备装好、通上电、拍拍屁股走人 | 包管理器 / 模板引擎 | 装修完就下班了！凌晨 3 点制冰机卡死、主备脑裂或目标服务 DNS 失效，**Helm 完全不知道，也不会管** |
| **Operator（CRD + Controller）** | **24 小时驻场物业管家**：手里拿着一张《巡检标准清单》（CR），每隔几秒把所有设备查一遍，发现偏离立刻纠偏并把结果写回值班本（`.status`） | 自定义资源定义 + 持续调谐控制器 | **主动发现异常 → 回写健康状态 →（进阶）自动主备切换、扩容、备份、告警或摘流！** |

> **一句话本质公式**：
> **`Operator = CRD（教 K8s 认识新名词） + Custom Controller（教 K8s 怎么管好它） + 领域运维知识（SRE 大脑）`**

你在前几册其实早就**用过**一堆工业级 Operator 了：
- 第 08 册的 **Argo CD** 本质上是管理 `Application` CRD 的 GitOps Operator；
- 第 09 册的 **Prometheus Operator** 管理 `ServiceMonitor` / `PrometheusRule` CRD；
- 第 14 册的 **Rook-Ceph** 管理 `CephCluster` CRD；
- 第 15 册的 **RabbitMQ Cluster Operator** 管理 `RabbitmqCluster` CRD。

只是过去我们一直在“用别人写的管家”；**从这一册开始，我们亲手写一个、构建一个、部署一个属于 KubeForge 自己的 Operator！**

![Helm 一次性模板安装 vs Operator Level 1-5 成熟度对比矩阵](../docs/images/16m_helm_vs_operator_level_matrix.png)

**看图导览与操作要点**：
- 从左向右对照 Day 0/1 与 Day 2 边界：Helm 渲染并 `apply` 完即退出，不驻留监听运行态；Operator 会常驻 Pod 持续执行 Reconcile 调谐。
- 本册手写的 `ServiceHealthCheck`（15s 主动探测并回写 `.status`）对应 **Level 1-2** 教学起点；第 14 册 Rook-Ceph 与第 15 册 RabbitMQ 属于 **Level 3**。
- 选型时不要盲目造轮子：无状态 Web/API 用 Helm 即可，需要持续守护状态机、主备切换或自定义领域自愈逻辑再投入 Operator。

### 1.2 为什么本项目刻意不用 Kubebuilder / Operator SDK，而用纯 Go 标准库？

市面上的 Operator 教程常常一上来就让你装 `operator-sdk`、`kubebuilder`、`controller-runtime`、`kustomize`，生成 40 个文件、2000 行脚手架代码，初学者连“控制器到底怎么跟 API Server 说话”都没看懂就先劝退了。

KubeForge `operator/` 刻意采用 **零第三方依赖纯 Go 1.23 标准库**（请打开 [`operator/go.mod`](../operator/go.mod) 确认，真的只有 3 行！）：
- 最初核心骨架只有 **227 行**（现仓库加固版 [`operator/main.go`](../operator/main.go) 共 **359 行**，补充了 SSRF `DialContext` 防护与 Token 热重读）；
- **无需隐藏任何黑盒魔法**：你可以亲眼看到控制器如何读取 Pod 里挂载的 `ca.crt` 和 `token`、如何拼接 `https://$KUBERNETES_SERVICE_HOST:$KUBERNETES_SERVICE_PORT/apis/ops.kubeforge.io/v1alpha1/...`、如何用 `application/merge-patch+json` 仅更新 `/status` 子资源；
- 看透这 359 行后，你再去学 Kubebuilder / `controller-runtime`，就会有一种“原来框架只是把这些底层 HTTP/TLS/JSON/Watch/WorkQueue 帮我封装好了！”的通透感。

![Kubebuilder/controller-runtime 框架 vs 纯 Go 标准库控制器对照](../docs/images/16p_kubebuilder_vs_stdlib_matrix.png)

**看图导览与操作要点**：
- 左列是本册零依赖纯 Go 教学版：当前仓库最新 [`operator/main.go`](../operator/main.go) 共 **359 行**（初版 227 行基础上补齐了 SSRF 防护与 SA Token 热重读），`go.mod` 无任何外部 `require`。
- 中列是生产主流 Kubebuilder / `controller-runtime`：封装了 `SharedInformer` 缓存、`RateLimiting WorkQueue`、`Lease` 选主与 Webhook 代码生成。
- 对照右列决定升级时机：当 CR 数量达数百上千、需要多副本选主 HA 或多版本转换 Webhook 时，再从纯标准库平滑迁往 Kubebuilder。

---

## 二、核心原理图解：CRD、CR、Controller 与 Reconcile Loop

### 2.1 三大核心对象分工（千万别混！）

| 术语 | 全称 | 大白话定位 | 本册真实示例 |
| --- | --- | --- | --- |
| **CRD** | CustomResourceDefinition | **户型图纸 / 语法字典**：告诉 API Server “集群多了一种新资源类型，有哪些合法字段” | `servicehealthchecks.ops.kubeforge.io` |
| **CR** | CustomResource | **按图纸造出来的具体实例**：声明“我想巡检哪个 URL、期望什么 HTTP 状态码” | `kubeforge-go-health`、`kubeforge-frontend-health`、`fault-broken-svc-check` |
| **Controller** | 自定义控制器 | **驻场管家进程**：常驻在 Deployment Pod 里，循环对比「期望状态 `spec`」和「实际探测结果」并回写 `status` | `kubeforge-shc-operator`（镜像 `kubeforge-operator:v1.0.0`） |
| **Subresource `/status`** | 状态子资源 | **读写分离保护锁**：业务团队改 `spec`，管家只改 `status`，彼此不覆盖、不越权 | `servicehealthchecks/status` |

### 2.2 全链路架构图（Mermaid）

```mermaid
flowchart TB
    DEV["SRE / 开发者<br/>kubectl apply -f sample-shc.yaml"] -- "1. 提交 CR (仅写 spec)" --> API["GKE kube-apiserver<br/>(:443 HTTPS)"]
    CRD["CRD 图纸<br/>servicehealthchecks.ops.kubeforge.io<br/>(OpenAPI v3 Schema 校验)"] -. "注册 Schema" .-> API
    API -- "2. 校验通过并持久化" --> ETCD[("etcd 状态存储<br/>(GKE 托管)")]

    subgraph OP["kubeforge 命名空间 · Operator Pod"]
        SA["ServiceAccount: shc-operator-sa<br/>挂载 token + ca.crt"]
        CTRL["kubeforge-shc-operator<br/>(纯 Go 标准库 · 每 15s 调谐)"]
        SA -. "最小权限 Role" .-> CTRL
    end

    CTRL -- "3. GET /apis/ops.kubeforge.io/v1alpha1/.../servicehealthchecks<br/>(verbs: get, list, watch)" --> API
    CTRL -- "4. HTTP GET 探测 targetUrl" --> GO["kubeforge-go Service<br/>(2 副本 ClusterIP :80/readyz)"]
    CTRL -- "4. HTTP GET 探测 targetUrl" --> FE["kubeforge-frontend Service<br/>(ClusterIP :80/)"]
    CTRL -- "4. HTTP GET 探测 targetUrl" --> BRK["fault-broken-svc<br/>(不存在的域名 → DNS 报错)"]
    CTRL -- "5. PATCH .../servicehealthchecks/{name}/status<br/>(verbs: get, patch, update)" --> API
    USER["kubectl get shc"] -- "6. 读取 additionalPrinterColumns" --> API
```

### 2.3 Reconcile Loop（调谐循环）ASCII 原理图

```text
                ┌───────────────────────────────────────────────────────┐
                │   启动: newInClusterController()                       │
                │   读取 KUBERNETES_SERVICE_HOST / PORT / SA token / CA │
                └──────────────────────────┬────────────────────────────┘
                                           ▼
                ┌───────────────────────────────────────────────────────┐
                │   立即执行一次 reconcileOnce()，随后启动 15s Ticker    │
                └──────────────────────────┬────────────────────────────┘
                                           ▼
       ┌──────────────────────────────────────────────────────────────────┐
       │  1. List CRs: GET .../namespaces/kubeforge/servicehealthchecks   │
       │     拿到 3 条期望声明 (targetUrl, expectStatus, 上次失败计数)      │
       └───────────────────────────────────┬──────────────────────────────┘
                                           ▼
       ┌──────────────────────────────────────────────────────────────────┐
       │  2. Evaluate: 对每条 CR 发 HTTP GET (超时 5s)                     │
       │     ├─ HTTP 状态码 == expectStatus ──► Phase="Healthy", Fail=0   │
       │     ├─ HTTP 状态码 != expectStatus ──► Phase="Degraded", Fail++  │
       │     └─ DNS/超时/连接拒绝 (err!=nil) ─► Phase="Degraded", HTTP=0  │
       └───────────────────────────────────┬──────────────────────────────┘
                                           ▼
       ┌──────────────────────────────────────────────────────────────────┐
       │  3. Patch Status: PATCH .../servicehealthchecks/<name>/status    │
       │     Content-Type: application/merge-patch+json                   │
       │     仅回写 .status，绝不触碰 .spec（最小权限隔离）                │
       └───────────────────────────────────┬──────────────────────────────┘
                                           │
                          休眠等待下一个 15s Tick ──┘ (收到 SIGTERM 优雅退出)
```

> **核心理念：水平触发（Level-Triggered）而非边缘触发（Edge-Triggered）**
> 哪怕 Operator Pod 刚才被 GKE Spot 节点抢占重启、错过了中间 30 秒，只要它重新起来执行一轮 `reconcileOnce()`，它读取的是 API Server 里的**当前全量期望状态**，立刻就能恢复正常巡检并补写最新 `.status`——这就是云原生控制器的**幂等性与自愈韧性**。

![KubeForge Operator 水平触发调谐循环架构图](../docs/images/16b_operator_informer_reconcile_loop.png)

> **红框 ①②③ 导读**：① **单向事实源**：开发者仅提交 `.spec`，经 API Server OpenAPI 校验后落盘 etcd；② **三步调谐引擎**：教学版用 `List` 轮询（生产升级 `SharedInformer + WorkQueue`）→ `evaluateProbe()` 发 5s 超时探测 → `merge-patch` 仅回写 `/status`；③ **三路真实目标**：两项正常服务返 `Healthy 200`，不存在的 `fault-broken-svc` 置 `Degraded 0`。

---

## 三、项目真实文件逐行精讲（YAML + Go + Dockerfile）

### 3.1 `operator/go.mod` 与多阶段构建 `operator/Dockerfile`

先看 [`operator/go.mod`](../operator/go.mod)（3 行）：

```go
module github.com/shiranzby/kube-forge-lab/operator

go 1.23
```

**零 `require` 块**——不下载任何外部 Go Module，编译极快且供应链攻击面趋近于零！

再看 [`operator/Dockerfile`](../operator/Dockerfile)（11 行）：

```dockerfile
FROM golang:1.23-alpine AS builder          # 第 1 阶段：构建镜像（含完整 Go 编译器）
WORKDIR /src
COPY go.mod ./                               # 先拷 go.mod，利用 Docker 层缓存
COPY . .                                     # 再拷 main.go / main_test.go
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/operator .
# ↑ CGO_ENABLED=0：纯静态链接，不依赖 glibc/musl 动态库
# ↑ -trimpath：剥离本地构建路径，避免泄露开发机目录结构
# ↑ -ldflags="-s -w"：剥离符号表和调试信息，显著缩小二进制体积

FROM alpine:3.20                             # 第 2 阶段：超轻量运行时镜像
RUN adduser -D -u 10002 operator             # 创建非 root 用户 UID 10002（最小权限运行）
COPY --from=builder /out/operator /usr/local/bin/operator
USER 10002                                   # 强制以非 root 身份运行容器进程
ENTRYPOINT ["/usr/local/bin/operator"]
```

> **安全加分点**：生产面试里被问到“你们的 Operator 镜像怎么做安全加固”，这里三条可以直接甩出来：**① 多阶段构建不带 Go 编译器进运行层；② `CGO_ENABLED=0` 静态二进制；③ `USER 10002` 非 root 运行**（对比 `kubeforge-go` 使用的 UID `10001`，做到不同微服务/控制器 UID 分离）。

### 3.2 `operator/crd-servicehealthcheck.yaml` 逐行精讲

打开 [`operator/crd-servicehealthcheck.yaml`](../operator/crd-servicehealthcheck.yaml)（共 69 行）：

```yaml
apiVersion: apiextensions.k8s.io/v1        # K8s 1.22+ 唯一正式 CRD API 版本（v1beta1 已废弃）
kind: CustomResourceDefinition
metadata:
  # 【铁律】CRD 的 metadata.name 必须严格等于 <plural>.<group>！写错会被 API Server 直接拒绝
  name: servicehealthchecks.ops.kubeforge.io
spec:
  group: ops.kubeforge.io                    # 自定义 API 组名（通常用反转域名避免与官方组冲突）
  scope: Namespaced                          # 作用域为命名空间级（类似 Deployment），而非集群级（类似 Node）
  names:
    plural: servicehealthchecks              # REST 路径与复数名：/apis/ops.kubeforge.io/v1alpha1/namespaces/<ns>/servicehealthchecks
    singular: servicehealthcheck             # 单数名：kubectl get servicehealthcheck
    kind: ServiceHealthCheck                 # YAML 里填写的 kind（严格驼峰大小写敏感）
    shortNames:
      - shc                                  # 简称！让你直接敲 kubectl get shc，省 15 个字母
  versions:
    - name: v1alpha1                         # 版本号：实验迭代阶段用 v1alpha1，稳定后演进为 v1beta1 / v1
      served: true                           # 允许通过 REST API 暴露并访问此版本
      storage: true                          # 持久化到 etcd 时使用此版本（同一 CRD 只能有且仅有一个 storage: true）
      subresources:
        status: {}                           # ★ 关键设计！启用 /status 子资源，实现 spec 与 status 读写权限分离
      schema:
        openAPIV3Schema:                     # 强类型校验！v1 CRD 必填，拒绝非法字段与错误类型写入 etcd
          type: object
          properties:
            spec:
              type: object
              required:
                - targetUrl                  # 必填校验：提交不带 targetUrl 的 CR 会在 API Server 入口直接被拦下
              properties:
                targetUrl:
                  type: string
                  description: HTTP URL probed by the ServiceHealthCheck controller.
                intervalSeconds:
                  type: integer
                  minimum: 5                 # 防止用户误填 0 或 1 导致探活风暴打爆集群
                  default: 15                # 默认 15 秒
                expectStatus:
                  type: integer
                  minimum: 100
                  maximum: 599
                  default: 200               # 默认期望 HTTP 200
            status:
              type: object
              properties:
                phase:
                  type: string               # Healthy / Degraded
                httpStatus:
                  type: integer              # 200 / 503 / 0（网络或 DNS 失败）
                lastChecked:
                  type: string               # RFC3339 UTC 时间戳
                consecutiveFailures:
                  type: integer              # 连续失败计数器（健康即归 0）
                message:
                  type: string               # 可读诊断信息
      additionalPrinterColumns:              # ★ 颜值担当！决定 kubectl get shc 默认打印哪几列
        - name: Target
          type: string
          jsonPath: .spec.targetUrl
        - name: Phase
          type: string
          jsonPath: .status.phase
        - name: HTTP
          type: integer
          jsonPath: .status.httpStatus
        - name: Failures
          type: integer
          jsonPath: .status.consecutiveFailures
        - name: LastChecked
          type: string
          jsonPath: .status.lastChecked
```

**初学者最容易忽略的两个神级字段**：
1. **`subresources: { status: {} }`**：开启后会有 3 个直接好处——
   - 修改 `/status` **不会**递增 `metadata.generation`（你看实测 `evidence/24` 中即使控制器调谐了很多次，`Generation` 依然是 `1`！）；
   - 普通用户哪怕有 `servicehealthchecks` 的 `update` 权限，也不能伪造 `.status`；
   - Operator 哪怕只有 `servicehealthchecks/status` 的 `patch/update` 权限，也绝对改不动用户的 `.spec`（**最小权限原则教科书级范例**）。
2. **`additionalPrinterColumns`**：没有它时，`kubectl get shc` 只会干巴巴输出 `NAME` 和 `AGE`；加上它以后，直接变身专业级巡检大屏！

![CRD 图纸逐行解剖：OpenAPI v3 与 status 子资源](../docs/images/16c_crd_yaml_openapiv3_anatomy.png)

> **红框 ①②③ 导读**：① **命名铁律**：`metadata.name` 必须严格写成 `<plural>.<group>`（`servicehealthchecks.ops.kubeforge.io`），配合 `shortNames: [shc]` 简化敲命令；② **`subresources.status`**：把 `spec` 与 `status` 拆成独立端点，回写状态不递增 `Generation`；③ **Schema 与打印列**：`minimum: 5` 在入口拦截探活风暴，`additionalPrinterColumns` 直出巡检大屏。

![spec vs status 子资源隔离、generation 与 observedGeneration 防死循环流](../docs/images/16o_status_subresource_generation_flow.png)

**看图导览与操作要点**：
- 顺着通道 A 看用户修改 `.spec`：只有 `.spec` 变更才会递增 `metadata.generation` 与 `resourceVersion`，用于区分“用户真的改了期望配置”。
- 顺着通道 B 看控制器回写 `/status`：请求打到独立子资源端点 `.../status`，`resourceVersion` 递增但 **`Generation` 恒保持不变**（本册实测为 `1`）。
- 生产写 Watch 控制器时，通常会在 `.status` 增加 `observedGeneration` 字段配合事件过滤器，避免回写状态再次触发自身调谐形成死循环（本册教学版 `v1alpha1` CRD 暂未包含该字段，可作为进阶练习补充）。

### 3.3 `operator/deploy-operator.yaml` 逐行精讲（最小权限 RBAC）

打开 [`operator/deploy-operator.yaml`](../operator/deploy-operator.yaml)（共 64 行）：

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: shc-operator-sa                      # 控制器专属身份（绝不复用 default SA！）
  namespace: kubeforge
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role                                   # 用 Role 而非 ClusterRole！严格限制在 kubeforge 单命名空间内
metadata:
  name: shc-operator-role
  namespace: kubeforge
rules:
  # 规则 1：对 CR 主资源仅给只读权限（get/list/watch），绝不给 create/update/delete！
  - apiGroups: ["ops.kubeforge.io"]
    resources: ["servicehealthchecks"]
    verbs: ["get", "list", "watch"]
  # 规则 2：仅对 /status 子资源放开回写权限（get/patch/update）
  - apiGroups: ["ops.kubeforge.io"]
    resources: ["servicehealthchecks/status"]
    verbs: ["get", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: shc-operator-rb
  namespace: kubeforge
subjects:
  - kind: ServiceAccount
    name: shc-operator-sa
    namespace: kubeforge
roleRef:
  kind: Role
  name: shc-operator-role
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubeforge-shc-operator
  namespace: kubeforge
  labels:
    app: kubeforge-shc-operator
spec:
  replicas: 1                                # 单副本运行！若需多副本高可用必须加 Leader Election 选主
  selector:
    matchLabels:
      app: kubeforge-shc-operator
  template:
    metadata:
      labels:
        app: kubeforge-shc-operator
    spec:
      serviceAccountName: shc-operator-sa    # 自动挂载 token/ca.crt/namespace 到 /var/run/secrets/...
      securityContext:
        runAsNonRoot: true
        runAsUser: 10002                     # ★ 与 operator/Dockerfile 的 `USER 10002` 严格一致！
        runAsGroup: 10002
      containers:
        - name: operator
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-operator:v1.0.0
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: WATCH_NAMESPACE
              value: kubeforge               # 告知控制器仅巡检 kubeforge 命名空间
          resources:                         # 纯 Go 零依赖的极低资源开销！
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

> **安全边界审视**：注意与第 06 册的业务微服务 `kubeforge-app-sa`（`automountServiceAccountToken: false`）形成鲜明对比——**业务 Pod 默认不挂载 Token；只有真正需要调用 API Server 的 Operator Pod 才挂载专属 SA，且只授予单命名空间两条最小权限 RBAC 规则**。哪怕这个 Operator 某天被黑客攻破，攻击者连 `Secret`、`Pod` 或其他命名空间都读不到，也删不掉任何 `ServiceHealthCheck` CR！

![最小权限 RBAC 拆解：CR 只读与 /status 写权分离](../docs/images/16d_status_subresource_rbac_split.png)

> **红框 ①②③ 导读**：① **专属身份**：仅给控制器 Pod 挂载 `shc-operator-sa`，杜绝复用 `default` SA；② **双规则最小授权**：主资源只给 `get/list/watch`（禁改 `.spec`、禁删 CR），写权精准锁死在 `servicehealthchecks/status` 与单命名空间 `Role`；③ **极低资源与 HA 提醒**：静态 Go 二进制仅需 `16Mi/64Mi` 内存，多副本部署前须先补 `Lease` 选主锁。

![Operator 运行拓扑：专属 SA / 最小权限 Role 与 API Server /status 交互](../docs/images/16k_operator_deployment_topology.png)

**看图导览与操作要点**：
- 先看底部 RBAC 选型红线：真实 [`operator/deploy-operator.yaml`](../operator/deploy-operator.yaml) 刻意使用单命名空间 **`Role`**（而非高危跨集群 `ClusterRole`），主资源只读、写权仅限 `servicehealthchecks/status`。
- 核对容器安全上下文：[`operator/deploy-operator.yaml`](../operator/deploy-operator.yaml) 已将 Pod `securityContext` 与 `Dockerfile` 统一对齐为非 root **UID `10002`**，并启用 `readOnlyRootFilesystem: true` 与 `drop: ["ALL"]`。
- 从左向右追踪数据面与拒绝面：正常目标返 `Healthy 200`；不存在域名记 `Degraded 0`；元数据地址被 SSRF 防护拦截；跨命名空间与读 `Secret` 被 RBAC 拦为 `403`。

### 3.4 `operator/sample-shc.yaml` 逐行精讲

打开 [`operator/sample-shc.yaml`](../operator/sample-shc.yaml)（共 29 行），一次性创建 3 个极具教学意义的巡检实例：

```yaml
apiVersion: ops.kubeforge.io/v1alpha1
kind: ServiceHealthCheck
metadata:
  name: kubeforge-go-health                  # ① 后端 API 就绪探针（预计 Healthy 200）
  namespace: kubeforge
spec:
  targetUrl: http://kubeforge-go.kubeforge.svc.cluster.local/readyz
  intervalSeconds: 15
  expectStatus: 200
---
apiVersion: ops.kubeforge.io/v1alpha1
kind: ServiceHealthCheck
metadata:
  name: kubeforge-frontend-health            # ② 前端 Nginx 入口（预计 Healthy 200）
  namespace: kubeforge
spec:
  targetUrl: http://kubeforge-frontend.kubeforge.svc.cluster.local/
  intervalSeconds: 15
  expectStatus: 200
---
apiVersion: ops.kubeforge.io/v1alpha1
kind: ServiceHealthCheck
metadata:
  name: fault-broken-svc-check               # ③ 故意指向不存在的 Service（预计 Degraded 0）
  namespace: kubeforge
spec:
  targetUrl: http://fault-broken-svc.kubeforge.svc.cluster.local/
  intervalSeconds: 15
  expectStatus: 200
```

> **DNS 全限定域名小贴士**：`kubeforge-go.kubeforge.svc.cluster.local` 是集群内完整 FQDN（`<service>.<namespace>.svc.cluster.local`），就算将来 Operator 被移到别的命名空间，也能精准解析目标 Service。

### 3.5 `operator/main.go` 逐段逐行精讲（纯 Go 核心骨架拆解，现行加固版 359 行）

#### 第一段：数据结构与控制器句柄（第 20–53 行）

```go
type shcSpec struct {
	TargetURL       string `json:"targetUrl"`
	IntervalSeconds int    `json:"intervalSeconds,omitempty"`
	ExpectStatus    int    `json:"expectStatus,omitempty"`
}

type shcStatus struct {
	Phase               string `json:"phase"`
	HTTPStatus          int    `json:"httpStatus"`
	LastChecked         string `json:"lastChecked"`
	ConsecutiveFailures int    `json:"consecutiveFailures"`
	Message             string `json:"message"`
}

type shcObject struct {
	Metadata struct {
		Name      string `json:"name"`
		Namespace string `json:"namespace"`
	} `json:"metadata"`
	Spec   shcSpec   `json:"spec"`
	Status shcStatus `json:"status"`
}

type shcList struct {
	Items []shcObject `json:"items"`
}

type controller struct {
	apiBase     string       // 例如 https://10.30.0.1:443
	token       string       // ServiceAccount Bearer JWT
	namespace   string       // 监听的命名空间，例如 kubeforge
	k8sClient   *http.Client // 仅信任集群 CA，访问 kube-apiserver（超时 10s）
	probeClient *http.Client // 探测目标业务 HTTP URL（超时 5s）
}
```

**为什么要把 `k8sClient` 和 `probeClient` 拆成两个 `*http.Client`？**
因为 `k8sClient` 必须加载集群内部根证书 `ca.crt` 校验 API Server 身份（严禁 `InsecureSkipVerify: true`！），且需要 10s 超时应对 API Server 波动；而 `probeClient` 访问的是普通业务 Service（5s 超时，防止单个慢服务拖慢整轮调谐）。

#### 第二段：纯函数 `evaluateProbe`（第 55–98 行）——天然方便单元测试！

```go
func evaluateProbe(ctx context.Context, client *http.Client, spec shcSpec, prevFailures int) shcStatus {
	expect := spec.ExpectStatus
	if expect == 0 {
		expect = http.StatusOK                // 兜底默认期望 200
	}
	now := time.Now().UTC().Format(time.RFC3339)
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, spec.TargetURL, nil)
	if err != nil {
		return shcStatus{
			Phase:               "Degraded",
			HTTPStatus:          0,            // URL 语法非法，无 HTTP 响应码
			LastChecked:         now,
			ConsecutiveFailures: prevFailures + 1,
			Message:             "invalid targetUrl: " + err.Error(),
		}
	}
	resp, err := client.Do(req)
	if err != nil {
		return shcStatus{
			Phase:               "Degraded",
			HTTPStatus:          0,            // DNS 解析失败、连接拒绝或超时 → HTTP 0
			LastChecked:         now,
			ConsecutiveFailures: prevFailures + 1,
			Message:             err.Error(),
		}
	}
	defer resp.Body.Close()                   // ★ 必须关闭 Body，否则会泄漏 TCP 连接与 FD！
	if resp.StatusCode == expect {
		return shcStatus{
			Phase:               "Healthy",
			HTTPStatus:          resp.StatusCode,
			LastChecked:         now,
			ConsecutiveFailures: 0,            // 只要成功一次，连续失败计数立刻清零
			Message:             fmt.Sprintf("matched expected HTTP %d", expect),
		}
	}
	return shcStatus{
		Phase:               "Degraded",
		HTTPStatus:          resp.StatusCode,  // 记录真实异常码，如 503 / 404 / 500
		LastChecked:         now,
		ConsecutiveFailures: prevFailures + 1,
		Message:             fmt.Sprintf("expected HTTP %d, got %d", expect, resp.StatusCode),
	}
}
```

> **工程好习惯**：把“网络探测逻辑”抽成**不依赖 K8s 集群、不读环境变量**的纯函数 `evaluateProbe`，让 `main_test.go` 在你本地 Windows 笔记本上 **0 费用、0.00s** 就能完整测通 `Healthy` / `Degraded` / 失败累计与清零！

#### 第三段：In-Cluster 自动鉴权初始化（第 100–139 行）

```go
func newInClusterController() (*controller, error) {
	host := os.Getenv("KUBERNETES_SERVICE_HOST")
	port := os.Getenv("KUBERNETES_SERVICE_PORT")
	if host == "" || port == "" {
		return nil, fmt.Errorf("not running in-cluster (missing KUBERNETES_SERVICE_HOST/PORT)")
	}
	tokBytes, err := os.ReadFile("/var/run/secrets/kubernetes.io/serviceaccount/token")
	...
	caBytes, err := os.ReadFile("/var/run/secrets/kubernetes.io/serviceaccount/ca.crt")
	...
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(caBytes) {
		return nil, fmt.Errorf("failed to parse cluster CA")
	}
	ns := os.Getenv("WATCH_NAMESPACE")
	if ns == "" {
		if b, err := os.ReadFile("/var/run/secrets/kubernetes.io/serviceaccount/namespace"); err == nil {
			ns = strings.TrimSpace(string(b))
		}
	}
	if ns == "" {
		ns = "kubeforge"
	}
	...
}
```

这就是 `client-go` 底层 `rest.InClusterConfig()` 的全部秘密！K8s 在启动挂载了 ServiceAccount 的 Pod 时，自动完成两件事：
1. 注入环境变量 `KUBERNETES_SERVICE_HOST` 和 `KUBERNETES_SERVICE_PORT`（指向 `default` 命名空间里的 `kubernetes` Service）；
2. 将 Projected Volume 挂载到 `/var/run/secrets/kubernetes.io/serviceaccount/`，内含 `token`、`ca.crt` 和 `namespace` 三个文件。

#### 第四段：List 与 Status Merge-Patch（第 141–183 行）

```go
func (c *controller) listObjects(ctx context.Context) ([]shcObject, error) {
	url := fmt.Sprintf("%s/apis/ops.kubeforge.io/v1alpha1/namespaces/%s/servicehealthchecks", c.apiBase, c.namespace)
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	...
	req.Header.Set("Authorization", "Bearer "+c.token)
	...
}

func (c *controller) patchStatus(ctx context.Context, name string, st shcStatus) error {
	url := fmt.Sprintf("%s/apis/ops.kubeforge.io/v1alpha1/namespaces/%s/servicehealthchecks/%s/status", c.apiBase, c.namespace, name)
	body, _ := json.Marshal(map[string]any{"status": st})
	req, err := http.NewRequestWithContext(ctx, http.MethodPatch, url, bytes.NewReader(body))
	...
	req.Header.Set("Authorization", "Bearer "+c.token)
	req.Header.Set("Content-Type", "application/merge-patch+json")
	...
}
```

**关键细节对比**：
- 为什么 `listObjects` 的 URL 结尾是 `.../servicehealthchecks`，而 `patchStatus` 的结尾多了一个 **`/status`**？因为 CRD 开启了 `subresources: { status: {} }`，只有请求 `/status` 子资源才会命中 Role 的第二条权限规则，同时避免误覆盖 `metadata` 或 `spec`！
- 为什么用 `HTTP PATCH` + `application/merge-patch+json` 而不是 `PUT`？`PATCH` 只局部合并 `status` 字段，并发冲突风险远低于全量替换 `PUT`。

#### 第五段：Reconcile 主循环与优雅退出（第 185–227 行）

```go
func (c *controller) reconcileOnce(ctx context.Context) error {
	items, err := c.listObjects(ctx)
	if err != nil {
		return err
	}
	for _, obj := range items {
		next := evaluateProbe(ctx, c.probeClient, obj.Spec, obj.Status.ConsecutiveFailures)
		if err := c.patchStatus(ctx, obj.Metadata.Name, next); err != nil {
			log.Printf("reconcile error name=%s err=%v", obj.Metadata.Name, err)
			continue
		}
		log.Printf("reconciled shc=%s/%s target=%s phase=%s http=%d failures=%d",
			c.namespace, obj.Metadata.Name, obj.Spec.TargetURL, next.Phase, next.HTTPStatus, next.ConsecutiveFailures)
	}
	return nil
}

func main() {
	ctrl, err := newInClusterController()
	...
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	_ = ctrl.reconcileOnce(ctx)                 // 启动立刻跑一轮（不要白等 15s）
	ticker := time.NewTicker(15 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():                      // 收到 Pod 缩容/更新 SIGTERM 时干净退出
			log.Println("operator shutting down cleanly")
			return
		case <-ticker.C:
			if err := ctrl.reconcileOnce(ctx); err != nil {
				log.Printf("reconcile loop error: %v", err)
			}
		}
	}
}
```

> **诚实的代码级局限说明（面试加分项！）**：
> 细心的同学一定发现了 `main.go` 还有 4 处“刻意简化、生产需要升级”的设计：
> 1. **按 CR `spec.intervalSeconds` 轻量轮询（1s Tick）**：现行加固版 [`operator/main.go`](../operator/main.go) 每秒 tick 一次并记录每个 CR 的 `lastProbe`，**已真正按各 CR 的 `spec.intervalSeconds`（默认 `15s`，最小 `5s`）独立触发探测**（但仍属教学级轻量轮询循环，与生产 `controller-runtime` Informer/WorkQueue 机制不同）；
> 2. **轮询而非 Watch/Informer**：Role 已提前授予 `watch` 动词，但当前用 `listObjects` 定时拉取。生产规模达到上千个 CR 时，必须升级为 **List-Watch + SharedInformer 本地缓存 + RateLimiting WorkQueue**；
> 3. **单副本未做 Leader Election**：`replicas: 1`；若要多副本高可用，需加基于 `coordination.k8s.io/v1` `Lease` 的选主锁，防止两个副本同时重复探测并争抢写 `.status`；
> 4. **Token 文件动态热更新**：GKE 签发的 Projected SA Token 默认周期性轮换，现行加固版 `operator/main.go` 已通过 `readSAToken()` 在每次请求前动态重读 `token` 文件，彻底规避长期运行令牌过期。

![零依赖纯 Go Reconciler 核心代码走读](../docs/images/16e_go_reconciler_code_walkthrough.png)

> **红框 ①②③ 导读**：① **纯函数 `evaluateProbe`**：解耦 K8s 依赖，让 `main_test.go` 用 `httptest` 在本地 `0.00s` 验证清零与累加，并紧跟 `defer resp.Body.Close()` 防连接泄漏；② **`patchStatus` 局部更新**：请求精确打到 `/status` 子资源并带 `application/merge-patch+json`；③ **`reconcileOnce` 演进方向**：生产环境升级为 `SharedInformer/WorkQueue` 与 SA Token 热重读。

![Operator 真实 SSRF 纵深防御链：TrimSuffix 到 DialContext 解析 IP 拦截](../docs/images/16l_ssrf_guard_dialcontext_flow.png)

**看图导览与操作要点**：
- 上排对应最新 [`operator/main.go`](../operator/main.go)（359 行，已同步补齐 `readSAToken()` 每次请求热重读）第 1 层 `validateTargetURL()`：仅放行 `http/https`，通过 `TrimSuffix(".")` 剥离尾点，再用 `parseNonCanonicalIP()` 捕获十进制/十六进制/八进制伪装 IP。
- 下排对应第 2 层连接期 `DialContext` 与 `CheckRedirect`：即使域名伪装正常或存在 DNS 重绑定，拨号前也会强制 `LookupIPAddr` 并逐一经 `isBlockedIP()` 封堵 `169.254.169.254`、链路本地与未指定地址，随后直连已审 IP。
- 跳转同样受控（最多 5 跳，每跳重跑 `validateTargetURL()`）；任意层命中均回写 `Degraded (HTTP=0)`，[`operator/main_test.go`](../operator/main_test.go) 已覆盖全部 9 类绕过载荷单测。

---

## 四、手把手实操：本地 `go test` → 镜像构建 → 云上部署全流程

![编写、单测、注册 CRD 与验证自愈的 Operator 四步实战 SOP](../docs/images/16n_write_run_test_operator_step.png)

**看图导览与操作要点**：
- 严格按 **① 写 Schema 与控制器 → ② 本机 `$0` 单测 → ③ CRD -> Operator -> CR 顺序部署 → ④ RBAC 与自愈验收** 推进，每一步都有明确的验收标准。
- 第 2 步在本机跑 `go test -count=1 -v ./...` 无需开启 GKE 集群，即可秒级验证 `TestEvaluateProbeHealthyAndDegraded` 与 `TestValidateTargetURLAndSSRFGuard`。
- 第 3 步务必等 `crd/servicehealthchecks.ops.kubeforge.io` 达到 `Established` 再提交 `sample-shc.yaml`，也可直接用 `bash scripts/lab_profile.sh up operator` 一键按序部署。

### 4.1 第 1 步：本地零费用跑 Go 单元测试

打开 [`operator/main_test.go`](../operator/main_test.go)（36 行），它使用标准库 `net/http/httptest` 在本机起两个临时 HTTP Server（分别返回 `200` 与 `503`）：
- 用例 1：上一次失败 `2` 次，本次命中 `200` → 断言 `Phase == "Healthy"`、`HTTPStatus == 200`、`ConsecutiveFailures == 0`；
- 用例 2：上一次失败 `1` 次，本次返回 `503` → 断言 `Phase == "Degraded"`、`HTTPStatus == 503`、`ConsecutiveFailures == 2`。

**执行环境**：`[本机 Windows PowerShell]`

```powershell
Set-Location "<YOUR_REPO_DIR>\operator"
go test -v ./...
```

**本机真实输出实录**：

```text
=== RUN   TestEvaluateProbeHealthyAndDegraded
--- PASS: TestEvaluateProbeHealthyAndDegraded (0.00s)
PASS
ok  	github.com/shiranzby/kube-forge-lab/operator	(cached)
```

> 若想绕过 Go 测试缓存强制重跑，加上 `-count=1`：`go test -count=1 -v ./...`。

### 4.2 第 2 步：构建并推送 Operator 镜像到 GCP Artifact Registry（**务必先于 `lab_profile.sh up operator` 执行！**）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
cd ~/k8s-learn-gcp/operator

# 先构建并推送镜像至 Artifact Registry（否则 deploy-operator.yaml 拉取镜像会报 ImagePullBackOff）
REGION="us-central1"
PROJECT_ID="k8s-learn-shy"
IMG="${REGION}-docker.pkg.dev/${PROJECT_ID}/kube-forge/kubeforge-operator:v1.0.0"

sudo docker build -t "${IMG}" .
sudo docker push "${IMG}"
```

### 4.3 第 3 步：按正确顺序部署 CRD → Operator → 示例 CR

> **顺序铁律**：必须先 `apply` CRD，等 API Server 注册完 `servicehealthchecks.ops.kubeforge.io`，再部署 Operator 与 CR；否则 `sample-shc.yaml` 会报 `no matches for kind "ServiceHealthCheck" in version "ops.kubeforge.io/v1alpha1"`！

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
cd ~/k8s-learn-gcp/operator

# 1. 注册 CRD 图纸并确认已就绪
kubectl apply -f crd-servicehealthcheck.yaml
kubectl wait --for=condition=Established crd/servicehealthchecks.ops.kubeforge.io --timeout=60s

# 2. 部署 ServiceAccount + 最小权限 Role + RoleBinding + Operator Deployment
kubectl apply -f deploy-operator.yaml
kubectl -n kubeforge rollout status deploy/kubeforge-shc-operator --timeout=120s

# 3. 创建 3 条 ServiceHealthCheck 示例 CR
kubectl apply -f sample-shc.yaml

# 4. 等待首轮 15s 调谐周期完成
sleep 22
kubectl get crd servicehealthchecks.ops.kubeforge.io
kubectl -n kubeforge get shc
```

![K8s CRD 列表页查看 servicehealthchecks.ops.kubeforge.io 注册状态导览](../docs/images/16g_crd_list_shc_gke_webui.png)

**看图导览与操作要点**：
- 部署完 `crd-servicehealthcheck.yaml` 后，先在 CRD 列表搜索 `ops.kubeforge.io`，核对资源全名严格符合 `<plural>.<group>` 且作用域为 `Namespaced`。
- 重点检查详情区 3 项：`shortNames` 为 `shc`、`subresources.status: {}` 已开启（防 PATCH `/status` 报 404）、`storage: true` 版本为 `v1alpha1`。
- 确认 `Conditions` 显示 `Established=True` 与 `NamesAccepted=True` 后，再下发 `sample-shc.yaml` 实例清单。

### 4.4 第 4 步：执行 RBAC 最小权限自检（验证没多给权限！）

```bash
# 应返回 yes（允许 list 主资源 & patch status 子资源）
kubectl auth can-i list servicehealthchecks.ops.kubeforge.io -n kubeforge \
  --as=system:serviceaccount:kubeforge:shc-operator-sa
kubectl auth can-i patch servicehealthchecks.ops.kubeforge.io/status -n kubeforge \
  --as=system:serviceaccount:kubeforge:shc-operator-sa

# 应返回 no（严禁删除 CR、严禁修改 spec、严禁读取 Secret、严禁跨命名空间！）
kubectl auth can-i delete servicehealthchecks.ops.kubeforge.io -n kubeforge \
  --as=system:serviceaccount:kubeforge:shc-operator-sa
kubectl auth can-i update servicehealthchecks.ops.kubeforge.io -n kubeforge \
  --as=system:serviceaccount:kubeforge:shc-operator-sa
kubectl auth can-i get secrets -n kubeforge \
  --as=system:serviceaccount:kubeforge:shc-operator-sa
kubectl auth can-i list servicehealthchecks.ops.kubeforge.io -n default \
  --as=system:serviceaccount:kubeforge:shc-operator-sa
```

---

## 五、真实云上实测截图与 `evidence/24-operator-crd.txt` 完整解读

### 5.1 实测 Annotated 截图（红框 ①→②→③ 导读）

![自定义Go Operator调谐实况](../docs/images/16a_operator_crd_status_annotated.png)

> **红框 ①→②→③ 导读**：
> - **红框 ①（自定义 CRD 实例表）**：三行真实 CR 巡检结果一目了然——`fault-broken-svc-check` 探测不存在的域名 `http://fault-broken-svc.kubeforge.svc.cluster.local/`，被置红为 **`Degraded`**，`HTTP 码 = 0`、`连续失败 = 4`、`状态说明` 精准捕获了 CoreDNS（`10.30.0.10:53`）报错 `no such host`；而 `kubeforge-frontend-health` 与 `kubeforge-go-health` 均为绿灯 **`Healthy`**、`HTTP 码 = 200`、`连续失败 = 0`、`matched expected HTTP 200`。
> - **红框 ②（`.status.phase` 调谐状态列）**：突出展示控制器每 15s 自动通过 `/status` 子资源回写的状态徽章——不需要任何人工干预，正常变绿 `Healthy`，异常变红 `Degraded`。
> - **红框 ③（终端 `kubectl get shc` 实时状态回显）**：还原了集群终端中的真实 `kubectl get shc` 输出与 `kubeforge-shc-operator` 启动日志（`2026/12/22 20:11:02 kubeforge ServiceHealthCheck operator started (namespace=kubeforge)`），时间戳与上方实例表逐秒完全一致（`20:12:02Z` / `20:12:03Z`）。

### 5.2 `evidence/24-operator-crd.txt` 全量真实输出精讲

以下是真实采集保存的 [`evidence/24-operator-crd.txt`](../evidence/24-operator-crd.txt) 核心回显（推荐在 `standard` `2×e2-standard-2` 4C/16G 复现；*注：该历史原始日志采自早期 `fullstack` `2 × n2-standard-4` 8C/32G 环境*）：

```text
--- CRD ---
NAME                                   CREATED AT
servicehealthchecks.ops.kubeforge.io   2026-12-22T20:10:59Z

--- Initial SHC Status (Healthy expected for go/frontend, Degraded for broken svc) ---
NAME                        TARGET                                                   PHASE      HTTP   FAILURES   LASTCHECKED
fault-broken-svc-check      http://fault-broken-svc.kubeforge.svc.cluster.local/     Degraded   0      1          2026-12-22T20:11:17Z
kubeforge-frontend-health   http://kubeforge-frontend.kubeforge.svc.cluster.local/   Healthy    200    0          2026-12-22T20:11:17Z
kubeforge-go-health         http://kubeforge-go.kubeforge.svc.cluster.local/readyz   Healthy    200    0          2026-12-22T20:11:18Z
```

**解读要点 1 — 为什么启动后第一轮日志出现在 `20:11:17`，而不是 `20:11:02`？**
看时间线：`20:11:02` Operator Pod 启动并立刻跑了第 0 轮 `reconcileOnce()`——但此时 `sample-shc.yaml` 刚刚在 `20:11:02` 创建（可能比 Pod 第 0 轮 List 慢了几十毫秒），所以第 0 轮拿到空列表，直到 **15 秒后**（`20:11:17`）第一个 Ticker 触发，才立刻拉到全部 3 个 CR 并回写 `FAILURES=1`！

```text
--- Inject /debug/fault ready=false on kubeforge-go ---
{"alloc_chunks":0,"delay_ms":0,"error_pct":0,"ready":false}

--- SHC After Fault Injection ---
NAME                        TARGET                                                   PHASE      HTTP   FAILURES   LASTCHECKED
fault-broken-svc-check      http://fault-broken-svc.kubeforge.svc.cluster.local/     Degraded   0      3          2026-12-22T20:11:47Z
kubeforge-frontend-health   http://kubeforge-frontend.kubeforge.svc.cluster.local/   Healthy    200    0          2026-12-22T20:11:48Z
kubeforge-go-health         http://kubeforge-go.kubeforge.svc.cluster.local/readyz   Healthy    200    0          2026-12-22T20:11:48Z
```

**解读要点 2 — `kubectl describe shc kubeforge-go-health` 关键字段验证**：

```text
Metadata:
  Creation Timestamp:  2026-12-22T20:11:02Z
  Generation:          1                     # ★ 调谐了 4 轮，Generation 仍是 1！（/status 子资源保护生效）
  Resource Version:    1797970308671455017   # ★ 每次 PATCH /status 都会递增 ResourceVersion（乐观锁）
  UID:                 5a7a5b81-1cd8-4393-97a6-ac854846190c
Spec:
  Expect Status:     200
  Interval Seconds:  15
  Target URL:        http://kubeforge-go.kubeforge.svc.cluster.local/readyz
Status:
  Consecutive Failures:  0
  Http Status:           200
  Last Checked:          2026-12-22T20:11:48Z
  Message:               matched expected HTTP 200
  Phase:                 Healthy
```

![控制台查看 ServiceHealthCheck 实例列表与 .status.phase 回写结果导览](../docs/images/16h_shc_custom_resource_status_webui.png)

**看图导览与操作要点**：
- 控制台表格列与 `kubectl -n kubeforge get shc` 一一对应（均来自 CRD 的 `additionalPrinterColumns`），一眼区分绿灯 `Healthy 200` 与红灯 `Degraded 0`。
- 点开 `fault-broken-svc-check` 可见无 HTTP 响应码时 `httpStatus` 记为 `0`，连续失败次数按 15s 节奏稳步 `1 -> 2 -> 3 -> 4`。
- 核对详情区的 `Generation: 1` 与持续递增的 `ResourceVersion`，直接印证 `/status` 子资源隔离并未修改用户的 `.spec` 修订号。

**解读要点 3 — 控制器连续 4 轮日志节奏（精确到 15 秒！）**：

```text
2026/12/22 20:11:02 kubeforge ServiceHealthCheck operator started (namespace=kubeforge)
2026/12/22 20:11:17 reconciled shc=kubeforge/fault-broken-svc-check target=http://fault-broken-svc.kubeforge.svc.cluster.local/ phase=Degraded http=0 failures=1
2026/12/22 20:11:18 reconciled shc=kubeforge/kubeforge-frontend-health target=http://kubeforge-frontend.kubeforge.svc.cluster.local/ phase=Healthy http=200 failures=0
2026/12/22 20:11:18 reconciled shc=kubeforge/kubeforge-go-health target=http://kubeforge-go.kubeforge.svc.cluster.local/readyz phase=Healthy http=200 failures=0
2026/12/22 20:11:33 reconciled shc=kubeforge/fault-broken-svc-check target=http://fault-broken-svc.kubeforge.svc.cluster.local/ phase=Degraded http=0 failures=2
...
2026/12/22 20:11:48 reconciled shc=kubeforge/fault-broken-svc-check target=http://fault-broken-svc.kubeforge.svc.cluster.local/ phase=Degraded http=0 failures=3
...
2026/12/22 20:12:03 reconciled shc=kubeforge/fault-broken-svc-check target=http://fault-broken-svc.kubeforge.svc.cluster.local/ phase=Degraded http=0 failures=4
```

看到没？`20:11:17` → `20:11:33` → `20:11:48` → `20:12:03`，`fault-broken-svc-check` 的 `failures` 稳稳从 `1 → 2 → 3 → 4` 递增，两个正常服务永远维持 `Healthy 200 failures=0`！

![Operator Pod 结构化 JSON 调谐日志（每 15s 探测 + SSRF 拦截记录）导览](../docs/images/16i_operator_logs_reconcile_webui.png)

**看图导览与操作要点**：
- 图中展示将日志接入采集栈后按 JSON 字段（`phase="Degraded"` / `msg=~"blocked"`）检索的视图，柱状节奏每 15s 稳定出现 3 条调谐记录（注：当前 `operator/main.go` 原生调用 `log.Printf` 输出 key=value 行，升级为 `log/slog.NewJSONHandler` 即可直出原生 JSON）。
- 区分两类真实的 SSRF 阻断文案：入口静态规则拦截输出 `blocked targetUrl`，DNS 解析命中元数据或链路本地地址时 `DialContext` 输出 `ssrf blocked resolved IP`。
- 目标服务挂掉会正常回写 `status` 而不报错退出；若日志反复出现 `reconcile error ... HTTP 403`，应第一时间排查 Role 是否漏配 `servicehealthchecks/status` 写权。

![Operator 实测故障注入与双副本摘流真相标注](../docs/images/16f_live_shc_fault_selfheal_annotated.png)

> **红框 ①②③ 导读**：① **双副本 HA 摘流（非 Bug）**：`port-forward` 只连中 Pod A，`kubelet` 连续 3 次探测失败后将其移出 `EndpointSlice`，Service 流量全落健康 Pod B 故仍返 `Healthy 200`；② **`Generation: 1` 铁证**：调谐 4 轮后 `ResourceVersion` 递增但 `Generation` 不变，证明 `/status` 子资源隔离生效；③ **精确 15s 节奏**：`fault-broken-svc-check` 失败计数稳步 `1 → 2 → 3 → 4`。

---

## 六、本册必看实测真坑：为什么注入 `ready=false` 后 `kubeforge-go-health` 还是 `Healthy 200`？

很多初学者看到 `evidence/24-operator-crd.txt` 这一段时都会怀疑人生：“**我明明 `POST /debug/fault {"ready": false}` 成功了，返回值都变成 `{"ready":false}` 了，为什么 Operator 查出来的还是 `Healthy 200`？是不是我的 Operator 有 Bug？！**”

**答案恰恰相反：不是 Operator 有 Bug，而是 Kubernetes 双副本 + Readiness 摘流机制在忠实保护你的服务！**

### 6.1 真相还原示意图（双副本 Service + Readiness 摘流）

查看 [`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml)（`replicaCount: 2`，`autoscaling.minReplicas: 2`）与 [`deploy/helm/kube-forge/templates/app.yaml`](../deploy/helm/kube-forge/templates/app.yaml)（`readinessProbe: /readyz, periodSeconds: 5, failureThreshold: 3`）：

```text
                       ┌─────────────────────────────────────────────────┐
  curl POST            │  Pod A: kubeforge-go-xxx-1   (readyFlag=false)  │
  /debug/fault   ─────►│  1) GET /readyz ──► HTTP 503                    │
  (port-forward 单Pod) │  2) kubelet 连续失败 3 次 (~15s) 标记 NotReady    │
                       │  3) EndpointSlice 自动剔除 Pod A IP!             │
                       └─────────────────────────────────────────────────┘
                                                ✕ (流量不再进来！)
  kubeforge-shc-operator                        │
  GET http://kubeforge-go.kubeforge.svc.cluster.local/readyz
                       │
                       ▼
                Service ClusterIP ──► 仅转发到健康的 Pod B!
                       │
                       ▼
                       ┌─────────────────────────────────────────────────┐
                       │  Pod B: kubeforge-go-xxx-2   (readyFlag=true)   │
                       │  GET /readyz ──► HTTP 200 "ready\n"             │
                       └─────────────────────────────────────────────────┘
```

结合 [`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go#L418-L433) 与 [`/debug/fault`](../app-go/cmd/server/main.go#L614-L664) 的源码，可以看到双重保障：
1. **`readyFlag` 是单个 Pod 进程内存里的原子布尔值**——你对 `svc/kubeforge-go` 执行 `kubectl port-forward` 时，**K8s 底层实际上只会随机选中 1 个 Pod 建立单条 TCP 转发隧道**！你发送的 `{"ready": false}` **只关掉了 Pod A**，Pod B 毫不知情；
2. **即便在 kubelet 尚未摘流的前几秒**，Operator 探测 Service 也有 50% 概率直接落到 Pod B 拿到 `200`；一旦 15 秒后（`periodSeconds: 5 × failureThreshold: 3`）Pod A 被 kubelet 标记为 `NotReady` 并从 `EndpointSlice` 摘除，**100% 的 Service 流量都会落到 Pod B，永远返回 `200 Healthy`！**

### 6.2 想亲眼看到 `kubeforge-go-health` 变成 `Degraded 503`？三种正确验证姿势

```bash
# 方法 A（最推荐 · 不破坏双副本高可用）：直接看 Pod 级 READY 状态与 EndpointSlice 变化！
kubectl -n kubeforge get pods -l app=kubeforge-go -o wide
kubectl -n kubeforge get endpointslice -l kubernetes.io/service-name=kubeforge-go
# 你会亲眼看到被注入故障的 Pod 变成 0/1 Running，且对应 EndpointSlice 的 ready=false！

# 方法 B（测试 Service 全挂语义）：向「每一个」kubeforge-go Pod 都注入 ready=false
for pod in $(kubectl -n kubeforge get pods -l app=kubeforge-go -o jsonpath='{.items[*].metadata.name}'); do
  kubectl -n kubeforge exec "${pod}" -- \
    wget -qO- --post-data='{"ready":false}' --header='Content-Type: application/json' \
    http://127.0.0.1:8080/debug/fault
done
# 注：精简镜像若无 wget/curl，可在管理机分别对两个 Pod 开 port-forward 逐个 curl POST！
# 此时 Service 无任何 Ready Endpoint，Operator 就会立刻把 kubeforge-go-health 置为 Degraded (HTTP 0 connection refused)！

# 方法 C（对照验证）：直接创建一条指向 Pod A IP 的临时 ServiceHealthCheck（不经 Service 摘流）
# 此时无需等待 Endpoint 剔除，立刻就能看到 Degraded 503！
```

> **实验完毕务必恢复现场**：对被注入故障的 Pod 再次 `POST http://127.0.0.1:8080/debug/fault` 传入 `{"ready":true}`，等待约 5 秒就会重新回到 `1/1 Running`！

---

## 七、GUI ↔ CLI 对照表与常见踩坑急救包

### 7.1 GUI（Kuboard / 巡检面板）↔ `kubectl` 常用操作对照表

| 运维动作 | 可视化面板（Kuboard v3 / 第 12 册） | 等价 `kubectl` CLI 命令 |
| --- | --- | --- |
| 查看集群所有自定义资源类型 | 集群概览 → CRD 列表搜索 `servicehealthchecks` | `kubectl get crd \| grep kubeforge` |
| 查看 `shc` 实例健康大屏 | 命名空间 `kubeforge` → 自定义资源 → `ServiceHealthCheck` | `kubectl -n kubeforge get shc` |
| 查看某条 CR 完整报错 `message` | 点击 `fault-broken-svc-check` 详情页 | `kubectl -n kubeforge describe shc fault-broken-svc-check` |
| 仅导出 `.status` JSON 给脚本消费 | 复制详情页 YAML 的 `status` 段 | `kubectl -n kubeforge get shc kubeforge-go-health -o jsonpath='{.status}'` |
| 动态修改期望状态码测试 `Degraded` | 点击「编辑」修改 `spec.expectStatus: 201` | `kubectl -n kubeforge patch shc kubeforge-go-health --type=merge -p '{"spec":{"expectStatus":201}}'` |
| 查看 Operator 实时调谐日志 | 工作负载 → `kubeforge-shc-operator` → 日志 | `kubectl -n kubeforge logs -f deploy/kubeforge-shc-operator` |
| 验证控制器权限边界 | RBAC → `shc-operator-role` | `kubectl -n kubeforge describe role shc-operator-role` |
| 重启控制器验证自愈与幂等 | Deployment → 点击「重启」 | `kubectl -n kubeforge rollout restart deploy/kubeforge-shc-operator` |

![【集群实拍标注】Argo CD 纳管 kubeforge-operator 全绿资源树（CRD 与 3 个 SHC 实例）](../docs/images/16j_real_argocd_operator_tree.png)

**实拍核验要点**：
- 实拍 `Argo v3.6.7` 的 `kubeforge-operator` 应用详情树：顶部 **`APP HEALTH: Healthy`** 与 **`SYNC STATUS: Synced`**（开启 Auto sync，左侧筛选计数 `Synced 8` / `OutOfSync 0` / `Healthy 4` / `Degraded 0`）。
- 红框 ① 完整展示受管资源依赖：`shc-operator-sa`、`servicehealthchecks.ops.kub...`（CRD）、`kubeforge-shc-operator`（Deployment → ReplicaSet → Pod）、`shc-operator-role`，以及 3 条在线 `ServiceHealthCheck` CR 实例（**`fault-broken-svc-check`**、**`kubeforge-frontend-health`**、**`kubeforge-go-health`**）。
- 下方 `16j_argocd_crd_shc_tree_webui.png` 为**字段与结构拆解图**，补充拆解 `sync-wave` 分波次排序注解与 CRD `Prune=false` 护栏结构。

![Argo CD 纳管 CRD + Operator Deployment + CR (shc) 依赖拓扑树字段与结构拆解图](../docs/images/16j_argocd_crd_shc_tree_webui.png)

**看图导览与操作要点**：
- 这是一个进阶 GitOps 编排示意：把本册三份清单接入第 08 册 Argo CD 时，可用 `argocd.argoproj.io/sync-wave` 注解固化 `Wave 0: CRD -> Wave 1: RBAC & Operator -> Wave 2: CR (shc)` 顺序。
- 顶部 `Synced` 与 `Healthy` 双绿徽章代表 Git 仓库与集群态完全一致；若有人手工修改了受管 `shc` 的 `.spec`，开启 `selfHeal` 后会被自动拉回。
- 生产务必在 CRD 清单上加 `Prune=false` / `Delete=confirm` 同步选项护栏，防止 Git 分支重构或误删文件时触发全集群 CR 级联清空。

### 7.2 踩坑急救包（遇到报错直接查表）

| 报错现象 | 根因定位 | 一键修复命令 / 解决方案 |
| --- | --- | --- |
| `no matches for kind "ServiceHealthCheck"` | 还没先 `apply` CRD，或 CRD 尚未 `Established` | 先 `kubectl apply -f operator/crd-servicehealthcheck.yaml && kubectl wait --for=condition=Established crd/servicehealthchecks.ops.kubeforge.io` |
| `list shc HTTP 403: ... is forbidden` | Role 规则 `apiGroups` / `resources` 写错，或 Deployment 忘挂 `serviceAccountName: shc-operator-sa` | 检查 `kubectl -n kubeforge get deploy kubeforge-shc-operator -o jsonpath='{.spec.template.spec.serviceAccountName}'` 和 `RoleBinding` |
| `patch status ... HTTP 403` | Role 只给了 `servicehealthchecks`，漏写了 `servicehealthchecks/status` 子资源 | 核对 [`operator/deploy-operator.yaml`](../operator/deploy-operator.yaml) 第 16–18 行两条独立规则 |
| `patch status ... HTTP 404` | CRD 没启用 `subresources.status: {}` 却请求了 `/status` 路径 | 补上 CRD `versions[0].subresources.status: {}` 后重新 `kubectl apply` |
| `HTTP 422: spec.intervalSeconds: Invalid value` | OpenAPI v3 Schema 拦截了 `< 5` 的非法巡检间隔 | 把 CR 中 `intervalSeconds` 改为 `>= 5`（默认 `15`） |
| `kubeforge-shc-operator` 一直 `CrashLoopBackOff`，报 `missing KUBERNETES_SERVICE_HOST` | 有人在容器里误设置了 `automountServiceAccountToken: false` 或在集群外直接跑二进制 | 确保 Deployment 未禁用 SA Token 挂载；本地仅跑 `go test ./...` |
| `fault-broken-svc-check` 一直 `HTTP 0`，但业务服务明明叫 `kubeforge-go` | 故意设计的负向测试 CR（目标域名不存在） | 这是预期表现，用于验证 Operator 准确捕获 DNS 故障并累加 `FAILURES` |
| 双副本 `kubeforge-go` 注入 `ready=false` 后 CR 仍 `Healthy` | `port-forward` 仅命中单 Pod + Readiness 探针已摘流 | 见第 6 章，观察 `EndpointSlice` 或同时对所有副本注入故障 |

---

## 八、环境清理指南（防残留与零成本收尾）

学完本册后，如果你想清理 `ServiceHealthCheck` 测试资源但保留集群继续做第 17 册：

```bash
cd ~/k8s-learn-gcp/operator

# 1. 先删 CR 实例（观察是否有残留 finalizer，本 CRD 无 finalizer 会秒删）
kubectl delete -f sample-shc.yaml --ignore-not-found

# 2. 再删 Operator Deployment + RBAC
kubectl delete -f deploy-operator.yaml --ignore-not-found

# 3. 最后删 CRD 定义（注意：删 CRD 会级联删除集群中所有同类型 CR！）
kubectl delete -f crd-servicehealthcheck.yaml --ignore-not-found

# 4. 确认零残留
kubectl -n kubeforge get deploy kubeforge-shc-operator 2>&1 || true
kubectl get crd servicehealthchecks.ops.kubeforge.io 2>&1 || true
```

> **[注意] 生产血泪警告**：永远**不要**在生产环境随手执行 `kubectl delete crd xxx`！删除 CRD 会触发 API Server 级联删除全集群所有命名空间里该类型的全部 CR 实例（例如误删 `Prometheus` 或 `CephCluster` CRD 可能导致灾难性配置丢失）。

---

## 本章高频面试真题与深挖追问

### Q1. Helm 和 Operator 的本质区别是什么？什么场景该写 Operator？
> **满分答法**：「Helm 是**声明式包安装与模板管理工具**（Day 0 部署与 Day 1 升级），安装完不驻留集群、不感知运行时状态；Operator 是 **CRD + 自定义控制器**，持续驻留执行 Day 2 运维闭环（巡检、故障切换、备份恢复、版本迁移、证书轮换）。简单无状态应用用 Helm 足够；**有状态中间件（Ceph/MySQL/Kafka/RabbitMQ）或自定义领域自愈逻辑**必须上 Operator。」
>
> **面试官连环追问**：CRD 的 `metadata.name` 为什么必须写成 `<plural>.<group>`？如果写错了 API Server 会怎样？
> - **追问要点**：这是 API Server 的全局唯一键约束，保证 `/apis/<group>/<version>/<plural>` 在全集群唯一映射到该 CRD；格式不匹配会直接被 API Server 拒绝创建并返回校验错误。

### Q2. CRD 里的 `subresources.status: {}` 有什么作用？为什么 Role 要拆分两条规则？
> **满分答法**：「开启 `/status` 子资源后：① API Server 将 `spec` 和 `status` 拆成两个独立端点，实现**最小权限读写分离**（业务侧改 `spec`，Operator 仅 `get/list/watch` 主资源 + `get/patch/update` `/status`）；② 回写 `status` 不会递增 `metadata.generation`（本册实测 `Generation: 1` 不变）；③ 降低并发覆盖冲突。」
>
> **面试官连环追问**：如果 Operator 使用 `HTTP PUT` 全量替换而非 `PATCH merge-patch+json`，并发时可能出什么问题？
> - **追问要点**：`PUT` 必须携带最新 `resourceVersion`，一旦用户同时修改注解或标签就会触发 `409 Conflict` 频繁重试，甚至误覆盖他人字段；而针对 `/status` 的 `merge-patch+json` 只局部更新目标字段，冲突率与带宽开销更低。

### Q3. Kubernetes 控制器的 Reconcile Loop 为什么强调「水平触发（Level-Triggered）」？
> **满分答法**：「边缘触发只关心事件发生那一瞬间的动作，一旦控制器重启或网络丢包就会漏事件导致状态永久不一致；**水平触发**每次调谐都直接基于**当前全量期望状态（Spec）与实际状态（Observed）**计算差值并收敛，天然具备幂等性和崩溃自愈韧性（如 Spot 节点抢占重启后下一轮立刻补全）。」
>
> **面试官连环追问**：生产用 Kubebuilder / `controller-runtime` 时，为什么强调 `Reconcile()` 必须幂等？
> - **追问要点**：`SharedInformer` 会周期性 Resync、网络抖动或 `409` 冲突会触发 `WorkQueue` 重复投递同一 Key。如果 `Reconcile()` 不是幂等的（比如每次调谐都新建一张告警单或云盘），很快会制造海量重复脏资源。

### Q4. 把本册纯 Go `listObjects + ticker` 升级为生产级高可用 Operator，你会补哪 4 件事？
> **满分答法**：「① **List-Watch + SharedInformer + RateLimiting WorkQueue**（避免高频全量轮询压垮 API Server）；② **Leader Election（`Lease` 对象）**（支撑 `replicas: 2+` 防双主并发写 `.status`）；③ **按 CR 独立 `RequeueAfter` + 指数退避 + SA Token 热重读**；④ **Finalizer 优雅清理外部资源**与 Prometheus `/metrics` 指标暴露。」
>
> **面试官连环追问**：如果 CR 上挂了 `finalizer`，而 Operator Pod 已经挂了，用户删 CR 会出现什么现象？
> - **追问要点**：CR 会永久卡在 `Terminating` 状态（写入了 `deletionTimestamp`，但因 finalizer 未清空而无法从 etcd 移除）。排查时要先恢复 Operator 正常执行清理逻辑，切忌在生产未核实外部资源前盲目强删 finalizer。

### Q5. 本册实测给 `kubeforge-go` 注入 `ready=false`，为什么 `kubeforge-go-health` 还是 `Healthy 200`？
> **满分答法**：「`kubeforge-go` 是 `2` 副本并配了 `/readyz` Readiness 探针（`5s × 3`）。通过 `port-forward` 注入只修改了单个 Pod 内存中的 `readyFlag`；另一健康副本仍返回 `200`，且故障 Pod 在 ~15s 后被标记 `NotReady` 并从 `EndpointSlice` 自动摘除。Service 层依然保持 `200 Healthy`——这恰恰验证了 K8s 自愈与摘流机制！」
>
> **面试官连环追问**：Operator 在 Pod 里怎么安全连 `kube-apiserver`？能把 `kubeconfig` 打进镜像吗？
> - **追问要点**：**严禁把 `kubeconfig` 打进镜像！** 应绑定最小权限 `ServiceAccount`，自动读取 `KUBERNETES_SERVICE_HOST/PORT` 与 `/var/run/secrets/kubernetes.io/serviceaccount/{token,ca.crt,namespace}` 走 In-Cluster HTTPS 鉴权，并严格校验证书池 `RootCAs`。

### Q6. CRD 升级版本（例如 `v1alpha1` → `v1`）时需要注意什么？怎么平滑迁移？
> **满分答法**：「同一 CRD 可同时暴露多个 `served: true` 版本，但**有且只能有一个 `storage: true` 版本**；若字段结构不兼容，需配置 **Conversion Webhook** 实时在多版本间双向转换请求，等全量存量 CR 重写迁移至 `v1` 并更新 `status.storedVersions` 后，才能安全下线 `v1alpha1`。」
>
> **面试官连环追问**：如果直接把旧版 CRD 从集群里 `kubectl delete crd`，会产生什么灾难性后果？
> - **追问要点**：API Server 会**级联删除全集群所有命名空间中该 CRD 的全部 CR 实例**！生产中如果误删 `CephCluster` 或 `Prometheus` CRD 会导致整套平台配置瞬间归零，必须配合 RBAC 禁删与 Argo CD / Velero 备份保护。

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 场景 | 执行命令 | 费用与进度影响 |
| --- | --- | --- |
| **隔夜休眠（明天继续第 17 册）** | `bash scripts/pause_lab.sh --detach-lb` | 节点池缩 **0** + 停 `k8s-mgr`，保留全部 CRD/CR 与集群状态，算力 **`$0/h`**！ |
| **次日快速续学** | `bash scripts/resume_lab.sh --chapter 17` | 约 **2 分钟**恢复 `standard`（4C/16G）集群。 |
| **跨周销毁（彻底归零）** | `bash scripts/lab_profile.sh down operator` → `bash scripts/down_gke.sh` + `python scripts/cleanup_gcp_api.py` | 清理 Operator/CRD 与 GKE 资源，账单彻底归 **`$0/h`**！ |

---

> **下一站预告**：我们刚刚亲手打造了集群内的“运维管家”。接下来进入企业级平台基础设施双子星——[第 17 册：Harbor 私有仓与 Rancher 多集群治理实战](./17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md)，把镜像安全扫描、Robot 机器人账号和跨云多集群统一治理一次打通！

---

> **导航**：← 上一册：[第 15 册：有状态中间件容器化：Helm 进阶与 RabbitMQ / ZooKeeper / Kafka 高可用集群实战](./15-有状态中间件容器化_Helm进阶与RabbitMQ-ZooKeeper-Kafka高可用集群实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 17 册：企业级镜像仓库与多集群治理——Harbor 私有仓与 Rancher 管理平台实战](./17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md) →
