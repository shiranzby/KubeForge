# 第 15 册：有状态中间件容器化：Helm 进阶与 RabbitMQ / ZooKeeper / Kafka 高可用集群实战

> **导航**：← 上一册：[第 14 册：云原生分布式存储 Rook 架构深度解析与对接 Ceph 全栈持久化实战](./14-云原生分布式存储_Rook架构深度解析与对接Ceph全栈持久化实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 16 册：Kubernetes 扩展机制——Operator 架构原理与自定义控制器实战](./16-Kubernetes扩展机制_Operator架构原理与自定义控制器实战.md) →
>
> **KubeForge 全链路位置**：前置依赖（第 06 册 StatefulSet/探针基础 + 第 08 册 Helm 基础 + 第 14 册 `rook-ceph-block` / `standard-rwo` 存储类） → **本册位于七层架构 `L3`（有状态异步消息中间件与打包工程化进阶）** → 承接第 16 册（自定义 Operator 自动化治理）与第 20 册（ELFK 用 `kafka` 集群承接 Filebeat 高并发日志削峰！）
>
> **本册定位**：基于仓库真实 [`labs/03-middleware/`](../labs/03-middleware/) 全部 4 份清单与真实云端验收证据 [`evidence/23-rabbitmq-kafka-zk.txt`](../evidence/23-rabbitmq-kafka-zk.txt) 编写的 **Helm 进阶 + RabbitMQ 3 节点 HA + ZooKeeper & Kafka 3-Broker + KRaft 对照** 全栈实操手册。
> **预计学习时长**：120 分钟 · **本册包含**：**21 张高清实测与架构图**（含 RabbitMQ UI/Quorum/Exchanges 导览、Kafka Topics/Lag 面板、双 Worker 与 Headless DNS 拓扑、探针超 1s 与 `KAFKA_PORT` 排查 SOP、四维选型与内存对照矩阵）+ 3 幅架构流程图 + Helm 进阶与回滚实战 + **两个血泪级真实生产真坑复盘**（`rabbitmq-diagnostics` exec 超时 & `KAFKA_PORT` 环境变量冲突！）+ 4 份 YAML 逐行精讲 + 6 道高频面试真题与追问。
> **学完你能独立做到**：熟练使用 `helm template` / `upgrade --install` / `history` / `rollback`；讲清 **StatefulSet + Headless Service + 稳定 DNS** 为什么是有状态集群的命根子；亲手拉起 3 节点 **RabbitMQ 3.13.7** 集群与 **Kafka 3-Broker**（含 `kubeforge-logs` 3 分区 2 副本收发验真）；独立排查探针重启风暴、StatefulSet `OrderedReady` 卡住与 K8s `Service` 环境变量注入冲突！
>
> ### 本章最低配置与断档恢复卡
>
> | 项目 | 本章推荐 | 说明 |
> | --- | --- | --- |
> | **最低集群档位** | **`standard`（`2×e2-standard-2 Spot`，4C/16G，`UBUNTU_CONTAINERD`）** | RabbitMQ 3 节点 + ZooKeeper + Kafka 3-Broker 真实工作集约 **`~2.5 GiB`**，运行在 `standard`（约 `$0.04/h`）上非常充裕（*注：早期历史 `15a` 截图采自 `fullstack` `2 × n2-standard-4` 8C/32G 环境，日常学习无需 8C/32G*）。 |
> | **断档一键恢复** | `bash scripts/resume_lab.sh --chapter 15` | 自动启动 `k8s-mgr` 并唤醒/创建 `standard` 集群。 |
> | **一键拉起中间件** | `bash scripts/lab_profile.sh up middleware` | 若前面实验仍常驻且内存吃紧，先 `lab_profile.sh down storage` 腾空间。 |

### 本册资产、镜像与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **中间件 YAML 清单** | [`labs/03-middleware/rabbitmq-statefulset.yaml`](../labs/03-middleware/rabbitmq-statefulset.yaml) · [`labs/03-middleware/zookeeper-kafka-statefulset.yaml`](../labs/03-middleware/zookeeper-kafka-statefulset.yaml) · [`labs/03-middleware/kafka-kraft-single.yaml`](../labs/03-middleware/kafka-kraft-single.yaml) · [`labs/03-middleware/kafka-ui.yaml`](../labs/03-middleware/kafka-ui.yaml) · [`labs/03-middleware/rabbitmq-cluster-helm-values.yaml`](../labs/03-middleware/rabbitmq-cluster-helm-values.yaml) | RMQ 3 节点 + ZK/Kafka 3-Broker + KRaft 对照 + Kafka UI (`v0.7.2`) + Bitnami Values | 仓库清单 |
| **应用 Helm Chart** | [`deploy/helm/kube-forge/`](../deploy/helm/kube-forge/) · [`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml) | Release 名 `kubeforge-go`，副本键名 **`replicaCount`** | 仓库清单 |
| **隧道与启停脚本** | [`scripts/lab_profile.sh`](../scripts/lab_profile.sh) · [`scripts/tunnel_helper.ps1`](../scripts/tunnel_helper.ps1) · [`scripts/start_port_forwards.sh`](../scripts/start_port_forwards.sh) | `-WithOptionalPorts` 含 `:15672` RabbitMQ UI 与 `:18082` Kafka UI | 仓库脚本 |
| **实测证据文件** | [`evidence/23-rabbitmq-kafka-zk.txt`](../evidence/23-rabbitmq-kafka-zk.txt) | 7 Pod、`cluster_status`、3 分区 2 副本 ISR 验收 | 仓库证据 |
| **RabbitMQ 镜像** | `rabbitmq:3.13-management-alpine`（实测 `3.13.7` / Erlang `26.2.5.16`） | 含 `management` 与 `prometheus` 插件 | [Docker Hub: rabbitmq](https://hub.docker.com/_/rabbitmq) |
| **Confluent ZK/Kafka** | `confluentinc/cp-zookeeper:7.7.1` · `confluentinc/cp-kafka:7.7.1` | 经典 ZK 模式（需 `unset KAFKA_PORT`） | [cp-zookeeper](https://hub.docker.com/r/confluentinc/cp-zookeeper) · [cp-kafka](https://hub.docker.com/r/confluentinc/cp-kafka) |
| **Apache Kafka KRaft** | `apache/kafka:3.8.1` | 去 ZooKeeper 单节点对照清单 | [Docker Hub: apache/kafka](https://hub.docker.com/r/apache/kafka) |
| **HTTP 探活与 UI 镜像** | `curlimages/curl:8.10.1` · `provectuslabs/kafka-ui:v0.7.2` | 集群内调用 `:15672/api/overview` 与可选 Kafka Web UI | [curlimages/curl](https://hub.docker.com/r/curlimages/curl) · [provectuslabs/kafka-ui](https://hub.docker.com/r/provectuslabs/kafka-ui) |

---

## 一、零基础大白话导读：为什么无状态用 Deployment，消息中间件必须用 StatefulSet？

### 1.1 生活类比：连锁奶茶店 vs 挂号诊室 + 三种角色的区分

- **Deployment（无状态服务）**：像商场里的 3 台共享充电宝柜——哪台坏了直接换台新的，名字随机叫 `kubeforge-go-7b9d4-xk2p9` 无所谓，顾客根本不在乎连的是哪一台。
- **StatefulSet（有状态中间件）**：像医院的 **“专家 0 号室、1 号室、2 号室”**——每位专家都带着自己的病历柜（独立 PVC 持久化卷），彼此要互相认名字开会仲裁（固定主机名 `rabbitmq-0` / `rabbitmq-1` / `rabbitmq-2`）。如果重启后名字变成随机串，**Erlang 集群和 Kafka Broker 直接就不认识彼此了！**

再把本册的 **4 个主角**用大白话一次分清：

| 组件 | 生活类比 | 擅长什么场景？ | 典型短板 |
| --- | --- | --- | --- |
| **Helm 3（进阶）** | **中央厨房标准配方包** | 把 10+ 份 YAML 模板化、多环境切换 `values.yaml`、带版本号一键回滚 | 不持续盯着集群防手工漂移（漂移自愈靠 Argo CD！） |
| **RabbitMQ（3 节点 HA）** | **带精细分拣台的快递驿站** | 复杂消息路由（Exchange/Queue）、ACK 签收、死信/延迟队列（订单、支付状态机） | 不擅长千万级每秒的日志流与长期历史回放 |
| **Kafka（3-Broker）** | **银行只追加滚动流水账本** | 磁盘顺序写百万级吞吐、多消费组独立 Offset 回放、**第 20 册 ELFK 日志削峰！** | 路由规则不如 RabbitMQ 灵活；老版需伴随 ZooKeeper |
| **ZooKeeper vs KRaft** | **外聘物业经理 vs 店内自治委员会** | ZK 帮老版 Kafka 管 Broker 注册、选 Controller 与元数据；**KRaft（Kafka 3.8+）** 把元数据内置进 Broker 自己用 Raft 投票，**彻底甩掉 ZK！** | ZK 多维护一套 JVM 集群，运维和扩缩容成本高 |

### 1.2 集群整体组网拓扑图（Headless DNS 是灵魂！）

```mermaid
flowchart TB
    classDef svc fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef rmq fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef zk fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef kf fill:#24193f,stroke:#8b5cf6,stroke-width:2px,color:#f3e8ff

    subgraph NS["命名空间：middleware"]
        direction TB
        RMQ_SVC["Service: rabbitmq (ClusterIP 10.30.4.243)<br/>5672 / 15672 / 15692"]:::svc
        RMQ_HL["Headless Service: rabbitmq-headless (None)<br/>publishNotReadyAddresses: true"]:::svc
        R0["rabbitmq-0<br/>10.20.1.22 (s4hn)"]:::rmq
        R1["rabbitmq-1<br/>10.20.0.22 (hppv)"]:::rmq
        R2["rabbitmq-2<br/>10.20.1.23 (s4hn)"]:::rmq

        ZK_SVC["Service: zookeeper (10.30.4.88:2181)<br/>+ zookeeper-headless"]:::svc
        ZK0["zookeeper-0<br/>10.20.0.21 (hppv)"]:::zk

        KF_SVC["Service: kafka (10.30.8.5:9092)<br/>+ kafka-headless (None)"]:::svc
        K0["kafka-0 (Broker 0)<br/>10.20.1.21 (s4hn)"]:::kf
        K1["kafka-1 (Broker 1)<br/>10.20.0.23 (hppv)"]:::kf
        K2["kafka-2 (Broker 2)<br/>10.20.1.24 (s4hn)"]:::kf
    end

    RMQ_SVC --> R0 & R1 & R2
    RMQ_HL -. "DNS 解析 + K8s Peer Discovery" .- R0 & R1 & R2
    R0 <-->|"Erlang Cookie + :25672"| R1 <-->|"Erlang Cookie + :25672"| R2

    KF_SVC --> K0 & K1 & K2
    KF_HL -. "Advertised Listeners 稳定域名" .- K0 & K1 & K2
    K0 & K1 & K2 -->|"zk:2181 元数据注册"| ZK_SVC --> ZK0
```

> **记住一个经典黄金公式**：凡是在 K8s 里搭有状态集群，**通常都是成对建两个 Service**：
> 1. **普通 `ClusterIP` Service**（如 `rabbitmq` / `kafka`）→ 给外部**业务客户端**当统一负载均衡入口；
> 2. **`Headless` Service（`clusterIP: None`）**（如 `rabbitmq-headless` / `kafka-headless`）→ 不分配虚 IP，CoreDNS 直接为每个 Pod 生成一条永不变的专属域名 **`<pod>.<headless-svc>.<ns>.svc.cluster.local`**，专供节点之间互相组网与客户端直连分区 Leader！

![StatefulSet + Headless Service + 独立 PVC 组网解剖](../docs/images/15b_statefulset_headless_pvc_anatomy.png)

> **红框 ①②③ 导读**：① **ClusterIP 入口**：给业务方提供统一负载均衡接入点；② **Headless `clusterIP: None`**：必须开启 `publishNotReadyAddresses: true`，冷启动未 Ready 时就先发布 DNS 记录防死锁；③ **固定序号 + 专属 PVC**：`0/1/2` 主机名永不变，生产用 `volumeClaimTemplates` 为每个节点绑定独立 RWO 块盘（默认删 StatefulSet 不删 PVC）。

![StatefulSet 有序 Pod + Headless DNS 稳定身份与 PVC 独立绑定链路](../docs/images/15p_statefulset_headless_dns_flow.png)

**看图导览与操作要点**：
- **双 Service 各司其职**：外部客户端首跳连 `ClusterIP`（`rabbitmq 10.30.4.243` / `kafka 10.30.8.5`）拉元数据，节点互联与分区直连走 `clusterIP: None` 的 Headless 服务。
- **冷启动别漏关键开关**：Headless Service 必须显式配置 `publishNotReadyAddresses: true`，让 Pod 未 `Ready` 时 CoreDNS 就先发布 `<pod>.<headless-svc>.<ns>.svc.cluster.local` 记录避免死锁。
- **身份与存储 1:1 绑定**：StatefulSet 为 `0/1/2` 分配独立 PVC（`data-rabbitmq-0/1/2`），缩容或删除 StatefulSet 时默认保留原盘，重建后自动挂回原节点。

---

## 二、Helm 进阶实战：模板渲染、Values 覆盖、Release 升级与秒级回滚

在真正拉起 RabbitMQ 和 Kafka 之前，先补齐企业面试高频的 **Helm 进阶四件套**（以本项目已落地的 [`deploy/helm/kube-forge/`](../deploy/helm/kube-forge/) 与 [`labs/03-middleware/rabbitmq-cluster-helm-values.yaml`](../labs/03-middleware/rabbitmq-cluster-helm-values.yaml) 为载体）。

### 2.1 Chart / Values / Release 三概念速记

| 概念 | 大白话类比 | 仓库真实位置 |
| --- | --- | --- |
| **Chart** | **一份通用菜谱模板**（包含 `Chart.yaml`、`values.yaml` 与 `templates/*.yaml`） | `deploy/helm/kube-forge/`（`app.yaml`、`frontend.yaml`、`redis.yaml`、`serviceaccount-rbac.yaml`） |
| **Values** | **按门店定制的口味单**（开发/测试/生产各一份 YAML，不改模板代码就能换副本数、镜像 Tag、资源大小） | `labs/03-middleware/rabbitmq-cluster-helm-values.yaml` |
| **Release** | **真正炒好端上桌的一盘菜**（每次 `helm upgrade --install` 生成一个 revision `1, 2, 3...`，存成 Secret 供随时回滚） | `helm list -A` |

### 2.2 生产必会 Helm 进阶命令（先干跑渲染，绝不盲敲 `install`！）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 本地语法体检（抓缩进错、缺字段，零集群副作用）
helm lint ~/k8s-learn-gcp/deploy/helm/kube-forge

# 2. ★ 上生产前必做：把模板+values 渲染成最终 YAML 肉眼审查（--dry-run --debug 可进一步校验 API Server schema）
#    注意：deploy/helm/kube-forge/values.yaml 中的副本键名为 replicaCount，Release 名为 kubeforge-go！
helm template kubeforge-go ~/k8s-learn-gcp/deploy/helm/kube-forge \
  -n kubeforge \
  --set replicaCount=3 \
  | less

# 3. 幂等部署/升级（若出现异常超时，--atomic 会自动回滚到上一个健康版本！）
helm upgrade --install kubeforge-go ~/k8s-learn-gcp/deploy/helm/kube-forge \
  -n kubeforge --create-namespace \
  -f ~/k8s-learn-gcp/deploy/helm/kube-forge/values.yaml \
  --set replicaCount=3 \
  --atomic --timeout 3m

# 4. 查看 Release 历史版本与具体 diff（生产复盘神技）
helm history kubeforge-go -n kubeforge
# 5. 一秒回滚到指定修订号（如 revision 1）
helm rollback kubeforge-go 1 -n kubeforge
```

### 2.3 逐行解读 [`labs/03-middleware/rabbitmq-cluster-helm-values.yaml`](../labs/03-middleware/rabbitmq-cluster-helm-values.yaml)（官方 Bitnami Chart 备选方案）

**执行环境**：`[清单阅读 / Git 仓库参考，通过 helm -f 传入]`

```yaml
# Bitnami RabbitMQ Helm Chart values (与手写 StatefulSet 二选一!)
replicaCount: 3                        # ① 3 节点 HA 集群（奇数节点防 Quorum 队列脑裂）
auth:
  username: kubeforge                  # ② 管理员用户名
  password: "change-me-in-prod"        # ③ ★ 实验占位符！生产严禁明文入 Git，用 existingSecret 或 External Secrets 注入！
  erlangCookie: "kubeforge-lab-erlang-cookie" # ④ 3 节点必须完全一致的集群握手暗号（生产用 openssl rand -base64 32）
clustering:
  enabled: true                        # ⑤ 开启自动 K8s Peer Discovery 组网
  forceBoot: false                     #    生产慎开 forceBoot，避免数据分歧节点强行单飞
metrics:
  enabled: true                        # ⑥ 开启 :15692 Prometheus 指标抓取端口
  serviceMonitor:
    enabled: false                     #    若已装 kube-prometheus-stack（第 09 册），改 true 自动被采集！
persistence:
  enabled: true                        # ⑦ ★ 生产必开持久化！（Bitnami Chart 自动生成 volumeClaimTemplates）
  size: 2Gi
  storageClass: standard-rwo           #    第 14 册跑通后也可直接切为 rook-ceph-block！
resources:
  requests: { cpu: 100m, memory: 256Mi }
  limits:   { cpu: 500m, memory: 512Mi }
```

> **新手怎么选：手写 StatefulSet vs Bitnami Helm Chart？**
> - **学习原理 + 避坑排查**：强烈推荐亲手 `apply` 下面第三、四章的 **`rabbitmq-statefulset.yaml` 和 `zookeeper-kafka-statefulset.yaml`**——没有黑盒模板包裹，每一行 `RBAC`、`ConfigMap`、`Headless Service`、`env`、`probe` 全透明！
> - **企业生产提效**：多数团队直接套成熟社区 Helm Chart（如 Bitnami RabbitMQ / Strimzi Kafka Operator）配独立 `values-prod.yaml` 管理，并纳入 Argo CD GitOps！

### 2.4 Helm 模板高频语法速查（读懂仓库里每一份 `templates/*.yaml`）

在 `deploy/helm/kube-forge/templates/` 里，最常见的 5 种 Go Template 语法如下，背熟以后能看懂 90% 的社区 Helm Chart：

| 模板写法 | 作用与含义 | 常见踩坑 |
| --- | --- | --- |
| `{{ .Values.replicaCount }}` | 从 `values.yaml` 或 `--set` 读取值 | 嵌套键拼错时默认渲染为空，建议配合 `default 2` 或 `required` |
| `{{- if .Values.ingress.enabled }}...{{- end }}` | 条件开关（`{{-` 左减号会吞掉前面的空行/缩进） | 漏写 `-` 会导致渲染出多余空行甚至 YAML 缩进错误 |
| `{{ toYaml .Values.resources \| nindent 10 }}` | 把对象原样转成 YAML 并整体缩进 10 空格 | 缩进格数差 2 格直接报 `did not find expected key` |
| `--set` vs `-f values-prod.yaml` | 优先级：**`--set` > 右侧 `-f` > 左侧 `-f` > Chart 默认 `values.yaml`** | 含点号或逗号的值（如注解 `a.b/c`）用 `--set` 必须反斜杠转义，推荐全写 `-f` 文件 |
| `helm get values <rel> -n <ns> --all` | 反查线上集群当前 Release 真正生效的全部最终参数 | 故障复盘时最先敲这条，确认是不是某次误传 `--set` 覆盖了配置！ |

```mermaid
flowchart LR
    subgraph SRC["Helm 模板源码 (templates/app.yaml)"]
        T1["containers[0].resources: (缩进 10 格)<br/>{{- toYaml .Values.resources | nindent 12 }}<br/>或 {{- include 'app.labels' . | nindent 8 }}"]
    end
    subgraph VAL["values.yaml 输入"]
        V1["requests:<br/>  cpu: 25m<br/>  memory: 32Mi"]
    end
    subgraph OUT["渲染后 YAML (缩进精确对齐)"]
        O1["          resources:<br/>            requests:<br/>              cpu: 25m<br/>              memory: 32Mi"]
    end
    T1 --> O1
    V1 --> O1
```

### 2.5 StatefulSet 更新策略全对照（看懂为什么 `rabbitmq-0` 死活不滚动！）

| 配置字段 | 可选值 | 行为差异 | 生产选型建议 |
| --- | --- | --- | --- |
| `podManagementPolicy` | **`OrderedReady`**（默认） | 严格 `0 → 1 → 2` 启停；**前序 Pod 不 `Ready` 时卡死等待！** | 适合依赖首节点初始化的传统集群；更新卡死需手动删故障 Pod |
| `podManagementPolicy` | **`Parallel`** | 并发同时拉起/销毁所有副本 | 适合已具备自治发现能力的 RabbitMQ/Consul，扩缩容快 3 倍 |
| `updateStrategy.type` | **`RollingUpdate`**（默认） | 按 **倒序 `2 → 1 → 0`** 逐台滚动重建（支持 `partition` 灰度先只更新 `pod-2`！） | 绝大多数场景首选（配合 `partition: 2` 可先拿最后 1 台金丝雀试水） |
| `updateStrategy.type` | **`OnDelete`** | 改完模板**绝不自动重启**，必须人工逐台 `delete pod` | 金融级重型数据库，防止半夜误发版导致主备同时切换 |

---

## 三、RabbitMQ 3 节点 HA 集群实战（含真实探针 & `OrderedReady` 大坑！）

### 3.1 逐行精讲 [`labs/03-middleware/rabbitmq-statefulset.yaml`](../labs/03-middleware/rabbitmq-statefulset.yaml)

由于全文共 199 行，我们按 5 个核心积木块逐行拆解：

**积木 ①：最小权限 RBAC（让 RabbitMQ 自己去问 API Server “我的兄弟节点是谁？”）**

**执行环境**：`[清单阅读 / Git 仓库参考，由第 4.3 节 kubectl apply 执行]`

```yaml
apiVersion: v1
kind: Namespace
metadata: { name: middleware }
---
apiVersion: v1
kind: ServiceAccount
metadata: { name: rabbitmq, namespace: middleware }
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: { name: rabbitmq-peer-discovery, namespace: middleware }
rules:
  - apiGroups: [""]
    resources: ["endpoints", "events"]        # ★ 只需读 endpoints 找同伴 + 写 events 报集群事件，零多余权限！
    verbs: ["get", "list", "watch", "create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: { name: rabbitmq-peer-discovery-rb, namespace: middleware }
subjects: [{ kind: ServiceAccount, name: rabbitmq, namespace: middleware }]
roleRef: { kind: Role, name: rabbitmq-peer-discovery, apiGroup: rbac.authorization.k8s.io }
```

**积木 ②：Erlang Cookie 暗号 + 集群配置 `ConfigMap`**

**执行环境**：`[清单阅读 / Git 仓库参考]`

```yaml
apiVersion: v1
kind: Secret
metadata: { name: rabbitmq-erlang-cookie, namespace: middleware }
type: Opaque
stringData:
  # ★ 仅为实验占位值！生产务必用随机强密码 + External Secrets / Vault，绝不提交明文进仓库！
  erlang-cookie: "kubeforge-lab-cookie-2026"  # 三节点共享 Erlang 分布式通信暗号，不一致直接拒绝组网！
  admin-user: "admin"
  admin-pass: "kubeforge-mq"
---
apiVersion: v1
kind: ConfigMap
metadata: { name: rabbitmq-config, namespace: middleware }
data:
  enabled_plugins: |
    [rabbitmq_management,rabbitmq_peer_discovery_k8s,rabbitmq_prometheus].
  rabbitmq.conf: |
    cluster_formation.peer_discovery_backend = rabbit_peer_discovery_k8s
    cluster_formation.k8s.host = kubernetes.default.svc.cluster.local
    cluster_formation.k8s.address_type = hostname
    cluster_formation.k8s.service_name = rabbitmq-headless
    cluster_formation.k8s.hostname_suffix = .rabbitmq-headless.middleware.svc.cluster.local
    cluster_formation.node_cleanup.only_log_warning = true
    cluster_partition_handling = autoheal     # 发生脑裂/网络分区时自动选多数派自愈（生产可权衡 pause_minority）
    queue_master_locator = min-masters        # 新队列自动打散到当前队列最少的节点，防单节点倾斜
    vm_memory_high_watermark.relative = 0.6   # 内存水位线阈值（达 60% 触发流控背压，见下文截图实测发现！）
    loopback_users.guest = false
```

**积木 ③：双 Service 设计（特别注意 `publishNotReadyAddresses: true`！）**

**执行环境**：`[清单阅读 / Git 仓库参考]`

```yaml
apiVersion: v1
kind: Service
metadata: { name: rabbitmq-headless, namespace: middleware }
spec:
  clusterIP: None                             # ★ 无头服务，返回每个 Pod 的 A 记录域名
  publishNotReadyAddresses: true              # ★ 救命开关！Pod 还没 Ready 前就必须先注册 DNS，否则首节点等自己、次节点找不到大哥死锁！
  selector: { app: rabbitmq }
  ports:
    - { name: amqp, port: 5672 }              # AMQP 业务端口
    - { name: epmd, port: 4369 }              # Erlang 端口映射守护进程
    - { name: dist, port: 25672 }             # 节点间集群复制与 CLI 通信端口
---
apiVersion: v1
kind: Service
metadata: { name: rabbitmq, namespace: middleware }
spec:
  selector: { app: rabbitmq }
  ports:
    - { name: amqp,       port: 5672,  targetPort: 5672 }
    - { name: management, port: 15672, targetPort: 15672 }  # Web UI 管理端口
    - { name: metrics,    port: 15692, targetPort: 15692 }  # Prometheus 指标端口
```

**积木 ④：StatefulSet 核心节点身份与“修复后的”探针**

**执行环境**：`[清单阅读 / Git 仓库参考]`

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: rabbitmq, namespace: middleware }
spec:
  serviceName: rabbitmq-headless
  replicas: 3
  podManagementPolicy: OrderedReady           # 按 0 -> 1 -> 2 顺序严格启动（注意下面的真坑！）
  ...
  env:
    - { name: MY_POD_NAME,      valueFrom: { fieldRef: { fieldPath: metadata.name } } }
    - { name: MY_POD_NAMESPACE, valueFrom: { fieldRef: { fieldPath: metadata.namespace } } }
    - { name: RABBITMQ_USE_LONGNAME, value: "true" }
    # ★ 生成唯一长节点名：rabbit@rabbitmq-0.rabbitmq-headless.middleware.svc.cluster.local
    - { name: RABBITMQ_NODENAME, value: "rabbit@$(MY_POD_NAME).rabbitmq-headless.$(MY_POD_NAMESPACE).svc.cluster.local" }
    - { name: RABBITMQ_ERLANG_COOKIE, valueFrom: { secretKeyRef: { name: rabbitmq-erlang-cookie, key: erlang-cookie } } }
    - { name: RABBITMQ_DEFAULT_USER,  valueFrom: { secretKeyRef: { name: rabbitmq-erlang-cookie, key: admin-user } } }
    - { name: RABBITMQ_DEFAULT_PASS,  valueFrom: { secretKeyRef: { name: rabbitmq-erlang-cookie, key: admin-pass } } }
    - { name: K8S_SERVICE_NAME, value: rabbitmq-headless }
  readinessProbe:
    tcpSocket: { port: amqp }                 # ★ 修复后：毫秒级 TCP 探测 5672，不再拉起沉重 Erlang CLI！
    initialDelaySeconds: 20
    periodSeconds: 10
    timeoutSeconds: 3
  livenessProbe:
    tcpSocket: { port: amqp }
    initialDelaySeconds: 45
    periodSeconds: 20
    timeoutSeconds: 3
  resources:
    requests: { cpu: 100m, memory: 256Mi }
    limits:   { cpu: 500m, memory: 512Mi }
  volumeMounts:
    - { name: config, mountPath: /etc/rabbitmq/rabbitmq.conf,   subPath: rabbitmq.conf }
    - { name: config, mountPath: /etc/rabbitmq/enabled_plugins, subPath: enabled_plugins }
    - { name: data,   mountPath: /var/lib/rabbitmq }
  volumes:
    - { name: config, configMap: { name: rabbitmq-config } }
    - { name: data,   emptyDir: {} }          # ★ 实验轻量化用 emptyDir；生产务必换成下方注释里的 volumeClaimTemplates！
```

### 3.2 [重点] 生产级真实踩坑 #1：`rabbitmq-diagnostics` exec 探针超 1s 引发无限重启 + `OrderedReady` 更新卡死！

这是本次上云真实踩出的**教科书级 SRE 事故**，强烈建议面试时当成“我修过最典型的有状态重启风暴”讲出来：

1. **故障现象**：初版模板用官方常见写法 `exec: ["rabbitmq-diagnostics", "-q", "ping"]` 做 `readinessProbe`/`livenessProbe`，结果 **`rabbitmq-0` 启动起来刚过 45 秒就被 K8s 杀掉重启，陷入无限 `CrashLoopBackOff`**！
2. **根因剖析**：`rabbitmq-diagnostics` 每次执行都要临时冷启动一个 **Erlang VM 虚拟机进程**去连本地节点，在 `cpu: 500m` 的容器限额下耗时常常在 **1.2~3 秒**！而 Kubernetes 探针的 **`timeoutSeconds` 默认值只有 `1` 秒**——每次探针刚启动一半就超时判定失败，连挂 3 次 `livenessProbe` 直接发 `SIGKILL`，雪上加霜的是冷启动刚重来又撞超时，形成死循环！
3. **连锁二级大坑（`OrderedReady` 更新卡死）**：当我们把 YAML 改成轻量 `tcpSocket: { port: 5672 }` (`timeoutSeconds: 3`) 并 `kubectl apply` 后，神奇的事发生了——**`rabbitmq-0` 竟然还是旧的 `exec` 探针，压根没有重建！**
   为什么？因为在 **`podManagementPolicy: OrderedReady`** 策略下，StatefulSet 的滚动更新控制器会遵循严格的保护逻辑：**如果旧的 `ordinal-0` 还没变成 `Ready`，控制器认为集群状态异常、不敢贸然继续，干脆卡住等待人工介入！**
4. **彻底解法（两步连招）**：
   - 把探针改成 **`tcpSocket: { port: amqp }`**（且显式设置 **`timeoutSeconds: 3`**）；如果业务必须做应用层协议校验，也应给 `exec` 设置 `timeoutSeconds: 10` 以上，**且只放 `startupProbe`/`readinessProbe`，别放激进的 `livenessProbe`**；
   - 更新 StatefulSet 模板后，**手动删除卡死的 `rabbitmq-0`**：
     ```bash
     # [管理机 k8s-mgr 终端] 强制触发 StatefulSet 用新模板重建 ordinal-0！
     kubectl -n middleware delete pod rabbitmq-0
     kubectl -n middleware get pods -l app=rabbitmq -w
     ```
   - 随后 `rabbitmq-0` 秒变 `1/1 Running`，紧接着 `rabbitmq-1`、`rabbitmq-2` 顺利按序加入！

![RabbitMQ exec 探针超 1s 无限重启与 OrderedReady 修复解剖](../docs/images/15c_rabbitmq_probe_timeout_pitfall_annotated.png)

> **红框 ①②③ 导读**：① **错误初版（红框）**：`rabbitmq-diagnostics` 冷起 Erlang VM 耗时 `1.2–3s`，撞上 K8s 默认 `1s` 超时引发 `CrashLoopBackOff`；② **修复配置（绿框）**：改用毫秒级 `tcpSocket: { port: amqp }` + `timeoutSeconds: 3`；③ **水位线与解锁（琥珀/蓝框）**：改用 `absolute = 350MiB` 防止误读宿主机内存 OOM，并用 `delete pod rabbitmq-0` 打破 `OrderedReady` 僵局。

![RabbitMQ 冷启超 1s 探针重启风暴 + OrderedReady 锁死与修复流](../docs/images/15m_rmq_1s_probe_storm_fix_flow.png)

**看图导览与操作要点**：
- **先认清重启死循环**：`rabbitmq-diagnostics -q ping` 每次冷起 Erlang VM 耗时 `1.2-3.0s`，撞上未显式设置的默认 `timeoutSeconds: 1` 连续失败即触发 `SIGKILL`。
- **理解为什么改完不生效**：在 `OrderedReady` 策略下，控制器见到 `rabbitmq-0` 未 `Ready` 会拒绝推进滚动更新，导致 Pod 仍停留旧 `exec` 探针模板。
- **两步连招彻底解锁**：先把探针改为 `tcpSocket: { port: amqp }`（`:5672`、`timeoutSeconds: 3`），再执行 `kubectl -n middleware delete pod rabbitmq-0` 强制重建，`0 -> 1 -> 2` 顺序秒变全绿。

### 3.3 RabbitMQ 管理界面真实截图红框导读（`15a`）

开启本地隧道查看 Web UI：

**执行环境**：`[管理机 k8s-mgr 终端 A（后台运行不阻塞当前窗口）]`

```bash
kubectl -n middleware port-forward svc/rabbitmq 15672:15672 --address=127.0.0.1 >/tmp/pf-rmq.log 2>&1 &
# 本机运行 tunnel_helper.ps1 -WithOptionalPorts（或 ssh -L 15672:127.0.0.1:15672）后访问 http://127.0.0.1:15672
# 查看日志/停止：cat /tmp/pf-rmq.log | pkill -f 'svc/rabbitmq 15672'
```

![RabbitMQ 3节点HA集群UI](../docs/images/15a_rabbitmq_cluster_ui_annotated.png)

**红框图解导读（按图中 ①→②→③ 顺序看）**：

- **红框 ①（左侧 `Nodes` 列表）**：3 个节点 **`rabbit@rabbitmq-0/1/2.rabbitmq-headless.middleware.svc.cluster.local`** 全部在线，证明 **Headless DNS + Erlang Cookie + `rabbit_peer_discovery_k8s`** 自动组网 100% 成功（`RabbitMQ 3.13.7` / `Erlang 26.2.5.16`）。
- **红框 ②（中部健康指标矩阵）**：3 节点全部**全绿运行**——文件句柄（`52 / 46 / 46` vs `1,048,576` 可用）、Socket 句柄（`0` vs `943,629` 可用）、Erlang 进程（`456 / 450 / 450` vs `1,048,576` 可用）、内存（`156 / 154 / 154 MiB`）、磁盘（`36 / 35 / 36 GiB` 可用，远高于 `48 MiB` 低水位告警线），每节点识别 `4 Cores`。
- **红框 ③（顶部导航页签）**：常用 6 大页签依次为 **`Overview`（总览）→ `Connections`（客户端连接）→ `Channels`（信道）→ `Exchanges`（交换机，默认 7 个内置交换机）→ `Queues and Streams`（队列与流）→ `Admin`（用户、权限与策略配置）**。

> **火眼金睛彩蛋（生产大加分！）**：仔细看红框 ② 里 `Memory` 那一列下方小字：**`19 GiB high watermark`**！为什么容器 `limits.memory` 设了 `512Mi`，它却以为自己有 `19 GiB` 内存可用？因为 `vm_memory_high_watermark.relative = 0.6` 读取了宿主机物理内存估算（*历史 `15a` 截图采自早期 `fullstack` `2 × n2-standard-4` 32 GiB/节点，`32 × 0.6 ≈ 19 GiB`；即便在当前推荐 `standard` `2×e2-standard-2` 8 GiB/节点下，0.6 仍会误算为 `~4.8 GiB`，依然远超 `512Mi`！*）**一旦大量消息堆积，容器会在触达高水位线之前就被 K8s `512Mi` cgroup 无情 `OOMKilled (Exit 137)`！** 生产环境务必显式改用 **`vm_memory_high_watermark.absolute = 350MiB`**（或启用 Erlang cgroup v2 感知，约留 `limits` 的 60%–70%）！

![【云端实拍标注】RabbitMQ 3.13.7 三节点 HA 集群全绿总览 (:15672)](../docs/images/15g_real_rmq_3nodes.png)

**实拍核验要点**：
- 实拍确认运行版本为 **`RabbitMQ 3.13.7` / `Erlang 26.2.5.16`**，全局计数 `Exchanges: 8`、`Queues: 1`；红框 ① 显示 `rabbit@rabbitmq-0/1/2` 三节点全绿在线（均通过 Headless DNS 自动发现）。
- 实测各节点内存 `150–156 MiB`（下方提示 **`9.4 GiB high watermark`**，正好印证上文相对水位线坑！）、可用磁盘 `20–22 GiB`（低水位 `48 MiB`）、FD `45 / 1,048,576`、`4 Cores`。
- 下方 `15g_rabbitmq_overview_3nodes_webui.png` 为**字段与结构拆解图**，配合实拍逐列解释水位线与运维控制按钮。

![RabbitMQ 管理 UI (:15672) Overview 总览页 3 节点全绿与水位线字段与结构拆解图](../docs/images/15g_rabbitmq_overview_3nodes_webui.png)

**看图导览与操作要点**：
- **先核对隧道与 3/3 在线**：通过 `port-forward` + `SSH -L 15672` 访问 `http://127.0.0.1:15672/#/`，看到 `rabbitmq-0/1/2` 三台 Disk Nodes 全绿且 `Alarms`/`Partitions` 为 `(none)` 即组网成功。
- **读懂 FD / 磁盘健康基线**：实测每节点 FD 仅 `46-52`（上限 `1,048,576`）、可用磁盘 `35-36 GiB`（告警线 `48 MiB`），任意指标飘红时先暂停写入再排障。
- **牢记内存水位修正动作**：`relative = 0.6` 会误按宿主机内存算高水位，生产务必改为 `vm_memory_high_watermark.absolute = 350MiB`，让流控背压先于容器 `512Mi` OOM 触发。

![【云端实拍标注】RabbitMQ Exchanges 清单与持久化 kubeforge.events topic 交换机](../docs/images/15i_real_rmq_exchanges.png)

**实拍核验要点**：
- 切换顶部 **`Exchanges`** 页签，列表显示 `All exchanges (8)`：除 7 个内置默认交换机外，红框 ① 突出显示自定义持久化交换机 **`kubeforge.events`**（类型 **`topic`**，标记 **`D`** 即 Durable）。
- 点击交换机名称即可进入详情页核对 `Bindings` 路由绑定列表并测试发布消息，确保不存在无匹配规则的静默丢弃。
- 下方 `15i_rabbitmq_exchanges_bindings_webui.png` 为**字段与结构拆解图**，补充拆解 Routing Key 通配匹配与 DLX 死信交换机绑定字段。

![RabbitMQ Exchanges 页 Routing Key 路由与死信交换机绑定字段与结构拆解图](../docs/images/15i_rabbitmq_exchanges_bindings_webui.png)

**看图导览与操作要点**：
- **区分三种常用交换机**：`direct` 精确匹配 `routing_key`，`topic` 支持 `*`/`#` 通配（如 `order.*`），`fanout` 忽略 key 广播到所有绑定队列；集群自带 7 个内置交换机。
- **消息永远先发给 Exchange**：业务生产者不直接投递 Queue，若 `routing_key` 未命中任何 binding 规则，消息会被静默丢弃或退回，配置完务必点进详情核对 `Bindings` 列表。
- **用 DLX 死信交换机兜底异常**：将队列绑定 `x-dead-letter-exchange: dlx.kubeforge`，被拒收（`nack requeue=false`）或 TTL 过期的订单消息会自动落入 `kubeforge.dlq.orders` 供复核重放。

---

## 四、ZooKeeper & Kafka 3-Broker 集群实战（含 `KAFKA_PORT` 真实大坑！）

### 4.1 逐行精讲 [`labs/03-middleware/zookeeper-kafka-statefulset.yaml`](../labs/03-middleware/zookeeper-kafka-statefulset.yaml)

**执行环境**：`[清单阅读 / Git 仓库参考，由第 4.3 节 kubectl apply 执行]`

```yaml
# --- 第一部分：ZooKeeper 单节点实验协调器（生产需 replicas: 3 奇数仲裁！） ---
apiVersion: v1
kind: Service
metadata: { name: zookeeper-headless, namespace: middleware }
spec:
  clusterIP: None
  selector: { app: zookeeper }
  ports:
    - { name: client,   port: 2181 }          # Kafka / 客户端连接端口
    - { name: follower, port: 2888 }          # ZK 节点间数据同步端口
    - { name: election, port: 3888 }          # ZK Leader 选举端口
---
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: zookeeper, namespace: middleware }
spec:
  serviceName: zookeeper-headless
  replicas: 1
  ...
  containers:
    - name: zookeeper
      image: confluentinc/cp-zookeeper:7.7.1
      env:
        - { name: ZOOKEEPER_CLIENT_PORT, value: "2181" }
        - { name: ZOOKEEPER_TICK_TIME, value: "2000" }
        - { name: ZOOKEEPER_ADMIN_ENABLE_SERVER, value: "false" } # 关掉默认抢 8080 端口的 Jetty Admin Server
        - { name: KAFKA_HEAP_OPTS, value: "-Xms128m -Xmx256m" }   # ★ JVM 堆必须小于容器 limits(512Mi)，防 OOMKilled！
```

```yaml
# --- 第二部分：Kafka 3-Broker StatefulSet（同一份 YAML 清单下半段） ---
apiVersion: v1
kind: Service
metadata: { name: kafka-headless, namespace: middleware }
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector: { app: kafka }
  ports: [{ name: broker, port: 9092 }]
---
apiVersion: apps/v1
kind: Service
metadata: { name: kafka, namespace: middleware }
spec:
  selector: { app: kafka }
  ports: [{ name: broker, port: 9092 }]
---
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: kafka, namespace: middleware }
spec:
  serviceName: kafka-headless
  replicas: 3
  ...
  env:
    - { name: POD_NAME, valueFrom: { fieldRef: { fieldPath: metadata.name } } }
    - { name: KAFKA_ZOOKEEPER_CONNECT, value: "zookeeper.middleware.svc.cluster.local:2181" }
    - { name: KAFKA_LISTENER_SECURITY_PROTOCOL_MAP, value: "PLAINTEXT:PLAINTEXT" }
    - { name: KAFKA_INTER_BROKER_LISTENER_NAME, value: "PLAINTEXT" }
    # ★ 生产级内部 Topic 副本因子：3 节点至少设 2（默认 1 的话任一 Broker 挂了消费位移全丢！）
    - { name: KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR, value: "2" }
    - { name: KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR, value: "2" }
    - { name: KAFKA_TRANSACTION_STATE_LOG_MIN_ISR, value: "1" }
    - { name: KAFKA_AUTO_CREATE_TOPICS_ENABLE, value: "true" }
    - { name: KAFKA_HEAP_OPTS, value: "-Xms256m -Xmx512m" }
  command:
    - sh
    - -c
    - |
      unset KAFKA_PORT                                            # ★★ 救命一行！避开 K8s Service 环境变量注入大坑！
      export KAFKA_BROKER_ID="${POD_NAME##*-}"                    # 自动从 kafka-0/1/2 提取 broker.id = 0 / 1 / 2
      export KAFKA_LISTENERS="PLAINTEXT://0.0.0.0:9092"           # 监听容器内所有网卡
      # ★ 告诉客户端和兄弟 Broker：下次要找我这个分区 Leader，请直连我的稳定 Headless 域名！
      export KAFKA_ADVERTISED_LISTENERS="PLAINTEXT://${POD_NAME}.kafka-headless.middleware.svc.cluster.local:9092"
      exec /etc/confluent/docker/run                              # 用 exec 替换 shell，让 Kafka JVM 成 PID 1 正确接管 SIGTERM！
```

### 4.2 [重点] 生产级真实踩坑 #2：K8s 自动注入 `KAFKA_PORT=tcp://...` 触发 Confluent Kafka `CrashLoopBackOff`！

1. **故障现象**：只要在同一个命名空间里建了一个名叫 `kafka` 的 Service，启动 `confluentinc/cp-kafka:7.7.1` 容器就会立刻报错退出（`CrashLoopBackOff`），日志提示 `KAFKA_PORT` 冲突 / 参数格式非法（因为老镜像脚本把 `KAFKA_*` 开头的**所有**环境变量都当成 Kafka `server.properties` 配置项解析！）。
2. **根因揭秘**：Kubernetes 有个历史悠久的默认行为（Docker Link 兼容遗留）：同命名空间内只要存在叫 **`kafka`** 的 Service，kubelet 会自动往**所有新建 Pod** 里强行塞进一组环境变量：
   ```text
   KAFKA_PORT=tcp://10.30.8.5:9092
   KAFKA_PORT_9092_TCP=tcp://10.30.8.5:9092
   KAFKA_SERVICE_HOST=10.30.8.5
   KAFKA_SERVICE_PORT=9092
   ```
   结果 **`KAFKA_PORT=tcp://10.30.8.5:9092`** 被 Confluent 启动脚本误当成 Kafka 核心配置项 `port=tcp://...` 校验，当场崩溃！
3. **两种彻底解法**：
   - **本仓库采用（精准外科手术）**：在 `command` 脚本第一行加 **`unset KAFKA_PORT`**（再配合 `exec /etc/confluent/docker/run`）；
   - **更现代的全局解法**：在 Pod `spec` 里直接写 **`enableServiceLinks: false`**，彻底禁止 kubelet 注入乱七八糟的历史 `*_PORT` 变量（集群内服务发现一律走 CoreDNS！）。

![Kafka 同名 Service 注入 KAFKA_PORT 冲突与修复标注](../docs/images/15e_kafka_port_collision_fix_annotated.png)

> **红框 ①②③ 导读**：① **触发源头**：同命名空间真实存在 `service/kafka`（ClusterIP `10.30.8.5:9092`）；② **崩溃机制**：kubelet 自动注入 `KAFKA_PORT=tcp://10.30.8.5:9092`，Confluent 镜像脚本将其误解析为 `server.properties` 参数直接秒崩；③ **双解法**：首行 `unset KAFKA_PORT` 或在 Pod spec 配置 `enableServiceLinks: false`，同时用 `exec` 接管 PID 1。

![同名 Service kafka 注入 KAFKA_PORT 击穿 cp-kafka:7.7.1 四步排查 SOP](../docs/images/15n_kafka_port_env_collision_step.png)

**看图导览与操作要点**：
- **第 1-2 步抓证据定根因**：用 `logs kafka-0 --previous` 找到 `KAFKA_PORT=tcp://10.30.8.5:9092` 报错，核对 ClusterIP 即可确认是同名 Service 引发的环境变量撞车。
- **第 3 步精准清理并保信号**：在 `command` 首行执行 `unset KAFKA_PORT`（或 Pod spec 配 `enableServiceLinks: false`），末尾务必加 `exec /etc/confluent/docker/run` 让 JVM 接管 PID 1 与 `SIGTERM`。
- **第 4 步核验全部副本**：重新 `apply` 后用 `kubectl -n middleware get pods -l app=kafka -w` 确认 `kafka-0/1/2` 均 `1/1 Running` 且 `0 RESTARTS`。

### 4.3 部署并验收真实 `evidence/23-rabbitmq-kafka-zk.txt`

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 一键部署 RabbitMQ 3 节点 + ZooKeeper + Kafka 3-Broker（等价于 lab_profile.sh up middleware）
kubectl apply -f ~/k8s-learn-gcp/labs/03-middleware/rabbitmq-statefulset.yaml
kubectl apply -f ~/k8s-learn-gcp/labs/03-middleware/zookeeper-kafka-statefulset.yaml

# 2. 等待所有有状态 Pod 全部 1/1 Running
kubectl -n middleware get pods,svc -o wide

# 3. 验证 RabbitMQ 3 节点集群状态
kubectl -n middleware exec rabbitmq-0 -- rabbitmqctl cluster_status

# 4. 在 Kafka 集群创建 Topic（3 分区 / 2 副本），发送并消费 1 条 JSON 消息！
kubectl -n middleware exec kafka-0 -- kafka-topics \
  --bootstrap-server kafka:9092 \
  --create --if-not-exists \
  --topic kubeforge-logs --partitions 3 --replication-factor 2

kubectl -n middleware exec kafka-0 -- kafka-topics \
  --bootstrap-server kafka:9092 \
  --describe --topic kubeforge-logs

echo '{"msg":"hello-kafka-zk","ts":"2026-12-23"}' | \
  kubectl -n middleware exec -i kafka-0 -- kafka-console-producer \
  --bootstrap-server kafka:9092 --topic kubeforge-logs

kubectl -n middleware exec kafka-0 -- kafka-console-consumer \
  --bootstrap-server kafka:9092 --topic kubeforge-logs \
  --from-beginning --max-messages 1 --timeout-ms 10000
```

**逐行解读真实云端验收证据 [`evidence/23-rabbitmq-kafka-zk.txt`](../evidence/23-rabbitmq-kafka-zk.txt)**（只读输出样本）：

```text
--- Middleware Pods & Services ---
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE
pod/kafka-0       1/1     Running   0          84s   10.20.1.21   ...-s4hn
pod/kafka-1       1/1     Running   0          61s   10.20.0.23   ...-hppv
pod/kafka-2       1/1     Running   0          33s   10.20.1.24   ...-s4hn
pod/rabbitmq-0    1/1     Running   0          85s   10.20.1.22   ...-s4hn
pod/rabbitmq-1    1/1     Running   0          61s   10.20.0.22   ...-hppv
pod/rabbitmq-2    1/1     Running   0          35s   10.20.1.23   ...-s4hn
pod/zookeeper-0   1/1     Running   0          10m   10.20.0.21   ...-hppv

--- RabbitMQ 3-Node Cluster Status ---
Disk Nodes:
  rabbit@rabbitmq-0.rabbitmq-headless.middleware.svc.cluster.local
  rabbit@rabbitmq-1.rabbitmq-headless.middleware.svc.cluster.local
  rabbit@rabbitmq-2.rabbitmq-headless.middleware.svc.cluster.local
CPU Cores: 4 / 4 / 4 (Total cluster-wide: 12)
Maintenance status: all 3 nodes not under maintenance
Listeners (all 3 nodes): 15672 (HTTP API), 15692 (Prometheus), 25672 (clustering), 5672 (AMQP)
Alarms: (none)
Network Partitions: (none)
Feature flags: classic_mirrored_queue_version (enabled), quorum_queue (enabled), stream_queue (enabled), khepri_db (disabled)
# 注：evidence/23 中 Running Nodes / Versions 第 2 行存在重复显示 `rabbitmq-0` 的采集文本异常，
# 但同一份回显的 Disk Nodes、CPU Cores、Listeners 以及图 15a 管理界面均已实证 0 / 1 / 2 三节点全部绿灯在线！

--- Kafka Topic kubeforge-logs create + produce/consume ---
Created topic kubeforge-logs.
Topic: kubeforge-logs   TopicId: zydI-jIGRuS_NM-h-KJFnQ   PartitionCount: 3   ReplicationFactor: 2
  Topic: kubeforge-logs   Partition: 0   Leader: 0   Replicas: 0,2   Isr: 0,2
  Topic: kubeforge-logs   Partition: 1   Leader: 2   Replicas: 2,1   Isr: 2,1
  Topic: kubeforge-logs   Partition: 2   Leader: 1   Replicas: 1,0   Isr: 1,0
{"msg":"hello-kafka-zk","ts":"2026-12-23"}
Processed a total of 1 messages
```

**解读要点**：
- 7 个 Pod 全部 **`1/1 Running / 0 RESTARTS`**！而且 `kafka-0/1/2` 与 `rabbitmq-0/1/2` 都自然打散分布在了 `s4hn` 和 `hppv` 两台宿主机上；
- **极其漂亮的 Kafka 高可用分布**：3 个分区的 **`Leader` 均匀分散在 `0 / 2 / 1` 三台 Broker 上**，且每个分区的 **`Replicas` 和 `Isr`（In-Sync Replicas，同步副本集）完全一致**——任意挂掉 1 台 Broker，剩下 2 台仍能毫秒级选主继续服务不丢数据！
- RabbitMQ 已经开启了现代 **`quorum_queue`**（基于 Raft 共识，比老旧 `classic_mirrored_queue` 稳十倍！）与 **`stream_queue`**（高吞吐流式队列）。

![Kafka Topic 分区、Leader 分布与 ISR 实测标注](../docs/images/15f_kafka_topic_partitions_isr_annotated.png)

> **红框 ①②③ 导读**：① **3 分区 2 副本**：`kubeforge-logs` 兼顾并行吞吐与容忍任意单 Broker 宕机；② **Leader 均匀 + ISR 完整**：`Partition 0/1/2` 的 Leader 分别落在 Broker `0 / 2 / 1`，且 `Replicas == Isr`，零同步滞后；③ **端到端闭环**：真实消费出 JSON 消息 `{"msg":"hello-kafka-zk"}`（为第 20 册 ELFK 日志削峰铺路）。

![middleware 命名空间双 Worker 真实放置与 Headless DNS 拓扑图](../docs/images/15l_rmq_kafka_zk_pod_topology.png)

**看图导览与操作要点**：
- **核对 7 Pod 跨节点分布**：`s4hn` 承载 `rabbitmq-0/2` 与 `kafka-0/2`，`hppv` 承载 `rabbitmq-1`、`zookeeper-0` 与 `kafka-1`，全部实测 IP 与 `evidence/23` 一一对应。
- **看清双 DNS 与端口分工**：业务入口走 `ClusterIP`（`:5672/:15672/:15692`、`:2181`、`:9092`），集群内部组网与 Kafka 广播域名走右列 `Headless DNS`（`publishNotReadyAddresses: true`）。
- **记住生产反亲和红线**：本栈真实工作集约 `~2.5 GiB`，实验双节点够用；上生产须扩至 `>=3` Worker 并配置 `podAntiAffinity`，防止单机宕机同时带走 2 个副本。

![【集群实拍标注】Kafka UI Topics 列表与 ISR 零滞后副本状态](../docs/images/15j_real_kafkaui_topics_isr.png)

**实拍核验要点**：
- 实拍 `UI for Apache Kafka` 集群 `k8s-kafka`（绿点在线）并开启 `Show Internal Topics`：红框 ① 同时展示内部主题 `__consumer_offsets`（`50` 分区、`Replication Factor=2`、`264` 条消息）与业务主题 **`kubeforge-logs`**（`1` 分区、`1` 副本当前基线态）。
- 核心健康校验：两者的 **`Out of sync replicas` 均为 `0`**，说明所有副本都保持在 ISR 同步集合内；多 Broker 容灾场景请参考上文 `evidence/23` 的 3 分区 2 副本配置。
- 下方 `15j_kafka_topics_isr_panel_webui.png` 为**字段与结构拆解图**，补充拆解多副本下的 Leader 分布均衡与 URP 指标列结构。

![Kafka Topics 与 ISR 监控面板字段与结构拆解图](../docs/images/15j_kafka_topics_isr_panel_webui.png)

**看图导览与操作要点**：
- **盯紧 Leader 均衡与 URP=0**：`kubeforge-logs` 3 个分区的 Leader 均匀落在 Broker `0 / 2 / 1`，`ISR` 合计 `6/6` 且滞后副本数 `URP` 为 `0`，代表任意宕机 1 台都不丢数据。
- **别漏掉内部位移主题副本数**：清单已显式将 `KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR` 设为 `2`（若用默认 `1`，单台 Broker 宕机会丢掉全组消费位移）。
- **无第三方 UI 也能精确验真**：仓库已提供可选清单 [`labs/03-middleware/kafka-ui.yaml`](../labs/03-middleware/kafka-ui.yaml)（`provectuslabs/kafka-ui:v0.7.2`；通过 `kubectl -n middleware port-forward svc/kafka-ui 18082:8080 >/tmp/pf-kui.log 2>&1 &` 配合 [`scripts/tunnel_helper.ps1`](../scripts/tunnel_helper.ps1) `-WithOptionalPorts` 访问 `http://127.0.0.1:18082`），日常也可直接跑 `kafka-topics --bootstrap-server kafka:9092 --describe --topic kubeforge-logs` 零内存开销验真。

### 4.4 进阶动手：用管理 HTTP API 验活 RabbitMQ Quorum 队列与联动 `kubeforge-go`

不仅要会起集群，还要亲手验证消息流与业务微服务对接（`kubeforge-go v2.2.0` 的 **`GET /api/mq/status`** 正是通过调用 RabbitMQ `:15672/api/overview` 和 TCP 探测 Kafka `:9092` 来汇报全景依赖健康的！）：

**执行环境**：`[管理机 k8s-mgr 终端]`（演示命令使用本册实验占位密码，生产环境务必从 Secret / Vault 注入！）

```bash
# 1. 一条命令通过 RabbitMQ HTTP API 查询 3 节点健康概览（验证管理平面可用）
kubectl -n middleware run mq-curl --rm -it --restart=Never --image=curlimages/curl:8.10.1 -- \
  curl -sf -u admin:kubeforge-mq http://rabbitmq.middleware.svc.cluster.local:15672/api/overview \
  | head -c 400; echo

# 2. 在默认 vhost 声明一个生产推荐的高可用 Quorum 队列（基于 Raft 多数派，比传统镜像队列更安全！）
kubectl -n middleware exec rabbitmq-0 -- rabbitmqctl eval \
  'rabbit_amqqueue:declare({resource, <<"/">>, queue, <<"kubeforge.orders.quorum">>}, true, false, [{<<"x-queue-type">>, longstr, <<"quorum">>}], none, <<"admin">>).'

# 3. 核验队列类型与 3 节点成员分布（会看到 leader + followers 均匀分布在 rabbitmq-0/1/2！）
kubectl -n middleware exec rabbitmq-0 -- rabbitmqctl list_queues name type leader members messages
```

![【云端实拍标注】RabbitMQ Queues and Streams 页 kubeforge.orders.quorum 仲裁队列 (+2)](../docs/images/15h_real_rmq_quorum_queues.png)

**实拍核验要点**：
- 在 **`Queues and Streams`** 页签可见红框 ① 队列 **`kubeforge.orders.quorum`**（vhost `/`），`Node` 列主节点后带蓝色 **`+2`** 徽章，证明 3 副本已跨越 3 个 RabbitMQ 节点。
- `Type` 为 **`quorum`**（基于 Raft 共识），`Features` 显示 **`D Args`**，`State` 为绿灯 `running`（当前 `Ready/Unacked/Total` 均为 `0`）。
- 下方 `15h_rabbitmq_queues_quorum_webui.png` 为**字段与结构拆解图**，补充拆解消息积压判断规则与新建队列表单字段。

![RabbitMQ Queues and Streams 页识别 Quorum 仲裁队列与积压字段与结构拆解图](../docs/images/15h_rabbitmq_queues_quorum_webui.png)

**看图导览与操作要点**：
- **优先认准 `quorum` 队列类型**：相比单点 `classic` 队列，Quorum 基于 Raft 多数派复制，确认 `kubeforge.orders.quorum` 拥有分布在 `0/1/2` 的 3 个成员。
- **秒判 Ready 与 Unacked 含义**：`Ready` 持续上涨说明消费速度跟不上或无消费者在线；`Unacked` 居高不下则说明消费者拉走消息后卡死或未正确返回 `ACK`。
- **新建队列同步配死信策略**：在 `Add a new queue` 表单选 `x-queue-type: quorum` 并挂载 `x-dead-letter-exchange`，即可兼具高可用与异常消息隔离。

### 4.5 生产持久化改造模板：把 `emptyDir` 替换为第 14 册 `rook-ceph-block`！

在 [`rabbitmq-statefulset.yaml`](../labs/03-middleware/rabbitmq-statefulset.yaml) 的末尾，仓库已经预留好了可直接启用的生产级 **`volumeClaimTemplates`** 片段——删掉 `emptyDir` 卷后取消注释即可让每个节点独享一块永不丢失的 RWO 块盘：

**执行环境**：`[清单阅读 / 生产改造 YAML 片段参考]`

```yaml
  # 删除 spec.template.spec.volumes 中的 { name: data, emptyDir: {} }，在 StatefulSet spec 下增加：
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: rook-ceph-block   # 第 14 册 Ceph RBD（纯公有云亦可填 standard-rwo）
        resources:
          requests:
            storage: 2Gi                    # 自动创建 data-rabbitmq-0 / data-rabbitmq-1 / data-rabbitmq-2 三块独立 PVC！
```

> **重要提醒**：`StatefulSet` 的 `volumeClaimTemplates` **创建后不可原地修改存储大小或 StorageClass**！且缩容或删除 `StatefulSet` 时，K8s 出于安全考虑**默认保留所有 `data-rabbitmq-*` PVC**——这正是“有状态保护”的体现（真正确定废弃数据时才人工 `kubectl delete pvc`！）。

---

## 五、架构演进对照：去 ZooKeeper 化的 KRaft 模式（[`kafka-kraft-single.yaml`](../labs/03-middleware/kafka-kraft-single.yaml)）

Kafka 3.3+ 将 **KRaft（Kafka Raft Metadata Mode）** 标为生产可用，**Kafka 4.0 已彻底移除 ZooKeeper**！对照仓库 [`labs/03-middleware/kafka-kraft-single.yaml`](../labs/03-middleware/kafka-kraft-single.yaml) 逐行看懂发生了什么变化：

**执行环境**：`[清单阅读 / Git 仓库参考，需体验时 kubectl apply -f labs/03-middleware/kafka-kraft-single.yaml]`

```yaml
# Modern ZooKeeper-less Kafka KRaft single-node lab reference (Kafka 3.8+)
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: kafka-kraft, namespace: middleware }
spec:
  serviceName: kafka-kraft
  replicas: 1
  template:
    spec:
      containers:
        - name: kafka
          image: apache/kafka:3.8.1                     # ① 改用 Apache 官方镜像（去 Confluent 历史包袱！）
          ports:
            - { containerPort: 9092, name: plaintext }  # 业务数据面端口
            - { containerPort: 9093, name: controller } # ② 新增：内部 Raft 元数据投票端口！
          env:
            - { name: KAFKA_NODE_ID, value: "1" }       # ③ 旧版叫 broker.id，KRaft 统一叫 node.id
            - { name: KAFKA_PROCESS_ROLES, value: "broker,controller" } # ④ 单节点同时兼任 Broker 与 Controller（生产拆开部署！）
            - { name: KAFKA_LISTENERS, value: "PLAINTEXT://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093" }
            - { name: KAFKA_ADVERTISED_LISTENERS, value: "PLAINTEXT://kafka-kraft-0.kafka-kraft.middleware.svc.cluster.local:9092" }
            - { name: KAFKA_CONTROLLER_LISTENER_NAMES, value: "CONTROLLER" }
            - { name: KAFKA_CONTROLLER_QUORUM_VOTERS, value: "1@kafka-kraft-0.kafka-kraft.middleware.svc.cluster.local:9093" }
            - { name: KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR, value: "1" }
            - { name: CLUSTER_ID, value: "MkU3OEVBNTcwNTJENDM2Qk" } # ⑤ 必须全集群统一的 Base64 UUID（替代 ZK 的 cluster.id）
```

| 对比维度 | 经典 ZooKeeper + Kafka（`cp-kafka:7.7.1`） | 现代 KRaft 模式（`apache/kafka:3.8.1`） |
| --- | --- | --- |
| **需要额外组件？** | **是**（需另维护 3 节点 ZooKeeper 集群） | **否！** 只需部署一套 Kafka（`__cluster_metadata` 内部主题） |
| **分区数上限 & 故障切换** | Controller 故障需向 ZK 重拉海量元数据，几十秒抖动 | Raft 日志热备，**毫秒~秒级切换**，支持百万级分区 |
| **新版本支持** | 3.x 过渡，**4.0 已彻底移除** | **Kafka 官方唯一主线未来** |
| **老项目迁移** | 存量老集群极多（含第 21 册 Pinpoint HBase 仍用 ZK） | 新建业务与 ELFK 平台强烈首选 |

![Kafka 经典 ZooKeeper 模式 vs 现代 KRaft 模式对比](../docs/images/15d_kafka_zk_vs_kraft_architecture.png)

> **红框 ①②③ 导读**：① **左侧经典 ZK 模式**：必须额外维护奇数节点 ZooKeeper 集群，Controller 故障切换需重拉海量元数据（Kafka 4.0 已移除 ZK）；② **右侧现代 KRaft**：零 ZK 依赖，元数据内置进 `__cluster_metadata` 主题并用 `9093 CONTROLLER` 端口 Raft 强一致选主；③ **生产建议**：新建平台优先 KRaft 且将 `broker` 与 `controller` 角色拆分部署。

![RabbitMQ vs Kafka vs ZooKeeper 模式 vs KRaft 模式选型与内存矩阵](../docs/images/15o_zk_vs_kraft_rmq_vs_kafka_matrix.png)

**看图导览与操作要点**：
- **按业务特性秒判消息引擎**：订单/支付等需要复杂路由、死信与延迟队列选 **RabbitMQ Quorum**；海量日志削峰、多消费组独立回放（如第 20 册 ELFK）选 **Kafka**。
- **对照真实内存预算做规划**：本仓库 RMQ×3（req `768Mi`/实测 RSS `~464MiB`）+ Kafka×3（req `1.5Gi`/堆 `256-512m`）+ ZK×1（req `256Mi`）合计约 **`~2.5 GiB`**，在 `standard` 集群上很宽裕。
- **新平台直接拥抱 KRaft 模式**：`apache/kafka:3.8.1` 用 `:9093 CONTROLLER` 内置 `__cluster_metadata`，直接省去整套 ZooKeeper JVM 集群的内存与运维成本。

---

## 六、GUI ↔ CLI 常用对照表

| 运维动作 | GUI 入口（RabbitMQ UI `:15672` / Kuboard v3） | 等价命令行（`[管理机 k8s-mgr 终端]`） |
| --- | --- | --- |
| 查看 3 节点集群健康 | RabbitMQ UI → `Overview` → `Nodes`（全绿） | `kubectl -n middleware exec rabbitmq-0 -- rabbitmqctl cluster_status` |
| 查看队列堆积与交换机 | RabbitMQ UI → `Queues and Streams` / `Exchanges` | `kubectl -n middleware exec rabbitmq-0 -- rabbitmqctl list_queues name messages consumers` |
| 查看 StatefulSet 滚动进度 | Kuboard v3 → `middleware` → **有状态副本集** | `kubectl -n middleware get sts,pods -o wide` |
| 查看 Kafka Topic 与 ISR | （可配 Kafka UI / AKHQ，命令行最可靠） | `kubectl -n middleware exec kafka-0 -- kafka-topics --bootstrap-server kafka:9092 --describe` |
| Helm 查历史与回滚 | Kuboard v3 / Argo CD 历史面板 | `helm history <rel> -n <ns>` / `helm rollback <rel> <rev> -n <ns>` |

![【集群实拍标注】Kafka UI Consumers 页 logstash-elfk 消费组 STABLE 状态](../docs/images/15k_real_kafkaui_consumer_lag.png)

**实拍核验要点**：
- 切换到左侧 **`Consumers`** 页签，红框 ① 确认消费组 **`logstash-elfk`** 在线（`Num Of Members: 1`、`Num Of Topics: 1`、`Coordinator: 1`），右侧状态徽章为绿底 **`STABLE`**。
- 实拍时刻 `Consumer Lag` 显示 `N/A`（因 `kubeforge-logs` 尚无待消费消息）；持续写入日志后点击消费组 ID 即可下钻查看各分区实时 Lag。
- 下方 `15k_kafka_consumer_lag_webui.png` 为**字段与结构拆解图**，补充拆解 Lag 倾斜排查与 `Empty` 态安全重置 Offset 字段。

![Kafka Consumer Group 消费延迟 Lag 告警排查与重置 Offset 字段与结构拆解图](../docs/images/15k_kafka_consumer_lag_webui.png)

**看图导览与操作要点**：
- **分清全局慢还是单分区倾斜**：若 3 个分区 `Lag` 同步上涨通常是下游 DB/ES 写入瓶颈；若仅单分区暴涨，优先排查该分区对应消费者实例卡死或 hotkey 倾斜。
- **对齐消费者与分区数量**：在 `kafka-consumer-groups --describe` 里核对活跃消费者数不超过分区数（例如 3 分区最多配 3 消费者并发，多出的实例只会空转）。
- **重置 Offset 务必先 `--dry-run`**：必须先停掉消费组使状态变为 `Empty`，再用 `--dry-run` 预览目标位移并双人复核，确认无误后才换 `--execute` 执行。

---

## 七、排障急救包（5 大有状态中间件高频事故）

| 编号 | 报错 / 异常现象 | 真正根因 | 一步到位的急救动作 |
| :---: | --- | --- | --- |
| **1** | `rabbitmq-0` 启动后无限重启，Events 报 `Liveness probe failed: command timed out` | `rabbitmq-diagnostics` 冷起 Erlang VM 超过默认 `1s` 超时 | 改为 `tcpSocket: { port: 5672 }` + `timeoutSeconds: 3`；并手动 **`kubectl -n middleware delete pod rabbitmq-0`** 打破 `OrderedReady` 僵局！ |
| **2** | `kafka-0` 秒崩 `CrashLoopBackOff`，报 `KAFKA_PORT` 异常 | K8s 自动为同名 `kafka` Service 注入了 `KAFKA_PORT=tcp://...` | 在启动命令加 **`unset KAFKA_PORT`** 或在 Pod spec 加 **`enableServiceLinks: false`** |
| **3** | `rabbitmq-1/2` 启动了却各玩各的（单机独立集群） | **Erlang Cookie 不一致** 或 `Headless Service` 忘了开 `publishNotReadyAddresses: true` 或 RBAC 缺 `endpoints` 读权 | 核对 Secret `erlang-cookie`、查看 `rabbitmq-0` 日志中 `rabbit_peer_discovery_k8s` 报错 |
| **4** | RabbitMQ 容器无预警被 **`OOMKilled (Exit 137)`** | `vm_memory_high_watermark.relative = 0.6` 误按宿主机内存算（注：`0.6` 相对比例会按宿主节点物理内存计算，在 `16G`/`32G` 节点上远超 `512Mi` 容器限额！历史 32G 机算成 `19 GiB`，`standard` 8G 机仍算 `4.8 GiB`！） | 改用 **`vm_memory_high_watermark.absolute = 350MiB`**（设为容器 `limits` 的 60%–70%） |
| **5** | Kafka 客户端连上 `kafka:9092` 后发消息报 `NotLeaderOrFollower` / 连不上 IP | `KAFKA_ADVERTISED_LISTENERS` 写成了 `localhost` 或 `ClusterIP` 而非 Pod 专属 Headless 域名 | 必须设为 **`${POD_NAME}.kafka-headless.middleware.svc.cluster.local:9092`** |

---

## 八、生产加固清单与一键清理

### 8.1 从实验走向生产的 4 项硬性改造（面试答完这 4 条稳赢！）
1. **持久化**：把 `emptyDir: {}` 替换为 **`volumeClaimTemplates`**（GKE 用 `standard-rwo`，自建/混合云用第 14 册 **`rook-ceph-block`**）；
2. **反亲和打散**：为 `rabbitmq` 与 `kafka` 加上 `podAntiAffinity`（`topologyKey: kubernetes.io/hostname`）并扩容到 **≥ 3 节点**，避免 2 个副本同死在一台宕机节点上！
3. **机密外置**：严禁把 `erlang-cookie`、`admin-pass` 写死在 Git，改用 **External Secrets Operator + GCP Secret Manager / Vault**，且用 `openssl rand -base64 32` 随机生成；
4. **队列与探针规范**：RabbitMQ 新队列优先用 **`quorum` 队列**（非已废弃的镜像队列），并加设 `PodDisruptionBudget (minAvailable: 2)` 保护节点维护 `drain`！

### 8.2 学完清理命令（省内存、保留整洁；若马上要做第 20 册 ELFK 可先保留 Kafka！）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 一键卸载整个 middleware 命名空间（等价于 rmq + zk + kafka 全清）
bash ~/k8s-learn-gcp/scripts/lab_profile.sh down middleware

# 确认无残留 Pod
kubectl get ns middleware
```

---

## 本章高频面试真题与深挖追问

### Q1. 部署 RabbitMQ / Kafka 集群时，为什么一定要配 Headless Service 和 `publishNotReadyAddresses: true`？
> **满分答法**：「普通 `ClusterIP` Service 做随机负载均衡，只适合业务方接入，无法满足**节点精准寻址**。加上 `clusterIP: None` 的 **Headless Service** 后，CoreDNS 会为 StatefulSet 每个副本返回固定 A 记录（如 `rabbitmq-0.rabbitmq-headless.middleware.svc.cluster.local`），供 RabbitMQ Erlang 互联及 Kafka `KAFKA_ADVERTISED_LISTENERS` 直连分区 Leader。而 **`publishNotReadyAddresses: true`** 防止冷启动时未 Ready 节点 DNS 被隐藏导致互相找不到死锁。」
>
> **面试官连环追问**：如果 Kafka 客户端连上了 `kafka:9092` 却发消息报 `NotLeaderOrFollower` 或连不上目标 IP，通常是什么配置错了？
> - **追问要点**：`KAFKA_ADVERTISED_LISTENERS` 误写成了 `localhost`、容器临时 IP 或 `ClusterIP`！Kafka 协议第一步连接 bootstrap 只用于拉取元数据，真正读写消息会按 Broker 返回的 `advertised.listeners` 直连，因此 K8s 内必须写成 **`${POD_NAME}.kafka-headless.middleware.svc.cluster.local:9092`**。

### Q2. 说说你在 K8s 部署 RabbitMQ 和 Kafka 真实踩过的两个坑？
> **满分答法**：「**第一坑是 RabbitMQ 探针风暴与 `OrderedReady` 更新卡死**：最初 `rabbitmq-diagnostics ping` `exec` 探针冷起 Erlang VM 超过默认 `1s` 超时触发无限重启；改为毫秒级 `tcpSocket: 5672`（`timeoutSeconds: 3`）后，因 `OrderedReady` 在 `pod-0` 未 Ready 时拒绝自动滚动，需手动 `kubectl delete pod rabbitmq-0` 解锁。**第二坑是 K8s 环境变量撞车**：同名 `kafka` Service 导致 kubelet 注入 `KAFKA_PORT=tcp://...`，触发 Confluent `cp-kafka` 启动崩溃；用 `unset KAFKA_PORT`（或 `enableServiceLinks: false`）根治。」
>
> **面试官连环追问**：除了改 `tcpSocket`，RabbitMQ 容器在 `limits: 512Mi` 下为什么还会莫名其妙被 `OOMKilled`？
> - **追问要点**：`vm_memory_high_watermark.relative = 0.6` 默认读宿主机物理内存而非 cgroup limit（`32G` 机误算成 `19 GiB`，`8G` 机也误算成 `4.8 GiB`），导致消息堆积时还没触发流控背压就被 Linux OOM Killer 杀掉！生产必改 **`vm_memory_high_watermark.absolute`**（约 limits 的 60%–70%）。

### Q3. Kafka 里的 `ReplicationFactor` 和 `ISR` 是什么关系？怎么保证消息不丢？
> **满分答法**：「拿实测 `kubeforge-logs` 举例：`PartitionCount: 3, ReplicationFactor: 2`，每个分区 1 个 Leader + 1 个 Follower，**`ISR`（In-Sync Replicas）** 是跟得上 Leader 同步进度的副本集。保证消息不丢需三端协同：**生产者** `acks=all`；**Broker** `replication.factor >= 3`、`min.insync.replicas >= 2`、关闭脏选举 `unclean.leader.election.enable=false`；**消费者**关闭自动提交、业务落盘后手动提交 Offset。」
>
> **面试官连环追问**：如果生产里某个分区只剩 1 台 Broker 在 `ISR` 中，且设了 `min.insync.replicas=2`，此时 `acks=all` 的生产者会怎样？
> - **追问要点**：Broker 会主动拒绝写入并返回 `NotEnoughReplicasException`（牺牲可用性 CP 保一致性不丢数）。这正是分布式系统 CAP 权衡的典型体现：日志场景可酌情设 `min.insync.replicas=1` 保高可用，金融账单场景则必须强一致拒写并触发告警。

### Q4. Helm 和 Argo CD 有什么区别？为什么不直接只用 Helm？
> **满分答法**：「Helm 是**静态打包与渲染工具**（管理 Chart 模板、多环境 `values.yaml` 与 revision 回滚），**没有常驻集群的漂移监控控制器**——如果同事手工 `kubectl scale` 改坏了副本数，Helm 完全无感。Argo CD 是 **GitOps 持续调谐引擎**，能实时检测 `OutOfSync` 漂移并自动 `selfHeal` 拉回 Git 期望状态。生产最佳实践是 **`Helm 管复用 + Argo CD 管同步与 git revert 回滚`**。」
>
> **面试官连环追问**：`helm upgrade --install` 加上 `--atomic` 有什么好处？有什么风险？
> - **追问要点**：好处是新版本超时或 Pod 启动失败时自动回滚到上一个健康 revision；风险是如果该 Release 包含有状态数据库 Schema 变更或 PVC 扩容，自动回滚只回退 YAML 清单，**无法自动回滚已执行的数据表迁移**，且超时时间过短可能误杀正常冷启动中的重型中间件。

### Q5. ZooKeeper 模式和 KRaft 模式核心差异是什么？为什么 Kafka 4.0 移除 ZK？
> **满分答法**：「旧版需要额外维护 3/5 节点 ZooKeeper 存储 Broker 注册、分区元数据与 Controller 选举，不仅运维重（多一套 JVM 集群），Controller 故障时还需从 ZK 全量重拉海量元数据导致数十秒抖动。**KRaft** 把元数据内置进 `__cluster_metadata` 主题并用 Raft 强一致同步，新增 `9093 CONTROLLER` 端口，切换降至毫秒~秒级、支持百万级分区，是 Kafka 官方唯一主线。」
>
> **面试官连环追问**：生产部署 KRaft 集群时，应该让节点同时跑 `KAFKA_PROCESS_ROLES=broker,controller` 吗？
> - **追问要点**：**不应该！** 实验单机合并角色省资源；生产环境必须把 **`controller` 角色（3 或 5 个轻量独立节点）** 与 **`broker` 角色（按吞吐横向扩容）** 拆分隔离，防止业务高吞吐 GC/磁盘打满拖垮元数据选主。

### Q6. StatefulSet 的 `volumeClaimTemplates` 扩缩容和删集群有什么“反直觉”保护行为？
> **满分答法**：「① 缩容副本数（如 `3 → 2`）或删除整个 `StatefulSet` 时，K8s **默认绝不会删除**已创建的 `data-rabbitmq-*` PVC，防止误操作丢数（扩容再恢复时会重新挂回原盘）；② `volumeClaimTemplates` 字段创建后**不可原地修改**（如不能直接 `apply` 把 `2Gi` 改为 `5Gi` 或更换 StorageClass）。」
>
> **面试官连环追问**：线上 RabbitMQ 磁盘真满了，不删 StatefulSet 怎么安全把 `2Gi` PVC 扩到 `10Gi`？
> - **追问要点**：只要底层 `StorageClass` 开启了 **`allowVolumeExpansion: true`**，可直接 `kubectl patch pvc data-rabbitmq-{0,1,2}` 改大 `spec.resources.requests.storage` 实现在线扩容（RBD/GCE PD 支持直接扩，部分文件系统需重启 Pod 触发 `resize2fs`）。

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 场景 | 执行命令 | 费用与进度影响 |
| --- | --- | --- |
| **隔夜休眠（明天继续第 16 册）** | `bash scripts/pause_lab.sh --detach-lb` | 节点池缩 **0** + 停 `k8s-mgr`，保留全部命名空间与状态，算力 **`$0/h`**！ |
| **次日快速续学** | `bash scripts/resume_lab.sh --chapter 16` | 约 **2 分钟**恢复 `standard`（4C/16G）集群。 |
| **跨周销毁（彻底归零）** | `bash scripts/lab_profile.sh down middleware` → `bash scripts/down_gke.sh` + `python scripts/cleanup_gcp_api.py` | 清除中间件与 GKE 资源，账单彻底归 **`$0/h`**！ |

---

## 本册自检清单

- [ ] 会使用 `helm lint` / `helm template` / `helm upgrade --install --atomic` / `helm history` / `helm rollback`
- [ ] 牢记成对 `ClusterIP` + `Headless Service`（`publishNotReadyAddresses: true`）及 `volumeClaimTemplates` 原理
- [ ] 能复盘 **RabbitMQ `exec` 超 1s + `OrderedReady` 删 `pod-0`** 与 **Kafka `unset KAFKA_PORT`** 两个真实大坑
- [ ] 看懂 `kubeforge-logs` 3 分区 2 副本的 `Leader` 分布与 `ISR` 语义，并能对比 ZooKeeper 与 KRaft 差异
- [ ] 牢记把 RabbitMQ `vm_memory_high_watermark` 改为 `absolute` 与严禁把明文 Cookie/密码放 Git

---

> **导航**：← 上一册：[第 14 册：云原生分布式存储 Rook 架构深度解析与对接 Ceph 全栈持久化实战](./14-云原生分布式存储_Rook架构深度解析与对接Ceph全栈持久化实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 16 册：Kubernetes 扩展机制——Operator 架构原理与自定义控制器实战](./16-Kubernetes扩展机制_Operator架构原理与自定义控制器实战.md) →
