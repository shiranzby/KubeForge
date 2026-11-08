# 第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战

> **导航**：← 上一册：[第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战](./19-微服务流量治理进阶_Ingress-Header灰度发布与Istio服务网格全链路实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 21 册：微服务全链路监控 APM——SkyWalking 与 Pinpoint 追踪体系对比及实战](./21-微服务全链路监控APM_SkyWalking与Pinpoint追踪体系对比及实战.md) →
>
> **KubeForge 全链路位置**：**第 20 站（L6 企业级全文检索日志与双轨选型）** · 本站产出：Filebeat → Kafka → Logstash → Elasticsearch 8.15 → Kibana 8.15 全链路实测平台（与第 09 册 Loki 双轨对照）
>
> **推荐实验规格**：`<project-id>`（`us-central1-a`）· GKE **`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`，30 GiB 节点盘）**（注：历史 `evidence/28` 采集自旧重型规格；单跑 `middleware + efk` 约 `~5.5 GiB` 工作集，默认 `standard` 可分配 `~11.8 GiB` 稳稳够用，若要全栈 24 组件同跑选 `fullstack` `8C/32G`） · 依赖命名空间：`middleware`（第 15 册 Kafka `kubeforge-logs`） → 写入 `logging-efk` · **配套脚本**：`bash ~/k8s-learn-gcp/scripts/lab_profile.sh up efk` · **预计学习时长**：120 分钟
> **本册包含**：**20 张高清图解、实拍标注与字段结构拆解图（含真实 Kibana `8.15.3` `:15601` 实拍 4 张 + 真实 Discover 入库红框标注图 + `evidence/28` 逐字段标注 + 字段与结构拆解图）** + 真实证据 [`evidence/28-elfk-pipeline.txt`](../evidence/28-elfk-pipeline.txt) 全文判读 + 仓库清单（[`labs/07-efk-elfk/*`](../labs/07-efk-elfk/)）逐行精讲 + **EFK vs ELFK vs PLG（Loki）10 维选型矩阵** + `vm.max_map_count` 与 ES `yellow` 分片深度揭秘 + `trace_id` 跨服务排障工作流（对齐 `app-go/cmd/server/main.go`）+ ILM 五阶段生命周期图与三大磁盘水位线防爆 + 6 道深挖追问面试真题。
> **本册学完你能独立做到**：用大白话讲透为什么生产环境必须在日志链路中加 Kafka 削峰；在“成本敏感型 Loki”与“全文检索型 ELFK”之间做出有据可依的架构选型；逐行写懂 Elasticsearch `sysctl` 初始化、Filebeat `filestream` 软链挂载与 gzip 批处理、Logstash `kafka → json/mutate → elasticsearch` 清洗入库；排查单节点 `yellow` 分片与 Flood-stage `95%` 只读锁定；并用 `trace_id` + KQL 3 分钟锁定故障根因！

> **本章最低配置与断档恢复卡**
> - **最低推荐规格**：`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`），同时跑 `middleware`（`~2.5 GiB`）+ `efk`（`~3.2 GiB`）合计约 `~5.7 GiB`；若叠加更多实验模块请升配至 `fullstack`（`8C/32G`）。
> - **断档一键续学**：`bash scripts/resume_lab.sh --chapter 20` → 先确认 `middleware` 就绪再执行 `bash scripts/lab_profile.sh up efk`。
> - **前置依赖提醒**：本册依赖第 15 册 `middleware` 命名空间的 `kafka.middleware.svc.cluster.local:9092`（Topic `kubeforge-logs`）。

### 本章清单、脚本与上游版本速查表

| 类别 | 名称 / 仓库路径 | 固定版本 / 作用 | 官方链接 / 仓库跳转 |
| --- | --- | --- | --- |
| **ES + Kibana** | `elasticsearch-kibana.yaml` | ES `8.15.3`（`sysctl` + `-Xms1g -Xmx1g`）+ 中文 Kibana | [labs/07-efk-elfk/elasticsearch-kibana.yaml](../labs/07-efk-elfk/elasticsearch-kibana.yaml) |
| **Filebeat（ELFK 缓冲）** | `filebeat-daemonset.yaml` | 含 **RBAC + `add_kubernetes_metadata` + `hostPath` registry** 生产强化 | [labs/07-efk-elfk/filebeat-daemonset.yaml](../labs/07-efk-elfk/filebeat-daemonset.yaml) |
| **Filebeat（EFK 直连）** | `filebeat-efk-direct.yaml` | 免 Kafka 直写 ES 的精简对照清单 | [labs/07-efk-elfk/filebeat-efk-direct.yaml](../labs/07-efk-elfk/filebeat-efk-direct.yaml) |
| **Logstash + ILM** | `logstash-pipeline.yaml` / `ilm-policy.json` | 双层 JSON 清洗入库 + 30 天 Hot→Warm→Delete 策略 | [logstash-pipeline.yaml](../labs/07-efk-elfk/logstash-pipeline.yaml) · [ilm-policy.json](../labs/07-efk-elfk/ilm-policy.json) |
| **脚本与证据** | `lab_profile.sh` / `evidence/28` | `up/down efk` 与 ES 入库实测回显 | [scripts/lab_profile.sh](../scripts/lab_profile.sh) · [evidence/28-elfk-pipeline.txt](../evidence/28-elfk-pipeline.txt) |
| **上游镜像** | Elastic Stack 全家桶 | `elasticsearch` / `kibana` / `logstash` / `filebeat` **`8.15.3`** · `busybox:1.36` | [Elastic Stack 8.15](https://www.elastic.co/guide/en/elastic-stack/8.15/index.html) · [Docker Elastic](https://www.docker.elastic.co/) |

---

## 一、零基础大白话导读：为什么要加 Kafka？ELFK 与 Loki 到底谁更香？

### 1.1 生活类比：没有 Kafka 的日志直连 = 双十一零点仓库被快递员直接淹死

想象你的微服务集群是一座 24 小时发货的电商大楼，每台机器的容器每秒钟都会往磁盘里吐出成百上千条 JSON 日志（这就是快递包裹）。

- **简单直连模式（EFK：Filebeat → Elasticsearch → Kibana）**：平时每秒 100 个包裹，ES 工人（写盘建倒排索引）干得轻松又开心；可一旦某天数据库抖动，100 个 Pod 同时疯狂狂打 `ERROR stack trace`，瞬时变成 **每秒 50,000 个包裹**！ES 的内存队列瞬间打爆、JVM 疯狂 Full GC、写入线程池疯狂拒收（`429 EsRejectedExecutionException`），**最需要查日志救命的那一刻，日志平台自己先挂了！**
- **缓冲削峰模式（ELFK：Filebeat → Kafka → Logstash → ES → Kibana）**：在快递员和仓库之间修了一座**超大自动化中转分拣场（Kafka）**！无论高峰期有多猛，Filebeat 只管把压缩好的包裹顺序丢进 Kafka 磁盘队列（吞吐轻松十万级/秒）；下游 Logstash 按自己的最大消化能力平稳消费、拆包清洗 JSON、补齐字段，再按节奏喂给 Elasticsearch。**高峰过去后日志一条不丢，缓缓消化完毕！**

```mermaid
flowchart LR
    classDef bad fill:#3a1428,stroke:#ec4899,stroke-width:2px,color:#fce7f3
    classDef good fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef buf fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef es fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe

    subgraph EFK["模式 A：精简 EFK（直连，小规模适用）"]
        FB1["Filebeat ×N"]:::bad -- "故障日志风暴!<br/>直冲 ES" --> ES1["Elasticsearch<br/>易 429 / GC 雪崩"]:::bad
    end

    subgraph ELFK["模式 B：企业级 ELFK（本册主线，抗风暴削峰！）"]
        FB2["Filebeat DaemonSet<br/>(每节点 gzip 批处理)"]:::good -- "顺序高吞吐写入" --> KF["Kafka Topic:<br/>kubeforge-logs<br/>(3 分区 / 2 副本)"]:::buf
        KF -- "平稳拉取消费<br/>group: logstash-elfk" --> LS["Logstash<br/>(json + mutate ETL)"]:::buf
        LS -- "Bulk 批量入库" --> ES2["Elasticsearch 8.15.3<br/>(倒排索引全文检索)"]:::es
        ES2 --> KB["Kibana 8.15.3<br/>(Discover / KQL / ILM)"]:::es
    end
```

![日志洪峰来袭时 Kafka 缓冲削峰保护 Logstash / ES 免于雪崩背压流](../docs/images/20o_kafka_buffer_spike_protection_flow.png)

**看图导览与操作要点**：
- **上行直连雪崩链**：故障瞬间 50,000 条/秒 ERROR 堆栈直砸 ES Bulk 队列，直接触发 `429 EsRejectedExecutionException` 与 JVM Full GC，排障黄金窗口反而丢日志。
- **下行 Kafka 削峰链**：Filebeat 先用 `compression: gzip` 省下 `60%–80%` 带宽并轮询写入 `kubeforge-logs`（3 分区 / RF=2），靠磁盘蓄水池稳稳扛住数小时积压。
- **盯死黄金告警指标**：日常只需盯着 Kafka 消费者组 `logstash-elfk` 的 **Consumer Lag**；一旦持续上涨，先将 Logstash 扩容至与分区数相等（`replicas=3`）平滑消化。

### 1.2 EFK vs ELFK vs 第 09 册 PLG（Alloy + Loki）全面选型对比矩阵

很多初学者学完第 09 册的 Loki，又看到本册的 ELFK，最大的困惑就是：**“公司里到底用哪个？两者差在哪？”** 下表从 10 个真实架构维度一次讲透：

| 选型维度 | **EFK（Filebeat → ES → Kibana）** | **ELFK（本册：+ Kafka + Logstash）** | **PLG（第 09 册：Alloy → Loki → Grafana）** |
| --- | --- | --- | --- |
| **核心组件栈** | Filebeat + ES + Kibana | Filebeat + Kafka + Logstash + ES + Kibana | Grafana Alloy + Loki + Grafana |
| **索引哲学** | **全文倒排索引**（几乎每个词都建索引） | **全文倒排索引**（同左，清洗后结构化更规整） | **只索引低基数 Label**（如 `namespace`/`app`，正文压缩存块） |
| **内存与 JVM 占用** | **高**（仅单节点 ES+Kibana 就需 ~2–4 GiB） | **最高**（+Kafka/ZK + Logstash JVM，**本册仅 `logging-efk` 约 `requests 3.0 GiB / limits 6.3 GiB`**） | **极低**（Go 编写无 JVM，**Loki 单体仅 ~200–512 MiB**，省 5~10 倍内存！） |
| **磁盘存储成本** | 较高（原文 + 倒排索引 ≈ 原文 **1.2–2.0×**） | 较高（同左 + Kafka 临时留存磁盘） | **极低**（高度压缩 chunk ≈ 原文 **0.1–0.3×**，直存对象存储 S3/GCS/Ceph RGW） |
| **全文关键词检索** | **极快（毫秒级）**，适合模糊搜、复杂多字段聚合 | **极快（毫秒级）**，且支持复杂聚合仪表盘/安全审计 | 较慢（需先靠 Label 圈定时间窗，再线性扫描过滤正文） |
| **高基数字段风险** | 怕 **Mapping Explosion**（动态字段数量爆炸） | Logstash `target => "app"` 可提前收敛隔离字段 | **极怕高基数 Label**（绝不能把 `request_id`/`trace_id`/IP 做成 Label！） |
| **复杂 ETL 清洗能力** | 弱（需依赖 ES Ingest Pipeline） | **最强**（Logstash Grok/JSON/GeoIP/脱敏/多路分发） | 中等（依赖 Alloy River/OTel 管道正则/JSON 解析） |
| **抗日志风暴削峰** | 弱（Filebeat 仅本地小缓冲队列） | **最强**（Kafka 可扛数小时/数天积压，重启不丢） | 中等（依赖内存/WAL，大规模生产也可前挂 Kafka） |
| **运维复杂度** | 中高（分片、GC、ILM、水位线、升级） | **高**（需同时维护 Kafka + Logstash + ES 集群） | **低**（单二进制或简单微服务，与 Prometheus 共用 Grafana） |
| **最适用场景** | 中小型需全文检索、安全审计日志（SOC） | **大型金融/电商核心交易日志、强审计、高并发削峰、多下游分流** | **云原生 K8s 日常排障、预算敏感团队、指标日志一体化** |

> **大厂真实趋势（面试加分！）**：
> 很多云原生团队采用 **“双轨分层”**：日常海量微服务运行日志进 **Loki / ClickHouse / VictoriaLogs** 把账单砍掉 70%，只有 **核心交易流水、安全审计、风控与合规必须保留全文检索的日志** 才走 **ELFK**！而且采集端还可以把笨重的 Java Logstash 视情况替换成轻量的 **Fluent Bit**（C 语言，仅 ~15 MiB 内存）+ **ES Ingest Pipeline**，进一步降本。

![EFK vs ELFK vs PLG (Loki) 三大日志架构选型对决](../docs/images/20b_plg_loki_vs_elfk_architecture.png)

> **红框 ①②③ 导读**：① **左列 EFK 直连**：故障日志洪峰直砸 ES，极易触发 `429` 与 JVM Full GC；② **中列 ELFK（本册）**：加 Kafka 磁盘缓冲削峰 + Logstash 结构化 ETL，强审计与核心交易流水首选；③ **右列 PLG/Loki（第 09 册）**：只索引低基数 Label，内存省 5–10 倍、对象存储膨胀仅 `0.1–0.3×`，日常排障降本王者。

### 1.3 本册组件资源水位核算（确保不撑爆 `standard` `4C/16G`）

严格对齐 [`labs/07-efk-elfk/*`](../labs/07-efk-elfk/) 实测清单：

| 组件 | 类型 | 副本数 | `requests` (CPU / 内存) | `limits` (CPU / 内存) | JVM 堆设置 |
| --- | --- | :---: | :---: | :---: | --- |
| `elasticsearch` (`8.15.3`) | `StatefulSet` | 1 | `250m / 1536Mi` | `1500m / 2560Mi` | `-Xms1g -Xmx1g` |
| `kibana` (`8.15.3`) | `Deployment` | 1 | `150m / 512Mi` | `1000m / 1536Mi` | Node.js（自动） |
| `logstash` (`8.15.3`) | `Deployment` | 1 | `150m / 768Mi` | `1000m / 1536Mi` | `-Xms512m -Xmx512m` |
| `filebeat` (`8.15.3`) | `DaemonSet` | **2**（每节点 1） | `2 × (50m / 128Mi)` = `100m / 256Mi` | `2 × (300m / 384Mi)` = `600m / 768Mi` | Go（无 JVM） |
| **合计（`logging-efk`）** | — | **5 Pods** | **`650m / ~3.0 GiB`** | **`4100m / ~6.3 GiB`** | — |

> **关键依赖提醒**：ELFK 依赖第 15 册部署在 `middleware` 命名空间里的 **Kafka 3-Broker 集群**（额外约 `~2.5 GiB` 内存请求）。在推荐的 **`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，可分配 `~11.8 GiB`）** 节点池上，两者合计约 `~5.7 GiB` 稳稳跑通；如需叠加 `tracing`、`harbor` 或全栈 24 组件，请切到 **`fullstack`（`2 × n2-standard-4 Spot`，`8C/32G`）**。

![Filebeat -> Kafka -> Logstash -> ES 削峰数据流图](../docs/images/20c_filebeat_kafka_logstash_es_backpressure.png)

> **红框 ①②③ 导读**：① **红标 ①–②（采集软链坑与压缩）**：`/var/log/containers/*.log` 只是软链，必须只读挂整个 `/var/log`；Filebeat 启用 `gzip` 压缩直降 `60%–80%` 带宽；② **红标 ③（Kafka 削峰缓冲）**：`kubeforge-logs` 3 分区 / RF=2 顺序写磁盘扛住风暴，下游停机数小时数据不丢；③ **红标 ④–⑥（平稳入库与检索）**：Logstash 靠 `group_id` 可扩 3 副本并行消费，黄金告警指标是消费者 **Lag**。

![ELFK 五大组件在双 Worker 节点的物理放置、跨 NS 调用与 PVC 规划](../docs/images/20l_elfk_5components_pod_topology.png)

**看图导览与操作要点**：
- **跨命名空间资源账本**：`logging-efk`（5 Pod，请求约 `3.0 GiB` / 上限 `6.3 GiB`）与 `middleware` 里的 Kafka×3（约 `2.5 GiB`）同跑在 `standard`（`2 × e2-standard-2 Spot`，`4C/16G`）双 Worker 上，合计约 `~5.7 GiB`。
- **底部 DaemonSet 全节点覆盖**：`filebeat` 自动在每台 Worker 各跑 1 份，务必只读挂载整个 `/var/log`（避免软链失效）；`kafka-0/1/2` 放置与 `evidence/23` 实测对齐，单副本 ELFK Pod 为默认调度示意。
- **生产持久化改造边界**：实验用 `emptyDir` 方便清理，生产环境必须把 ES 改为 `volumeClaimTemplates` SSD PVC、Filebeat `data` 改为 `hostPath`，并至少扩至 3 个 ES 数据节点。

---

## 二、实战前置检查：确认第 15 册 Kafka `kubeforge-logs` 主题就绪

本册 Filebeat 与 Logstash 都通过 Kubernetes 集群内 **FQDN 域名** 访问第 15 册的 Kafka：
**`kafka.middleware.svc.cluster.local:9092`**（为什么不能只写 `kafka:9092`？因为 `filebeat` 和 `logstash` 住在 `logging-efk` 命名空间，而 Kafka 住在 `middleware` 命名空间，**跨命名空间访问必须带 `<service>.<namespace>.svc.cluster.local`！**）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 若尚未启动第 15 册中间件（Kafka + ZooKeeper），先启动它
kubectl -n middleware get pods || bash ~/k8s-learn-gcp/scripts/lab_profile.sh up middleware

# 2. 确认 Kafka Topic kubeforge-logs 已存在（若无则创建 3 分区 / 2 副本）
kubectl -n middleware exec kafka-0 -- kafka-topics --list \
  --bootstrap-server localhost:9092

# （可选）查看主题详情，核对分区与 ISR 同步副本状态
kubectl -n middleware exec kafka-0 -- kafka-topics --describe \
  --topic kubeforge-logs --bootstrap-server localhost:9092
```

对齐第 15 册真实证据 [`evidence/23-rabbitmq-kafka-zk.txt`](../evidence/23-rabbitmq-kafka-zk.txt)：

```text
Topic: kubeforge-logs	TopicId: zydI-jIGRuS_NM-h-KJFnQ	PartitionCount: 3	ReplicationFactor: 2	Configs: 
	Topic: kubeforge-logs	Partition: 0	Leader: 0	Replicas: 0,2	Isr: 0,2
	Topic: kubeforge-logs	Partition: 1	Leader: 2	Replicas: 2,1	Isr: 2,1
	Topic: kubeforge-logs	Partition: 2	Leader: 1	Replicas: 1,0	Isr: 1,0
{"msg":"hello-kafka-zk","ts":"2026-12-23"}
Processed a total of 1 messages
```

记住那条曾在第 15 册冒烟测试写入的 JSON 消息 **`{"msg":"hello-kafka-zk","ts":"2026-12-23"}`**！待会 Logstash 启用 `auto_offset_reset => "earliest"` 后，就会第一时间把它精准消费进 Elasticsearch 并在 Kibana Discover 中亮出来！

---

## 三、核心清单逐行精讲（仓库 `labs/07-efk-elfk/*` 全量 3 份 YAML）

### 3.1 Elasticsearch 8.15.3 + Kibana 8.15.3：[`elasticsearch-kibana.yaml`](../labs/07-efk-elfk/elasticsearch-kibana.yaml)

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: logging-efk
---
apiVersion: v1
kind: Service
metadata:
  name: elasticsearch
  namespace: logging-efk
spec:
  selector: { app: elasticsearch }
  ports:
    - { name: http, port: 9200, targetPort: 9200 }       # REST API / Kibana / Logstash 写入端口
    - { name: transport, port: 9300, targetPort: 9300 }  # 多节点 ES 内部选主与分片同步端口
---
apiVersion: apps/v1
kind: StatefulSet                                        # ES 有状态服务用 StatefulSet（稳定网络名与卷绑定）
metadata:
  name: elasticsearch
  namespace: logging-efk
spec:
  serviceName: elasticsearch
  replicas: 1
  selector:
    matchLabels: { app: elasticsearch }
  template:
    metadata:
      labels: { app: elasticsearch }
    spec:
      # [注意] 新手头号必死坑！Linux 默认 vm.max_map_count=65530，不调到 262144 ES 会直接拒绝启动！
      initContainers:
        - name: sysctl-vm-max-map-count
          image: busybox:1.36
          securityContext:
            privileged: true                             # 仅实验环境快捷写法；生产见下方安全替代！
          command: ["sh", "-c", "sysctl -w vm.max_map_count=262144"]
      containers:
        - name: elasticsearch
          image: docker.elastic.co/elasticsearch/elasticsearch:8.15.3
          env:
            - { name: discovery.type, value: single-node }      # 单节点实验跳过集群仲裁选主检查
            - { name: xpack.security.enabled, value: "false" }  # 实验免密；生产必须设为 true + TLS！
            - { name: ES_JAVA_OPTS, value: "-Xms1g -Xmx1g" }    # 堆内存黄金法则：Xms==Xmx！
          ports:
            - { containerPort: 9200, name: http }
            - { containerPort: 9300, name: transport }
          readinessProbe:
            httpGet: { path: /_cluster/health, port: 9200 }     # 就绪才接 Logstash/Kibana 流量
            initialDelaySeconds: 25
            periodSeconds: 10
          resources:
            requests: { cpu: 250m, memory: 1536Mi }             # 留足 512Mi+ 给 OS Page Cache（Lucene 加速核心！）
            limits: { cpu: 1500m, memory: 2560Mi }
          volumeMounts:
            - { name: es-data, mountPath: /usr/share/elasticsearch/data }
      volumes:
        - name: es-data
          emptyDir: {}                                          # 实验轻量用；生产必换 volumeClaimTemplates (SSD PVC)！
---
apiVersion: v1
kind: Service
metadata:
  name: kibana
  namespace: logging-efk
spec:
  selector: { app: kibana }
  ports:
    - { name: http, port: 5601, targetPort: 5601 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kibana
  namespace: logging-efk
spec:
  replicas: 1
  selector:
    matchLabels: { app: kibana }
  template:
    metadata:
      labels: { app: kibana }
    spec:
      containers:
        - name: kibana
          image: docker.elastic.co/kibana/kibana:8.15.3
          env:
            - { name: ELASTICSEARCH_HOSTS, value: "http://elasticsearch:9200" }
            - { name: I18N_LOCALE, value: "zh-CN" }             # 原生全中文界面！
          ports:
            - { containerPort: 5601, name: http }
          readinessProbe:
            httpGet: { path: /api/status, port: 5601 }
            initialDelaySeconds: 30
            periodSeconds: 10
          resources:
            requests: { cpu: 150m, memory: 512Mi }
            limits: { cpu: 1000m, memory: 1536Mi }
```

**三个必须吃透的内核级知识点**：
1. **为什么非设 `vm.max_map_count=262144` 不可？** Elasticsearch 底层是 Apache Lucene，它用 `mmap`（内存映射文件）把磁盘上的倒排索引段直接映射到进程虚拟地址空间以获得极速检索。Linux 默认允许一个进程最多拥有 `65,530` 个内存映射区域，索引一多就会直接 `OutOfMemoryError: Map failed`。因此 ES 启动自检遇到 `<262144` 会立刻退出保护自己！
   - **生产更安全替代**：若集群启用了 Pod Security Admission `restricted` 禁止 `privileged: true`，不要给 ES Pod 开特权！改为在节点启动模板（GKE `linuxNodeConfig.sysctls` 或 Node Pool 初始化脚本 / 特权节点调优 DaemonSet）里统一固化 `vm.max_map_count=262144`。
2. **ES 堆内存（`ES_JAVA_OPTS`）三大黄金法则**：
   - **`-Xms` 必须等于 `-Xmx`**：防止 JVM 运行期动态扩缩堆引发长时间 GC 停顿；
   - **堆大小绝不超过容器内存上限的 50%**：本例 `limits.memory=2560Mi`，堆设为 `1g`（40%），剩下的 `~1.5 GiB` 故意留给 Linux **Page Cache（文件页缓存）** 加速 Lucene 热索引读取（老手常犯把 2G 容器全给 JVM 堆的错，结果既 OOM 又变慢！）；
   - **生产大机器上堆大小绝不超过 `31GB`**：超出 `~31GB` 后 JVM **Compressed OOPs（压缩对象指针）** 失效，可用寻址反而倒退！
3. **`emptyDir` vs `volumeClaimTemplates`**：实验完要销毁集群，用 `emptyDir` 干净利落；生产中绝不能用 `emptyDir`（Pod 一重启所有历史日志瞬间清零），必须换成基于 `pd-ssd` / Ceph RBD 的持久卷模板！

![ES JVM 堆内存调优对照：-Xms/-Xmx <= 50% 容器上限 vs 设满引发 OOMKilled 137](../docs/images/20m_es_jvm_heap_oom_tuning_matrix.png)

**看图导览与操作要点**：
- **避开左列 `OOMKilled 137`**：把 `limits.memory=2560Mi` 全塞给 `-Xms/-Xmx` 会挤干堆外内存与 OS Page Cache，刚建索引就会被 Linux OOM Killer 击杀重启。
- **避开中列抖动与指针失效**：`-Xms != -Xmx` 会触发运行期扩缩堆 Full GC 抖动；生产大机单实例堆一旦超过 `~31GB`，JVM Compressed OOPs 失效反而降低可用寻址空间。
- **照抄右列黄金配比**：本仓库实配 `-Xms1g -Xmx1g`（占上限 `40% <= 50%`），留足 `~1.5 GiB` 给 OS Page Cache 加速 Lucene `mmap`；同法则下 Logstash 设 `-Xms512m -Xmx512m`（占 `33%`）。

### 3.2 Filebeat DaemonSet：[`filebeat-daemonset.yaml`](../labs/07-efk-elfk/filebeat-daemonset.yaml)

> **清单演进说明**：仓库最新版 `filebeat-daemonset.yaml` 已补充 **`ServiceAccount / ClusterRole / ClusterRoleBinding`（RBAC）+ `add_kubernetes_metadata`（自动富化 Pod/NS/Label）+ `hostPath` registry（持久化采集位点防重启重采）**；若想对比免 Kafka 直写 ES 精简架构，可参阅同目录 [`filebeat-efk-direct.yaml`](../labs/07-efk-elfk/filebeat-efk-direct.yaml)。下方展示最核心的 `ConfigMap + DaemonSet` 主体结构供逐行理解：

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: filebeat-config
  namespace: logging-efk
data:
  filebeat.yml: |
    filebeat.inputs:
      - type: filestream                        # 8.x 推荐输入（替代已弃用的 type: log）
        id: kubeforge-containers                # 唯一输入 ID，用于记录采集偏移量 Registry
        paths:
          - /var/log/containers/*kubeforge*.log # 仅采 kubeforge 业务日志，避免控制面噪声淹没实验 ES
        parsers:
          - container: ~                        # 自动剥离 containerd/CRI 日志头（时间戳/stdout/F 标记）
    processors:
      - add_host_metadata: ~                    # 自动补充节点主机名、OS、架构
      - add_fields:
          target: cluster
          fields:
            name: k8s-learn-gke                 # 打上集群标签，便于多集群汇入同一 ES 时按集群过滤
    # ELFK 削峰模式：输出到 Kafka！（若切换为简单直连 EFK，注释此段并解开下面注释即可）
    output.kafka:
      hosts: ["kafka.middleware.svc.cluster.local:9092"]   # 跨命名空间 FQDN！
      topic: "kubeforge-logs"
      partition.round_robin:
        reachable_only: false                   # 轮询分散到 3 个 Kafka 分区，避免单分区热点
      required_acks: 1                          # Leader 落盘即确认（兼顾性能与可靠性；金融强一致用 -1/all）
      compression: gzip                         # 开启 gzip 压缩，网络带宽直降 60%~80%！
      max_message_bytes: 1000000                # 单条上限 ~1MB，与 Kafka broker 默认上限对齐防拒收
    # 简单直连 EFK 备用模式：
    # output.elasticsearch:
    #   hosts: ["http://elasticsearch.logging-efk.svc.cluster.local:9200"]
    #   index: "kubeforge-efk-%{+yyyy.MM.dd}"
---
apiVersion: apps/v1
kind: DaemonSet                                 # 确保集群每台 Worker 节点自动跑 1 个采集 Agent
metadata:
  name: filebeat
  namespace: logging-efk
spec:
  selector:
    matchLabels: { app: filebeat }
  template:
    metadata:
      labels: { app: filebeat }
    spec:
      terminationGracePeriodSeconds: 15         # 滚动升级时留 15s 刷新尾巴缓冲区与偏移量
      containers:
        - name: filebeat
          image: docker.elastic.co/beats/filebeat:8.15.3
          args: ["-c", "/etc/filebeat.yml", "-e"]   # -e 把 Filebeat 自身日志打到 stderr，方便 kubectl logs 排查
          securityContext:
            runAsUser: 0                        # 宿主机 /var/log/pods 文件通常属 root 只读
          volumeMounts:
            - { name: config, mountPath: /etc/filebeat.yml, subPath: filebeat.yml, readOnly: true }
            - { name: varlog, mountPath: /var/log, readOnly: true }      # [注意] 必须挂载整个 /var/log！
            - { name: data, mountPath: /usr/share/filebeat/data }        # 保存采集位点 Registry
          resources:
            requests: { cpu: 50m, memory: 128Mi }
            limits: { cpu: 300m, memory: 384Mi }
      volumes:
        - name: config
          configMap: { name: filebeat-config }
        - name: varlog
          hostPath: { path: /var/log }
        - name: data
          emptyDir: {}                          # 生产必改 hostPath /var/lib/filebeat-data，防重启重复全量采集！
```

> **超级隐蔽的容器软链大坑（90% 新手踩过！）**：
> 在 GKE `UBUNTU_CONTAINERD` 节点上，`/var/log/containers/*.log` 其实不是真实文件，而是**软链接（symlink）**，真正的数据文件藏在 `/var/log/pods/<ns>_<pod>_<uid>/<container>/0.log`！如果你只挂载 `hostPath: /var/log/containers`，Filebeat 顺着软链找过去就是死链，**采集行数永远是 0 且几乎不报错！** 所以必须完整挂载整个 **`/var/log`**（`readOnly: true`）。

### 3.3 Logstash 清洗管道：[`logstash-pipeline.yaml`](../labs/07-efk-elfk/logstash-pipeline.yaml)

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: logstash-config
  namespace: logging-efk
data:
  logstash.conf: |
    input {
      kafka {
        bootstrap_servers => "kafka.middleware.svc.cluster.local:9092"
        topics => ["kubeforge-logs"]
        group_id => "logstash-elfk"             # 消费者组！扩容 replicas=3 时 3 个 Pod 自动分摊 3 个分区！
        auto_offset_reset => "earliest"         # 首次启动从最早偏移量消费（不漏掉启动前的积压消息！）
        codec => json                           # 直接把 Kafka 顶层 JSON 消息解成结构化字段
      }
    }
    filter {
      # 处理 Filebeat 包裹后的容器日志：真正的业务 JSON 嵌在 [message] 字符串里
      if [message] =~ /^\{.*\}$/ {
        json {
          source => "message"
          target => "app"                       # 放入 app.* 子对象！防止业务随意加字段污染顶层 ES Mapping！
          skip_on_invalid_json => true          # 偶发非 JSON 堆栈文本也不崩管道
        }
      }
      mutate {
        # 盖上专属管道水印，一眼确认某条文档确确实实走过了 ELFK 全链路！
        add_field => { "pipeline" => "filebeat-kafka-logstash-es" }
      }
    }
    output {
      elasticsearch {
        hosts => ["http://elasticsearch.logging-efk.svc.cluster.local:9200"]
        index => "kubeforge-logs-%{+YYYY.MM.dd}"   # 按 UTC 日期滚动建索引，便于后期按天清理过期数据
      }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: logstash
  namespace: logging-efk
spec:
  replicas: 1                                   # 高峰期可直接 scale 到 3（对齐 Topic 3 分区实现 3 倍并行！）
  selector:
    matchLabels: { app: logstash }
  template:
    metadata:
      labels: { app: logstash }
    spec:
      containers:
        - name: logstash
          image: docker.elastic.co/logstash/logstash:8.15.3
          env:
            - { name: LS_JAVA_OPTS, value: "-Xms512m -Xmx512m" }
            - { name: XPACK_MONITORING_ENABLED, value: "false" }   # 实验关闭自身监控上报省内存与噪声
          volumeMounts:
            - { name: conf, mountPath: /usr/share/logstash/pipeline/logstash.conf, subPath: logstash.conf }
          resources:
            requests: { cpu: 150m, memory: 768Mi }
            limits: { cpu: 1000m, memory: 1536Mi }
      volumes:
        - name: conf
          configMap: { name: logstash-config }
```

> **双层解析精妙设计（看懂就不晕！）**：
> - 如果某条消息直接是 `{"msg":"hello-kafka-zk","ts":"2026-12-23"}`（如 Kafka 冒烟测试写入），**`input { codec => json }`** 直接把它解析为顶层字段 `msg`、`ts`（同时 Logstash 8.x ECS 兼容模式会把原始 JSON 字符串备份到 `event.original`）；
> - 如果某条消息来自 **Filebeat**，顶层是 Filebeat 封装的信封（含 `host`、`cluster`、`kubernetes` 和字符串字段 `message`），此时 **`filter { if [message] =~ /^\{.*\}$/ }`** 就会触发二次解析，把 `kubeforge-go` 的业务 JSON 安全收纳到 **`app.trace_id`、`app.status`、`app.latency_ms`** 等子字段里，既规整又避免 **Mapping Explosion（字段爆炸）**！

![Logstash 清洗管道双层 JSON 解析 YAML 解剖](../docs/images/20d_logstash_grok_json_filter_anatomy.png)

> **红框 ①②③ 导读**：① **编号 ①（跨 NS 消费）**：必须写 `kafka.middleware.svc.cluster.local:9092`，`auto_offset_reset => "earliest"` 不漏掉启动前积压消息；② **编号 ②（`target => "app"` 防爆炸）**：将 `[message]` JSON 隔离到 `app.*` 子对象并开启 `skip_on_invalid_json` 防堆栈崩溃；③ **编号 ③–④（水印与日索引）**：盖上 `pipeline=filebeat-kafka-logstash-es` 水印后写入 `kubeforge-logs-%{+YYYY.MM.dd}`。

---

## 四、一键部署与真实云端证据判读（对齐 `evidence/28-elfk-pipeline.txt`）

### 4.1 一键拉起 ELFK 全家桶

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 一键部署 Elasticsearch -> Kibana -> Logstash -> Filebeat
bash ~/k8s-learn-gcp/scripts/lab_profile.sh up efk

# 2. 按顺序等待核心组件就绪（首次拉取 Elastic 镜像约 2~3 分钟）
kubectl -n logging-efk rollout status sts/elasticsearch --timeout=240s
kubectl -n logging-efk rollout status deploy/kibana --timeout=240s
kubectl -n logging-efk rollout status deploy/logstash --timeout=180s
kubectl -n logging-efk rollout status ds/filebeat --timeout=120s

# 3. 检查全部 5 个 Pod 状态与集群健康度
kubectl -n logging-efk get pods -o wide
kubectl -n logging-efk exec sts/elasticsearch -- curl -s 'http://localhost:9200/_cluster/health?pretty'
kubectl -n logging-efk exec sts/elasticsearch -- curl -s 'http://localhost:9200/_cat/indices?v'
kubectl -n logging-efk exec sts/elasticsearch -- curl -s 'http://localhost:9200/kubeforge-logs-*/_search?size=1&pretty'
```

![启动 ELFK 五组件并逐跳验收文档流进 Kibana 的四步 SOP](../docs/images/20n_elfk_bringup_verify_step.png)

**看图导览与操作要点**：
- **第 1–2 步先依赖后顺序**：先确认 `middleware` 里的 `kubeforge-logs` 主题在线，再跑 `lab_profile.sh up efk` 并按序等待 `elasticsearch -> kibana -> logstash -> filebeat` 全部 `5/5 Running`。
- **第 3 步逐跳排查不盲等**：依次核验 Filebeat `harvester` 计数、Kafka `logstash-elfk` 消费组 Lag 与 ES `_cat/indices`，哪一跳断流一眼锁定。
- **第 4 步核对端到端水印**：通过 `port-forward svc/kibana 15601:5601` 打开 Kibana `:15601` 搜索 `pipeline : "filebeat-kafka-logstash-es"`，确认文档走完完整链路。

### 4.2 真实 ES 健康度输出与 **`yellow` 揭秘**

以下输出完整摘自真实证据 [`evidence/28-elfk-pipeline.txt`](../evidence/28-elfk-pipeline.txt)：

```json
{
  "cluster_name" : "docker-cluster",
  "status" : "yellow",
  "timed_out" : false,
  "number_of_nodes" : 1,
  "number_of_data_nodes" : 1,
  "active_primary_shards" : 30,
  "active_shards" : 30,
  "relocating_shards" : 0,
  "initializing_shards" : 0,
  "unassigned_shards" : 1,
  "delayed_unassigned_shards" : 0,
  "number_of_pending_tasks" : 0,
  "number_of_in_flight_fetch" : 0,
  "task_max_waiting_in_queue_millis" : 0,
  "active_shards_percent_as_number" : 96.7741935483871
}
```

**新手看到 `"status" : "yellow"` 别慌！这完全正常，而且是面试必考经典题**：

对照下面真实 `_cat/indices?v` 表格一眼看穿根因：

```text
health status index                                                      pri rep docs.count store.size
green  open   .internal.alerts-transform.health.alerts-default-000001      1   0          0       227b
...（其余 13 个 .internal.* / .kibana-* 系统索引均为 pri=1, rep=0，全部 green）...
yellow open   kubeforge-logs-2026.12.22                                    1   1          1      7.5kb
```

- **原因**：Elasticsearch 默认给新建业务索引分配 **`pri=1, rep=1`**（1 个主分片 + 1 个副本分片）。为了防止单点故障（主副在同一台机器挂了全丢），**ES 硬规定同一个分片的主与副绝不能放在同一台节点上**。当前实验只有 **`number_of_data_nodes: 1`**，那 **1 个副本分片找不到第二台机器安放**，于是成为 **`unassigned_shards: 1`**（`30/31 = 96.77%`），集群状态变 **`yellow`（主分片全健康可读可写，仅无副本容灾）**！
- **实验环境一键变 `green`**：
  ```bash
  kubectl -n logging-efk exec sts/elasticsearch -- curl -X PUT \
    "http://localhost:9200/kubeforge-logs-*/_settings" \
    -H 'Content-Type: application/json' -d '{"index":{"number_of_replicas":0}}'
  ```
- **生产环境解法**：至少部署 **`3` 个数据节点**（主分片与副本分片天然跨节点、跨可用区散落），严禁在生产设 `number_of_replicas: 0`！

![【集群实拍标注】Kibana 8.15.3 Dev Tools Console 交互式 ES REST 查询编辑器](../docs/images/20i_real_kibana_devtools_indices.png)

**实拍点按与核验要点（直查 Elasticsearch DSL）**：
- **入口路径**：在全中文 Kibana `8.15.3`（`http://127.0.0.1:15601`）左侧菜单进入 **`开发工具 -> 控制台`**，同排提供 **`Search Profiler`**、**`Grok Debugger`** 与 **`Painless 实验室`** 调试工具。
- **即开即查**：左窗直接输入 `GET _cat/indices?v&s=store.size:desc` 或 `GET /kubeforge-logs-*/_search`（如图中预置 `PUT /my-index`、`POST`、`GET` 示例），点击行首执行按钮或 `Ctrl+Enter` 即在右窗返回 JSON。
- **与下图对照**：下方**字段与结构拆解图**进一步展开按 `app.path.keyword` 统计 Top 5 报错接口的完整 ES DSL 聚合模板与单节点 `yellow` 判定示例。

![Kibana Dev Tools (:15601) 执行 _cat/indices 与 ES DSL 聚合查询（字段与结构拆解图）](../docs/images/20i_kibana_devtools_es_dsl_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**：
- **告别繁琐终端转义**：在 Kibana 深色 `Management -> Dev Tools -> Console` 中直接发 `GET _cat/indices?v&s=store.size:desc`，自带路径与 JSON 补全，按 `Ctrl+Enter` 秒级执行。
- **统计聚合务必加 `size: 0`**：用 ES DSL 按 `app.path.keyword` 统计 Top 5 报错接口时只返回聚合桶不拉明细文档，既快又省内存。
- **看懂 `yellow` 并慎用写接口**：右窗实测行 `pri=1, rep=1` 印证单节点正常 `yellow`；实验免密模式下才允许直接 `PUT _settings` 改副本为 `0`，生产必须开启认证与审计。

### 4.3 真实入库文档逐字段解剖（含溯源诚实说明！）

摘自 [`evidence/28-elfk-pipeline.txt`](../evidence/28-elfk-pipeline.txt) 的真实 `_search` 命中结果：

![evidence/28 Elasticsearch 真实入库文档红框标注](../docs/images/20e_live_es_indexed_doc_evidence_annotated.png)

> **红框 ①②③ 导读**：① **红框 ①（`took: 2ms` 检索）**：1/1 主分片查询成功无失败，单节点因副本无法异机放置故集群呈正常 `yellow`；② **红框 ②（索引与 `_id`）**：文档落入 UTC 按日索引 `kubeforge-logs-2026.12.22`；③ **红框 ③（管道水印与原文审计）**：`msg: "hello-kafka-zk"`、`event.original` 原文及水印 `pipeline: "filebeat-kafka-logstash-es"` 三重证实走通完整削峰链路。

```json
{
  "_index" : "kubeforge-logs-2026.12.22",
  "_id" : "bF-Hn6IBHlIQlctUJKrG",
  "_score" : 1.0,
  "_source" : {
    "msg" : "hello-kafka-zk",
    "event" : {
      "original" : "{\"msg\":\"hello-kafka-zk\",\"ts\":\"2026-12-23\"}"
    },
    "@version" : "1",
    "ts" : "2026-12-23",
    "pipeline" : "filebeat-kafka-logstash-es",
    "@timestamp" : "2026-12-22T20:52:41.912542513Z"
  }
}
```

| 字段名 | 实测真实值 | 谁生成的 & 代表什么含义 |
| --- | --- | --- |
| `_index` | `kubeforge-logs-2026.12.22` | Logstash `output.elasticsearch` 按 UTC 当天自动创建（`docs.count=1, store.size=7.5kb`） |
| `_id` | `bF-Hn6IBHlIQlctUJKrG` | Elasticsearch 自动生成的全局唯一文档 ID |
| `msg` | `"hello-kafka-zk"` | Kafka 冒烟消息经 Logstash `codec => json` 直接提取出的顶层业务字段 |
| `ts` | `"2026-12-23"` | 业务自带的日期字段（Kibana 自动识别为 `date` 类型，显示 `12月 23, 2026 @ 00:00:00.000`） |
| `event.original` | `"{\"msg\":\"hello-kafka-zk\",\"ts\":\"2026-12-23\"}"` | Logstash 8.x ECS 兼容模式自动保留的原始报文字符串，方便审计对账与回溯 |
| `@version` | `"1"` | Logstash 事件模型版本号 |
| **`pipeline`** | **`"filebeat-kafka-logstash-es"`** | **`logstash.conf` 里 `mutate { add_field }` 盖上的管道水印，证实经过完整 Kafka → Logstash → ES 链路！** |
| `@timestamp` | `"2026-12-22T20:52:41.912542513Z"` | Logstash 消费该消息并构建事件的 UTC 纳秒级时间戳（Kibana 时间轴默认按此聚合！） |

> **严谨溯源说明**：本轮实测窗口里尚未产生新的 `kubeforge-go` 容器访问流量（`kubeforge-go` 部署在另一轮核心栈），因此当前 `kubeforge-logs-2026.12.22` 命中的这 1 条样本是由 **第 15 册 Kafka 冒烟测试写入 `kubeforge-logs` 主题的消息**，被 Logstash 以 `group_id => "logstash-elfk"` + `auto_offset_reset => "earliest"` 从 Kafka **原样实时消费、打标入库**。若你在集群里同时运行 `kubeforge-go`，Filebeat 也会把 `/var/log/containers/*kubeforge*.log` 持续推入同一主题，经 `filter.json` 解析到 `app.*` 子对象！

---

## 五、Kibana Discover 实测入库与红框标注图导读

### 5.1 通过加密隧道打开 Kibana 并创建 Data View

> **一键推荐**：本机可直接运行 `powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User <VM_USER> -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn" -WithOptionalPorts` 统一转发 Kibana **`15601 -> 5601`**（与全套截图及端口表一致！）。

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n logging-efk port-forward --address 127.0.0.1 svc/kibana 15601:5601 >/tmp/pf-kibana.log 2>&1 &
```

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --format='value(networkInterfaces[0].accessConfigs[0].natIP)'
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N -L 15601:127.0.0.1:15601 "<VM_USER>@${MGR_IP}"
```

浏览器打开 **`http://127.0.0.1:15601`**（全中文界面！）→ 左侧菜单 **`Stack Management（堆栈管理）→ Data Views（数据视图）→ 创建数据视图`**：
- **名称**：`kubeforge-logs`
- **索引模式**：`kubeforge-logs-*`（通配符自动覆盖未来每天新建的按日索引！）
- **时间戳字段**：`@timestamp`

保存后点左上角菜单进入 **`Analytics → Discover`** 即可看到真实入库文档！

![【集群实拍标注】Kibana 8.15.3 Stack Management 数据视图管理入口与左侧数据菜单](../docs/images/20g_real_kibana_dataviews.png)

**实拍点按与核验要点（首次无索引时的引导态）**：
- **入口路径**：访问 `127.0.0.1:15601` 后展开左上角菜单，点击 **`Stack Management -> 数据视图`**；左侧「数据」分组完整集成 `索引管理`、`索引生命周期策略`、`数据集质量`、`拍取快照并还原` 与 `汇总/打包作业`。
- **核验步骤**：尚未导入样本时页面会提示“准备试用 Kibana? 首先，您需要数据。”；当 `kubeforge-logs-YYYY.MM.DD` 有数据落盘后，点下方「检查新数据」或手动新建通配符视图即可。
- **与下图对照**：下方**字段与结构拆解图**完整展示了填入 `kubeforge-logs-*` 与 `@timestamp` 并命中预览索引后的创建表单结构。

![Kibana 8.15 (:15601) 创建 kubeforge-logs-* Data View 索引视图（字段与结构拆解图）](../docs/images/20g_kibana_data_view_create_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**：
- **对齐仓库统一端口 `:15601`**：无论是使用 `scripts/tunnel_helper.ps1 -WithOptionalPorts` 还是上节手动转发 `15601:5601`，统一通过 `http://127.0.0.1:15601` 访问全中文 Kibana，与全部截图严格一致。
- **必须填写通配符 `kubeforge-logs-*`**：Logstash 按 UTC 天级滚动创建索引，通配符会自动覆盖未来每天新建的按日索引；右侧实时预览命中 `1 个已命中` 即代表匹配正确。
- **绑定 `@timestamp` 时间字段**：Kibana 8.x 已将旧版 Index Pattern 更名为 Data View，保存后即刻支撑 Discover 直方图时间窗缩放。

### 5.2 真实 Kibana Discover 截图：红框 ①→②→③ 导读

![Kibana Discover 实测入库](../docs/images/20a_efk_kibana_discover_annotated.png)

**红框 ①→②→③ 逐项精读**：

1. **红框 ①（Kibana Data View：`kubeforge-logs-*` 索引视图）**：
   - 左上角蓝色下拉框选中了 **`kubeforge-logs`** 数据视图，下方「可用字段 `6`」清晰列出 ES 自动映射出来的 6 个可检索字段：`@timestamp`、`@version`、`event.original`、`msg`、`pipeline`、`ts`（外加 `元数据 4`：`_id`、`_index`、`_score`、`_ignored`）。
   - 点开任意字段名即可看到该字段 Top-5 分布，点「`+`」号能把它变成表格独立列！
2. **红框 ②（日志时序直方图 — 过去 15 分钟）**：
   - 展示时间窗 `Dec 22, 2026 @ 20:38:12.337 - Dec 22, 2026 @ 20:53:12.337`（时间间隔 **`自动 - 30 秒`**）。
   - 在 `20:52:30` 桶位亮起一根绿色柱体（高度 `1`），精准对齐文档的 `@timestamp: 20:52:41.912` —— **真实生产遇故障时，这根柱子会突然蹿高几十倍，框选尖峰时间段就能秒级缩小排查范围！**
3. **红框 ③（真实入库文档：标记 `pipeline=filebeat-kafka-logstash-es`）**：
   - 清晰显示时间 `12月 22, 2026 @ 20:52:41.912`、`_id bF-Hn6IBHlIQlctUJKrG`、`_index kubeforge-logs-2026.12.22`、`msg hello-kafka-zk`、`pipeline filebeat-kafka-logstash-es`、`ts 12月 23, 2026 @ 00:00:00.000` 以及原始 `event.original`。
   - **顺带留意右下角黄色弹窗**：`您的空间 / 您的数据并非安全无忧` —— 这正是 Kibana 在贴心提醒我们实验里设了 `xpack.security.enabled: "false"`，**生产部署千万别点“忽略”，务必开启账号认证 + TLS + RBAC 最小权限！**

### 5.3 Kibana 高频 KQL（Kibana Query Language）排查速查表

| 排查场景 | KQL 查询语句（粘贴进 Discover 顶部搜索框） | 说明 |
| --- | --- | --- |
| 精确查管道水印 | `pipeline : "filebeat-kafka-logstash-es"` | 校验文档是否走完 ELFK 全链路 |
| 全文关键词模糊查 | `msg : *kafka*` | 仅建议带前缀时谨慎使用通配符 |
| 查全部 5xx 错误 | `app.status >= 500` | 针对 Filebeat→Logstash `target=>"app"` 的业务日志 |
| 查高延迟慢请求 | `app.latency_ms > 500 and app.method : "GET"` | 定位拖垮 P99 的慢接口 |
| 排除健康检查噪声 | `not (app.path : "/healthz" or app.path : "/readyz")` | 秒清探针刷屏 |
| 按版本对比金丝雀 | `app.version : "v2.2.0-canary" and app.level : "error"` | 验证新版本是否引入报错 |
| 按单条链路跟踪 | `app.trace_id : "<32位trace_id>"` | 全站还原一次请求跨服务完整日志！ |
| 按节点/集群筛选 | `cluster.name : "k8s-learn-gke" and host.name : *hppv*` | 怀疑某台 Node 异常时定向查 |
| 检查 JSON 解析失败 | `_exists_ : app.status` / `not _exists_ : app.status` | 筛出非结构化 panic/stack trace 文本 |
| 组合条件排障 | `app.level : ("error" or "warn") and not app.path : "/metrics"` | 值班大盘首选过滤模板 |

![【集群实拍标注】Kibana 8.15.3 分析检索欢迎页（:15601 接入数据视图后进入 Discover KQL）](../docs/images/20h_real_kibana_discover_kql.png)

**实拍点按与核验要点（区分空载欢迎态与入库态）**：
- **当前画面说明**：全新拉起的 Kibana `8.15.3`（`:15601`）在尚未创建 Data View / 接入集成时默认展示「欢迎使用分析！」引导页。
- **衔接 Discover 操作**：完成上节 `kubeforge-logs-*` 数据视图绑定（或点击图中「添加集成」接入日志）后，即可进入上方 `20a` 实测入库视图执行 KQL 检索。
- **与下图对照**：下方**字段与结构拆解图**拆解了接入日志后的 KQL 过滤框、柱状图尖峰拖选与字段列固定布局。

![Kibana Discover (:15601) 使用 KQL 检索 status >= 500 与字段筛选（字段与结构拆解图）](../docs/images/20h_kibana_discover_kql_search_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**：
- **组合条件精准降噪**：顶部 KQL 搜索栏输入 `app.status >= 500 and not app.path : "/healthz"`，先筛出真实业务 5xx 并秒清探针日志刷屏。
- **框选柱图尖峰直击故障窗**：直接在时序直方图上鼠标拖选突然蹿高的柱体（如示例 `15:10`），无需手动敲起止时间戳。
- **固定关键列并串联链路**：点左侧字段旁的「`+`」号固定 `app.level/status/path/trace_id` 为表格列，复制 `app.trace_id` 即可跳往第 21 册追踪全链路；无业务流量时可先搜 `pipeline` 水印验真。

---

## 六、`trace_id` 串联排障工作流（对齐 `kubeforge-go:v2.2.0` 真实代码！）

单纯堆日志没法定位微服务故障——**真正值班 3 分钟破案靠的是 Metrics → Logs → Traces 三位一体串联！**

### 6.1 真实源码剖析：[`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go) 如何打日志与传递 `trace_id`？

我们的后端 `kubeforge-go:v2.2.0` 原生实现了跨协议 `trace_id` 提取函数（兼容 **W3C `traceparent`**、**Apache SkyWalking `sw8`** 与自定义 **`X-Trace-ID`**！）：

```go
// 摘自 app-go/cmd/server/main.go（第 163-183 行）
func extractTraceID(h http.Header) string {
    if tp := strings.TrimSpace(h.Get("traceparent")); tp != "" {
        parts := strings.Split(tp, "-")
        if len(parts) == 4 && len(parts[1]) == 32 {
            return strings.ToLower(parts[1])   // 提取 W3C 32 位 hex trace-id
        }
    }
    if sw8 := strings.TrimSpace(h.Get("sw8")); sw8 != "" {
        parts := strings.Split(sw8, "-")
        if len(parts) >= 2 {
            if raw, err := base64.StdEncoding.DecodeString(parts[1]); err == nil && len(raw) > 0 {
                return string(raw)             // 提取 SkyWalking Base64 traceId
            }
        }
    }
    if x := strings.TrimSpace(h.Get("X-Trace-ID")); x != "" {
        return x
    }
    return randomHex(16)                       // 入口未传时自动生成 32 位随机 hex
}
```

每条 HTTP 请求结束后，`withObservability` 中间件会自动向 `stdout` 吐出一条标准单行 JSON（同时把 `X-Request-ID` 和 `X-Trace-ID` 写回响应头，方便前端/用户截图报障！）。下面是真实日志格式参考 [`evidence/17-v2-json-logs.txt`](../evidence/17-v2-json-logs.txt)（`v2.0.0` 实测；`v2.2.0` 在此基础上新增了 `trace_id` 字段）：

```json
{"git_sha":"gitops200","latency_ms":0,"level":"error","method":"GET","path":"/api/items","request_id":"714b6249704fcc46","status":500,"timestamp":"2026-12-22T15:10:14.509536999Z","version":"v2.0.0"}
```

当 `v2.2.0` 日志经 Filebeat → Kafka → Logstash `json { target => "app" }` 入库 ES 后，字段会规整落在：
`app.timestamp`、`app.level`、`app.request_id`、`app.trace_id`、`app.method`、`app.path`、`app.status`、`app.latency_ms`、`app.version`、`app.git_sha`！

### 6.2 标准 SRE 四步跨平台排障闭环

```mermaid
flowchart LR
    S1["1. Grafana / Alertmanager<br/>发现 kubeforge 5xx 飙升至 38%<br/>(记下故障时间窗)"] --> S2["2. Kibana Discover<br/>框选时间窗 + KQL:<br/>app.status >= 500"]
    S2 --> S3["3. 提取任意报错日志的<br/>app.trace_id & app.request_id<br/>全局搜索该 trace_id"]
    S3 --> S4["4. 跳往第 21 册 SkyWalking UI<br/>按同一 traceId 打开 Span 瀑布图<br/>精确看哪一跳超时/报错!"]
```

**亲手制造一条带 `trace_id` 的测试请求**（若 `kubeforge-go:v2.2.0` 已在运行）：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 携带标准 W3C traceparent 访问，并打印响应头核对 X-Trace-ID！
curl -i -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01" \
  "http://<INGRESS_OR_SVC>/api/items"
# 回到 Kibana Discover 搜：app.trace_id : "4bf92f3577b34da6a3ce929d0e0e4736"
```

![Kibana 可视化错误日志大盘 (:15601) 级别柱状图 / Top 路径 / 状态码分布（字段与结构拆解图）](../docs/images/20k_kibana_error_log_dashboard_webui.png)

**字段与结构拆解图导读**：
- **一屏浓缩核心故障态势**：把 `app.level` 柱状图、Top 报错接口路径与 HTTP 状态码分布拼成值班大盘，先对齐 Grafana 告警起止时间窗确认真实 5xx 占比。
- **点击柱体全局联动下钻**：在 Kibana Lens 中单击 `ERROR` 柱体即可下发全局过滤条件，下方表格同步只显示 Error 级接口与版本号（如迅速揪出 `v2.2.0-canary`）。
- **带着过滤条件直达 trace**：从大盘回跳 Discover 复制高发路径样本的 `app.trace_id`，无缝衔接第 21 册 SkyWalking Span 瀑布图。

---

## 七、生产级护城河：ILM 索引生命周期管理与 ES 磁盘防爆

**没有配 ILM 的 Elasticsearch，本质上就是一颗随时会炸的定时炸弹！** 一旦索引只写不删，磁盘早晚飙到 95% 锁死整个集群。

### 7.1 ILM 五阶段生命周期（Hot → Warm → Cold → Frozen → Delete）

```mermaid
flowchart LR
    classDef hot fill:#3a1428,stroke:#ec4899,stroke-width:2px,color:#fce7f3
    classDef warm fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef cold fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef frz fill:#0b2b36,stroke:#06b6d4,stroke-width:2px,color:#cffafe
    classDef del fill:#1f2937,stroke:#6b7280,stroke-width:2px,color:#e5e7eb

    H["Hot 热层 (0–3d)<br/>介质: 高速 NVMe/SSD<br/>行为: 积极写入 + 高频查询<br/>触发: 30GB 或 1d Rollover"]:::hot
    W["Warm 温层 (3–14d)<br/>介质: 大容量 SSD/HDD<br/>行为: 只读 + forcemerge(1)<br/>动作: 降副本省空间"]:::warm
    C["Cold 冷层 (14–30d)<br/>介质: 廉价 HDD / 快照<br/>行为: 罕见低频排查<br/>动作: searchable snapshot"]:::cold
    F["Frozen 冻结层 (30–180d)<br/>介质: S3 / GCS / Ceph RGW<br/>行为: 按需拉取元数据<br/>场景: 金融/审计长期合规"]:::frz
    D["Delete 删除层 (>30d)<br/>介质: 彻底释放<br/>行为: 安全删除整索引<br/>避坑: 远超只读水位 95%!"]:::del

    H -- "Rollover" --> W -- "Shrink/Migrate" --> C -- "Mount Snapshot" --> F -- "Expire" --> D
```

| 阶段 | 存储介质 | 分片行为 | 典型保留周期（电商参考） |
| --- | --- | --- | --- |
| **Hot（热）** | 高速 NVMe/SSD | 积极写入 + 高频查询；达 `30GB` 或 `1d` 执行 `rollover` | `0–3 天` |
| **Warm（温）** | 大容量 SSD/HDD | 只读不再写入；可 `forcemerge` 合并段、降副本省空间 | `3–14 天` |
| **Cold（冷）** | 廉价 HDD / 快照 | 罕见排查；可转 `searchable snapshot`（降 50% 存储） | `14–30 天` |
| **Frozen（冻结）** | 对象存储（GCS/S3/Ceph RGW） | 仅挂元数据按需拉取，成本接近冷备份 | `30–180 天`（合规要求） |
| **Delete（删除）** | — | 自动安全删除过期索引，彻底释放空间 | `>30 天`（或合规到期后） |

### 7.2 可直接落地的 ILM 策略模板（对应 [`labs/07-efk-elfk/ilm-policy.json`](../labs/07-efk-elfk/ilm-policy.json)，勿直接误删实验数据）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 通过 ES REST API 创建 30 天自动滚转与过期删除策略
kubectl -n logging-efk exec sts/elasticsearch -- curl -X PUT \
  "http://localhost:9200/_ilm/policy/kubeforge-logs-ilm" \
  -H 'Content-Type: application/json' -d '{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": { "max_primary_shard_size": "30gb", "max_age": "1d" }
        }
      },
      "warm": {
        "min_age": "3d",
        "actions": {
          "forcemerge": { "max_num_segments": 1 },
          "readonly": {}
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": { "delete": {} }
      }
    }
  }
}'
```

> **分片黄金大小法则**：单主分片控制在 **`10–50 GiB`** 最健康！几 KB 的小索引建几十个主分片是灾难（会吃光堆内存维护元数据）；单分片超过 `100 GiB` 会导致恢复和迁移极慢。

![【集群实拍标注】Kibana Stack Management 8.15.3 总览与索引生命周期策略（ILM）入口](../docs/images/20j_real_kibana_ilm.png)

**实拍点按与核验要点**：
- **入口路径**：在 `:15601` 左侧导航进入 **`Stack Management 8.15.3`**，从左侧「数据」栏点击 **`索引生命周期策略`**（`ILM`）即可图形化查看与编辑滚动清理策略。
- **与 API 联动**：通过本节 `PUT _ilm/policy/kubeforge-logs-ilm` 创建策略后，回到该入口刷新即可确认策略已生效并核对绑定索引数。
- **与下图对照**：下方**字段与结构拆解图**拆解 `Hot -> Warm -> Delete` 三阶段滚动参数与索引模板挂载关系。

![Kibana ILM 索引生命周期 (:15601) Hot -> Warm -> Delete 自动清理配置页（字段与结构拆解图）](../docs/images/20j_kibana_ilm_index_lifecycle_webui.png)

**字段与结构拆解图导读（互补上方实拍截图）**：
- **可视化对齐第 7.2 节策略**：在 `Stack Management -> ILM` 中将 `Hot` 设 `30gb / 1d` 滚动、`Warm (3d)` 执行 `forcemerge(1) + readonly`、`Delete (30d)` 安全删整索引。
- **删整索引才立刻回盘**：切忌只靠按查询删除文档来释放空间（段合并前磁盘不归还），唯有按期自动删除整个旧索引才能远离 `95%` 只读锁。
- **别漏挂 Index Template**：策略保存后必须绑定至 `kubeforge-logs` 的索引模板与写入别名，新滚动产生的按日索引才会自动受管。

### 7.3 ES 三大磁盘水位线与 Flood-stage `95%` 锁死急救

| 水位线 | 默认阈值 | ES 触发动作 | 业务表现 |
| --- | :---: | --- | --- |
| **Low（低水位）** | **`85%`** | 停止往该节点分配**新分片** | 新建索引可能卡 `yellow` |
| **High（高水位）** | **`90%`** | 主动把已有分片**迁移**到其他较空节点 | 出现跨节点 I/O 飙升 |
| **Flood-stage（洪泛水位）** | **`95%`** | **把相关索引强制加上 `read_only_allow_delete: true` 只读锁！** | **Logstash 疯狂报 `429 / index_read_only_allow_delete_block`，彻底停写！** |

**值班急救三连（清理出磁盘空间后，必须手动解锁！老版本 ES 不会自动解除！）**：

![ES ILM 五阶段生命周期与三大磁盘水位线防爆图](../docs/images/20f_es_ilm_rollover_sizing.png)

> **红框 ①②③ 导读**：① **红标 ①（`Hot 0–3d` 黄金分片）**：按 `30GB` 或 `1d` 自动 `rollover`，单主分片维持 `10–50 GiB`；② **红标 ②（`85%` / `90%` 水位）**：分别停止分配新分片与主动跨节点迁移分片；③ **红标 ③（`95%` Flood 只读锁）**：自动加锁导致 Logstash `429` 停写，清理老索引至 `<85%` 后必须手动 `PUT /_all/_settings` 置 `null` 解锁。

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 删除最老的无用过期索引腾出空间（磁盘降到 85% 以下！）
kubectl -n logging-efk exec sts/elasticsearch -- curl -X DELETE "http://localhost:9200/kubeforge-logs-2026.11.*"

# 2. 解除只读锁定，恢复 Logstash 正常写入！
kubectl -n logging-efk exec sts/elasticsearch -- curl -X PUT \
  "http://localhost:9200/_all/_settings" \
  -H 'Content-Type: application/json' \
  -d '{"index.blocks.read_only_allow_delete": null}'
```

---

## 八、GUI ↔ CLI 运维对照总表 & 6 大踩坑急救包

### 8.1 Kibana / GCP ↔ `kubectl` / ES REST API 对照表

| 你在 Kibana 网页点什么 | 等价 `[管理机 k8s-mgr 终端]` 命令 | 一句话用途 |
| --- | --- | --- |
| `Stack Monitoring` 看红黄绿状态 | `kubectl -n logging-efk exec sts/elasticsearch -- curl -s 'localhost:9200/_cluster/health?pretty'` | 秒判集群 `green/yellow/red` 与未分配分片 |
| `Index Management` 看索引与文档数 | `kubectl -n logging-efk exec sts/elasticsearch -- curl -s 'localhost:9200/_cat/indices?v&s=store.size:desc'` | 抓出哪个索引吃爆了磁盘 |
| `Discover` 搜 `kubeforge-logs-*` | `kubectl -n logging-efk exec sts/elasticsearch -- curl -s 'localhost:9200/kubeforge-logs-*/_search?size=5&pretty'` | 命令行验证文档是否真实落盘 |
| 查看 Kafka 积压（消费延迟 Lag） | `kubectl -n middleware exec kafka-0 -- kafka-consumer-groups --bootstrap-server localhost:9092 --describe --group logstash-elfk` | **ELFK 第一黄金告警指标！** |
| 查看 Filebeat 是否采集成功 | `kubectl -n logging-efk logs ds/filebeat --tail=50` | 查 `harvester started` 与发送计数 |
| 查看 Logstash 启动/解析报错 | `kubectl -n logging-efk logs deploy/logstash --tail=80` | 查 Kafka 连接、JSON 异常与 ES 写入状态 |

### 8.2 生产级踩坑急救包（6 大真坑速查）

| 故障现象 | 常见根因 | 快速诊断 | 一键修复方案 |
| --- | --- | --- | --- |
| ES 启动即 `CrashLoopBackOff` | `max virtual memory areas vm.max_map_count [65530] is too low` | `kubectl -n logging-efk logs sts/elasticsearch` | 保留 `sysctl -w vm.max_map_count=262144` initContainer，或固化至节点系统参数 |
| ES 一直是 `yellow`（`unassigned_shards: 1`） | 单节点 ES 默认 `number_of_replicas: 1`，副分片无处安放 | `_cat/indices?v` 看 `rep=1` | 实验设 `number_of_replicas: 0`；生产扩 ≥3 数据节点 |
| Filebeat Running 但 Kafka 始终 0 消息 | ① 只挂了 `/var/log/containers` 导致软链断裂；② `paths` 过滤没匹配到容器名 | `kubectl -n logging-efk logs ds/filebeat` 看 `harvester` 数 | 必须挂整个 **`/var/log`**；检查 `kubeforge` 文件名匹配规则 |
| Logstash 写入报错 `mapper_parsing_exception` | 同名字段先被写成字符串 `"ok"` 后又来了对象 `{...}`（字段类型冲突 / Mapping 爆炸） | 看 Logstash 日志 & `_mapping` | 业务字段统一收敛进 `target => "app"` 并建立显式 Index Template 禁用动态字段爆炸 |
| Pod 重启后日志丢失或全量重复入库 | ES 用 `emptyDir`（丢历史）；Filebeat `data` 用 `emptyDir`（丢采集位点导致重采） | 重启前后查 `docs.count` | 生产环境 ES 换 SSD PVC，Filebeat `data` 换 `hostPath` 持久化 Registry |
| 日志突然全部停写，报 `429 / read_only_allow_delete` | 触发 ES **Flood-stage `95%` 磁盘水位线**自动锁只读 | `_cluster/allocation/explain` & `df -h` | 删过期索引降到 `<85%`，再 `PUT /_all/_settings` 将 `read_only_allow_delete` 设为 `null` |

![Logstash JSON 解包失败 / _grokparsefailure 四步定位与修复 SOP](../docs/images/20p_logstash_pipeline_debug_step.png)

**看图导览与操作要点**：
- **第 1–2 步先抓样本再定性**：在 Discover 搜索 `tags : "_grokparsefailure"` 或 `not _exists_ : app.status` 导出 `event.original`，配合 Logstash 日志区分纯文本堆栈、双重编码还是 `mapper_parsing_exception`。
- **第 3 步守住隔离防线**：在 `logstash.conf` 保留正则守卫 `/^\{.*\}$/`、`target => "app"` 与 `skip_on_invalid_json => true`，防止偶发非 JSON 堆栈崩管道或污染顶层 ES Mapping。
- **第 4 步热更新复核闭环**：`apply` 并 `rollout restart deploy/logstash` 后补发测试报文，确认 `app.*` 子字段规整落盘且解析错误标签归零。

---

## 九、实验清理与零残留验真

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 一键删除 logging-efk 命名空间（ES / Kibana / Logstash / Filebeat 全量清空，释放 ~3-6 GiB 内存！）
bash ~/k8s-learn-gcp/scripts/lab_profile.sh down efk

# 2. 若后续不再需要 Kafka/RabbitMQ（注：第 21 册不依赖 Kafka，可直接停掉省内存）
#    先确认是否还需要保留 middleware，按需执行：
# bash ~/k8s-learn-gcp/scripts/lab_profile.sh down middleware

# 3. 核验残留清零
kubectl get ns logging-efk || echo "OK: logging-efk removed"
kubectl top nodes
```

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 省钱模式 | 适用场景 | 一键命令 | 保留状态与费用 |
| --- | --- | --- | --- |
| **模式 A：0 节点休眠** | 明天继续学第 21 册（间隔 `<3` 天） | `bash scripts/pause_lab.sh --detach-lb` | 保留集群对象与 `k8s-mgr` 盘数据，算力归 `$0/h`；次日 `bash scripts/resume_lab.sh --chapter 21` 自动按 `fullstack` 档衔接 |
| **模式 B：跨周彻底销毁** | 暂缓学习超过 3 天 | `bash scripts/lab_profile.sh down efk && bash scripts/down_gke.sh` | 释放 `logging-efk` 与 `middleware`（不再需要时 `down middleware`），销毁 GKE 并停机 `k8s-mgr`（详见第 11 册） |

---

## 本章高频面试真题与深挖追问

### Q1：ELFK 架构相比直连 EFK 多了 Kafka 和 Logstash，具体解决了什么核心痛点？
**满分答法**：核心是 **削峰填谷、解耦与复杂 ETL 清洗**。直连 EFK 在业务雪崩或流量洪峰时会把海量日志直接砸向 Elasticsearch，引发线程池拒收（`429`）、Full GC 甚至节点宕机；引入 Kafka 作为高吞吐持久化缓冲区后，Filebeat 只需 gzip 压缩顺序写入 Kafka，下游 Logstash 通过 `group_id` 横向扩容平稳消费，并完成 Grok/JSON 解析（`target => "app"`）、脱敏和字段打标，还可让同一份日志流同时扇出给风控、Flink 实时计算与长期冷备对象存储。

> **面试官连环追问**：如何第一时间发现 ELFK 日志链路开始堵车了？如果 Logstash 消费速度追不上 Kafka 生产速度怎么办？
> **追问满分答法**：盯死第一黄金指标——Kafka 消费者组 `logstash-elfk` 的 **Consumer Lag**（持续攀升即堵车）。扩容手段：① 先确认 `kubeforge-logs` 分区数（如 3 分区），将 Logstash Deployment 扩至与分区数相等（如 `replicas=3`）；② 调大 `pipeline.batch.size` / `pipeline.workers`；③ 若瓶颈在 ES 写入（`429` 拒收），则扩 ES Data 节点、`refresh_interval` 调至 `30s`、关闭非必要动态索引。

### Q2：ELFK（Elasticsearch）和第 09 册的 PLG（Grafana Loki）本质区别是什么？你怎么为公司选型？
**满分答法**：根本差异在 **索引模型**：ES 对日志正文构建**全量倒排索引**，因此毫秒级全文检索和复杂多字段聚合极强，代价是高内存（JVM + Page Cache）和高存储成本（1.2–2×）；Loki **只索引少量低基数 Label**，正文高压缩存进对象存储，因此内存省 5–10 倍、存储成本降到 0.1–0.3×，但大跨度无 Label 筛选的全文扫描较慢。实际选型遵循“分层双轨”：常规云原生 K8s 排障首选 Loki，强合规审计、核心交易流水或重全文聚合检索场景上 ELFK。

> **面试官连环追问**：把 `request_id` 或用户手机号做成 Loki 的 Label，或者在 ES 里任由业务随意往顶层塞动态 JSON 字段，分别会炸出什么事故？
> **追问满分答法**：Loki 会发生 **高基数索引风暴（High Cardinality Explosion）**，chunk/stream 数量暴增瞬间打爆内存与磁盘；ES 会发生 **Mapping Explosion（字段映射爆炸）**，cluster state 膨胀拖死 Master 节点且易引发 `mapper_parsing_exception`。分别的防线是：Loki 只将 `namespace`/`app`/`env` 作 Label；ES 用 Logstash `target => "app"` 隔离并配显式 Index Template（`dynamic: false`）。

### Q3：为什么 Elasticsearch 经常因为 `vm.max_map_count` 启动失败？JVM 堆内存应该怎么配？
**满分答法**：ES 底层 Lucene 使用 `mmap` 将索引文件段映射到虚拟内存地址空间加速检索，Linux 默认 `65530` 远不够用，ES 启动自检发现低于 **`262144`** 会直接退出。JVM 堆遵循三条铁律：① **`-Xms` 等于 `-Xmx`** 避免运行期缩扩堆抖动；② **不超过物理/容器内存上限的 50%**（本例 2560Mi 配 `-Xms1g -Xmx1g`），把另一半留给 Linux **Page Cache** 缓存 Lucene 文件；③ 大机器单实例绝不超过 **~31GB**，保住 JVM **Compressed OOPs** 指针压缩。

> **面试官连环追问**：如果生产集群启用了 Pod Security Admission `restricted`，禁止 Pod 跑 `privileged: true` 的 `initContainer`，你怎么设 `vm.max_map_count`？
> **追问满分答法**：绝不为了省事放宽业务命名空间为 `privileged`！正确做法是在 **基础设施节点池层** 固化参数——例如 GKE 使用 `linuxNodeConfig.sysctls`、自建集群通过节点启动脚本/Ansible 或专门放在受控系统命名空间的节点调优 DaemonSet 写入 `/etc/sysctl.d/`。

### Q4：为什么单节点 Elasticsearch 部署完默认会显示 `yellow`？能直接上生产吗？
**满分答法**：`yellow` 表示**所有主分片均正常在线可读可写，但至少有 1 个副本分片处于 `unassigned`**。本例实测中 `.internal.*` 系统索引都是 `rep=0`（绿），唯有新建的 `kubeforge-logs-2026.12.22` 默认 `pri=1, rep=1`，而单节点上 ES 严禁把主分片和副分片放在同一节点（防止单点全丢）。实验环境可把 `number_of_replicas` 改成 `0` 变绿；**绝不能**在生产用单节点或 `rep=0`，生产至少 3 数据节点跨可用区部署保证容灾高可用。

> **面试官连环追问**：如果线上突然出现集群 `red` 状态，你的前 3 条排查命令和止血优先级是什么？
> **追问满分答法**：`red` 代表有**主分片丢失/未分配**，直接影响读写。前 3 步：① 查 `_cluster/health` 与 `_cat/shards?v` 定位哪个索引的哪个 `p`（primary）分片 `UNASSIGNED`；② 查 `_cluster/allocation/explain` 看未分配原因（磁盘满 / 节点宕机 / 索引损坏）；③ 恢复节点或从 Snapshot 恢复，绝不盲目执行 `_reroute?accept_data_loss`。

### Q5：Kubernetes 里用 Filebeat DaemonSet 采日志，为什么只挂载 `/var/log/containers` 经常采不到？
**满分答法**：在 `containerd`/CRI 运行时（如 GKE `UBUNTU_CONTAINERD`）下，`/var/log/containers/*.log` 本质上是**符号链接（symlink）**，真正落盘的文件位于 `/var/log/pods/<ns>_<pod>_<uid>/<container>/0.log`。只挂 `containers` 目录会导致容器内软链变成死链，采集器找不到目标文件。正确写法是只读挂载整个 **`/var/log`**，并把 Filebeat 的位点文件目录 `/usr/share/filebeat/data` 持久化到宿主机 `hostPath`，防止 Pod 重启丢失 offset 造成全量重复采集。

> **面试官连环追问**：在日志平台压测时，你觉得 Filebeat 和 Fluent Bit 谁更省资源？如果 Logstash 也想砍掉怎么替代？
> **追问满分答法**：**Fluent Bit**（纯 C 编写，通常仅 ~15–30 MiB 内存）比 Go 写的 Filebeat 更轻量，特别适合节点密集、边缘或微服务超多的 K8s 集群；若只需简单 JSON 解析、打标与脱敏而无需重型跨源富化插件，可直接用 **Fluent Bit → Kafka → ES Ingest Pipeline** 彻底省掉吃内存的 JVM Logstash！

### Q6：什么是 ES 磁盘三大水位线？遇到 `read_only_allow_delete` 怎么快速恢复并根治？
**满分答法**：ES 默认三道水位线为 **`85%`（Low，停分新分片）、`90%`（High，主动迁分片）、`95%`（Flood-stage，强制加只读锁 `read_only_allow_delete: true` 防写爆宕机）**。急救步骤是先删除过期历史索引或扩容磁盘使使用率降到 85% 以下，再调用 `PUT /_all/_settings` 把 `index.blocks.read_only_allow_delete` 置为 `null` 解锁；根治方案是配置 **ILM 索引生命周期管理**（Hot → Warm → Cold → Delete 自动 `rollover` 与到期清理），同时为 Kafka 消费者组 `logstash-elfk` 配 **Lag 告警**。

> **面试官连环追问**：为什么明明删除了 100GB 旧索引，磁盘还是没释放多少、ES 依然锁死 `read_only_allow_delete`？
> **追问满分答法**：常见三大坑：① 删错了非目标节点上的索引或删了未达阈值的数据，需用 `df -h` 复核具体挂盘节点是否降到 `<85%`；② 若之前只做了 `DELETE /index/_doc` 删文档而非删整索引，Lucene 段合并前磁盘**不会**立刻归还（须删整索引或 `forcemerge`）；③ 老版本 ES 降到 `<90%` 后不会自动清除只读块标记，必须显式调用 `PUT /_all/_settings` 置 `null`。

---

## 十一、本册毕业自检清单

- [ ] 能脱稿画清 `Filebeat → Kafka → Logstash → Elasticsearch → Kibana` 链路，并讲出 Kafka 削峰填谷与 `gzip`/`round_robin` 参数价值；
- [ ] 能对比说明 EFK、ELFK 与第 09 册 Loki（PLG）在索引哲学、内存成本与适用场景上的核心区别；
- [ ] 知道为什么必须设 `vm.max_map_count=262144`、必须挂完整 `/var/log`（软链陷阱）以及单节点 `yellow` 的真实根因；
- [ ] 能用 KQL 与 `trace_id` 完成从 Grafana 报警 → Kibana 筛 `app.status >= 500` → 锁 `app.trace_id` 的排障闭环；
- [ ] 掌握 ILM 四阶段与 ES `85% / 90% / 95%` 水位线解锁急救，并完成 `lab_profile.sh down efk` 清理。

> **下一站预告**：指标（第 09 册）与双轨日志（第 09/20 册）已经齐备，可观测性的**最后一块王牌拼图**就是分布式全链路追踪！下一站进入 **[第 21 册：微服务全链路监控 APM SkyWalking 与 Pinpoint 追踪体系对比及实战](./21-微服务全链路监控APM_SkyWalking与Pinpoint追踪体系对比及实战.md)**，用 `sw8` 与 W3C `traceparent` 把 `frontend → go v2.2.0 → redis` 的毫秒级 Span 瀑布图彻底点亮！
>
> **导航**：← 上一册：[第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战](./19-微服务流量治理进阶_Ingress-Header灰度发布与Istio服务网格全链路实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 21 册：微服务全链路监控 APM——SkyWalking 与 Pinpoint 追踪体系对比及实战](./21-微服务全链路监控APM_SkyWalking与Pinpoint追踪体系对比及实战.md) →
