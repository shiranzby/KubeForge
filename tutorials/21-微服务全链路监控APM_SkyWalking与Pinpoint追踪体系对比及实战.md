# 第 21 册：微服务全链路监控 APM——SkyWalking 与 Pinpoint 追踪体系对比及实战

> **导航**：← 上一册：[第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 22 册：云原生 AI 与大模型工程化——Kubernetes 部署 LLM 推理服务与弹性扩缩实战](./22-云原生AI与大模型工程化_Kubernetes部署LLM推理服务与弹性扩缩实战.md) →
>
> **KubeForge 全链路位置**：**第 21 站（`L6 可观测与 APM 层` · Profile `tracing` · 闸门 `P2`）** → 前序已打通 Prometheus 指标（[第 09 册](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md)）与 Loki / ELFK 日志（[第 20 册](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md)），本册补齐可观测性最后一块拼图——**分布式链路追踪（Traces）**。
>
> **推荐实验规格**：**`fullstack`（`2 × n2-standard-4 Spot`，`8 vCPU / 32 GiB RAM`，`UBUNTU_CONTAINERD`）**（本册同场拉起 SkyWalking + Pinpoint/HBase 双 APM 或 24 组件全栈联调时推荐 `fullstack`；叠加 `k8s-mgr` 1 vCPU 稳稳控制在配额 `CPUS_ALL_REGIONS=12` 以内。若仅单跑 SkyWalking 不跑 Pinpoint，`standard` `2 × e2-standard-2` `4C/16G` 亦可胜任！历史 `evidence/29` 采集自旧重型规格，对应证据文件 [`evidence/29-skywalking-pinpoint.txt`](../evidence/29-skywalking-pinpoint.txt)）。
>
> **本册定位**：专为 **Kubernetes 与云原生零基础初学者** 打造的微服务 APM（Application Performance Monitoring，应用性能监控）实战对比手册。不空谈概念——我们在同一台 GKE 集群的 `tracing` 命名空间里**同场部署了 Apache SkyWalking 9.7.0 与 Pinpoint 2.5.4 + HBase**，结合 `kubeforge-go v2.2.0` 的真实源码级请求头解析与云上 HBase 冷启动踩坑日志，让你一次搞懂分布式追踪原理、落地选型与三位一体排障闭环。
>
> **预计学习时长**：105 分钟 · **本册包含**：**23 张高清图解、实拍标注与字段结构拆解图（含 SkyWalking `9.7` / `tracing` 双 APM 实拍与 Loki DNS 排障实拍共 6 张 + 历史实测/诊断图 2 张 + 字段与结构拆解/SOP 卡片 + `evidence/29` 对比标注）** + W3C `traceparent` 与 `sw8` 跨 3 层传递图 + `kubeforge-go` 源码级逐行精讲 + Pinpoint/HBase 真实故障排查 + 5 大主流方案选型矩阵 + 10 道深挖追问面试真题。

> **本章最低配置与断档恢复卡**
> - **最低推荐规格**：**`fullstack`（`2 × n2-standard-4 Spot`，`8 vCPU / 32 GiB RAM`，`UBUNTU_CONTAINERD`）**（双 APM 同场实测 / 24 组件全栈峰值预估 `24.2 GiB`，实测稳态 `17.4 / 26.45 GiB`；仅单练 SkyWalking 9.7 可退回 `standard` `4C/16G`）。
> - **断档一键续学**：`bash scripts/resume_lab.sh --chapter 21`（自动识别第 21 册并拉起 `fullstack` `8C/32G` 规格！），再执行 `bash scripts/lab_profile.sh up tracing`。
> - **内存预算预警**：Pinpoint 含 HBase + Collector + Web 三个重型 JVM（`limits` 合计 `5 GiB`），建议先停用暂时不练的 `efk` / `harbor` 模块。

### 本章清单、脚本与上游版本速查表

| 类别 | 名称 / 仓库路径 | 固定版本 / 作用 | 官方链接 / 仓库跳转 |
| --- | --- | --- | --- |
| **SkyWalking 清单** | `skywalking.yaml` | OAP `9.7.0`（`:11800/:12800`）+ UI（`:18088` 隧道） | [labs/08-tracing-skywalking-pinpoint/skywalking.yaml](../labs/08-tracing-skywalking-pinpoint/skywalking.yaml) |
| **Pinpoint 修复清单** | `pinpoint.yaml` | 含 **HBase `readinessProbe` + `initContainer` 就绪门禁 + quickstart** | [labs/08-tracing-skywalking-pinpoint/pinpoint.yaml](../labs/08-tracing-skywalking-pinpoint/pinpoint.yaml) |
| **Trace 注入 Job** | `skywalking-trace-demo-job.yaml` | 一键注入 `frontend -> go -> redis` v3 Segment 演示 Job | [labs/08-tracing-skywalking-pinpoint/skywalking-trace-demo-job.yaml](../labs/08-tracing-skywalking-pinpoint/skywalking-trace-demo-job.yaml) |
| **源码与证据** | `main.go` / `evidence/29` | `extractTraceID` 双协议解析 + 实测对比日志 | [app-go/cmd/server/main.go](../app-go/cmd/server/main.go) · [evidence/29-skywalking-pinpoint.txt](../evidence/29-skywalking-pinpoint.txt) |
| **脚本入口** | `lab_profile.sh` | `up/down tracing` | [scripts/lab_profile.sh](../scripts/lab_profile.sh) |
| **上游镜像** | SkyWalking / Pinpoint / busybox | `apache/skywalking-{oap-server,ui}:9.7.0` · `pinpointdocker/pinpoint-{hbase,collector,web}:2.5.4` · `busybox:1.36` | [SkyWalking](https://skywalking.apache.org/) · [Pinpoint](https://github.com/pinpoint-apm/pinpoint/releases) |

---

## 一、零基础大白话导读：有了监控指标和日志，为什么还必须做「全链路追踪」？

### 1.1 生活类比：顺丰物流扫码追踪一只跨省包裹

假设你网购了一台显示器，下单 5 天还没收到，你去查进度：
- **只有 Prometheus 指标（Metrics）**：仓库主管告诉你「今天全站包裹平均延迟 4.2 天，丢件率 0.3%」。你知道**整体出问题了**，但不知道**你的那一件**卡在哪个城市。
- **只有 Loki / ELFK 日志（Logs）**：每个分拣中心各有一本流水账——深圳仓写「已揽件」、武汉仓写「已发出」、杭州站写「正在派送」。全国一天几百万单，光翻单个仓库的本子根本拼不出你的包裹走过哪条路线。
- **全链路追踪（Tracing / APM）**：贴在快递箱上的那张**全局唯一运单号（`TraceID`）**，每经过一个网点就「嘀——」扫一次码，记下**网点名、进站时间、出站时间、上一站是谁、有没有破损（`Span`）**。你在手机上点开运单号，立刻看到一条清晰的**时间轴瀑布图**：原来前 4 站总共只花 8 小时，卡了整整 4 天的是「武汉中转场 → 杭州分拨中心」这一段！

把物流概念一对一翻译成 KubeForge 微服务链路：

| 顺丰物流场景 | 分布式追踪术语 | KubeForge 实测对应物 |
| --- | --- | --- |
| 整张全局唯一运单号 | **`Trace` / `TraceID`** | `kubeforge-trace-20261223-0001`（或 W3C 32 位十六进制 `trace_id`） |
| 单个网点的一次扫码记录 | **`Span` / `SpanID`** | `[Entry] frontend GET /api/items`、`[Exit] go → redis GET items` |
| 同一进程内的一次完整请求片段 | **`TraceSegment`（SkyWalking）** | Segment 1（`kubeforge-frontend`）、Segment 2（`kubeforge-go`） |
| 上一站网点单号 | **`ParentSpanID` / `SegmentRef`** | `go` 的 Entry Span 指向 `frontend` 的 Exit Span |
| 贴在箱子表面跨省不丢的运单标签 | **`Context Propagation`（上下文透传）** | HTTP 请求头 `traceparent`（W3C）或 `sw8`（SkyWalking） |
| 各网点汇总的全国物流热力图 | **`Service Topology` / `ServerMap`** | `kubeforge-frontend → kubeforge-go → kubeforge-redis` |
| 发现包裹破损时的红灯告警 | **`Error Tag` / 慢 Span 高亮** | HTTP 500、Redis 超时、异常堆栈（Exception Stack） |

### 1.2 三大概念关系图（Trace、Segment、Span、Context Propagation）

```mermaid
flowchart LR
    CLIENT["用户浏览器\nGET /api/items"] --> FE_IN["frontend Pod\nEntry Span (120ms)"]
    subgraph SEG1["Segment 1: kubeforge-frontend"]
        FE_IN --> FE_OUT["Exit Span\nHTTP kubeforge-go (100ms)"]
    end
    FE_OUT -- "HTTP Header 透传:\ntraceparent 或 sw8" --> GO_IN["go Pod v2.2.0\nEntry Span (90ms)"]
    subgraph SEG2["Segment 2: kubeforge-go"]
        GO_IN --> GO_OUT["Exit Span\nRESP :6379 GET items (50ms)"]
    end
    GO_OUT --> REDIS["kubeforge-redis\nStatefulSet :6379"]
```

用更直观的 **ASCII 时间轴瀑布图** 看清这 4 个 Span 的耗时嵌套关系（总耗时 120ms，**Redis 一次缓存读取独占 50ms**）：

```text
TraceID: kubeforge-trace-20261223-0001   总耗时: 120ms   (4 Spans / 2 Segments)
0ms                  20ms       40ms                90ms       110ms     120ms
|---------------------|----------|-------------------|----------|----------|
[Entry] frontend GET /api/items  [████████████████████████████████████████] 120ms
  [Exit] frontend -> kubeforge-go   [███████████████████████████████]       100ms
    [Entry] go GET /api/items (Ref)    [██████████████████████████]          90ms
      [Exit] go -> redis GET items          [███████████████]                50ms
```

> **初学者读瀑布图口诀**：**横向看起点和长度，纵向看父子嵌套**。
> - 父 Span 减去子 Span 的差值叫做 **Self Time（自身耗时）**。上图中 `go` 的 Entry Span 总耗时 `90ms`，调用 `redis` 花了 `50ms`，说明 Go 服务自身业务逻辑 + 序列化大约花了 `40ms`；优化重点应该优先排查 Redis 网络/大 Key（占比 55.6%），而不是盲目给 Go 扩容 CPU！

### 1.3 为什么本册要同场实测 SkyWalking 与 Pinpoint？

国内中大型企业面试里，**APM 链路追踪最常问的两套开源老牌王者**就是 **Apache SkyWalking** 与 **Pinpoint**，而云原生新一代标准则是 **OpenTelemetry（OTel）+ Jaeger / Grafana Tempo**。很多初学者只在博客上背「SkyWalking 性能好、Pinpoint 探针细、但 HBase 很重」——背得再熟，面试官追问一句「你真部署过 Pinpoint 吗？启动报错长什么样？」就露馅了。

本册带你用 `labs/08-tracing-skywalking-pinpoint/` 两份极简清单，在真实 GKE 集群里把两者**同场拉起来**，亲眼看到：
1. SkyWalking 9.7.0 如何仅靠 2 个轻量 Pod 在 **95 秒内** 就绪并接收 `/v3/segments`；
2. Pinpoint 2.5.4 + HBase 如何在云上暴露出 **ZooKeeper / HBase Master 冷启动竞态**（`pinpoint-web` 重启 3 次 + `OperationTimeout` / `Connection refused`！）。

---

## 二、核心原理深潜：Context Propagation 协议与 `kubeforge-go v2.2.0` 源码级精讲

很多新手困惑：「请求从 Nginx 飞到 Go，再从 Go 飞到 Redis，APM 系统又没偷窥内存，怎么知道它们属于同一条链路？」答案只有一个：**在每次跨进程通信的协议头里塞入追踪上下文（Context Propagation）**。

### 2.1 W3C `traceparent` 与 Apache SkyWalking `sw8` 协议逐字段拆解

目前业界最常见的两种 HTTP 链路请求头格式如下：

#### 协议 A：W3C Trace Context 标准 —— `traceparent`

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             │  │                                │                │
             │  │                                │                └─ flags (2位hex): 01=已采样, 00=未采样
             │  │                                └─ parent-id / span-id (16位hex = 8字节)
             │  └─ trace-id (32位hex = 16字节, 全局唯一且不能全0)
             └─ version (2位hex): 当前标准固定为 00
```

- **优点**：W3C 官方国际标准，OpenTelemetry、Jaeger、Tempo、Istio Envoy、Cloud Trace 全都原生识别，跨厂商、跨云、跨语言无缝串联！

#### 协议 B：Apache SkyWalking v3 标准 —— `sw8`

SkyWalking 用一个由 `-` 分隔的 **8 段式字符串** 传递完整跨进程引用，其中字符字段均采用 **Base64 编码**（避免斜杠、冒号等特殊字符破坏 HTTP 头）：

```text
sw8: 1-<traceId_b64>-<parentSegmentId_b64>-<parentSpanId>-<parentService_b64>-<parentInstance_b64>-<parentEndpoint_b64>-<networkAddress_b64>
     │ │             │                     │              │                   │                    │                    │
     │ │             │                     │              │                   │                    │                    └─ 8: 目标地址(如 kubeforge-go:8080)
     │ │             │                     │              │                   │                    └─ 7: 上游端点(如 GET:/api/items)
     │ │             │                     │              │                   └─ 6: 上游实例(如 fe-pod-01)
     │ │             │                     │              └─ 5: 上游服务名(如 kubeforge-frontend)
     │ │             │                     └─ 4: 上游 Exit Span 编号(整数, 从0开始)
     │ │             └─ 3: 上游 SegmentId (Base64)
     │ └─ 2: 全局 TraceId (Base64, kubeforge-go 提取的就是这一段!)
     └─ 1: sample 采样标记 (1=采样, 0=不采样)
```

> **动手算一笔 Base64**：在终端把 `kubeforge-trace-20261223-0001` 编成 Base64 是 `a3ViZWZvcmdlLXRyYWNlLTIwMjYxMjIzLTAwMDE=`。所以你在 `sw8` 的第 2 段看到它时，解码后就还原成肉眼可读的 `kubeforge-trace-20261223-0001`！

```mermaid
flowchart TB
    classDef fe fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef go fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef rd fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef hdr fill:#24193f,stroke:#8b5cf6,stroke-width:2px,color:#f3e8ff

    W3C["W3C traceparent (4 段定长 hex):<br/>00 | 4bf92f...4736 (32hex TraceID) | 00f067...02b7 (16hex ParentSpan) | 01 (已采样)"]:::hdr
    SW8["SkyWalking sw8 (8 段 '-' 分隔 Base64):<br/>1 | TraceID_b64 | ParentSegID_b64 | ParentSpanID | Svc | Inst | Endpoint | Peer"]:::hdr

    L1["第 1 层: kubeforge-frontend<br/>Entry SpanID=0 (parent=-1)<br/>Exit SpanID=1 (parent=0)"]:::fe
    L2["第 2 层: kubeforge-go v2.2.0<br/>Entry SpanID=0 (parent=-1, CrossProcess Ref -> FE Span 1)<br/>Exit SpanID=1 (parent=0, peer=redis:6379)"]:::go
    L3["第 3 层: kubeforge-redis<br/>(无 Agent · 靠上游 peer 字段推断虚拟节点)<br/>RESP GET items (50ms)"]:::rd

    L1 -- "HTTP 透传 traceparent (parent-id=Span 1) / sw8 (field4=1)" --> L2
    L2 -- "提取同一 TraceID 写入 X-Trace-ID & JSON 日志" --> L3
    W3C -. "统一识别" .-> L2
    SW8 -. "Base64 解码第 2 段" .-> L2
```

![W3C traceparent 与 SkyWalking sw8 协议及 extractTraceID 源码解剖](../docs/images/21c_w3c_traceparent_sw8_header_anatomy.png)

> **红框 ①②③ 导读**：① **编号 ①（W3C `traceparent`）**：国际标准固定 4 段（`00-32hex-16hex-01`），OTel/Jaeger/Tempo/Envoy 原生互通；② **编号 ②（SkyWalking `sw8`）**：8 段式 `-` 分隔 Base64，额外携带上游服务/实例/端点/目标地址以便即时构图；③ **编号 ③–④（`extractTraceID` 四级优先级）**：先校验 `traceparent`，再解码 `sw8`，其次 `X-Trace-ID`，最后 `randomHex(16)` 兜底。

### 2.2 源码级逐行精讲：`app-go/cmd/server/main.go` 如何统一兼容双协议？

打开仓库真实的后端代码 [`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go)（默认 `APP_VERSION=v2.2.0`），重点看两段核心函数。

#### （1）`extractTraceID`（第 163–184 行）：四级优先级提取全局追踪 ID

```go
// extractTraceID supports W3C traceparent (00-<32hex>-<16hex>-<2hex>),
// Apache SkyWalking sw8 (base64 traceId in field 2), and X-Trace-ID.
func extractTraceID(h http.Header) string {
	if tp := strings.TrimSpace(h.Get("traceparent")); tp != "" {
		parts := strings.Split(tp, "-")
		if len(parts) == 4 && len(parts[1]) == 32 {
			return strings.ToLower(parts[1])
		}
	}
	if sw8 := strings.TrimSpace(h.Get("sw8")); sw8 != "" {
		parts := strings.Split(sw8, "-")
		if len(parts) >= 2 {
			if raw, err := base64.StdEncoding.DecodeString(parts[1]); err == nil && len(raw) > 0 {
				return string(raw)
			}
		}
	}
	if x := strings.TrimSpace(h.Get("X-Trace-ID")); x != "" {
		return x
	}
	return randomHex(16)
}
```

**逐行精讲**：
1. **第 166–171 行（优先级 1：W3C `traceparent`）**：`http.Header.Get` 在 Go 标准库里大小写不敏感（`Traceparent` / `traceparent` 都能取到）；`strings.Split(tp, "-")` 切开后严格校验 **4 段** 且第 2 段（索引 `1`）长度必须是 **32 位**，再统一转小写 `strings.ToLower` 防止后续日志检索大小写不一致。
2. **第 172–179 行（优先级 2：SkyWalking `sw8`）**：按 `-` 切割，只要至少有 2 段，就用 `base64.StdEncoding.DecodeString(parts[1])` 解码第 2 段；解码成功且非空则直接返回原始 `traceId` 字符串！
   - **生产细节提示**：严格遵循 SkyWalking v8 协议时，第 2 段有时会被上游实现成无 padding 的 Base64；如果遇到某语言探针报解码失败，可升级为同时尝试 `base64.RawStdEncoding` 或校验字符合法性（避免脏头注入）。
3. **第 180–182 行（优先级 3：`X-Trace-ID`）**：方便内部脚本、旧网关或 `curl` 调试时直接塞一个自定义 ID 串日志。
4. **第 183 行（兜底：自生成 16 字节 = 32 位 hex）**：如果用户是直接打到 `kubeforge-go` 的入口请求（上游没有任何追踪头），服务自动调用 `randomHex(16)`（基于密码学安全随机源 `crypto/rand`）生成一条符合 W3C 长度规范的 32 位追踪 ID——**确保每一条日志永远不缺 `trace_id`！**

#### （2）`withObservability` 中间件（第 212–253 行）：指标、响应头与 JSON 日志三合一绑定

```go
func (s *server) withObservability(route string, next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		inFlight.Inc()
		defer inFlight.Dec()

		rec := &statusRecorder{ResponseWriter: w, status: http.StatusOK}
		reqID := r.Header.Get("X-Request-ID")
		if reqID == "" {
			reqID = newReqID()
		}
		traceID := extractTraceID(r.Header)
		rec.Header().Set("X-Request-ID", reqID)
		rec.Header().Set("X-Trace-ID", traceID)

		if d := s.injectDelayMs.Load(); d > 0 && route != "/healthz" && route != "/metrics" {
			time.Sleep(time.Duration(d) * time.Millisecond)
		}

		next(rec, r)

		dur := time.Since(start)
		codeStr := strconv.Itoa(rec.status)
		reqTotal.WithLabelValues(r.Method, route, codeStr).Inc()
		reqDuration.WithLabelValues(r.Method, route).Observe(dur.Seconds())

		entry := map[string]any{
			"timestamp":  time.Now().UTC().Format(time.RFC3339Nano),
			"level":      levelFor(rec.status),
			"request_id": reqID,
			"trace_id":   traceID,
			"method":     r.Method,
			"path":       r.URL.Path,
			"status":     rec.status,
			"latency_ms": dur.Milliseconds(),
			"version":    s.appVersion,
			"git_sha":    s.gitSHA,
		}
		b, _ := json.Marshal(entry)
		log.Println(string(b))
	}
}
```

**逐行精讲与架构亮点**：
- **第 223–225 行**：一旦提取或生成 `traceID`，立刻同时写入 HTTP 响应头 `X-Trace-ID` 和 `X-Request-ID`。你在浏览器 F12 或 `curl -i` 里拿到 `X-Trace-ID` 后，就能直接去 Loki 或 Kibana 搜出同一条后端日志！
- **第 235–236 行**：同步更新 Prometheus 计数器 `kubeforge_http_requests_total` 与直方图 `kubeforge_http_request_duration_seconds`（使用路由模板 `route` 而非原始路径 `r.URL.Path`，防止高基数标签炸穿 Prometheus 内存！）。
- **第 238–251 行**：将 `trace_id`、`request_id`、`status`、`latency_ms`、`version`、`git_sha` 以单行结构化 JSON 打到标准输出 `stdout`，由 Alloy/Loki 或 Filebeat/ELFK 自动采集。
- **诚实指出的边界（面试加分点！）**：`kubeforge-go` 当前演示版在**入口层**完成了 `trace_id` 提取与日志/响应头关联，但**还未**引入完整的 OpenTelemetry SDK (`otelhttp`) 或 SkyWalking Go Agent (`skywalking-go`) 来自动生成 Span 并向 Redis/Ollama 发起出站透传。因此我们在下面实验里直接用 Python/REST 向 `skywalking-oap:12800/v3/segments` 注入标准的 2 个 Segment（模拟真实 Agent 上报行为），生产环境推荐 Go 服务直接集成 **OpenTelemetry SDK** 或 **SkyWalking Go 编译期字节码注入 Agent**！

![kubeforge-go v2.2.0 withObservability 中间件逐行解剖](../docs/images/21d_go_middleware_trace_log_correlation.png)

> **红框 ①②③ 导读**：① **编号 ①（写回响应头）**：立刻将 `X-Request-ID` 与 `X-Trace-ID` 写回 HTTP 响应头，前端报错截图即可反查后端唯一日志；② **编号 ②（低基数 Prometheus 指标）**：使用路由模板 `route` 而非原始 `r.URL.Path`，绝不把 `trace_id` 放入指标 label；③ **编号 ③（结构化 JSON 日志）**：每条 stdout 日志均携带 `trace_id` / `status` / `latency_ms` / `version` / `git_sha`，无缝衔接 Loki 与 ELFK。

---

## 三、架构与清单逐行精讲：SkyWalking 9.7.0 与 Pinpoint 2.5.4

先看两套组件在同一 GKE 集群 `tracing` 命名空间里的资源与端口对照图：

```mermaid
flowchart TB
    subgraph NS["namespace: tracing (GKE fullstack 8C/32G Spot)"]
        subgraph SW["Apache SkyWalking 9.7.0 (轻量架构)"]
            SW_UI["skywalking-ui:9.7.0\n:8080 (ClusterIP)"] -- "GraphQL / HTTP\n:12800" --> SW_OAP["skywalking-oap:9.7.0\ngRPC :11800 | REST :12800\nSW_STORAGE=h2 (内存)"]
        end
        subgraph PP["Pinpoint 2.5.4 (重型 HBase 架构)"]
            PP_WEB["pinpoint-web:2.5.4\n:8080 (ClusterIP)"] -- "ZK :2181 / HBase RPC" --> PP_HB["pinpoint-hbase:2.5.4\n内嵌 ZK :2181 | UI :16010\nHBase 1.2.6 (JRuby)"]
            PP_COL["pinpoint-collector:2.5.4\n:9991-:9994 (TCP/gRPC)"] -- "ZK :2181 / 写 Span" --> PP_HB
        end
    end
```

![fullstack 8C/32G 上双套 APM 并行放置与端口拓扑](../docs/images/21m_dual_apm_fullstack_32g_topology.png)

> **看图导览与操作要点**：
> - **看懂节点与 Pod IP**：`skywalking-ui`、`pinpoint-hbase` 与 `pinpoint-collector` 落在 `worker-node-1 (-hppv)`（`10.20.0.x`），`skywalking-oap` 与 `pinpoint-web` 落在 `worker-node-2 (-s4hn)`（`10.20.1.x`），所有 Web 入口均经 `k8s-mgr` 隧道映射为 `127.0.0.1:18088` 与 `:18089`。
> - **算清内存预算账本**：SkyWalking 仅 2 个 Pod（`requests 1 GiB / limits 2 GiB`），Pinpoint 占 3 个重型 JVM（`requests 2.5 GiB / limits 5 GiB`），双套同跑 `limits` 合计 `7 GiB`——这就是推荐 `fullstack 8C/32G`（单跑 SkyWalking 可退回 `standard 4C/16G`）的实测依据。
> - **提前预判跨节点风险**：`pinpoint-web` 需要跨节点连接 `10.30.2.66:2181`，缺少启动门禁时会在 HBase 建表期间连续崩溃重启。

### 3.1 `labs/08-tracing-skywalking-pinpoint/skywalking.yaml` 逐行精讲

以下是仓库真实的 [`labs/08-tracing-skywalking-pinpoint/skywalking.yaml`](../labs/08-tracing-skywalking-pinpoint/skywalking.yaml)（80 行，极简清爽）：

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: tracing
---
apiVersion: v1
kind: Service
metadata:
  name: skywalking-oap
  namespace: tracing
spec:
  selector: { app: skywalking-oap }
  ports:
    - { name: grpc, port: 11800, targetPort: 11800 }
    - { name: rest, port: 12800, targetPort: 12800 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: skywalking-oap
  namespace: tracing
spec:
  replicas: 1
  selector:
    matchLabels: { app: skywalking-oap }
  template:
    metadata:
      labels: { app: skywalking-oap }
    spec:
      containers:
        - name: oap
          image: apache/skywalking-oap-server:9.7.0
          env:
            - { name: SW_STORAGE, value: "h2" }
            - { name: SW_HEALTH_CHECKER, value: "default" }
            - { name: JAVA_OPTS, value: "-Xms512m -Xmx1024m" }
          ports:
            - { containerPort: 11800, name: grpc }
            - { containerPort: 12800, name: rest }
          readinessProbe:
            tcpSocket: { port: 12800 }
            initialDelaySeconds: 25
            periodSeconds: 10
          resources:
            requests: { cpu: 200m, memory: 768Mi }
            limits: { cpu: 1000m, memory: 1536Mi }
---
apiVersion: v1
kind: Service
metadata:
  name: skywalking-ui
  namespace: tracing
spec:
  selector: { app: skywalking-ui }
  ports:
    - { name: http, port: 8080, targetPort: 8080 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: skywalking-ui
  namespace: tracing
spec:
  replicas: 1
  selector:
    matchLabels: { app: skywalking-ui }
  template:
    metadata:
      labels: { app: skywalking-ui }
    spec:
      containers:
        - name: ui
          image: apache/skywalking-ui:9.7.0
          env:
            - { name: SW_OAP_ADDRESS, value: "http://skywalking-oap:12800" }
          ports:
            - { containerPort: 8080, name: http }
          resources:
            requests: { cpu: 100m, memory: 256Mi }
            limits: { cpu: 500m, memory: 512Mi }
```

**关键参数逐行拆解**：
- **双端口设计（`11800` vs `12800`）**：`11800` 是 **gRPC** 端口（Java/Go/Python/Node Agent 与 OTel Collector 高并发推送指标和 Trace 专用）；`12800` 是 **REST/GraphQL** 端口（既给 `skywalking-ui` 查询数据，也开放 `/v3/segments` 供 HTTP 注入或轻客户端上报）。
- **`SW_STORAGE=h2`**：实验环境采用内嵌 H2 内存数据库，**零外部依赖、95 秒即用**；但记住 **H2 重启丢数据、不适合多副本扩展**，生产环境务必切换到 **Elasticsearch 8**（可复用第 20 册 ES 集群）或 SkyWalking 原生 **BanyanDB**！
- **`JAVA_OPTS="-Xms512m -Xmx1024m"` 与 `limits.memory: 1536Mi` 的黄金比例**：JVM 堆上限设为 `1024m`，容器 `limits.memory` 留出 **`512Mi` 余量**（存放 Metaspace、DirectBuffer、线程栈、H2 内存），防止 JVM 堆刚涨满就直接触发 cgroup `OOMKilled (ExitCode 137)`！
- **`SW_HEALTH_CHECKER=default`**：启用 SkyWalking 自带健康检查器，配合 `readinessProbe` 探测 `12800` TCP 端口，避免 Pod 启动初期还没完成初始化就接收 UI/Agent 流量。
- **`SW_OAP_ADDRESS=http://skywalking-oap:12800`**：同命名空间内直接用短 Service DNS 名通信。

### 3.2 `labs/08-tracing-skywalking-pinpoint/pinpoint.yaml` 逐行精讲

再看仓库真实的 [`labs/08-tracing-skywalking-pinpoint/pinpoint.yaml`](../labs/08-tracing-skywalking-pinpoint/pinpoint.yaml)（114 行）：

```yaml
# Lightweight Pinpoint APM stack (HBase + Collector + Web + Quickstart) for lab evaluation
apiVersion: v1
kind: Namespace
metadata:
  name: tracing
---
apiVersion: v1
kind: Service
metadata:
  name: pinpoint-hbase
  namespace: tracing
spec:
  selector: { app: pinpoint-hbase }
  ports:
    - { name: zk, port: 2181 }
    - { name: hbase-ui, port: 16010 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pinpoint-hbase
  namespace: tracing
spec:
  replicas: 1
  selector:
    matchLabels: { app: pinpoint-hbase }
  template:
    metadata:
      labels: { app: pinpoint-hbase }
    spec:
      containers:
        - name: hbase
          image: pinpointdocker/pinpoint-hbase:2.5.4
          ports:
            - { containerPort: 2181 }
            - { containerPort: 16010 }
          resources:
            requests: { cpu: 200m, memory: 1Gi }
            limits: { cpu: 1000m, memory: 2Gi }
---
apiVersion: v1
kind: Service
metadata:
  name: pinpoint-collector
  namespace: tracing
spec:
  selector: { app: pinpoint-collector }
  ports:
    - { name: agent, port: 9991 }
    - { name: stat, port: 9992 }
    - { name: span, port: 9993 }
    - { name: base, port: 9994 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pinpoint-collector
  namespace: tracing
spec:
  replicas: 1
  selector:
    matchLabels: { app: pinpoint-collector }
  template:
    metadata:
      labels: { app: pinpoint-collector }
    spec:
      containers:
        - name: collector
          image: pinpointdocker/pinpoint-collector:2.5.4
          env:
            - { name: CLUSTER_ENABLE, value: "false" }
            - { name: HBASE_HOST, value: "pinpoint-hbase" }
            - { name: HBASE_PORT, value: "2181" }
            - { name: PINPOINT_ZOOKEEPER_ADDRESS, value: "pinpoint-hbase" }
          resources:
            requests: { cpu: 200m, memory: 768Mi }
            limits: { cpu: 1000m, memory: 1536Mi }
---
apiVersion: v1
kind: Service
metadata:
  name: pinpoint-web
  namespace: tracing
spec:
  selector: { app: pinpoint-web }
  ports:
    - { name: http, port: 8080, targetPort: 8080 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pinpoint-web
  namespace: tracing
spec:
  replicas: 1
  selector:
    matchLabels: { app: pinpoint-web }
  template:
    metadata:
      labels: { app: pinpoint-web }
    spec:
      containers:
        - name: web
          image: pinpointdocker/pinpoint-web:2.5.4
          env:
            - { name: CLUSTER_ENABLE, value: "false" }
            - { name: HBASE_HOST, value: "pinpoint-hbase" }
            - { name: HBASE_PORT, value: "2181" }
            - { name: PINPOINT_ZOOKEEPER_ADDRESS, value: "pinpoint-hbase" }
          ports:
            - { containerPort: 8080 }
          resources:
            requests: { cpu: 200m, memory: 768Mi }
            limits: { cpu: 1000m, memory: 1536Mi }
```

**关键差异一眼看穿（这就是为什么后面 Pinpoint 会翻车！）**：
1. **组件数量与内存底盘**：SkyWalking 只要 2 个 Pod（`limits` 合计 `2 GiB`）；Pinpoint 起步就是 **3 个 JVM 重进程**（HBase + Collector + Web，`limits` 合计 **`5 GiB`**，且 HBase 里还塞着一个内嵌 ZooKeeper 和 HBase 1.2.6 初始化脚本 `hirb.rb`！）。
2. **四端口协议（`9991`–`9994`）**：`pinpoint-collector` 将 gRPC/Thrift 通道拆成了 `agent` (`9991`)、`stat` (`9992`)、`span` (`9993`)、`base` (`9994`)，远不如 SkyWalking 一个 `11800` 端口干净好管（防火墙、Istio、`NetworkPolicy` 都要多放 3 个端口）。
3. **缺少启动顺序编排与就绪探针**：`pinpoint.yaml` 没有为 `pinpoint-hbase` 配 `readinessProbe`，也没有在 `pinpoint-web` 前加 `initContainer` 等待 `2181` / `/hbase/master` 就绪——于是 K8s 并发拉起 3 个 Pod，把「启动竞态」赤裸裸暴露了出来！这在第四章的真实云上日志里表现得淋漓尽致。

---

## 四、手把手云上实操：部署双套 APM、注入 v3 Segment 与双图红框导读

### 4.1 第 1 步：一键拉起企业级集群与 `tracing` 实验档

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 如尚未开机，先拉起 fullstack 集群 (2 x n2-standard-4 Spot, 8 vCPU / 32 GiB RAM)
bash ~/k8s-learn-gcp/scripts/up_gke.sh --mode=fullstack

# 2. 使用统一的 lab_profile.sh 一键部署 SkyWalking 9.7.0 + Pinpoint 2.5.4
bash ~/k8s-learn-gcp/scripts/lab_profile.sh up tracing

# 3. 先等待 SkyWalking 两个组件就绪（Pinpoint-hbase 冷启动慢，稍后单独观察）
kubectl -n tracing rollout status deploy/skywalking-oap --timeout=180s
kubectl -n tracing rollout status deploy/skywalking-ui --timeout=180s
kubectl -n tracing get pods,svc -o wide
```

> **提示**：你也可以分步手动 apply `labs/08-tracing-skywalking-pinpoint/skywalking.yaml` 和 `pinpoint.yaml`，先体验 SkyWalking 单独秒级起服的丝滑感，再叠加部署 Pinpoint 观察资源变化。

### 4.2 第 2 步：实测向 `skywalking-oap:12800/v3/segments` 注入跨服务调用链

**执行环境**：`[管理机 k8s-mgr 终端]`

SkyWalking OAP 的 HTTP REST `12800` 端口原生暴露了 `/v3/segments` 接收接口（支持 JSON 数组批量提交 `Segment`）。我们可以在集群内用临时 Pod 或 `port-forward` 模拟一次完整的 `kubeforge-frontend → kubeforge-go → kubeforge-redis` 调用：

```bash
# 另开终端开启 OAP REST 端口转发（如需从管理机直推）
kubectl -n tracing port-forward --address 127.0.0.1 svc/skywalking-oap 12800:12800 >/tmp/pf-sw-oap.log 2>&1 &
PF_PID=$!
sleep 2

# 教学复现脚本：向 /v3/segments 注入 2 个关联 Segment（亦可直接 kubectl apply -f labs/08-tracing-skywalking-pinpoint/skywalking-trace-demo-job.yaml）
python3 - <<'PY'  # 在 Linux / k8s-mgr / Git Bash 运行（Windows PowerShell 请改用 `python`）
import json, time, urllib.request

now_ms = int(time.time() * 1000)
t0 = now_ms - 120
trace_id = "kubeforge-trace-20261223-0001"
seg_fe = "seg-frontend-001"
seg_go = "seg-go-001"

payload = [
    {
        "traceId": trace_id,
        "traceSegmentId": seg_fe,
        "service": "kubeforge-frontend",
        "serviceInstance": "fe-pod-01",
        "spans": [
            {
                "spanId": 0,
                "parentSpanId": -1,
                "startTime": t0,
                "endTime": t0 + 120,
                "operationName": "GET /api/items",
                "spanType": "Entry",
                "spanLayer": "Http",
                "componentId": 49,
                "isError": False,
            },
            {
                "spanId": 1,
                "parentSpanId": 0,
                "startTime": t0 + 10,
                "endTime": t0 + 110,
                "operationName": "HTTP /api/items",
                "peer": "kubeforge-go:8080",
                "spanType": "Exit",
                "spanLayer": "Http",
                "componentId": 49,
                "isError": False,
            },
        ],
    },
    {
        "traceId": trace_id,
        "traceSegmentId": seg_go,
        "service": "kubeforge-go",
        "serviceInstance": "go-pod-01",
        "spans": [
            {
                "spanId": 0,
                "parentSpanId": -1,
                "startTime": t0 + 15,
                "endTime": t0 + 105,
                "operationName": "GET /api/items",
                "spanType": "Entry",
                "spanLayer": "Http",
                "componentId": 5000,
                "refs": [
                    {
                        "refType": "CrossProcess",
                        "traceId": trace_id,
                        "parentTraceSegmentId": seg_fe,
                        "parentSpanId": 1,
                        "parentService": "kubeforge-frontend",
                        "parentServiceInstance": "fe-pod-01",
                        "parentEndpoint": "GET /api/items",
                        "networkAddressUsedAtPeer": "kubeforge-go:8080",
                    }
                ],
                "isError": False,
            },
            {
                "spanId": 1,
                "parentSpanId": 0,
                "startTime": t0 + 30,
                "endTime": t0 + 80,
                "operationName": "Redis GET items",
                "peer": "kubeforge-redis:6379",
                "spanType": "Exit",
                "spanLayer": "Cache",
                "componentId": 7,
                "isError": False,
            },
        ],
    },
]

req = urllib.request.Request(
    "http://127.0.0.1:12800/v3/segments",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=10) as resp:
    print("HTTP", resp.status, resp.read().decode("utf-8", errors="ignore"))
PY

kill "${PF_PID}" 2>/dev/null || true
```

**这段 JSON 最核心的 3 个字段**（看懂它你就懂了 SkyWalking 拓扑生成原理！）：
1. **`refs[].refType = "CrossProcess"`**：正是它告诉 OAP「`kubeforge-go` 的 `Entry Span` 是由 `kubeforge-frontend` 的 `seg-frontend-001` 第 `1` 号 `Exit Span` 调用过来的」，OAP 据此在服务拓扑图上画出 `frontend → go` 的连线！
2. **`peer = "kubeforge-redis:6379"` + `spanLayer = "Cache"`**：哪怕 Redis 本身**没有装任何 Agent**，只要上游 `kubeforge-go` 的 Exit Span 带上 `peer` 和 `spanLayer`，OAP 依然能推断出一个虚拟节点 `kubeforge-redis` 并画出 `go → redis` 依赖边！
3. **`spanId: 0` / `parentSpanId: -1`**：每个 Segment 内部都独立从 `0` 编号，`parentSpanId: -1` 代表本 Segment 的根入口。

> **同时验证 `kubeforge-go v2.2.0` 的 `sw8` 与 `traceparent` 头解析**（如已部署 `kubeforge`）：
> ```bash
> # 测试 W3C traceparent
> curl -i -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01" \
>   http://<KUBEFORGE_GO_URL>/api/items
> # 预期响应头含: X-Trace-ID: 4bf92f3577b34da6a3ce929d0e0e4736
>
> # 测试 SkyWalking sw8 (字段 2 为 kubeforge-trace-20261223-0001 的 Base64)
> SW8_TID=$(printf 'kubeforge-trace-20261223-0001' | base64 -w0)
> curl -i -H "sw8: 1-${SW8_TID}-c2VnLWZyb250ZW5kLTAwMQ==-1-a3ViZWZvcmdlLWZyb250ZW5k-ZmUtcG9kLTAx-R0VUIC9hcGkvaXRlbXM=-a3ViZWZvcmdlLWdvOjgwODA=" \
>   http://<KUBEFORGE_GO_URL>/api/items
> # 预期响应头含: X-Trace-ID: kubeforge-trace-20261223-0001
> ```

### 4.3 真实证据回显（[`evidence/29-skywalking-pinpoint.txt`](../evidence/29-skywalking-pinpoint.txt) 第 1–36 行）

```text
namespace/tracing created
service/skywalking-oap created
deployment.apps/skywalking-oap created
service/skywalking-ui created
deployment.apps/skywalking-ui created
Waiting for deployment "skywalking-oap" rollout to finish: 0 of 1 updated replicas are available...
deployment "skywalking-oap" successfully rolled out
deployment "skywalking-ui" successfully rolled out
Injected SkyWalking v3 segments (frontend -> go -> redis)
NAME                                  READY   STATUS    RESTARTS   AGE
pod/skywalking-oap-6857b6f767-7vj7f   1/1     Running   0          95s
pod/skywalking-ui-979dd49bb-kkp99     1/1     Running   0          95s

NAME                     TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)               AGE
service/skywalking-oap   ClusterIP   10.30.6.141    <none>        11800/TCP,12800/TCP   96s
service/skywalking-ui    ClusterIP   10.30.12.154   <none>        8080/TCP              95s
NAME                                  READY   STATUS    RESTARTS   AGE
pinpoint-collector-56c8c6647f-nch6x   1/1     Running   0          26s
pinpoint-hbase-7dd6674dfc-xf8ww       1/1     Running   0          27s
pinpoint-web-5c568fbbdc-tp4g4         1/1     Running   0          26s
skywalking-oap-6857b6f767-7vj7f       1/1     Running   0          2m21s
skywalking-ui-979dd49bb-kkp99         1/1     Running   0          2m21s
--- Pinpoint pods & HBase UI check ---
NAME                                      READY   STATUS    RESTARTS      AGE     IP           NODE                                           NOMINATED NODE   READINESS GATES
pod/pinpoint-collector-56c8c6647f-nch6x   1/1     Running   0             3m45s   10.20.0.52   gke-k8s-learn-gke-default-pool-d7d05450-hppv   <none>           <none>
pod/pinpoint-hbase-7dd6674dfc-xf8ww       1/1     Running   0             3m46s   10.20.0.51   gke-k8s-learn-gke-default-pool-d7d05450-hppv   <none>           <none>
pod/pinpoint-web-5c568fbbdc-tp4g4         1/1     Running   3 (25s ago)   3m45s   10.20.1.51   gke-k8s-learn-gke-default-pool-d7d05450-s4hn   <none>           <none>
pod/skywalking-oap-6857b6f767-7vj7f       1/1     Running   0             5m40s   10.20.1.50   gke-k8s-learn-gke-default-pool-d7d05450-s4hn   <none>           <none>
pod/skywalking-ui-979dd49bb-kkp99         1/1     Running   0             5m40s   10.20.0.50   gke-k8s-learn-gke-default-pool-d7d05450-hppv   <none>           <none>

NAME                         TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)                               AGE     SELECTOR
service/pinpoint-collector   ClusterIP   10.30.14.173   <none>        9991/TCP,9992/TCP,9993/TCP,9994/TCP   3m46s   app=pinpoint-collector
service/pinpoint-hbase       ClusterIP   10.30.2.66     <none>        2181/TCP,16010/TCP                    3m46s   app=pinpoint-hbase
service/pinpoint-web         ClusterIP   10.30.11.40    <none>        8080/TCP                              3m45s   app=pinpoint-web
service/skywalking-oap       ClusterIP   10.30.6.141    <none>        11800/TCP,12800/TCP                   5m41s   app=skywalking-oap
service/skywalking-ui        ClusterIP   10.30.12.154   <none>        8080/TCP                              5m40s   app=skywalking-ui
```

> **肉眼一眼看到对比结果**：在 `AGE 5m40s` 时，SkyWalking 的 `oap` 与 `ui` 一直是 **`RESTARTS: 0`**；而仅仅部署了 `3m45s` 的 `pinpoint-web-5c568fbbdc-tp4g4` 已经崩溃重启了 **`3` 次**！

![evidence/29 SkyWalking 0 重启 vs Pinpoint-HBase 冷启动崩溃标注](../docs/images/21f_skywalking_oap_graphql_evidence_annotated.png)

> **红框 ①②③ 导读**：① **红框 ①（SkyWalking 95s 稳启）**：`oap` 与 `ui` 双 Pod `0` 重启成功接收 `frontend -> go -> redis` v3 Segments，仅需 `:11800` / `:12800` 双端口；② **红框 ②（Pinpoint 3 分钟重启 3 次）**：`pinpoint-web` `RESTARTS=3`，Collector 需拆开 `9991–9994` 四个端口；③ **红框 ③（ZK 根因日志）**：`pinpoint-hbase` 虽 `Running` 却仍在跑 `hirb.rb` 建表，导致 `OperationTimeout` 与 `Connection refused`。

### 4.4 实测图 21a 与红框 ①→②→③ 导读（含坦诚说明）

![SkyWalking 9.7 拓扑与瀑布图](../docs/images/21a_skywalking_topology_trace_annotated.png)

> **诚实透明说明（拒绝“假装原生截图”）**：在本次 GCP 自动化截图窗口中，**SkyWalking UI 首次加载 H2 存储 SPA（单页应用）时渲染为空白页**（常见原因：OAP 刚完成 H2 初始化后前端首屏 GraphQL 查询尚未返回、无头浏览器等待时长短于 SPA 路由加载时间）。因此 `21a` **顶部明确注明**：「下图基于真实运行中 `skywalking-oap (:11800/:12800)` 与实测注入的 v3 Segments 绘制（完整终端记录见 `evidence/29-skywalking-pinpoint.txt`）」。你在本地通过 `kubectl -n tracing port-forward --address 127.0.0.1 svc/skywalking-ui 18088:8080 >/tmp/pf-sw-ui.log 2>&1 &`（避开 Go API 占用的 `:18080`！）并多等几秒刷新即可打开原生 UI 看板。

**红框 ①→②→③ 导读**：
- **红框 ①（跨服务拓扑：`frontend → go v2.2.0 → redis`）**：展示 `traceId: kubeforge-trace-20261223-0001` 对应的三跳依赖关系——`kubeforge-frontend` (`fe-pod-01 · Nginx`) 通过 `HTTP /api/items`（携带 `sw8` / `traceparent` 头）调用 `kubeforge-go` (`go-pod-01 · v2.2.0`)，后者通过 `RESP :6379 (Cache Exit)` 访问 `kubeforge-redis` (`StatefulSet · :6379`)。注意右下提示：`kubeforge-go` 会将统一 `trace_id` 同步写入响应头与 JSON stdout 日志。
- **红框 ②（Span 瀑布图：总耗时 120ms，Redis 占 50ms）**：共 `4 Spans · 2 Segments`，从上到下依次是 `[Entry] frontend GET /api/items (120ms)`、`[Exit] frontend → kubeforge-go (100ms)`、`[Entry] go GET /api/items (Ref, 90ms)`、`[Exit] go → redis GET items (50ms)`。让你直观练习从瀑布图中一眼定位占比最高的慢依赖（Redis `50ms`）。
- **红框 ③（OAP 真实运行与 v3 Segment 注入日志）**：直接截取自 [`evidence/29-skywalking-pinpoint.txt`](../evidence/29-skywalking-pinpoint.txt)，证明 `skywalking-oap-6857b6f767-7vj7f` (`10.30.6.141`)、`skywalking-ui-979dd49bb-kkp99` (`10.30.12.154`) 均已 `1/1 Running` 且 `RESTARTS=0`，并输出 `Injected SkyWalking v3 segments (frontend -> go -> redis)`。

### 4.5 SkyWalking UI (`:18088`) 三步界面实操导览（服务总览 → 拓扑图 → Trace 瀑布图）

通过 `scripts/tunnel_helper.ps1 -WithOptionalPorts`（或 `kubectl -n tracing port-forward svc/skywalking-ui 18088:8080`）打开 `http://127.0.0.1:18088` 后，建议按「**服务列表 → 拓扑连线 → 瀑布图 Span**」三步定位瓶颈：

![【集群实拍标注】SkyWalking 9.7 服务列表（已自动注册 kubeforge-frontend）](../docs/images/21h_real_skywalking_services.png)

> **实拍点按与核验要点（与下方字段与结构拆解图互补）**：
> - **入口路径**：打开 `http://127.0.0.1:18088`，在 `General-Root` 视图下停留 `Service` 页签，实测可见 `kubeforge-frontend` 已通过 `sw8` 上报自动发现并注册。
> - **空闲期指标说明**：截图窗口（`2026-12-23 11:27 ~ 11:57 UTC+0:0`）无连续压测流量，因此 `Load / Success Rate / Latency / Apdex` 显示 `No Data`；注入请求后右上角点刷新即可出数。
> - **与下图对照**：下方**字段与结构拆解图**拆解有持续流量时的 SLA、P99 与虚拟推断节点（Redis）结构。

![SkyWalking UI (:18088) 服务列表、SLA 成功率与 P99 响应时间总览（字段与结构拆解图）](../docs/images/21h_skywalking_general_service_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **① 确认隧道端口与模块入口**：核对浏览器地址为 `127.0.0.1:18088`，从左侧 `General Service` 进入服务列表；若 H2 内存库刚初始化遇空白页，稍等数秒后 `Ctrl+Shift+R` 硬刷新。
> - **② 先扫全局 SLA 与 P99**：`CPM` 代表每分钟调用量，先用顶部卡片锁定 SLA 跌破红线或 P99 异常飙高的服务，再点入详情页签（`Overview / Topology / Trace`）。
> - **③ 理解虚拟推断节点**：列表中 `kubeforge-redis` 无需安装任何 Agent，只要上游 `kubeforge-go` 在 Exit Span 写入 `peer` 就会自动聚合呈现。

![【集群实拍标注】SkyWalking 9.7 Marketplace 多层观测域矩阵](../docs/images/21i_real_skywalking_topology.png)

> **实拍点按与核验要点**：
> - **入口路径**：点击左侧图标栏最上方 **`Marketplace`**，一屏展示 SkyWalking `9.7` 原生覆盖的观测域：`General Service`、`Service Mesh`、`Kubernetes`、`Infrastructure`、`AWS Cloud`、`Browser`、`Gateway`、`Database`、`Message Queue` 与 `Self Observability`（右侧含 `Services`、`Visual Database`、`Visual Cache`、`Virtual MQ`）。
> - **验证价值**：证明 `skywalking-oap` 与 `skywalking-ui` 在 GKE 1.36 全栈联调期间 **0 次重启**即稳定提供多层观测入口。
> - **与下图对照**：下方**字段与结构拆解图**进一步拆解进入 `General Service -> Topology` 后连线上的 `CPM / SLA / 延迟` 判定逻辑。

![SkyWalking 服务拓扑图（CPM/SLA/延迟箭头）定位瓶颈节点（字段与结构拆解图）](../docs/images/21i_skywalking_topology_cpm_sla_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **① 从圆环与连线读健康度**：圆环变红提示服务自身出错或 SLA 下滑，箭头上的 `CPM / SLA / 平均延迟` 标明跨服务调用表现；本例 `go -> redis` 占 `go` 耗时 `55.6%`。
> - **② 认清画边关键字段**：下游 Entry Span 必须带 `refs[].refType="CrossProcess"`，否则拓扑会断成两座孤岛，此时优先检查 `sw8` 请求头是否被网关丢弃。
> - **③ 从慢箭头一键进链路**：排查时先点击耗时占比最高的箭头，按该调用边直接筛出慢请求 Trace 列表，比全站翻日志快得多。

![【集群实拍标注】SkyWalking 9.7 Dashboard List 内置云原生多层看板模板](../docs/images/21j_real_skywalking_trace_spans.png)

> **实拍点按与核验要点**：
> - **入口路径**：在左侧配置/看板区打开 **`Dashboard List`**，实拍可见官方预置的多层观测模板（如 `APISIX-*`、`AWS-DynamoDB-*`、`AWS_EKS-*`、`AWS_GATEWAY-*`、`AWS_S3-*`、`BookKeeper-*`、`Browser-App`），支持按 `Layer / Entity` 一键导出或导入定制模板。
> - **实操提示**：如需查看单条请求 Span 瀑布图，请切回 `General Service -> Trace` 页签并按 `traceId` 查询；下方**字段与结构拆解图**专门拆解瀑布图 `Self Time` 与 `Tags` 抽屉结构。

![SkyWalking Trace 瀑布图展开 Span 耗时定位慢 SQL/慢 Redis（字段与结构拆解图）](../docs/images/21j_skywalking_trace_waterfall_spans_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **① 精准过滤目标链路**：在查询栏输入响应头 `X-Trace-ID` 或设置 `minDuration` 与 `state=Error`，快速筛选出拉高 P99 的慢请求。
> - **② 用 Self Time 准确分锅**：`kubeforge-go` 总耗时 `90ms` 减去子 Span `Redis 50ms` 得自身耗时 `40ms`，据此优先优化占比更高的 Redis（或生产慢 SQL）而非盲目扩容 Go CPU。
> - **③ 点开右侧 Tags 抽屉定根因**：重点看 `db.statement`（脱敏 SQL）、`peer`、`http.status_code` 以及错误堆栈 `Logs`，做到有证据再调优。

---

## 五、真实云上踩坑实录：Pinpoint 2.5.4 + HBase 为什么把 `pinpoint-web` 搞重启了 3 次？

### 5.1 实测图 21b 与红框 ①→②→③ 导读

![Pinpoint 2.5.4 + HBase 实测启动诊断](../docs/images/21b_pinpoint_web_apm_annotated.png)

**红框 ①→②→③ 导读**：
- **红框 ①（同场部署 SkyWalking 与 Pinpoint 全套组件）**：列出 `tracing` 命名空间里 5 个 Pod 和 5 个 Service 的运行快照（截取时刻略晚于文本证据几秒，可见 `pinpoint-web-5c568fbbdc-tp4g4` 显示 `RESTARTS: 3 (30s ago)`，跨节点调度在 `gke-k8s-learn-gke-default-pool-d7d05450-s4hn`，而 `pinpoint-hbase` 在 `-hppv` 节点，`ClusterIP` 为 `10.30.2.66`）。
- **红框 ②（`pinpoint-web` 启动诊断：重依赖 HBase Master 初始化）**：展示 `pinpoint-web` 容器的真实 Spring Boot 2.5.4 启动日志（`Starting WebApp v2.5.4 using Java 11.0.16 on pinpoint-web-5c568fbbdc-tp4g4 with PID 1`），它启动期间立即尝试连接 `pinpoint-hbase` 的 ZooKeeper 与 HBase Master，在 HBase 还没初始化完成时直接异常退出导致重启循环。
- **红框 ③（生产选型结论：轻量化首选 SkyWalking + OTel）**：下方截取的是 `pinpoint-hbase` 容器真实输出的 JRuby/HBase `1.2.6` 建表脚本栈（`/opt/hbase/hbase-1.2.6/bin/hirb.rb:177`）——说明容器虽然早早显示 `Running`（进程没退），但**底层 HBase 正在慢吞吞地跑 JRuby 建表初始化**，远远谈不上“已就绪”！

### 5.2 逐行解剖 [`evidence/29-skywalking-pinpoint.txt`](../evidence/29-skywalking-pinpoint.txt) 末尾真实报错

```text
	at org.jruby.Main.main(Main.java:188)
2026-12-22 20:58:58,370 ERROR [main] client.ConnectionManager$HConnectionImplementation: Can't get connection to ZooKeeper: KeeperErrorCode = OperationTimeout
	at sun.nio.ch.SocketChannelImpl.finishConnect(Unknown Source) ~[?:?]
	at org.apache.hadoop.hbase.shaded.org.apache.zookeeper.ClientCnxnSocketNIO.doTransport(ClientCnxnSocketNIO.java:361) ~[hbase-shaded-client-1.7.2.jar!/:1.7.2]
	at org.apache.hadoop.hbase.shaded.org.apache.zookeeper.ClientCnxn$SendThread.run(ClientCnxn.java:1141) ~[hbase-shaded-client-1.7.2.jar!/:1.7.2]
12-22 20:58:59.059 [ter.local:2181)] INFO  o.a.h.h.s.o.a.z.ClientCnxn               : Opening socket connection to server pinpoint-hbase.tracing.svc.cluster.local/10.30.2.66:2181. Will not attempt to authenticate using SASL (unknown error)
12-22 20:58:59.059 [ter.local:2181)] WARN  o.a.h.h.s.o.a.z.ClientCnxn               : Session 0x0 for server null, unexpected error, closing socket connection and attempting reconnect
java.net.ConnectException: Connection refused
	at sun.nio.ch.SocketChannelImpl.checkConnect(Native Method) ~[?:?]
	at sun.nio.ch.SocketChannelImpl.finishConnect(Unknown Source) ~[?:?]
	at org.apache.hadoop.hbase.shaded.org.apache.zookeeper.ClientCnxnSocketNIO.doTransport(ClientCnxnSocketNIO.java:361) ~[hbase-shaded-client-1.7.2.jar!/:1.7.2]
	at org.apache.hadoop.hbase.shaded.org.apache.zookeeper.ClientCnxn$SendThread.run(ClientCnxn.java:1141) ~[hbase-shaded-client-1.7.2.jar!/:1.7.2]
```

**把整条故障因果链彻底串起来**：

```mermaid
flowchart TD
    A["同时 apply pinpoint.yaml\n3 个 Deployment 并发创建"] --> B["pinpoint-hbase Pod 处于 Running\n但内嵌 ZK(:2181) 与 HBase 1.2.6\n正在跑 hirb.rb 建表, 尚未监听端口"]
    B --> C["pinpoint-web 启动后连接\npinpoint-hbase:2181 (10.30.2.66)"]
    C --> D["第 1 阶段报错: java.net.ConnectException:\nConnection refused / OperationTimeout"]
    D --> E["典型冷启动连带报错:\nMasterNotRunningException /\nKeeperErrorCode=ConnectionLoss for /hbase/master"]
    E --> F["Spring Boot 上下文初始化失败退出\nK8s CrashLoop / RESTARTS = 3"]
```

**两句关键技术核实（避免张冠李戴）**：
1. 在 [`evidence/29-skywalking-pinpoint.txt`](../evidence/29-skywalking-pinpoint.txt) 截取的日志尾部里，直接记录的异常字符串是 `KeeperErrorCode = OperationTimeout`、`java.net.ConnectException: Connection refused`（连接 `pinpoint-hbase.tracing.svc.cluster.local/10.30.2.66:2181` 失败）以及 HBase `hirb.rb:177` 栈。
2. 当 `2181` 刚刚开始监听但 HBase Master 还没完成 ZooKeeper znode `/hbase/master` 注册时，Pinpoint 就会接着抛出图 `21b` 副标题总结的经典异常 **`MasterNotRunningException` / `KeeperErrorCode=ConnectionLoss for /hbase/master`**。两者根因完全一致：**`pinpoint-hbase` 内嵌 ZooKeeper + HBase 初始化远慢于 `pinpoint-web` 启动速度，且缺乏就绪门禁！**

### 5.3 如果公司硬要用 Pinpoint，工程上怎么彻底修好？

给 `pinpoint-web` 和 `pinpoint-collector` 加上 **`initContainer` 等待门禁**，并给 `pinpoint-hbase` 补齐 `readinessProbe` + 独立内存/存储（以下为生产参考修复片段，**无需改动仓库现有文件**）：

```yaml
# 参考修复片段 1：给 pinpoint-hbase 增加真正反映“表已建好/Master 可用”的就绪探针与更高内存
readinessProbe:
  httpGet:
    path: /master-status
    port: 16010
  initialDelaySeconds: 60
  periodSeconds: 15
  failureThreshold: 12
resources:
  requests: { cpu: "500m", memory: "2Gi" }
  limits: { cpu: "2000m", memory: "4Gi" }
```

```yaml
# 参考修复片段 2：给 pinpoint-web 增加 initContainer，等 HBase UI (16010) 和 ZK (2181) 都通了再起 JVM
initContainers:
  - name: wait-for-hbase
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        until nc -z pinpoint-hbase 2181 && nc -z pinpoint-hbase 16010; do
          echo "Waiting for pinpoint-hbase ZK(2181) & Master(16010)..."
          sleep 5
        done
```

> **更真实的生产建议**：生产环境**绝不会**把 `pinpointdocker/pinpoint-hbase` 单机一体化镜像直接丢进 K8s 就完事！必须拆分为 **独立的 ZooKeeper 3 节点 + HDFS + HBase RegionServer StatefulSet 集群**（或改用外部托管 Bigtable/HBase 服务），运维复杂度瞬间翻倍——这就是为什么下面选型表里中小团队几乎一边倒转向 **SkyWalking** 或 **OpenTelemetry + Tempo**！

![Pinpoint HBase 冷启动竞态与 initContainer 门禁 4 步 SOP](../docs/images/21n_hbase_zk_coldstart_initgate_step.png)

> **看图导览与操作要点**：
> - **① 看清“假 Running 真建表”陷阱**：`pinpoint-hbase` 容器进程虽存活却仍在跑 `hirb.rb:177` 建表，导致无门禁的 `pinpoint-web` 抢连 `10.30.2.66:2181` 报 `OperationTimeout` / `Connection refused` 并重启 3 次。
> - **② 双保险修法（探针 + 门禁）**：先给 HBase 补 `readinessProbe` 探 `/master-status:16010` 并调高内存到 `2Gi–4Gi`，再给 Web/Collector 加 `busybox` `initContainer` 同时等 `2181` 与 `16010` 连通。
> - **③ 用 RESTARTS=0 验收收口**：未就绪前 Pod 停留在 `Init:0/1` 而非疯狂崩溃；放行后确认 `RESTARTS=0` 且 `:18089` 可达，生产仍应拆出独立 HBase 集群或改用 SkyWalking。

### 5.4 Pinpoint Web (`:18089`) 核心排障界面导览（ServerMap / 散点图 → CallTree / Inspector）

> **仓库已更新修复**：最新版 [`labs/08-tracing-skywalking-pinpoint/pinpoint.yaml`](../labs/08-tracing-skywalking-pinpoint/pinpoint.yaml) 已补齐 **HBase `readinessProbe` + `initContainer` 就绪门禁 + quickstart**，显著降低冷启动重启震荡。启动转发后再打开浏览器：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n tracing port-forward --address 127.0.0.1 svc/pinpoint-web 18089:8080 >/tmp/pf-pinpoint.log 2>&1 &
```

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 推荐使用一键隧道脚本自动映射 :18088 (SkyWalking) 与 :18089 (Pinpoint)
powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User <VM_USER> -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn" -WithOptionalPorts
# 或手动单端口转发：
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --format='value(networkInterfaces[0].accessConfigs[0].natIP)'
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N -L 18089:127.0.0.1:18089 "<VM_USER>@${MGR_IP}"
```

当 HBase 初始化完成且 `pinpoint-web` 稳定就绪后，访问 **`http://127.0.0.1:18089`** 即可体验 Pinpoint 在 Java 生态里最经典的两步下钻：

![【集群实拍标注】tracing 命名空间双 APM Pod 与重启对比实证（SkyWalking 0 重启 vs Pinpoint 20 次重启）](../docs/images/21k_real_hbase_master_status.png)

> **实拍对比与核验要点（面试硬核实证！）**：
> - **重启次数悬殊**：`kubectl -n tracing get pods -o wide`（运行 `102m`）实测：**`skywalking-oap` 与 `skywalking-ui` 均保持 `0` 次重启**，而 **`pinpoint-collector` 重启 `10` 次**、**`pinpoint-web` 高达 `20` 次重启**（对照更早时点 `evidence/31` 的 `1` 次重启，可见其持续在 `2181` 连接失败下震荡）。
> - **Service 拓扑核验**：`pinpoint-hbase`（`10.30.8.210`）暴露 `2181/16010`，无独立 ZooKeeper 集群与 `initContainer` 就绪门禁直接导致下游反复震荡；这也是生产团队普遍首选 **SkyWalking + OTel** 而非单 Pod HBase 的有力实证。
> - **与下图对照**：下方**字段与结构拆解图**演示 `pinpoint-web` 稳定就绪后的 `ServerMap` 与散点图框选结构。

![Pinpoint Web (:18089) ServerMap 与散点图框选慢请求（字段与结构拆解图）](../docs/images/21k_pinpoint_servermap_scatter_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **① 核对 :18089 独立端口**：与 SkyWalking (`:18088`) 错开映射；若打不开，先查 `pinpoint-hbase` 是否仍处于冷启动建表期（对照 `21n`）。
> - **② 结合 ServerMap 看调用计数**：选中任意节点后右侧实时联动散点分布，箭头标出总请求数与 `1s/3s/5s` 慢请求、报错计数。
> - **③ 散点图拉框直捞偶发毛刺**：用鼠标在右上角高延迟区或红色 `Failed` 叉号拖拽矩形框，即刻弹出 Transaction 事务明细，点击慢行进入下钻调用栈。

![【集群实拍标注】Pinpoint 单 Pod HBase ZK 超时冷启动故障日志（OperationTimeout 与 2181 Connection refused）](../docs/images/21l_real_hbase_tables.png)

> **实拍日志根因链路（回答面试官“为什么生产不直接上单机 Pinpoint HBase？”）**：
> - **第一段根因（HBase 侧）**：`kubectl -n tracing logs deploy/pinpoint-hbase --tail=18` 打印 **`KeeperErrorCode = OperationTimeout`**（JRuby 启动建表连不上内嵌 ZooKeeper）。
> - **第二段传导（Web 侧）**：`kubectl -n tracing logs deploy/pinpoint-web --tail=18` 不断尝试连接 `pinpoint-hbase.tracing.svc.cluster.local/10.30.8.210:2181` 并抛 **`java.net.ConnectException: Connection refused`**，与上方 `20` 次重启完全吻合。
> - **与下图对照**：下方**字段与结构拆解图**展示健康态下的 Java 方法级 `CallTree` 与 `Inspector` 下钻结构。

![Pinpoint 调用栈 CallTree 与异常堆栈/JVM Inspector 下钻界面（字段与结构拆解图）](../docs/images/21l_pinpoint_calltree_inspector_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **① 看懂方法级字节码粒度**：Java 探针把 `CallTree` 细化到 `Controller -> Service -> Redis/SQL` 每个方法名、参数与 `Self(%)` 占比，一眼找出瓶颈代码行。
> - **② 免登机器直读异常堆栈**：点击标红的 `Failed` 行即可在下方展开完整 `Exception` 与 `Caused by`（如连接池耗尽、读超时）。
> - **③ 联动 Inspector 排除系统根因**：多接口同时抖动时切至 `Inspector`，同步排查 JVM Heap、Old GC 停顿与数据库连接池水位。

---

## 六、工程级客观选型对比：SkyWalking vs Pinpoint vs Jaeger vs Tempo vs OTel

不要踩「拉一踩一」的业余坑！每个方案都有它诞生的黄金场景，下面这张表直接按面试与架构评审（ADR）标准整理：

| 对比维度 | **Apache SkyWalking 9.7** | **Pinpoint 2.5.4** | **Jaeger** | **Grafana Tempo** | **OpenTelemetry (OTel)** |
| --- | --- | --- | --- | --- | --- |
| **定位角色** | 全功能 APM（Trace+Metrics+拓扑+日志关联） | 深度 Java 代码级 APM（字节码增强极细） | 专注分布式 Tracing 后端与 UI | **极低成本对象存储 Tracing 后端** | **厂商中立的采集/协议/SDK 统一标准** |
| **核心存储** | **BanyanDB / Elasticsearch / H2(实验)** | **强绑定 HBase + ZooKeeper** | ES / OpenSearch / Cassandra | **S3 / GCS / MinIO / Ceph RGW（无需重索引！）** | 无自有存储（导出至 SW/Jaeger/Tempo） |
| **协议标准** | 原生 `sw8` + 兼容 Zipkin / **OTel** | 自研 Thrift / gRPC（生态偏封闭） | 原生 Jaeger / **OTLP** | 原生 **OTLP** / Jaeger / Zipkin | **W3C `traceparent` + OTLP** |
| **多语言生态** | **极好**（Java/Go/Python/Node/PHP/Rust/Envoy） | **Java 极强**，PHP/Python/Go 支持弱 | 依赖 OTel SDK | 依赖 OTel SDK | **全语言第一标准** |
| **Agent 侵入性** | Java 无侵入；Go 编译期注入；支持 K8s Sidecar | Java 无侵入，**代码方法级追踪最细** | 需集成 SDK 或 OTel Operator 自动注入 | 同 Jaeger | Java/Python/Node 可自动注入，Go 需 SDK/eBPF |
| **K8s 部署复杂度** | **低**（单 OAP + UI，可复用 ES/BanyanDB） | **极高**（HBase/ZK/Collector/Web 全套） | 中（依赖 ES/Cassandra） | **最低**（无状态组件 + 对象存储） | 低（OTel Collector DaemonSet/Deployment） |
| **GKE 实测内存开销** | ~1.2–2 GiB（H2 实验室） | ~5 GiB+（易触发冷启动竞态） | ~2–4 GiB（含 ES） | ~1 GiB（不含对象存储） | ~256–512 MiB（仅 Collector） |
| **采样与查询能力** | 灵活采样 + 动态配置 + **原生拓扑与告警** | 默认全量/百分比，方法树下钻极强 | 支持自适应采样，UI 偏朴素 | 需配合 **Grafana TraceQL** 与 **Logs 跳查** | Collector 支持**头采样 + 尾采样（Tail Sampling）** |
| **与 Prometheus/Loki 联动** | 良好（支持 Prom Exporter 与 TraceID 日志关联） | 较弱（偏自成闭环体系） | 良好（Grafana 原生数据源） | **天花板级**（Exemplars + Derived Fields 一键跳转） | **最佳胶水层**（一套采集通吃三信号） |
| **适用团队与建议** | **国内中大型微服务 / 多语言首选** | **纯 Java 传统核心系统 / 已有 HBase 平台** | 纯 tracing 轻量需求 | **云原生重度 Grafana 技术栈降本首选** | **所有新项目必接的埋点与传输底座** |

### 一句话架构选型公式（直接背下来面试用！）

1. **新立项的云原生微服务**：代码侧统一接入 **OpenTelemetry SDK / Operator（W3C `traceparent` + OTLP）**——永远别把业务代码锁死在某一家 APM 的私有 SDK 上！
2. **想要开箱即用的服务拓扑 + 告警 + 中文文档友好**：OTel Collector 后端接 **Apache SkyWalking（BanyanDB / Elasticsearch）**；
3. **团队已有成熟 `kube-prometheus-stack` + Loki + Ceph RGW/GCS**：OTel Collector 后端接 **Grafana Tempo**，存储成本可比 ES 降低 60%–80%；
4. **纯 Java 金融/电商团队 + 已有现成 HBase 集群且极度渴求方法级调用树**：评估 **Pinpoint**。

![SkyWalking vs Pinpoint vs Tempo vs OpenTelemetry 四大 APM 架构对比](../docs/images/21e_skywalking_vs_pinpoint_hbase_arch.png)

> **红框 ①②③ 导读**：① **左一 SkyWalking 9.7（综合首选）**：2 Pod 轻量稳启、拓扑/告警/中文生态全齐，生产接 BanyanDB 或 ES；② **左二 Pinpoint 2.5.4 + HBase**：Java 方法级追踪极细但 HBase/ZK 运维重、实测易冷启动崩溃；③ **右二 Grafana Tempo + OTel**：业务代码统一接 OTel 避免锁定，后端 Tempo 直存对象存储省 `60%–80%` 磁盘成本。

![SkyWalking vs Pinpoint vs Jaeger / OTel 选型矩阵](../docs/images/21o_skywalking_vs_pinpoint_vs_jaeger_matrix.png)

> **看图导览与操作要点**：
> - **① 按四维硬指标做 ADR 评审**：横向对比语言探针、核心存储、通信端口（`11800/12800` vs `9991–9994` vs OTLP `4317/4318`）与实测内存（`2 GiB` vs `5 GiB+` vs `~1 GiB`），避免凭感觉选型。
> - **② 记住防锁定黄金公式**：新项目业务代码统一接 **OpenTelemetry**（W3C `traceparent` + OTLP），后端按需路由到 SkyWalking 或低成本 Grafana Tempo。
> - **③ 明确 Pinpoint 的适用边界**：仅在纯 Java 核心系统且公司已有成熟托管 HBase 集群、强需方法级调用树时再纳入评估。

---

## 七、可观测性三位一体联动排障标准流程（Metrics → Logs → Traces）

把 [第 09 册 Prometheus/Loki](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md)、[第 20 册 ELFK](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md) 和本册 **SkyWalking/OTel** 真正焊在一起，线上半夜 3 点报警时按以下 4 步走，**平均定位耗时（MTTR）从 40 分钟压到 3 分钟**：

```mermaid
flowchart LR
    M["1. Metrics (Prometheus/Grafana)\n发现 P99 延迟飙升或 5xx > 1%"] -- "Exemplar / 时间窗口" --> T["2. Traces (SkyWalking/Tempo)\n筛选慢/报错 TraceID\n瀑布图定位瓶颈 Span"]
    T -- "复制 trace_id\n(如 4bf92f35...)" --> L["3. Logs (Loki/Kibana)\n按 trace_id 精准捞出\n报错 Pod 的 JSON 上下文"]
    L --> R["4. 根因修复与复盘\n对应 Runbook / 第 22 册\nAI 助手给排查建议"]
```

用仓库真实的数据流演示一遍：

1. **Metrics 发现异常**：Grafana RED 看板（第 09 册）告警 `kubeforge_http_request_duration_seconds` 的 P99 突破 `200ms`，或 `kubeforge_http_requests_total{status="500"}` 飙升。
2. **Traces 定位瓶颈服务与 Span**：去 SkyWalking UI（或 Tempo）按「耗时 > 100ms」或 `isError=true` 筛选出异常链路 `kubeforge-trace-20261223-0001`，瀑布图一眼看到 `go → redis` 耗时 `50ms`（或直接报错）。
3. **Logs 精准下钻业务现场**：拿着 `trace_id`，在 **Loki** 或 **Kibana** 中一键检索：

```text
# Loki LogQL 精准检索（第 09 册）：
{namespace="kubeforge", app="kubeforge-go"} | json | trace_id="kubeforge-trace-20261223-0001"

# Kibana KQL 精准检索（第 20 册）：
kubernetes.namespace: "kubeforge" AND trace_id: "kubeforge-trace-20261223-0001"
```

对照仓库 [`evidence/17-v2-json-logs.txt`](../evidence/17-v2-json-logs.txt) 中真实产生的 `kubeforge-go` JSON 日志结构（v2.0.0 早期样例尚未注入 `trace_id`，**v2.2.0 已在 `withObservability` 中新增 `trace_id` 字段！**）：

```json
{
  "git_sha": "gitops200",
  "latency_ms": 0,
  "level": "error",
  "method": "GET",
  "path": "/api/items",
  "request_id": "714b6249704fcc46",
  "status": 500,
  "timestamp": "2026-12-22T15:10:14.509536999Z",
  "version": "v2.0.0"
}
```

而在 `kubeforge-go v2.2.0` 中，同一条日志会自动多出 `"trace_id": "<从 traceparent 或 sw8 解析出的统一 ID>"`（见第 22 册真实回显 `"trace_id": "c180028e550a9a3f0d1d00e955e159c8"`！），从而实现**指标 → 链路 → 日志**的丝滑闭环！

4. **如何打通“日志 → 链路”反向跳转？** 在 Grafana Loki 数据源里配置 `Derived Fields`，用正则 `"trace_id":"([^"]+)"` 提取 `trace_id`，点一下链接直接跳到 Tempo / SkyWalking 打开对应瀑布图——面试聊到 `Derived Fields` 和 `Prometheus Exemplars`，架构深度立刻拉开差距！

![三位一体可观测性 MTTR 压缩排障闭环图](../docs/images/21g_three_pillars_mttr_workflow.png)

> **红框 ①②③ 导读**：① **红标 ①→②（Metrics → Traces）**：从 Grafana P99/5xx 告警借助 `Exemplar` 或时间窗秒跳 SkyWalking/Tempo 瀑布图锁死瓶颈 Span（如 Redis `50ms`）；② **红标 ③（Traces → Logs）**：拿 `trace_id` 回 Loki / Kibana 还原 Pod 参数、状态码与异常堆栈；③ **红标 ④（Logs → AIOps）**：将脱敏事件送入第 22 册 `/api/ai/diagnose` 辅助分析并人工审批止血，把 MTTR 从 40 分钟压至 3 分钟。

![【集群实拍标注】Grafana Explore Loki 真实排障（loki.logging.svc 与 monitoring 命名空间 DNS 失配）](../docs/images/21p_real_grafana_trace_loki.png)

> **实拍排障要点（跨命名空间服务发现经典坑！）**：
> - **报错现场**：在 Grafana `Explore -> Loki` 执行 `{namespace="kubeforge"}`，顶部弹出 `An error occurred within the plugin`，正文报 **`lookup loki.logging.svc.cluster.local on 10.30.0.10:53: no such host`**。
> - **根因与修复**：`evidence/31` 实测 `loki-0` 实际运行在 **`monitoring`** 命名空间（而非 `logging`），将 Loki 数据源 URL 修正为 `http://loki.monitoring.svc.cluster.local:3100` 后即可恢复检索与 `Derived Fields` 跳转。
> - **与下图对照**：下方**字段与结构拆解图**拆解修复后从 Grafana 5xx 曲线 -> Loki `trace_id` -> SkyWalking 瀑布图的完整串联路径。

![Grafana 5xx 曲线 -> Loki trace_id -> SkyWalking 瀑布图一键跳转（字段与结构拆解图）](../docs/images/21p_trace_id_log_metric_jump_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **① 从 Prometheus 5xx 红峰拿线索**：仅对路由模板 `route` 聚合报警，通过 **OpenMetrics Exemplars** 抽样挂出异常 `trace_id`，绝不把 `trace_id` 放进指标 label 防止高基数炸库。
> - **② 配置 Loki Derived Fields 建超链**：在 Grafana Loki 数据源用正则 `"trace_id":"([^"]+)"` 提取字段并拼出 SkyWalking/Tempo 跳转 URL，实现从单行 JSON 日志一键直跳瀑布图。
> - **③ 三端共用同一 trace_id 闭环**：`kubeforge-go v2.2.0` 的 `withObservability` 会把统一 ID 写入响应头、stdout JSON 日志（Loki / Kibana 通用），最终在 `:18088` 瀑布图锁定报错 Span。

---

## 八、踩坑急救包（6 大真实 / 高频排障速查）

| # | 症状 / 报错 | 根因定位 | 一步急救与彻底方案 |
| :---: | --- | --- | --- |
| **1** | **SkyWalking UI 首次打开空白页** | `SW_STORAGE=h2` 下 OAP 仍在初始化表结构，或 SPA 前端静态资源/GraphQL 请求超时（见 `21a` 实测说明） | 先 `curl http://127.0.0.1:12800/internal/l7check` 或查 OAP 日志确认无报错，再硬刷新浏览器 `Ctrl+Shift+R`；注意 `SW_OAP_ADDRESS` 必须带 `http://` |
| **2** | **`pinpoint-web` `RESTARTS` 持续增长，报 `OperationTimeout` / `Connection refused` / `MasterNotRunningException`** | `pinpoint-hbase` 内嵌 ZK 与 HBase 1.2.6 初始化慢（`hirb.rb` 建表耗时），`pinpoint-web` 无等待门禁直接抢跑 | 观察 3–5 分钟等待 HBase Master 注册完毕；彻底解决需加 `initContainer` 等待 `2181`+`16010`、调大 `memory` 至 `2Gi–4Gi`，或生产换独立 HBase 集群 |
| **3** | **注入 `sw8` 后 `kubeforge-go` 的 `X-Trace-ID` 变成了随机 32 位 hex** | `sw8` 字段 2（`parts[1]`）不是合法的 Standard Base64（缺 `=` padding 或误用了明文/URL-safe `-`/`_`） | 确认编码为标准 Base64（如 `printf 'xxx' \| base64 -w0`）；检查中间网关/Nginx 有没有把自定义头丢弃（`underscores_in_headers`） |
| **4** | **SkyWalking 拓扑图断成了两张孤岛** | 下游 Entry Span 缺失 `refs`（`CrossProcess`），或 `sw8` 没有成功透传，导致上游 Exit 和下游 Entry 的 `traceId` 不同 | 检查出站 HTTP 客户端是否挂载追踪拦截器；核对 `kubeforge-go` 日志里的 `trace_id` 与上游网关日志是否完全一致 |
| **5** | **SkyWalking OAP 重启后所有历史 Trace 蒸发** | `skywalking.yaml` 使用了内存模式 `SW_STORAGE=h2`，无持久化存储 | 实验用 H2 正常；生产环境务必切换 `SW_STORAGE=elasticsearch`（配 ILM 保留 7–14 天）或 `banyandb`（配持久化 PVC） |
| **6** | **接入全量 Tracing 后集群存储/网卡费用暴涨** | 100% 头采样（Head Sampling）把海量健康检查 `/healthz`、`200 OK` 全部存盘 | 过滤 `/healthz`、`/readyz`、`/metrics` 路径；将普通 `200` 请求采样率调到 **1%–10%**，改用 **OTel Collector 尾采样（Tail Sampling）** 实现「**错误与慢请求 100% 保留，正常请求 5% 采样**」！ |

![生产环境 APM 采样率调优与 CPU 开销控制 4 步卡片](../docs/images/21q_apm_sampling_overhead_guide.png)

> **看图导览与操作要点**：
> - **① 区分演练期与生产期采样率**：本地/staging 验证阶段开 `1.0`（100%）确保每次测试都能查到链路；上线前先配黑名单过滤 `/healthz`、`/readyz`、`/metrics`，立刻省下 `30%–50%` 噪声流量。
> - **② 用两层尾采样保住关键故障**：第一层按 `traceID` 一致性哈希分发，第二层对 `ERROR` 与 `>1s` 慢请求 `100%` 保留、正常 `200` 请求按 `5%–10%` 留存，兼顾省钱与零漏报。
> - **③ 守住业务与采集器稳定性底线**：Java 探针预留 `3%–8%` CPU；Go 必须用异步 `BatchSpanProcessor`（禁生产用 `SimpleSpanProcessor`），Collector 配 `memory_limiter` 防大促 OOM。

---

## 九、安全清理与零残留验真（省钱红线！）

**执行环境**：`[管理机 k8s-mgr 终端]`

实验验证完毕后，务必清理 `tracing` 命名空间释放 **~7 GiB RAM 限制额度**（Pinpoint 三件套 + SkyWalking 双件套非常吃内存！）：

```bash
# 1. 一键删除 tracing 命名空间（同时销毁 SkyWalking 与 Pinpoint 全部资源）
bash ~/k8s-learn-gcp/scripts/lab_profile.sh down tracing

# 2. 确认命名空间已完全消失
kubectl get ns tracing

# 3. 确认无残留 LoadBalancer / 外部 IP / PVC（本实验默认全部为 ClusterIP + H2/容器盘）
kubectl get pvc,svc -A | grep -E "tracing|skywalking|pinpoint" || echo "CLEAN: zero tracing leftovers!"

# 4. 如果不再继续做第 22 册，直接销毁整个 GKE 集群确保费用归零！
# bash ~/k8s-learn-gcp/scripts/down_gke.sh
```

> **成本提示**：`skywalking.yaml` 与 `pinpoint.yaml` 均采用 `ClusterIP` 且未申请云盘 PVC，删除 `tracing` 命名空间后**零云盘/IP 残留**；但底层 `fullstack`（`2 × n2-standard-4 Spot`）节点仍在按秒计费，不学了必须执行 `scripts/pause_lab.sh` 或 `scripts/down_gke.sh` 并停机 `k8s-mgr`！

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 省钱模式 | 适用场景 | 一键命令 | 保留状态与费用 |
| --- | --- | --- | --- |
| **模式 A：0 节点休眠** | 明天继续学第 22 册（间隔 `<3` 天） | `bash scripts/pause_lab.sh --detach-lb` | 保留全部 `etcd` / CRD 状态与 `k8s-mgr` 数据，算力费用归 `$0/h`；次日 `bash scripts/resume_lab.sh --chapter 22`（仅需 `standard` 档）2 分钟恢复 |
| **模式 B：跨周彻底销毁** | 暂缓学习超过 3 天 | `bash scripts/lab_profile.sh down tracing && bash scripts/down_gke.sh` | 彻底回收 `fullstack` `8C/32G` 集群并停机 `k8s-mgr`，确保云端账单归零（详见第 11 册） |

---

## 本章高频面试真题与深挖追问

### Q1. Metrics、Logs、Traces 三者有什么区别？在故障排查中怎么配合？
> **参考答法**：Metrics 解决「**有没有问题**」（聚合数值、低成本长期存、适合告警），Traces 解决「**慢/错在哪一跳**」（跨服务调用树与耗时分解），Logs 解决「**为什么错**」（代码行、堆栈、业务参数）。线上排障按 **Metrics 告警 → Traces（经 Exemplars 或时间窗口）定位慢/错 Span → 拿 `trace_id` 去 Logs（Derived Fields）看现场** 的闭环流转。

> **面试官连环追问**：为什么不能干脆把 `trace_id` 加进 Prometheus 指标的 Label 里，直接按 `trace_id` 查延迟曲线？
> **追问满分答法**：`trace_id` 每次请求都唯一，属于极致**高基数（Unbounded Cardinality）**字段；塞进 Prometheus 会瞬间生成数亿条 Time Series，在几分钟内打爆 TSDB 内存和磁盘！正确关联机制是 **OpenMetrics Exemplars**（只在直方图桶里附着 1 个抽样 `trace_id` 指针，零基数膨胀）。

### Q2. 简述 Trace、Span、Segment（SkyWalking）和 Context Propagation 的关系。
> **参考答法**：一条完整用户请求是一棵 `Trace` 树（全局唯一 `TraceID`）；每个网点的一次调用记录叫 `Span`（含 `Entry`、`Exit`、`Local` 三类）；SkyWalking 为了减少上报次数，把同一线程/进程内的多个 Span 打包成一个 `Segment` 批量上报；跨进程不丢 `TraceID` 靠的就是 `Context Propagation`——将上下文塞进 HTTP Header（W3C `traceparent` / SkyWalking `sw8`）、gRPC Metadata 或 MQ Message Headers 里传递。

> **面试官连环追问**：在瀑布图里如果看到父 Span 耗时 `90ms`、唯一子 Span（查 Redis）耗时 `50ms`，你怎么判断是改 Redis 还是改业务代码？
> **追问满分答法**：先看 **Self Time**（`90 - 50 = 40ms`）与占比：Redis 单跳占了 `55.6%`，优先级更高（排查慢 Key/大 Value/跨可用区 RTT/连接池排队）；但若自身 `40ms` 异常偏高，也应顺查 GC 停顿、CPU 限流（Throttling）或串行未计入 Span 的本地 JSON 序列化逻辑。

### Q3. W3C `traceparent` 的格式是什么？和 SkyWalking `sw8` 有什么区别？
> **参考答法**：`traceparent` 是 `00-<32hex trace-id>-<16hex parent-id>-<2hex flags>`（4 段固定长度），是国际通用标准、OTel/Jaeger/Tempo/Envoy 原生兼容；`sw8` 是 SkyWalking 私有 8 段式 `-` 分隔协议，字符段经过 Base64 编码，额外携带了上游 `Service`、`Instance`、`Endpoint`、`peer` 等拓扑冗余信息，因此 SkyWalking OAP 无需再查上游就能即时算出拓扑边。本项目 `kubeforge-go v2.2.0` 的 `extractTraceID` 同时支持 `traceparent`、`sw8`（Base64 解码第 2 段）和 `X-Trace-ID` 回退。

> **面试官连环追问**：如果 Nginx 或某老网关转发时把自定义追踪头弄丢了，你在排查时会怎么定位断链发生在哪一跳？
> **追问满分答法**：逐跳 `curl -v` 与日志对账：① 在上一跳出站前抓包/打日志确认发出了 `traceparent`/`sw8`；② 查中间网关是否丢弃了含下划线或非标准头（如 Nginx `underscores_in_headers`）；③ 核对下游入口 `extractTraceID` 是否因 Base64 缺 padding 解析失败并回退成了随机 32 位 hex。

### Q4. 异步消息队列（Kafka / RabbitMQ）或 Go 协程池/线程池切换时，`trace_id` 会不会丢？怎么解决？
> **参考答法**：**一定会丢！** 因为 HTTP Header 不会自动流过线程边界或 MQ。解决思路：① **消息队列**：生产者把 `traceparent`/`sw8` 写入 Kafka/RabbitMQ 消息头（Headers），消费者取出后用 `CrossProcess` 引用（Link）新建子 Span，注意异步消费通常用 `Span Link` 而非同步嵌套延长父 Span 耗时；② **Go 语言**：显式传递 `context.Context`，禁止用 `context.Background()` 截断链路；③ **Java**：使用 `RunnableWrapper` / `TransmittableThreadLocal` 透传线程池上下文。

> **面试官连环追问**：为什么 Kafka 批量消费场景下推荐用 `Span Link` 而不是普通的父子 Span 嵌套？
> **追问满分答法**：因为一条消费批处理可能一次拉取来自 100 个不同生产者请求的 100 条消息，单个 Span 只能有 1 个 `ParentSpanID`，且异步堆积数小时会让上游生产者 Span 耗时虚高失真；**`Span Link`** 允许 1 个消费者 Span 同时关联多个上游 `TraceID` 上下文，又不拉长生产端耗时统计。

### Q5. 你真实对比部署过 SkyWalking 和 Pinpoint 吗？Pinpoint 为什么在 K8s 里难落地？
> **参考答法**：我在 GKE 集群（历史 `evidence/29`）同场部署过 `SkyWalking 9.7.0` 和 `Pinpoint 2.5.4`。SkyWalking `oap` + `ui` 两个 Pod `95s` 内稳定 `Running`（`RESTARTS=0`）；而 Pinpoint 强绑定 **HBase + ZooKeeper**，`pinpoint-hbase` 内嵌 HBase 1.2.6 初始化极慢，实测日志出现 `OperationTimeout` / `Connection refused (2181)`（未就绪还会抛出 `MasterNotRunningException / ConnectionLoss for /hbase/master`），导致 `pinpoint-web` 在前 3 分 45 秒内崩溃重启了 3 次，且需开放 `9991–9994` 四个采集端口。因此云原生环境除非已有托管 HBase 集群且强需 Java 方法级细粒度追踪，否则首选 **SkyWalking** 或 **OTel + Tempo**。

> **面试官连环追问**：如果甲方因为历史原因强要求你在 K8s 里上线 Pinpoint，你会做哪些最小改造保证稳定？
> **追问满分答法**：① 抛弃单机一体化 HBase 镜像，拆成独立 **3 节点 ZK + HDFS + HBase StatefulSet**（或托管服务）；② 给 `pinpoint-hbase` 配真实反映 Master 就绪的 `readinessProbe`（`/master-status:16010`）与 `2Gi–4Gi` 内存；③ 给 `pinpoint-web`/`collector` 加 `initContainer` 等待 `2181` 与 `16010` 同时连通后再起 JVM。

### Q6. 生产环境 SkyWalking 的 `SW_STORAGE=h2` 能上吗？该换什么？
> **参考答法**：绝不能上。H2 是内存数据库，Pod 重启数据全丢且不支持多 OAP 副本水平扩容。生产环境应切换为 **Elasticsearch 8 / OpenSearch**（生态成熟、支持 ILM 滚动清理与复杂检索）或 **BanyanDB**（SkyWalking 官方自研专用时序+Trace 存储，资源与磁盘成本更低）。

> **面试官连环追问**：切换成 Elasticsearch 存海量 Trace 后，如何防止把业务日志所在的 ES 集群拖垮？
> **追问满分答法**：**物理隔离集群**（Trace 与业务日志分不同 ES 集群，防止大范围排查扫垮彼此）+ 缩短 Trace 保留周期（通常 `7–14` 天足够排障）+ 配 **ILM** 自动滚转删除 + 下调健康请求采样率或改迁 **BanyanDB / Tempo**。

### Q7. 高并发下全量采集 Trace 撑爆存储怎么办？（头采样 vs 尾采样）
> **参考答法**：先做**入口黑名单**过滤 `/healthz`、`/readyz`、`/metrics` 等探针流量。再权衡采样策略：**头采样（Head Sampling）** 在请求入口按固定概率（如 5%）决定采不采，开销小但容易漏掉关键 500 报错；**尾采样（Tail Sampling）** 借助 **OTel Collector** 把整条 Trace 在内存缓冲数秒，发现含 `status>=500` 或 `latency > 1s` 的异常链路 **100% 留存**，其余正常链路按 1%–5% 丢弃——缺点是需要按 `TraceID` 做一致性哈希路由（Load-Balancing Exporter），确保同一条 Trace 的所有 Span 落到同一个 Collector 副本！

> **面试官连环追问**：尾采样需要把整条 Trace 在内存缓冲几秒钟，在大促流量洪峰时 OTel Collector OOM 了怎么办？
> **追问满分答法**：配两层 Collector：① 第一层轻量无状态 Agent 负责收流并通过 `loadbalancingexporter` 按 `traceID` 哈希分发到第二层尾采样集群；② 在尾采样层设置 `num_traces` / `memory_limiter` 硬上限，内存逼近 80% 时主动丢弃旧缓冲保命，宁可少采也不拖死采集链路。

### Q8. Java Agent 字节码增强与 eBPF 无侵入追踪各有什么优缺点？
> **参考答法**：Java Agent（如 SkyWalking/Pinpoint/OTel Java Agent）利用 `Instrumentation` + ByteBuddy 在类加载期改写字节码，优势是**信息极细**（能拿到 SQL 参数、方法栈、异常）；缺点是仅限 JVM 生态、有约 3%–8% CPU/内存开销。eBPF（如 Grafana Beyla / DeepFlow / Pixie）在内核态挂载 `uprobe`/`kprobe` 抓包解析协议，优势是**真正零侵入跨语言**（甚至不用重启应用），缺点是对 TLS 加密流量和复杂异步上下文还原（如业务自定义线程池）不如应用层 SDK 精确。

> **面试官连环追问**：如果线上是 Go 语言微服务，为什么不能像 Java 那样直接在启动脚本里加一个 `-javaagent` 参数实现零侵入？
> **追问满分答法**：Go 编译成静态机器码，没有 JVM 字节码和运行期动态类加载机制！Go 要做到低侵入追踪主要有两条路：① **编译期 AST 插桩**（如 `skywalking-go` 在 `go build -toolexec` 阶段自动改源码插探针）；② **eBPF 内核观测**（无需重编译）或标准推荐的 **`otelhttp` SDK 显式中间件**。

### Q9. Grafana Tempo 为什么说比 Elasticsearch 存 Trace 便宜很多？
> **参考答法**：Elasticsearch 需要给每个字段建**倒排索引**，索引体积膨胀且非常吃内存与 SSD；Tempo 的核心思想是**放弃对 Trace 内部属性的全局倒排索引**，只按 `TraceID` 建极简索引，把 Trace 压缩块直接写入廉价对象存储（GCS/S3/Ceph RGW）。日常从 Prometheus/Loki 拿到 `trace_id` 直接 `O(1)` 精确查出（新版本也补齐了 Parquet 块上的 TraceQL 标签搜索）。

> **面试官连环追问**：既然 Tempo 放弃了全局倒排索引，那如果用户只说“帮我找出刚才所有慢于 2 秒的下单链路”，手里并没有 `trace_id` 怎么办？
> **追问满分答法**：① 现代 **Tempo 2.x** 支持在 Parquet 块上执行 **TraceQL** 按属性（`duration > 2s && resource.service.name="order"`）扫描近期块；② 更常用工程组合是先用 **Loki** 搜 `latency_ms > 2000` 拿到具体 `trace_id` 列表，或从 Prometheus **Exemplars** 拿到慢样本 `trace_id`，再跳 Tempo 打开完整瀑布图！

### Q10. 如果你来主导把当前 `kubeforge-go v2.2.0` 改造为完整分布式追踪，最小改造步骤是什么？
> **参考答法**：当前 `extractTraceID` 已完成了 `traceparent` / `sw8` 入口解析与日志绑定。最小生产改造分 3 步：① 引入 OpenTelemetry Go SDK（`otel` + `otlptracegrpc`），配置全局 `TextMapPropagator` 兼容 `TraceContext` 与 `Baggage`；② 将 `http.ServeMux` 包裹 `otelhttp.NewHandler`，并用 `otelhttp.NewTransport` 替换 `s.httpClient.Transport` 让出站调用（如 `/api/ai/diagnose` 调 Ollama、调 RabbitMQ）自动注入 `traceparent`；③ 给 Redis 客户端（`internal/redisclient`）加上手工子 Span，并将 OTLP 统一导出到 **OTel Collector**（后端再灵活路由给 SkyWalking 或 Tempo，不锁定业务代码！）。

> **面试官连环追问**：接入 OTel SDK 后，如果后端 OTel Collector 突然宕机了，会不会阻塞 `kubeforge-go` 的业务 HTTP 响应？
> **追问满分答法**：不会，只要配置正确！OTel `BatchSpanProcessor` 默认采用**异步内存环形队列批量上报**，不走业务同步路径；一旦队列打满会**丢弃新 Span 并打内部告警日志**，而绝不阻塞业务请求 goroutine（切忌在生产误用仅限调试的 `SimpleSpanProcessor`）。

---

> **导航**：← 上一册：[第 20 册：企业级日志平台构建 EFK / ELFK 架构与 Filebeat-Logstash-ES-Kibana 全栈实战](./20-企业级日志平台构建_EFK-ELFK架构_Filebeat-Logstash-ES-Kibana全栈实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 22 册：云原生 AI 与大模型工程化——Kubernetes 部署 LLM 推理服务与弹性扩缩实战](./22-云原生AI与大模型工程化_Kubernetes部署LLM推理服务与弹性扩缩实战.md) →
