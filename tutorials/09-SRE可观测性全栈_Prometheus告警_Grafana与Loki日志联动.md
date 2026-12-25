# 第 09 册：SRE 可观测性全栈 Prometheus 告警、Grafana 与 Loki 日志联动

> **导航**：← 上一册：[第 08 册：CI/CD 持续交付演进 从 Jenkins 直连到 Helm 与 Argo CD GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) →
>
> **KubeForge 全链路位置**：**第 9 站（指标与轻量日志观测）** · 上一站：[08 CI/CD 与 GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) → 本站产出：Prometheus/Alertmanager/Grafana + Alloy/Loki 联动大盘 → 下一站：[10 混沌故障演练](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md)
>
> **本册对应闸门**：`G5`（Prometheus 监控与告警闭环）+ `G7`（Alloy + Loki 日志联动） · **预计学习时长**：120–150 分钟 *(注：`G5`/`G7` 为本课程内部里程碑验收编号，非 Kubernetes 术语)*
> **本册包含**：**24 张高清图解与实拍红框标注图**（含 5 张新增脱敏实拍标注截图、9 张实拍标注与架构图 `09a–09i`，以及 10 张字段与结构拆解图与排障图解 `09j–09s`：Prometheus Targets 与 PromQL 拆解图、Alertmanager 静默与抑制拆解图、Grafana 双数据源与 Loki Explore 拆解图、512Mi OOM 修复流、双 Worker 拓扑、RED 指标矩阵、低基数 4 步 SOP 及 ServiceMonitor 握手排障图）+ 10 条必考 PromQL 逐词拆解 + **真实踩坑 #2（Loki 只读盘）** 与 **真实踩坑 #4（Grafana `256Mi` OOMKilled 重启 4 次 + `emptyDir` 面板丢失！）** + 高基数爆炸原理 + 端到端故障注入联动演练。
> **本册学完你能独立做到**：部署精简生产版 `kube-prometheus-stack` + Loki + Alloy、解决 `ServiceMonitor` 标签握手问题、看懂并亲手写出 10 条 SRE 高频 PromQL、配置 Alertmanager 分组/抑制/静默规则、导入 [`kubeforge-red-dashboard.json`](../monitoring/dashboards/kubeforge-red-dashboard.json) 并完成「看到 5xx 尖峰 → 关联 Loki JSON 错误日志 → 锁定 `request_id` 定位根因」的完整值班排障闭环！
>
> > **本章最低集群规格与断档恢复**：`standard` 档（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`）。断档续学执行：`bash scripts/resume_lab.sh --chapter 09`。
> >
> > **`kubeadm ↔ GKE` 核心对照**：本地 `kubeadm` 需提前装 NFS/Local-Path Provisioner 才能让 Loki 动态拿到 PVC；GKE 开箱提供 **`standard-rwo`** 动态云盘（但销毁前必须先删 `sts loki` 再删 `pvc`，否则 `5Gi pd-standard` 盘会变成孤儿持续扣费！）。此外 GKE 默认隐藏控制面 etcd/scheduler 组件，监控指标视角聚焦于业务层与节点 `node-exporter`。

### 本册资产、Helm Chart 与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **监控 Helm Values** | [`monitoring/prom-stack-values.yaml`](../monitoring/prom-stack-values.yaml) | 已显式固定 `uid: Loki`；Alertmanager webhook 指向 `/api/events`（实验密码 `kubeforge-admin` 仅供 SSH 隧道本地演示） | 仓库清单 |
| **AlertmanagerConfig** | [`monitoring/alertmanager-config.yaml`](../monitoring/alertmanager-config.yaml) | 声明式 `AlertmanagerConfig` CRD 路由与抑制规则 | 仓库清单 |
| **告警规则清单** | [`monitoring/prometheus-rules.yaml`](../monitoring/prometheus-rules.yaml) | 4 条 `PrometheusRule`（含 `clamp_min` 防除零） | 仓库清单 |
| **独立 ServiceMonitor** | [`monitoring/servicemonitor.yaml`](../monitoring/servicemonitor.yaml) | 与 Helm 模板**二选一**，避免双倍抓取 | 仓库清单 |
| **Grafana 大盘 JSON / CM** | [`monitoring/dashboards/kubeforge-red-dashboard.json`](../monitoring/dashboards/kubeforge-red-dashboard.json) · [`monitoring/dashboards/kubeforge-red-dashboard-cm.yaml`](../monitoring/dashboards/kubeforge-red-dashboard-cm.yaml) | 6 面板 RED + Loki 同屏联动（含 GitOps sidecar ConfigMap 封装） | 仓库清单 |
| **日志栈 Helm Values** | [`logging/loki-values.yaml`](../logging/loki-values.yaml) · [`logging/alloy-values.yaml`](../logging/alloy-values.yaml) | `logging` 命名空间 + `SingleBinary` `5Gi` PVC + `Alloy` DaemonSet | 仓库清单 |
| **应用 Helm ServiceMonitor** | [`deploy/helm/kube-forge/templates/servicemonitor.yaml`](../deploy/helm/kube-forge/templates/servicemonitor.yaml) · [`deploy/helm/kube-forge/templates/app.yaml`](../deploy/helm/kube-forge/templates/app.yaml) | 已用 `.Capabilities.APIVersions.Has "monitoring.coreos.com/v1/ServiceMonitor"` 守卫防 CRD 缺失报错 | 仓库清单 |
| **实测证据文件** | [`evidence/11-monitoring.txt`](../evidence/11-monitoring.txt) · [`evidence/12-logging.txt`](../evidence/12-logging.txt) · [`evidence/17-v2-json-logs.txt`](../evidence/17-v2-json-logs.txt) · [`evidence/18-loki-query.txt`](../evidence/18-loki-query.txt) · [`evidence/19-prom-rules.txt`](../evidence/19-prom-rules.txt) | Pod 就绪、规则健康、JSON 日志与 LogQL 回显 | 仓库证据 |
| **Helm Chart** | `prometheus-community/kube-prometheus-stack` | 监控告警全家桶（Prometheus / Alertmanager / Grafana / node-exporter） | [prometheus-community/helm-charts](https://github.com/prometheus-community/helm-charts) |
| **Helm Chart** | `grafana/loki` | Chart `7.7.0` / Loki `3.6.20`（默认只读根盘，需开 `persistence`） | [grafana/loki](https://github.com/grafana/loki) |
| **Helm Chart** | `grafana/alloy` | DaemonSet 日志采集（替代已弃用/进入维护态的 Promtail） | [grafana/alloy](https://github.com/grafana/alloy) |

> **历史快照与当前仓库差异提醒**：仓库最新规范统一将 Loki + Alloy 部署在 **`logging` 命名空间**（[`logging/loki-values.yaml`](../logging/loki-values.yaml) 与 [`logging/alloy-values.yaml`](../logging/alloy-values.yaml)）；若在部分历史截图（如 `09m`）中看到 Loki 曾装在 `monitoring` 命名空间，或旧文档提到 Promtail，请一律以**当前仓库 `logging` 命名空间 + `Alloy` DaemonSet** 为准！

---

## 一、零基础大白话导读：可观测性三大支柱与五大组件分工

### 1.1 生活类比：医院重症监护室的「三件套」

很多初学者一听 Prometheus、Alertmanager、Grafana、Alloy、Loki 五个名字脑袋就嗡嗡响。别慌，用**医院体检**一秒分清**三大支柱（Metrics / Logs / Traces）**：

1. **Metrics（指标）= 床头心率/血压监护仪**：每 15 秒报一个数字（QPS=120、5xx=38%、内存=72%），占空间极小、画趋势图极快、最适合设告警阈值。
2. **Logs（日志）= 医生的详细病历本 / 飞机黑匣子**：记录某一次请求到底发生了什么（哪毫秒进来的、带了什么 `request_id`、报了哪行错）。体积大，用来在监护仪报警后**深挖根因**。
3. **Traces（链路追踪）= 顺丰快递全程物流单号**：记录一个请求穿过 Nginx → Go → Redis → DB 每一站分别耗时多久（本项目 V2 用 `X-Request-ID` 串联日志，进阶可接入 OpenTelemetry + Tempo）。

```mermaid
flowchart LR
    subgraph APP["kubeforge 业务命名空间"]
        GO["kubeforge-go Pod x2<br/>暴露 :8080/metrics + JSON stdout"]
        FE["kubeforge-frontend (Nginx)<br/>stdout 访问日志"]
    end
    subgraph MON["monitoring 命名空间"]
        PROM["Prometheus<br/>(定时 Pull 抓取 /metrics + 算告警)"]
        AM["Alertmanager<br/>(分组/抑制/静默/发通知)"]
        GRAF["Grafana<br/>(统一大盘 + Explore 探索)"]
    end
    subgraph LOG["logging 命名空间"]
        ALLOY["Alloy DaemonSet<br/>(每节点采日志 + 提取低基数 label)"]
        LOKI["Loki SingleBinary<br/>(5Gi standard-rwo PVC 持久化)"]
    end
    PROM -- "每 15s Pull" --> GO
    PROM -- "触发 Pending/Firing" --> AM
    ALLOY -- "采集 stdout" --> GO
    ALLOY -- "采集 stdout" --> FE
    ALLOY -- "Push 日志流" --> LOKI
    GRAF -- "PromQL 查询" --> PROM
    GRAF -- "LogQL 查询" --> LOKI
```

![SRE 可观测性双轨架构图](../docs/images/09f_prom_alert_loki_arch.png)

### 1.2 五大组件「做什么 / 绝不做什么」清晰边界表

| 组件 | 核心职责（做什么） | **明确不负责什么（面试别答混！）** |
| --- | --- | --- |
| **Prometheus** | 定时 Pull 抓取 `/metrics`、存时序数据、执行 PromQL 与 `PrometheusRule` | **不直接发邮件/钉钉/Webhook 通知**、不存全文日志 |
| **Alertmanager** | 接收告警 → **分组（`group_by`）、去重、抑制（`inhibit`）、静默（Silence）与路由** | 不计算 PromQL 表达式 |
| **Grafana** | 统一可视化大盘与 `Explore` 探索界面（同时查 Prometheus + Loki） | 不存储任何原始指标或日志 |
| **Alloy** | 以 DaemonSet 跑在每台节点上采集容器日志、解析 JSON 并推送给 Loki | 不做日志长期存储与查询 |
| **Loki** | 存储和查询日志（只索引少量低基数 Label + 压缩日志块，比 ES 省 5~10 倍内存） | **绝不把高基数字段（如 `request_id`、用户 IP）设为索引 Label！** |

```mermaid
flowchart TB
    subgraph DUAL["双轨职责分工：先指标发现异常，再日志锁死根因"]
        M1["指标流 Metrics<br/>低开销数字时序 (15s Pull)"] --> M2["Prometheus TSDB + PromQL<br/>发现 5xx/P99 异常与触发告警"]
        L1["日志流 Logs<br/>完整请求 JSON (DaemonSet Push)"] --> L2["Alloy -> Loki (低基数 Label)<br/>按 request_id 下钻报错现场"]
        M2 --> G["Grafana 同屏联动<br/>(指标尖峰时段 + Explore 日志)"]
        L2 --> G
    end
    subgraph P99["PromQL P99 延迟四步拆解流水线"]
        S1["1. 取分桶 Counter<br/>..._duration_seconds_bucket[5m]"] --> S2["2. 算每秒桶增量<br/>rate(..._bucket[5m])"]
        S2 --> S3["3. 保留 le 跨 Pod 求和<br/>sum by (le, route) (...)"]
        S3 --> S4["4. 线性插值求 99 分位<br/>histogram_quantile(0.99, ...)"]
    end
```

---

## 二、部署 `kube-prometheus-stack` 与两大真实踩坑（Grafana OOM & 标签握手）

### 2.1 [`monitoring/prom-stack-values.yaml`](../monitoring/prom-stack-values.yaml) 逐行掰开讲

为了在 2 台 Spot 节点的小集群里稳稳跑下整套监控，我们刻意精简了资源上限并写死了几个关键开关：

```yaml
prometheus:
  prometheusSpec:
    retention: 24h                        # 仅保留 24 小时时序数据，节省云盘与内存
    resources:
      requests: { cpu: 100m, memory: 256Mi }
      limits:   { cpu: 500m, memory: 768Mi }
    # ★ 关键开关（设为 false = 不挑食！任何命名空间的规则和 ServiceMonitor 都能被发现）
    ruleSelectorNilUsesHelmValues: false
    serviceMonitorSelectorNilUsesHelmValues: false
    podMonitorSelectorNilUsesHelmValues: false

alertmanager:
  alertmanagerSpec:
    resources:
      requests: { cpu: 20m, memory: 64Mi }
      limits:   { cpu: 100m, memory: 128Mi }
  config:
    global:
      resolve_timeout: 5m                 # 5 分钟没再收到 Firing 就自动标为 Resolved
    route:
      group_by: ['alertname', 'namespace']  # 同名同命名空间合并为 1 条，防告警轰炸
      group_wait: 10s                     # 首次触发等 10 秒，凑齐一批告警再发出
      group_interval: 1m                  # 同组有新成员加入时隔 1 分钟再汇总
      repeat_interval: 1h                 # 一直没好时隔 1 小时提醒一次
      receiver: 'null-webhook'            # 默认丢进空接收器（实验免骚扰）
      routes:
        - match: { severity: critical }   # 严重告警走单独路由
          receiver: 'kubeforge-webhook'
    receivers:
      - name: 'null-webhook'
      - name: 'kubeforge-webhook'
        webhook_configs:
          # POST 告警 JSON 至 kubeforge-go 的 /api/events（返回 HTTP 202 Accepted）；生产换成钉钉/飞书/Slack/PagerDuty！
          - url: 'http://kubeforge-go.kubeforge.svc.cluster.local:80/api/events'
            send_resolved: true
    inhibit_rules:
      # ★ 告警抑制：如果整个 Service 都零端点断流了（根因），就自动闭嘴下面的 5xx 告警（症状）！
      - source_match: { alertname: KubeForgeServiceNoEndpoints }
        target_match: { alertname: KubeForgeHighErrorRate }
        equal: ['namespace']

grafana:
  # [注意] 安全声明：kubeforge-admin 仅作为本实验通过 SSH 本地隧道访问时的 Grafana 默认密码！
  # 生产环境严禁明文写在 values.yaml，务必改用 existingSecret 引用 K8s Secret / Cloud Secret Manager！
  adminPassword: "kubeforge-admin"
  resources:
    requests: { cpu: 50m, memory: 192Mi }
    limits:   { cpu: 500m, memory: 512Mi }  # ★ 踩坑 #4 修复值！原来 256Mi 会 OOMKilled 重启 4 次！
  additionalDataSources:
    - name: Loki
      uid: Loki                           # ★ 已显式固定 uid: Loki，导入 JSON 大盘时免手动重绑数据源！
      type: loki
      url: http://loki.logging.svc.cluster.local:3100   # 内网 DNS 直连第五章部署的 Loki
      access: proxy
      isDefault: false                    # 默认数据源仍是 Prometheus
```

### 2.2 真实踩坑实录 #4：Grafana `256Mi` 触发 `OOMKilled` 连崩 4 次 + `emptyDir` 看板蒸发！

这是本次 GKE 实测里最经典的内存调优案例：
1. **故障现象**：早期我们想省内存，给 Grafana 设了 `limits.memory: 256Mi`。结果一导入看板、同时查 Prometheus + Loki，`kube-prom-stack-grafana` Pod 瞬间被 Linux 内核杀掉（**`OOMKilled`，Exit Code `137`，累计重启 `4 次`**）！
2. **修复方案**：在 [`monitoring/prom-stack-values.yaml`](../monitoring/prom-stack-values.yaml) 里把 Grafana 的 `requests.memory` 提到 **`192Mi`**、`limits.memory` 提到 **`512Mi`**，重启后稳如磐石！
3. **附赠血泪教训（`emptyDir` 大盘重置）**：因为默认没给 Grafana 挂 PVC，它把手动通过网页 `Import` 进来的仪表盘存在临时 `emptyDir`（SQLite 文件）里——**只要 Pod 发生一次 OOMKilled 或重启重建，你辛苦配好的大盘直接清零消失！** 生产解法二选一：① 开启 `grafana.persistence.enabled: true` 挂 PVC；② 更符合 GitOps 的做法——把 JSON 放进带标签 `grafana_dashboard: "1"` 的 `ConfigMap`，让 Grafana 自带的 sidecar 自动热加载！

![监控日志栈三大真实踩坑复盘矩阵](../docs/images/09g_grafana_oom_256_vs_512_fix.png)

![Grafana 256Mi OOMKilled 根因与 512Mi 持久化修复流](../docs/images/09o_grafana_512mi_oom_fix_flow.png)

**看图导览与操作要点**：
- **顺着上排看清因果链**：旧版 `limits.memory: 256Mi` 在双数据源并发查询时冲破上限（200-350Mi），触发 Linux 内核 `Exit 137` 强杀重启 4 次，同时临时 `emptyDir` 里的手动 Import 看板一并蒸发。
- **对照下排落实两步修复**：先在 `monitoring/prom-stack-values.yaml` 将 Grafana 调整为 `requests: 192Mi`、`limits: 512Mi`，再逐步改用带 `grafana_dashboard: "1"` 标签的 ConfigMap 交给 sidecar 自动热加载。
- **验收标准**：执行 `kubectl -n monitoring get pods` 确认 Grafana 为 `3/3 Running` 且 `RESTARTS=0`，连续刷新 RED + Loki 同屏大盘不掉线。

### 2.3 一键部署 `kube-prometheus-stack` 与规则对象

> **安装顺序铁律（真实踩坑提醒！）**：`kube-prometheus-stack` **必须先于** `helm upgrade --install kubeforge`（或任何开启 `serviceMonitor.enabled=true` 的应用 Chart）安装！因为 `ServiceMonitor` CRD 由 Prometheus Operator 提供；顺序反了会直接报错 `no matches for kind "ServiceMonitor" in version "monitoring.coreos.com/v1"`。

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp

# 1. 添加官方 Helm 仓库并更新索引
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update

# 2. 部署整套 Prometheus + Alertmanager + Grafana + NodeExporter + KubeStateMetrics
helm upgrade --install kube-prom-stack prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace \
  -f monitoring/prom-stack-values.yaml \
  --wait --timeout 8m

# 3. 下发 4 条自定义业务告警规则（PrometheusRule）；若应用 Chart 已开启 serviceMonitor.enabled=true，请勿重复 apply monitoring/servicemonitor.yaml！
kubectl apply -f monitoring/prometheus-rules.yaml
# 仅在 Helm 部署应用时传了 --set serviceMonitor.enabled=false 的情况下，才单独 apply 下面这行：
# kubectl apply -f monitoring/servicemonitor.yaml

# 4. 核验核心 Pod 与自定义规则
kubectl -n monitoring get pods,prometheusrules
kubectl get servicemonitor -A
```

**实测标准输出逐列判读（摘自 [`evidence/11-monitoring.txt`](../evidence/11-monitoring.txt)）**：

```text
NAME                                                         READY   STATUS    RESTARTS   AGE
pod/alertmanager-kube-prom-stack-kube-prome-alertmanager-0   2/2     Running   0          90s
pod/kube-prom-stack-grafana-9b4c889fb-qgqsh                  3/3     Running   0          94s
pod/kube-prom-stack-kube-prome-operator-dc484b95d-5vk9x      1/1     Running   0          94s
pod/kube-prom-stack-kube-state-metrics-6b564d85d-vw78m       1/1     Running   0          94s
pod/kube-prom-stack-prometheus-node-exporter-4c6dx           1/1     Running   0          94s
pod/kube-prom-stack-prometheus-node-exporter-mbfd2           1/1     Running   0          94s
pod/prometheus-kube-prom-stack-kube-prome-prometheus-0       2/2     Running   0          88s
```
- **为什么 `grafana` 是 `3/3`？** 因为里面除了 Grafana 主容器，还有 2 个 `sidecar` 容器（分别自动扫描带标签的仪表盘 ConfigMap 和数据源 ConfigMap）！
- **为什么 `prometheus` 和 `alertmanager` 是 `2/2`？** 因为多了一个 `config-reloader` 边车容器，你一改 `PrometheusRule` 或 `ServiceMonitor`，它自动热加载，不用重启 Prometheus！
- **为什么 `node-exporter` 有 2 个 Pod？** 它是 `DaemonSet`，2 台 GKE Spot 节点各跑 1 个，采宿主机 CPU/内存/磁盘/网卡指标。
- `kube-state-metrics`：专门把 K8s 对象状态（Pod 重启次数、Service 端点数、Deployment 期望副本数）翻译成 Prometheus 指标。

![monitoring 与 logging 双 Worker 放置拓扑与 5Gi PVC 挂载](../docs/images/09p_observability_pod_topology.png)

**看图导览与操作要点**：
- **分清管理机与工作节点职责**：`k8s-mgr` 只跑 `helm`、`curl/jq` 与三条 `port-forward` 隧道，所有 TSDB、Grafana 与 Loki 负载都跑在双 Spot Worker 上，实际落点由调度器动态分配。
- **盯紧三组 DaemonSet 与 5Gi 云盘**：`node-exporter`、`alloy`、`loki-canary` 在每台节点各驻留 1 份；`loki-0` 独占 `storage-loki-0`（`5Gi RWO standard-rwo`），与 `monitoring/prom-stack-values.yaml` 资源上限一一对应。
- **记住退场防扣费顺序**：销毁环境前务必先卸载 `loki` 解除挂载锁，再手动删除遗留 PVC `storage-loki-0`，避免 `5Gi` 孤儿云盘持续产生账单。

### 2.4 同时转发 Prometheus / Grafana / Alertmanager 到本机

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a `
  --project=k8s-learn-shy --format="get(networkInterfaces[0].accessConfigs[0].natIP)";
# 一条 SSH 隧道同时打通三个可观测性控制台！
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" `
  -L 19090:127.0.0.1:19090 `
  -L 13000:127.0.0.1:13000 `
  -L 19093:127.0.0.1:19093 `
  "<VM_USER>@$MGR_IP"
```

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
kubectl -n monitoring port-forward svc/kube-prom-stack-kube-prome-prometheus 19090:9090 >/tmp/pf-prom.log 2>&1 &
kubectl -n monitoring port-forward svc/kube-prom-stack-grafana 13000:80 >/tmp/pf-graf.log 2>&1 &
kubectl -n monitoring port-forward svc/kube-prom-stack-kube-prome-alertmanager 19093:9093 >/tmp/pf-am.log 2>&1 &
```

本机浏览器直接打开：
- **Prometheus**：`http://127.0.0.1:19090`
- **Grafana**：`http://127.0.0.1:13000`（账号 `admin`，实验默认密码见 `monitoring/prom-stack-values.yaml`）
- **Alertmanager**：`http://127.0.0.1:19093`

### 2.5 `ServiceMonitor` 标签握手原理与截图导航 ①

先看 [`monitoring/servicemonitor.yaml`](../monitoring/servicemonitor.yaml) 逐行拆解：

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: kubeforge-go-sm
  namespace: monitoring
  labels:
    release: kube-prom-stack          # ★ 暗号标签！默认必须和 Helm Release 名严格一致
spec:
  namespaceSelector:
    matchNames:
      - kubeforge                     # 跨命名空间去 kubeforge 找目标 Service
  selector:
    matchLabels:
      app: kubeforge-go               # 匹配带 app=kubeforge-go 的 Service
  endpoints:
    - port: http                      # ★ 写 Service.spec.ports[].name（"http"），绝不能写数字 80！
      path: /metrics
      interval: 15s                   # 每 15 秒 Pull 一次
      scrapeTimeout: 10s
```

> **防重复抓取铁律（避免双倍样本！）**：第 08 册的 Helm Chart（[`deploy/helm/kube-forge/templates/servicemonitor.yaml`](../deploy/helm/kube-forge/templates/servicemonitor.yaml)）**已内置一份 `ServiceMonitor`**，且现已加入 `.Capabilities.APIVersions.Has "monitoring.coreos.com/v1/ServiceMonitor"` 守卫（即便未提前装 Prometheus Operator 也不会渲染报错）。如果你打算使用本册独立的 [`monitoring/servicemonitor.yaml`](../monitoring/servicemonitor.yaml)，**必须先在 Helm 安装/升级应用时传入 `--set serviceMonitor.enabled=false`**；二者**绝不能同时开启**，否则 Prometheus 会同时抓到两份样本！也可直接用 Helm 托管的那一份即可。

**执行环境**：`[网页控制台点击路径]`
`浏览器打开 http://127.0.0.1:19090 → 顶部导航 Status → Target health`

![ServiceMonitor 到 /metrics 抓取链路与漏抓排障图](../docs/images/09s_servicemonitor_match_flow.png)

**看图导览与操作要点**：
- **按上排 1-4 步核对握手条件**：`Prometheus Operator` 靠 `release: kube-prom-stack` 标签认领 `ServiceMonitor`，跨命名空间找到 `app: kubeforge-go` 的 `Service`，最终展开 `EndpointSlice` 直抓真实 Pod IP 的 `:8080/metrics`。
- **遇到漏抓对照下排四坑速查**：Targets 整池消失优先查 `release` 标签与 `NilUsesHelmValues: false`；池在但 `0/0` 查标签拼写；红灯 `DOWN` 重点排查 `port` 是否误写成数字 `80`（必须填命名端口 `http`）。
- **警惕双份重复抓取**：第 08 册 Helm Chart（`templates/app.yaml`）已内置一份 `ServiceMonitor`，与 `monitoring/servicemonitor.yaml` 并存时生产只需保留一份。

![Prometheus Targets 标注图](../docs/images/09a_prometheus_targets_annotated.png)

红框逐项学习：

1. **红框 ①（关键词筛选框）**：输入 `kubeforge`，立刻隐藏无关系统抓取池，直奔业务指标。
2. **红框 ②（`serviceMonitor/kubeforge/kubeforge-go/0` — `2 / 2 up`）**：证明 `ServiceMonitor` 与 Prometheus 成功「握手」，自动发现了 2 个 Go 后端副本！
3. **红框 ③（绿灯 `UP`）**：证明过去 15 秒内抓取返回 HTTP `200`（实测 `Last scrape: 14.391s ago`，耗时仅 `2ms`！）。若是红灯 `DOWN`，点旁边箭头展开就能看到 `connection refused` 或 `404` 报错详情。
4. **红框 ④（直接抓 Pod IP `http://10.20.0.26:8080/metrics`）**：**重要原理！** Prometheus **不会**通过 Service ClusterIP 去抓（那样每次随机落到一个 Pod，指标全乱套！），而是直接拿到 `EndpointSlice` 里的**每个真实 Pod IP:容器端口**（如 `10.20.0.26:8080` 与 `10.20.1.17:8080`），精准逐个抓取！

![【集群实拍标注】Prometheus Targets 实测（serviceMonitor/kubeforge/kubeforge-go/0 8/8 UP）](../docs/images/09j_real_prom_targets.png)

- **实拍核验（`Status → Target health`）**：抓取池 **`serviceMonitor/kubeforge/kubeforge-go/0`** 实测 **`8 / 8 up`**，直连 4 个业务 Pod 的 `:8080/metrics`（`10.20.0.25`、`10.20.1.34`、`10.20.0.69`、`10.20.1.82`），单次抓取耗时仅 **`2ms–3ms`**。
- **为什么是 `8/8` 而不是 `4/4`？**：仔细看 Labels 列——同一批 4 个 Pod 同时被 `service="kubeforge"` 和 `service="kubeforge-go"` 两个 Service 选中，恰好印证上方「警惕双份重复匹配」提示；生产保留唯一选择器标签即可避免双倍样本。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，补充了红灯 `DOWN` 故障行与 CLI `/api/v1/targets` 校验说明。

![字段与结构拆解图 — Prometheus Targets UP 与 DOWN 排查界面](../docs/images/09j_prometheus_targets_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **从隧道地址到过滤词一步到位**：确认本机 `http://127.0.0.1:19090/targets` 可达后，在 `Status -> Target health` 中输入 `kubeforge`，重点核验池内是否显示 `2 / 2 UP` 且目标为真实 Pod IP。
- **对比绿灯行与示例红灯行**：前两行对齐 `09a` 实测（`10.20.0.26`、`10.20.1.17` 耗时约 `2ms`）；第 3 行为 `DOWN` 故障示例，展开 Error 列看到 `connection refused` 或 `404` 即可直接定位容器监听或 `path` 写错。
- **随时切回 CLI 自动化校验**：无浏览器环境时，直接复制底部 `curl ... /api/v1/targets | jq` 命令，批量输出每个业务 Pod 的 `instance` 与 `health` 状态。

---

## 三、SRE 必考 10 条实战 PromQL（逐词拆解！）与尖峰图导航

### 3.1 真实红框截图手把手导航 ②：Prometheus Query 故障尖峰图

**执行环境**：`[网页控制台点击路径]`
`浏览器打开 http://127.0.0.1:19090 → 顶部导航 Query → 切换到 Graph 标签`

![Prometheus PromQL 故障尖峰图](../docs/images/09b_prometheus_graph_alerts_annotated.png)

红框逐项学习：

1. **红框 ①（PromQL 输入框）**：我们输入的是 `sum by (route, status) (rate(kubeforge_http_requests_total[5m]))`，按路由与状态码拆分实时每秒请求速率。
2. **红框 ②（蓝色 `Execute` 按钮）**：每次改完表达式点这里（或按 `Shift+Enter`）刷新曲线；左侧 `30m` 控制查看时间窗。
3. **红框 ③（实测故障注入尖峰）**：清楚看到约 `17:33–17:38` 期间三层平顶方波同时抬升——这是我们在下面第六章调用 `/debug/fault` 注入 5xx 故障留下的真实指纹！
4. **红框 ④（图例 Legend）**：**绿色**是 `/api/items` `200`（正常请求约 `0.063 req/s`），**青色**是 `/api/items` `500`（错误请求约 `0.042 req/s`），**深红**是 `/debug/fault` `200`（注入与恢复指令本身）——点图例可单独高亮某条线！

![【集群实拍标注】Prometheus PromQL 查询 up==1 实时曲线（30m 全目标稳态在线）](../docs/images/09k_real_prom_graph.png)

- **实拍核验（`Query → Graph`）**：表达式输入最基础的存活指标 **`up`** 并点右侧 **`Execute`**，在 `30m` 时间窗内，`alertmanager`、`kubeforge-go` 及 `kubeforge` 全部目标稳定贴合 **`1.00`** 直线，证明零抓取丢包。
- **点击复核重点**：排查故障前先跑 `up` 排除“采集器断线假象”，确认全线 `1.00` 后再换成 `rate(kubeforge_http_requests_total[5m])` 观察业务状态码尖峰。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，系统标出 `rate()`、`clamp_min()` 防 `NaN` 与 P95 保留 `le` 标签要点。

![字段与结构拆解图 — Prometheus PromQL 查询与曲线界面](../docs/images/09k_prometheus_promql_graph_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **先分清通用模板与本仓真实指标名**：通用教材常写 `rate(http_requests_total[5m])`，在 KubeForge 仓内 Go 服务实际暴露为 `kubeforge_http_requests_total`（带 `method/route/status` 标签）。
- **切到 Graph 标签看故障拐点**：粘贴公式后按 `Shift+Enter`（或点 `Execute`），把时间窗调至 `30m`，即可观察 `17:33-17:38` 期间 `500` 错误速率冲高到 `0.042 req/s` 后回落的完整方波。
- **记住底部三行防踩坑速查**：`Counter` 必须套 `rate()`；算 5xx 百分比分母必须加 `clamp_min(..., 0.001)` 防 `NaN`；算 P95 延迟必须保留 `le` 分桶标签。

### 3.2 10 条 SRE 必背 PromQL 逐词掰开讲

先把三个最核心的**指标类型**记死，写 PromQL 永不出错：
- **`Counter`（只增不减计数器）**：如 `kubeforge_http_requests_total`（累计请求总数），**必须套 `rate()` 或 `increase()`**，绝不能直接画原始斜坡线！
- **`Gauge`（可升可降仪表盘）**：如内存、当前并发连接数 `kubeforge_http_in_flight_requests`，可直接读取瞬时值。
- **`Histogram`（分桶直方图）**：如 `kubeforge_http_request_duration_seconds_bucket`，必须保留 `le` 标签配合 `histogram_quantile()` 计算 P95/P99。

| # | 业务目的 | 完整 PromQL（直接复制粘贴！） | 逐词拆解与面试必避陷阱 |
| --- | --- | --- | --- |
| 1 | **总 QPS** | `sum(rate(kubeforge_http_requests_total[1m]))` | `rate(...[1m])` = 1 分钟平均每秒增长率；`sum(...)` 把所有 Pod/路由/状态码加总成一个总数 |
| 2 | **按路由与状态码看 QPS** | `sum by (route, status) (rate(kubeforge_http_requests_total[1m]))` | `by (route, status)` 保留这两个维度分组汇总，一眼分辨是 `/` 挂了还是 `/api/items` 挂了 |
| 3 | **HTTP 5xx 错误率** | `sum(rate(kubeforge_http_requests_total{status=~"5.."}[2m])) / clamp_min(sum(rate(kubeforge_http_requests_total[2m])), 0.001)` | `=~"5.."` 是正则匹配 500~599；**`clamp_min(..., 0.001)` 防凌晨无流量除零变成 `NaN` 断开告警！** |
| 4 | **P95 延迟（分位数）** | `histogram_quantile(0.95, sum by (le, route) (rate(kubeforge_http_request_duration_seconds_bucket[5m])))` | `0.95` = 95% 请求比它快；**必须保留 `le` 分桶标签，且必须先 `sum(rate())` 再算分位（绝不能平均分位数！）** |
| 5 | **当前并发处理中请求** | `sum(kubeforge_http_in_flight_requests)` | `Gauge` 无需 `rate()`，直接求和即可看集群瞬时拥堵程度 |
| 6 | **Redis 依赖失败率** | `sum(rate(kubeforge_dependency_calls_total{target="redis",outcome="error"}[2m]))` | 用大括号 `{target="redis",outcome="error"}` 精准筛选，秒判是 Go 代码 Bug 还是 Redis 挂了 |
| 7 | **Pod 内存占用 limit 比例** | `container_memory_working_set_bytes{namespace="kubeforge",container!=""} / clamp_min(kube_pod_container_resource_limits{namespace="kubeforge",resource="memory"}, 1)` | 用 **`working_set_bytes`**（最接近 Linux 内核 OOM 判定口径），比 `usage_bytes` 准；`container!=""` 排除空壳 cgroup |
| 8 | **CPU 被 CFS 节流比例** | `sum by (pod) (rate(container_cpu_cfs_throttled_periods_total{namespace="kubeforge"}[5m])) / clamp_min(sum by (pod) (rate(container_cpu_cfs_periods_total{namespace="kubeforge"}[5m])), 1)` | **接口变慢但监控 CPU 没到 100% 时必查！** 抓的就是 `limits.cpu` 卡死导致的毫秒级停顿 |
| 9 | **5 分钟内重启速率** | `increase(kube_pod_container_status_restarts_total{namespace="kubeforge"}[10m]) > 2` | 捕获 `CrashLoopBackOff` / `OOMKilled`（想看整数次数改用 `increase(...[1h])`） |
| 10 | **Service 零端点检测** | `kube_endpoint_address_available{namespace="kubeforge"} == 0` | 30 秒捕获第 07 册那种 `fault-broken-svc` `0/0` Selector 错配灾难！ |

![SRE RED 黄金三指标公式与告警阈值对照矩阵](../docs/images/09q_red_golden_signals_matrix.png)

**看图导览与操作要点**：
- **按三列速记核心职责**：`R (Rate)` 看吞吐突增或归零、`E (Errors)` 看 5xx 受损比例、`D (Duration)` 看 P95 长尾耗时，再配上底部饱和度告警 `KubeForgeHighMemoryUsage`（`>85%`）形成完整防线。
- **直接复用本仓告警阈值**：`KubeForgeHighErrorRate` 规则为 2 分钟窗口 `5xx > 5%` 且持续 `for: 1m`（`warning` 级别），公式已内置 `clamp_min(..., 0.001)` 防止凌晨零流量误断链。
- **核对统计学红线**：写 P95 时必须先 `sum by (le, route) (rate(..._bucket[5m]))` 再套 `histogram_quantile(0.95, ...)`，绝不能对多 Pod 分位数直接求平均值。

---

## 四、Alertmanager 告警状态机、分组/抑制/静默与真实 `Firing` 实验

### 4.1 告警三态生命周期：`Inactive → Pending → Firing`

看 [`monitoring/prometheus-rules.yaml`](../monitoring/prometheus-rules.yaml) 的核心片段（4 条规则：`KubeForgePodCrashLooping`、`KubeForgeHighErrorRate`、`KubeForgeHighMemoryUsage`、`KubeForgeServiceNoEndpoints`）：

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: kubeforge-alerts
  namespace: monitoring
  labels:
    release: kube-prom-stack            # 同样必须打标签，否则 Prometheus 不识别！
spec:
  groups:
    - name: kubeforge.rules
      rules:
        - alert: KubeForgeServiceNoEndpoints
          expr: kube_endpoint_address_available{namespace="kubeforge"} == 0
          for: 30s                      # ★ 防抖窗口：连续满足 30 秒才从 Pending 升为 Firing！
          labels:
            severity: critical          # 决定进 Alertmanager 哪条 route 分支
          annotations:
            summary: "Service {{ $labels.endpoint }} has zero ready endpoints"
            description: "Check Service selector, targetPort, or Pod readinessProbe."
```

**4 条自定义业务告警规则阈值速查表（100% 对应仓库 `monitoring/prometheus-rules.yaml`）**：

| 告警名称 | 严重级别 (`severity`) | 触发条件表达式 | 防抖 (`for`) | 排查入口 |
| --- | --- | --- | --- | --- |
| `KubeForgePodCrashLooping` | `critical` | `increase(kube_pod_container_status_restarts_total{namespace="kubeforge"}[10m]) > 2` | `1m` | 查 `describe pod` 的 `Last State`（OOMKilled 137 / Error） |
| `KubeForgeHighErrorRate` | `warning` | `5xx 比例 > 0.05`（5%，分母带 `clamp_min(..., 0.001)`） | `1m` | 跳 Grafana `Explore → Loki` 过滤 `level="error"` |
| `KubeForgeHighMemoryUsage` | `warning` | `working_set_bytes / limits.memory > 0.85`（85%） | `1m` | 排查内存泄漏，评估调大 limit（如 Grafana 踩坑 #4） |
| `KubeForgeServiceNoEndpoints` | `critical` | `kube_endpoint_address_available{namespace="kubeforge"} == 0` | `30s` | 查 Service `selector` 与 Pod Readiness 探针（同时会抑制 `HighErrorRate`！） |

用 CLI 验证 4 条规则全部加载健康（实测输出摘自 [`evidence/19-prom-rules.txt`](../evidence/19-prom-rules.txt)）：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
curl -fsS "http://127.0.0.1:19090/api/v1/rules" \
  | jq '.data.groups[] | select(.name=="kubeforge.rules") | {name, rules: [.rules[] | {name, state, health}]}'
```
```json
{
  "name": "kubeforge.rules",
  "rules": [
    { "name": "KubeForgePodCrashLooping",   "state": "inactive", "health": "ok" },
    { "name": "KubeForgeHighErrorRate",     "state": "inactive", "health": "ok" },
    { "name": "KubeForgeHighMemoryUsage",   "state": "inactive", "health": "ok" },
    { "name": "KubeForgeServiceNoEndpoints","state": "inactive", "health": "ok" }
  ]
}
```

![4 条自定义 SRE 告警规则加载健康验证](../docs/images/09h_prom_rules_evidence_annotated.png)
**逐字段判读**：`"health": "ok"` 表示 PromQL 语法无错、评估正常；`"state": "inactive"` 表示当前和平年代没有触发（若刚超过阈值但没满 `for`，会变成 `pending`；满时间后变 `firing` 并推给 Alertmanager）。

### 4.2 真实红框截图手把手导航 ③：Alertmanager 真实触发告警与静默维护

**执行环境**：`[网页控制台点击路径]`
`浏览器打开 http://127.0.0.1:19093 → 顶部导航 Alerts`

![Alertmanager 告警与静默标注图](../docs/images/09c_alertmanager_firing_silence_annotated.png)

红框逐项学习：

1. **红框 ①（`New Silence` 按钮）**：发布前做计划内维护静默入口！点进去填 Matcher（如 `namespace="kubeforge"`）、持续时长 `30m`、原因 `"planned helm upgrade"` → `Create`。**注意：静默不是关告警！告警照常记录在 Prometheus，只是不打扰值班手机。**
2. **红框 ②（`Filter` / `Group` 切换）**：切换按过滤词查找或按标签分组查看；右侧勾选框可显隐已静默（`Silenced`）和被抑制（`Inhibited`）的告警。
3. **红框 ③（真实触发告警 `KubeCPUOvercommit warning`）**：**这是我们在小型 2 节点 GKE Spot 集群上真实触发的系统级告警！** 它提醒你：如果所有 Pod 都吃满自己申报的 `requests.cpu`，单台节点宕机后另一台节点扛不下全部工作负载（在生产多节点集群里需要评估扩容节点，学习实验集群看到 `warning` 属正常现象）。**顺带看下面那条 `Watchdog (severity="none")`**——它是永远处于 Firing 的「死人开关（心跳灯）」，专门用来证明「告警通道自己没死！」。
4. **红框 ④（`+ Info` / `Silence`）**：点 `+ Info` 展开该告警的完整描述与排障建议；点 `Silence` 可一键带上该条告警的所有标签预填静默表单！

![【集群实拍标注】Alertmanager 实时告警分组与路由接收器（Watchdog 与真实告警分类）](../docs/images/09l_real_alertmanager.png)

- **实拍核验（`Alertmanager → Alerts`）**：清晰呈现两类接收器分工——`null-webhook` 吸收 `Watchdog`、`InfoInhibitor`（`tracing`）、`KubeCPUOvercommit`、`KubeMemoryOvercommit`、`rook-ceph` 2 项 DaemonSet 告警及 `KubeDeploymentReplicasMismatch`；`kubeforge-webhook` 收到 `KubeControllerManagerDown`、`KubeProxyDown`、`KubeSchedulerDown`（GKE 托管控制面常见误报，生产需按云平台规则关闭）。
- **点击复核重点**：右上 `New Silence` 用于发布窗口期静默；点击任一告警组的 `+` 可展开标签与描述，不要把 `Watchdog` 永久删掉。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，集中拆解 `group_wait` 参数、抑制（`Inhibited`）与静默（`Silenced`）的区别。

![字段与结构拆解图 — Alertmanager 告警分组、静默与抑制界面](../docs/images/09l_alertmanager_firing_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **先认清分组与等待参数**：顶部 KPI 对应 `monitoring/prom-stack-values.yaml` 真实配置（`group_wait: 10s`、`repeat_interval: 1h`、`resolve_timeout: 5m`），同名同命名空间告警会聚合防炸群。
- **区分抑制与静默两种闭嘴方式**：`KubeForgeServiceNoEndpoints` 触发时自动将同命名空间 `KubeForgeHighErrorRate` 压为 `Inhibited`（根因抑制）；计划内发版则点右上角 `New Silence` 填 `namespace="kubeforge"` 临时静音 30 分钟。
- **保留常驻心跳灯 Watchdog**：列表中 `Watchdog (severity=none)` 是死人开关，专门验证通知链路本身未中断，切勿手动删除或永久静默。

### 4.3 动手实验：亲眼把 `KubeForgeServiceNoEndpoints` 逼到 `FIRING`！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 创建一个故意写错 selector 的零端点 Service（模拟手滑上线事故）
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Service
metadata:
  name: fault-broken-svc
  namespace: kubeforge
spec:
  selector: { app: wrong-selector-label }
  ports: [{ port: 80, targetPort: 8080 }]
EOF

# 2. 等待 50 秒（覆盖 Prometheus 抓取周期 + for: 30s 防抖窗口）
sleep 50

# 3. 核验 Prometheus 告警状态（应看到 state: "firing"！）
curl -fsS "http://127.0.0.1:19090/api/v1/alerts" \
  | jq '.data.alerts[] | select(.labels.alertname=="KubeForgeServiceNoEndpoints") | {state, labels, annotations}'

# 4. 核验 Alertmanager 已接收并处于 active！
curl -fsS "http://127.0.0.1:19093/api/v2/alerts" \
  | jq '.[] | select(.labels.alertname=="KubeForgeServiceNoEndpoints") | {status, labels}'

# 5. 一键复原：删除故障 Service，等约 1 分钟自动恢复 inactive / resolved
kubectl -n kubeforge delete svc fault-broken-svc
```

想在等待 `50 秒` 时**实时看着告警从 `inactive → pending → firing` 跳变**？另开一个终端窗口跑下面这句：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
watch -n 5 'curl -fsS http://127.0.0.1:19090/api/v1/alerts | jq -r ".data.alerts[] | select(.labels.alertname==\"KubeForgeServiceNoEndpoints\") | \"\(.state) | svc=\(.labels.endpoint) | \(.activeAt)\""'
```

### 4.4 Alertmanager 抑制规则（`inhibit_rules`）为什么能救你凌晨 3 点的一条命？

设想一次真实故障：有人改错 `kubeforge-go` Service 的 selector → 瞬间 `EndpointSlice` 归零 → 网关开始疯狂报 5xx 错误 → 你的告警群里可能同时炸出 20 条 `KubeForgeHighErrorRate`。但有了 `prom-stack-values.yaml` 里的 `inhibit_rules`：
- **源告警（根因）**：`KubeForgeServiceNoEndpoints` 一旦 `firing`；
- **目标告警（症状）**：同 `namespace` 下的 `KubeForgeHighErrorRate` 自动被标为 **`inhibited`** 闭嘴！值班 SRE 睁眼只看 1 条直指根因的告警即可。

---

## 五、Loki + Alloy 日志链路、真实踩坑 #2 与低基数铁律


![Alloy + Loki 低基数标签管道与高基数反例](../docs/images/09i_alloy_loki_cardinality_pipeline.png)

> **图解导读**：牢记可观测性第一铁律——**Label 只放有限枚举（`namespace`/`app`/`container`），严禁把 `trace_id`/`request_id`/`user_id` 放进 Label！** 查询时把高基数 ID 留在 JSON 日志体里用 `|= "trace_id"` 过滤，否则 Loki/Prometheus 会直接 OOM。

### 5.1 真实踩坑实录 #2：`mkdir /var/loki: read-only file system`！

第一次在 GKE 上偷懒把 `persistence.enabled` 设为 `false` 部署 `grafana/loki` 时，`loki-0` 当场无限 `CrashLoopBackOff`！执行 `kubectl -n logging logs pod/loki-0 -c loki` 捕获真实报错：

```text
level=error caller=log.go:223 msg="error running loki"
  err="mkdir /var/loki: read-only file system\nerror initialising module: ruler-storage"
```

- **根因**：Loki `3.6.x` Chart 默认启用了只读根文件系统安全加固，启动时要向 `/var/loki` 写入规则与 TSDB 索引目录，没有可写卷就直接崩溃。
- **彻底解法**：在 [`logging/loki-values.yaml`](../logging/loki-values.yaml) 中打开 **`persistence.enabled: true, size: 5Gi`**，让 GKE 内置的 **`standard-rwo` StorageClass** 动态给你挂一块 5Gi 云盘！
- **附赠连环小坑**：期间我们还顺手试过关掉 `lokiCanary.enabled: false`，结果 Helm 校验直接拦下报错：`Helm test requires the Loki Canary to be enabled`——保留默认开启即可丝滑通过！

### 5.2 [`logging/loki-values.yaml`](../logging/loki-values.yaml) 与 [`logging/alloy-values.yaml`](../logging/alloy-values.yaml) 逐行精讲

[`logging/loki-values.yaml`](../logging/loki-values.yaml)（极致省内存的单体模式 `SingleBinary`）：
```yaml
deploymentMode: SingleBinary          # 小型/学习环境最省资源；把微服务全合进 1 个 loki-0 Pod
loki:
  auth_enabled: false                 # 关闭多租户 X-Scope-OrgID 校验，内网直查最省心
  commonConfig:
    replication_factor: 1
  storage:
    type: filesystem                  # 存在本地挂的 5Gi 云盘里（生产大规模改用 GCS/S3 对象存储！）
  schemaConfig:
    configs:
      - from: 2024-04-01
        store: tsdb                   # 新一代 TSDB 索引格式，查询更快省内存
        object_store: filesystem
        schema: v13
        index: { prefix: loki_index_, period: 24h }
singleBinary:
  replicas: 1
  resources:
    requests: { cpu: 50m, memory: 128Mi }
    limits:   { cpu: 300m, memory: 384Mi }
  persistence:
    enabled: true                     # ★ 踩坑 #2 修复开关！自动触发 standard-rwo 动态 PVC
    size: 5Gi
gateway: { enabled: false }           # 省掉 Nginx 网关 Pod，直接连 Service :3100
chunksCache: { enabled: false }       # 省内存！关掉独立 Memcached 缓存
resultsCache: { enabled: false }
# 下面把分布式模式的所有独立角色副本全部清零，防止多余 Pod 抢内存！
backend: { replicas: 0 }
read: { replicas: 0 }
write: { replicas: 0 }
# (ingester/querier/queryFrontend/queryScheduler/distributor/compactor/indexGateway/bloom* 均设为 0)
```

[`logging/alloy-values.yaml`](../logging/alloy-values.yaml)（数据采集流水线）：
```hcl
// 1. 自动发现集群里所有 Pod
discovery.kubernetes "pods" { role = "pod" }

// 2. 只保留 kubeforge 命名空间，并提取低基数标签 namespace / pod / app / version
discovery.relabel "kubeforge_pods" {
  targets = discovery.kubernetes.pods.targets
  rule {
    source_labels = ["__meta_kubernetes_namespace"]
    action        = "keep"
    regex         = "kubeforge"
  }
  rule { source_labels = ["__meta_kubernetes_namespace"]; target_label = "namespace" }
  rule { source_labels = ["__meta_kubernetes_pod_name"]; target_label = "pod" }
  rule { source_labels = ["__meta_kubernetes_pod_label_app"]; target_label = "app" }
  rule { source_labels = ["__meta_kubernetes_pod_label_version"]; target_label = "version" }
}

// 3. 拉取容器 stdout/stderr，交给 JSON 解析处理器
loki.source.kubernetes "pods" {
  targets    = discovery.relabel.kubeforge_pods.output
  forward_to = [loki.process.json_logs.receiver]
}

// 4. ★ 只把 level（info/warning/error 枚举值！）提取成索引 Label！
loki.process "json_logs" {
  stage.json { expressions = { level = "level" } }
  stage.labels { values = { level = "" } }
  forward_to = [loki.write.default.receiver]
}

// 5. 推送给集群内 Loki 服务
loki.write "default" {
  endpoint { url = "http://loki.logging.svc.cluster.local:3100/loki/api/v1/push" }
}
```

> **[重点] 高频面试题：为什么绝不能把 `request_id`、`user_id`、`latency_ms` 做成 Loki Label？**
> 答：Loki 不像 Elasticsearch 给全文每个词建倒排索引，它是按 **Label 组合给日志分桶成独立 Stream**。像 `level` 只有 `info/warning/error` 3 种可能，叫**低基数**；而 `request_id` 每来一次请求就多一个新值（**高基数爆炸**）——100 万个请求就会造出 100 万个索引 Stream，直接把 Loki 内存和磁盘打穿！**正确姿势**：只把枚举字段当 Label，高基数字段在查询期用 LogQL 的 `| json` 动态解包过滤。

```mermaid
flowchart LR
    subgraph GOOD["[通过] 低基数设计（推荐）"]
        L1["label: level<br/>仅有 info / warning / error"] --> S1["仅 3 个索引 Stream<br/>内存稳稳几十 MB!"]
    end
    subgraph BAD["[禁止] 高基数灾难（严禁！）"]
        L2["label: request_id<br/>每条请求都是唯一随机串"] --> S2["100 万个索引 Stream<br/>Loki 瞬间 OOM 崩溃!"]
    end
```

### 5.3 一键部署 Loki + Alloy 与输出逐列判读

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp

# 1. 安装 Loki SingleBinary + 5Gi standard-rwo 动态云盘 PVC
helm upgrade --install loki grafana/loki \
  -n logging --create-namespace \
  -f logging/loki-values.yaml \
  --wait --timeout 6m

# 2. 安装 Alloy DaemonSet 日志采集器（每台 GKE 节点自动起 1 个）
helm upgrade --install alloy grafana/alloy \
  -n logging \
  -f logging/alloy-values.yaml \
  --wait --timeout 5m

# 3. 核验 PVC 已 Bound 且全部 Pod 正常运行
kubectl -n logging get pods,pvc
```

**实测标准输出逐列判读（[`evidence/12-logging.txt`](../evidence/12-logging.txt)）**：

```text
NAME                    READY   STATUS    RESTARTS   AGE
pod/alloy-f7cfk         2/2     Running   0          52s
pod/alloy-q5klg         2/2     Running   0          53s
pod/loki-0              2/2     Running   0          113s
pod/loki-canary-5fsjm   1/1     Running   0          113s
pod/loki-canary-9qwq4   1/1     Running   0          113s

NAME                                   STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
persistentvolumeclaim/storage-loki-0   Bound    pvc-7db1782b-ddff-4708-9efc-d9a00949c935   5Gi        RWO            standard-rwo   <unset>                 113s
```
- `alloy-*`（2 个节点 2 副本）+ `loki-canary-*`（自检探针，确保写入和查询端到端通畅）+ `loki-0` 全部 `Running`！
- `storage-loki-0`：`STATUS: Bound`、`CAPACITY: 5Gi`、`ACCESS MODES: RWO`（ReadWriteOnce 单节点读写，匹配 `SingleBinary`）、`STORAGECLASS: standard-rwo`（GKE 默认平衡/标准持久盘动态供应器）。

![Loki 低基数标签铁律与 4 步日志下钻排障 SOP](../docs/images/09r_loki_low_cardinality_step.png)

**看图导览与操作要点**：
- **写采集规则前先过 1、2 步红线**：`logging/alloy-values.yaml` 只允许把有限枚举（`namespace/pod/app/version/level`）设为索引 Label，严禁把 `request_id`、`user_id` 或 IP 放进 `stage.labels` 引发 Stream 爆炸。
- **故障排障按 3、4 步逐层下钻**：先对照 RED 尖峰时间窗用 `{namespace="kubeforge", level="error"} |= "/api/items"` 粗筛报错，再复制 `request_id` 执行 `| json` 查询锁死版本、路径与耗时。
- **留意非 JSON 访问日志现象**：前端 Nginx 默认输出纯文本 access log，`| json` 解不出 `level` 字段时会在直方图里落入 `unknown`，后续改为 JSON `log_format` 即可统一检索。

---

## 六、端到端联动演练：注入 80% 5xx → 大盘尖峰 → 关联 Loki `request_id`！

### 6.1 注入故障并验证 Prometheus + Loki 双端响应

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 端口转发 Go 服务与 Loki 查询 API
kubectl -n kubeforge port-forward svc/kubeforge-go 18080:80 >/tmp/pf-v2.log 2>&1 &
kubectl -n logging port-forward svc/loki 13100:3100 >/tmp/pf-loki.log 2>&1 &
sleep 3

# 2. 注入 80% HTTP 500 故障并连发 20 次请求（实测节选见 evidence/16-v2-fault-log.txt）
curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":80}'
for i in $(seq 1 20); do
  curl -s -o /dev/null -w "code=%{http_code}\n" http://127.0.0.1:18080/api/items
done

# 3. 演练完毕立刻恢复 0%！（千万别忘！）
curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":0}'

# 4. 等 8 秒让 Alloy 推送完成，直接查 Loki API 核验入库（实测 evidence/18-loki-query.txt -> "success" / 2）
sleep 8
curl -fsS -G "http://127.0.0.1:13100/loki/api/v1/query_range" \
  --data-urlencode 'query={namespace="kubeforge",level="error"}' \
  --data-urlencode 'limit=5' | jq '.status, .data.result[0].values'
```

**实测结构化 JSON 日志样本（摘自 [`evidence/17-v2-json-logs.txt`](../evidence/17-v2-json-logs.txt)）**：
```json
{"git_sha":"gitops200","latency_ms":0,"level":"info","method":"GET","path":"/api/items","request_id":"4c1ac2cc4ee085cd","status":200,"timestamp":"2026-12-22T15:10:14.480678553Z","version":"v2.0.0"}
{"git_sha":"gitops200","latency_ms":0,"level":"error","method":"GET","path":"/api/items","request_id":"714b6249704fcc46","status":500,"timestamp":"2026-12-22T15:10:14.509536999Z","version":"v2.0.0"}
{"git_sha":"gitops200","latency_ms":0,"level":"error","method":"GET","path":"/api/items","request_id":"3241877dceb2022b","status":500,"timestamp":"2026-12-22T15:10:14.539409325Z","version":"v2.0.0"}
```

想进 Go Pod 内部亲眼验证原始 `/metrics` 输出和健康状态？

**执行环境**：`[管理机 k8s-mgr 终端（拉起临时调试容器）]`

```bash
kubectl -n logging exec -it loki-0 -c loki -- sh -c 'df -h /var/loki && ls -la /var/loki'
# 或直接用临时 curl 容器抓取 Go 服务暴露的原始指标前 30 行：
kubectl -n kubeforge run metrics-peek --rm -it --image=curlimages/curl:8.10.1 --restart=Never -- \
  curl -fsS http://kubeforge-go/metrics | grep kubeforge_ | head -n 30
```

### 6.2 导入预置 Grafana 大盘与截图导航 ④

1. **执行环境**：`[网页控制台点击路径]`
   `浏览器打开 http://127.0.0.1:13000 → 登录（admin / 见 prom-stack-values.yaml）→ Dashboards → New → Import → 上传仓库文件 monitoring/dashboards/kubeforge-red-dashboard.json → Import`

对照仓库真实文件 [`monitoring/dashboards/kubeforge-red-dashboard.json`](../monitoring/dashboards/kubeforge-red-dashboard.json)，共 **6 大面板**（精准覆盖 **RED 黄金方法**：Rate / Errors / Duration + 资源饱和度 + 日志联动！）：
1. `HTTP QPS (by Route & Status)`（Rate）
2. `HTTP 5xx Error Ratio (%)`（Errors）
3. `HTTP Request Latency P95 (s)`（Duration）
4. `Pod Memory Usage (% of Limit)`（Saturation 饱和度）
5. `Container Restarts (Last 1h)`（稳定性 Stat 卡片）
6. `Loki Error Logs (kubeforge)`（`{namespace="kubeforge", level="error"} | json` 直查 Loki！）

![【集群实拍标注】Grafana 三数据源配置与真实排障（Loki 误指 logging 命名空间 DNS 错误）](../docs/images/09m_real_grafana_datasources.png)

- **实拍排障现场（`Connections → Data sources`）**：同时列出 `Alertmanager`（`monitoring:9093`）、`Prometheus`（`monitoring:9090`，`default`）与 **`Loki`**。红框捕获了一个极真实的跨命名空间 DNS 故障：数据源地址配成了 **`http://loki.logging.svc.cluster.local:3100`**，而在实际把 Loki 部署进 **`monitoring`** 命名空间时，查询会报跨命名空间解析失败（`no such host`）！
- **根治动作**：先执行 `kubectl get svc -A | grep loki` 确认 Loki 真实所在命名空间——若 Loki 跑在 `monitoring`，必须把数据源 URL 修正为 **`http://loki.monitoring.svc.cluster.local:3100`**（同时对齐 Alloy 推送地址与 `prom-stack-values.yaml`）。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，标示 `Server (proxy)` 模式与 `Derived Fields` 关联调用链 Trace 的配置字段。

![字段与结构拆解图 — Grafana Prometheus 与 Loki 双数据源及 Trace 关联](../docs/images/09m_grafana_datasource_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **导入大盘前先核验双数据源绿灯**：进入 `Connections -> Data sources`，确认 `Prometheus` 为默认源（`isDefault: true`），且 `Loki` 已由 `prom-stack-values.yaml` 自动注入为 `Server (proxy)` 模式。
- **核对集群内 Loki 地址与端口**：`HTTP URL` 必须为 `http://loki.logging.svc.cluster.local:3100`；若 Explore 查询报 `502`，先排查 `loki-0` Pod 是否 `Running` 且端口未写错。
- **理解 Derived Fields 关联预留**：当前 V2 通过 JSON 里的 `request_id` 串联日志排查；第 21 册接入 Tempo 或 SkyWalking 后，按表单中的正则即可一键从日志跳到调用链 Trace。

![Grafana RED 大盘与 Loki 日志同屏标注图](../docs/images/09d_grafana_red_dashboard_annotated.png)

红框逐项学习（注意看图里一个极其真实的值得讲透的细节！）：

1. **红框 ①（R — Rate 实时 QPS）**：同时画出 `/api/items [200]`（绿）、`/api/items [500]`（黄）、`/debug/fault [200]`（蓝）三线尖峰。
2. **红框 ②（E — Errors 5xx 错误率）**：清晰捕捉到故障注入窗口 **`~38%`** 的错误率方波与恢复后归零的「自愈曲线」！
3. **红框 ③（D — Duration P95 延迟）**：正常约 **`4.8ms`**，注入窗口微升到 **`6.2ms`**。
4. **红框 ④（Metric 与 Log 同屏联动！）**：左下角 `Container Restarts` 四个绿 `0` 证明应用没崩溃重启；右下角直接列出同一时刻的 Loki JSON Error 日志（真实捕获 `"git_sha":"v210redis"`、`level:"error"`、`path:"/api/items"`）！
- **细心观察小课堂（为什么右中 `Pod Memory Usage` 显示 `No data`？）**：在实际 Grafana 截图里经常遇到某个面板短暂 `No data`！常见 3 个原因：① 时间范围选太短/刚采集尚未满一个周期；② GKE cAdvisor 暴露的指标标签与 `kube_pod_container_resource_limits` 里的 `container` 标签未完全对齐（例如需改用 `sum by (pod)` 对齐或检查 Prometheus `Explore` 里该指标是否存在）；③ 面板导入时没选中正确的 Prometheus 数据源 UID。**看到 `No data` 先点面板右上角 `Edit`，把表达式贴进 Prometheus UI 一测立刻定位！**

### 6.3 真实红框截图手把手导航 ⑤：Grafana `Explore → Loki` 精准追查 `request_id`

**执行环境**：`[网页控制台点击路径]`
`浏览器打开 http://127.0.0.1:13000 → 左侧栏 Explore → 顶部数据源下拉框切到 Loki`

![Grafana Explore Loki 日志分析标注图](../docs/images/09e_grafana_loki_explore_annotated.png)

红框逐项学习（这里还藏着一个超赞的**第 07 册跨册彩蛋**！）：

1. **红框 ①（数据源切换为 `Loki`）**：就是 `prom-stack-values.yaml` 里 `additionalDataSources` 自动注入好的数据源，开箱免手动配！
2. **红框 ②（LogQL 查询栏）**：输入 `{namespace="kubeforge"} | json`——先用低基数标签 `{namespace="kubeforge"}` 缩小流范围，再用 **`| json`** 在查询期把所有字段动态拆出来！
3. **红框 ③（分色日志量直方图）**：按时间柱状统计不同级别条数——实测捕获 **`error = 37`**（红）、**`info = 425`**（蓝）、**`warning = 8`**（黄）、**`unknown = 855`**（灰）。**为什么有 855 条 `unknown`？** 看截图最底下那两行明文日志就秒懂了——那是 `kubeforge-frontend` Nginx 的纯文本访问日志（甚至还能看到 **`GoogleHC/1.0`**，就是第 07 册 GCP 负载均衡健康检查打过来的真实探针请求！），它不是 JSON 所以解不出 `level`！
4. **红框 ④（精准捕获 `request_id` 与金丝雀 `version`）**：展开一条结构化日志，一眼看清 **`"request_id": "5ff5c08ddd65b3f1"`**、**`"version": "v2.1.0-canary"`**、**`"git_sha": "canary10"`**！这就是第 07 册金丝雀流量与第 09 册日志追踪的完美闭环！

![【集群实拍标注】Grafana Explore 查询交互界面（顶栏切换 Prometheus 与 Loki 数据源）](../docs/images/09n_real_grafana_loki_logql.png)

- **实拍核验（`Explore`）**：顶栏红框标示数据源下拉切换器（可一键在 `Prometheus` 与 `Loki` 之间切换），右侧提供 `Split` 分屏对照与 `Builder / Code` 查询模式切换按钮。
- **点击复核重点**：排查 5xx 故障时点击右上 `Split`，左侧选 `Prometheus` 画尖峰曲线，右侧切 `Loki` 并转到 `Code` 模式粘贴 LogQL 按 `request_id` 下钻。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，给出 `{namespace="kubeforge"} |= "error"` 与 JSON 解析过滤的完整查询结构示例。

![字段与结构拆解图 — Grafana Explore Loki LogQL 日志查询界面](../docs/images/09n_grafana_loki_explore_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **先切对数据源再输最简查询**：打开 `http://127.0.0.1:13000/explore` 并在顶部确认数据源为 `Loki`，先输入 `{namespace="kubeforge"} |= "error"` 快速粗筛全部含 `error` 关键字的日志行。
- **结合直方图与 JSON 样例定位根因**：对照 `09e` 实测统计（`37 error`、`855 unknown` Nginx 文本行），点击展开报错行即可读取 `evidence/17-v2-json-logs.txt` 同款字段（如 `request_id=714b6249704fcc46`、`status=500`）。
- **用底部进阶语句完成精准下钻**：把粗筛语句升级为 `| json | status >= 500 and latency_ms > 50` 或按 `request_id` 定点查询，即可在 60 秒内锁定受损接口与部署版本。

### 6.4 常用 4 条 LogQL 查询速查（粘贴即用！）

```logql
# 1. 只看 kubeforge 的错误日志
{namespace="kubeforge", level="error"}

# 2. 动态解包 JSON，过滤状态码 >= 500 且延迟 > 50ms 的慢错请求
{namespace="kubeforge"} | json | status >= 500 and latency_ms > 50

# 3. 拿着用户报障提供的 X-Request-ID 精准抓到整条调用记录
{namespace="kubeforge"} | json | request_id="5ff5c08ddd65b3f1"

# 4. 把日志直接变成每分钟错误趋势曲线
sum(rate({namespace="kubeforge", level="error"}[1m]))
```

---

## 七、GUI ↔ CLI 双视角对照、新手急救箱与一键清理

### 7.1 GUI ↔ CLI 双视角对照表

| 网页操作 | 等价 `[管理机 k8s-mgr 终端 A]` 命令 |
| --- | --- |
| Prometheus `Status → Target health` | `curl -fsS http://127.0.0.1:19090/api/v1/targets \| jq '.data.activeTargets[] \| select(.labels.namespace=="kubeforge") \| {instance: .labels.instance, health}'` |
| Prometheus `Alerts` | `curl -fsS http://127.0.0.1:19090/api/v1/alerts \| jq '.data.alerts[] \| {name: .labels.alertname, state}'` |
| Alertmanager `Alerts` | `curl -fsS http://127.0.0.1:19093/api/v2/alerts \| jq '.[] \| {name: .labels.alertname, status: .status.state}'` |
| Grafana `Explore → Loki` | `curl -fsS -G http://127.0.0.1:13100/loki/api/v1/query_range --data-urlencode 'query={namespace="kubeforge",level="error"}' --data-urlencode 'limit=5' \| jq .` |

### 7.2 新手急救箱（6 大高频故障秒解）

| 报错 / 症状 | 根因 | 秒解动作 |
| --- | --- | --- |
| `ServiceMonitor` / `PrometheusRule` 在网页里死活不出现 | 漏打标签 `release: kube-prom-stack` 或 `port` 写成了数字 `80` | 补标签 `release: kube-prom-stack`，并将 `port` 改为 Service 的命名端口 `http` |
| `loki-0` 报 `mkdir /var/loki: read-only file system` | Loki `3.6.x` 默认只读根文件系统且关了持久化 | 在 `logging/loki-values.yaml` 设 `singleBinary.persistence.enabled: true, size: 5Gi` |
| Helm 装 Loki 报 `Helm test requires the Loki Canary` | 手动设了 `lokiCanary.enabled: false` | 删掉该项或改回 `true`，保持 Canary 开启 |
| `Grafana` Pod 反复 `OOMKilled`（重启 4×）且大盘消失 | 内存 limit `256Mi` 太小 + 无持久化 `emptyDir` 重启丢失 | 调大 `limits.memory: 512Mi`，重新导入 JSON；生产建议改用 ConfigMap sidecar 挂载 |
| PromQL 算 5xx 百分比时图表断开出现 `NaN` | 某时间窗口内总请求为 `0`，发生除零 | 分母套上 `clamp_min(..., 0.001)` |
| Grafana `Explore` 选不到 `Loki` 或报 `502` | `loki-0` 未 Ready 或 `url` 端口/命名空间写错 | `kubectl -n logging get pods,svc loki`；核对 `http://loki.logging.svc.cluster.local:3100` |

### 7.3 演练后一键恢复 / 清理命令

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 确保故障注入比例已归零且临时故障 Service 已删
curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":0}' 2>/dev/null || true
kubectl -n kubeforge delete svc fault-broken-svc --ignore-not-found

# 2. 若不再需要整套监控日志（例如准备销毁集群前省盘费）：
# helm uninstall alloy loki -n logging
# helm uninstall kube-prom-stack -n monitoring
# [注意] 注意：uninstall loki 后若不再使用，别忘了手动删遗留 PVC（storage-loki-0），否则 GCP 会继续按 5Gi 云盘计费！
# kubectl -n logging delete pvc storage-loki-0 --ignore-not-found
```

---

## 八、本册自检清单

- [ ] 能脱口而出 Prometheus、Alertmanager、Grafana、Alloy、Loki 五大组件各自「做什么」和「不做什么」。
- [ ] 牢记 `ServiceMonitor` / `PrometheusRule` 的 `release: kube-prom-stack` 标签握手，以及 `port: http` 必须写端口名而非数字。
- [ ] 会写 `clamp_min` 防除零 5xx 错误率、`histogram_quantile` P95 延迟（保留 `le`！）以及 `working_set_bytes` / `cfs_throttled` 排障 PromQL。
- [ ] 能讲清真实踩坑 #2（Loki 只读根盘 → `5Gi standard-rwo` PVC）与真实踩坑 #4（Grafana `256Mi` OOMKilled 4× → `512Mi` + `emptyDir` 大盘丢失教训）。
- [ ] 深刻理解 Loki **低基数原则**（`level` 做 Label，`request_id` 用 `| json` 查询期解包）。
- [ ] 能看懂 Alertmanager 的 `inhibit_rules`、`Watchdog` 心跳告警以及 `KubeCPUOvercommit` 在小实验集群的真实含义。
- [ ] 已能独立完成「`5xx` 注入 → Prometheus 尖峰 → Grafana RED 大盘 → `Explore → Loki` 锁住 `request_id` 与 `v2.1.0-canary`」全链路！

---

## 本章高频面试真题与深挖追问

### Q1. Prometheus 和 Alertmanager 各自的职责边界是什么？为什么不让 Prometheus 直接发钉钉/邮件？
**标准答法**：Prometheus 只负责定时 Pull 指标、存储 TSDB、执行 PromQL 计算告警规则并在状态变成 `Firing` 后推送事件；**Alertmanager 负责路由（`route`）、分组（`group_by`）、去重、抑制（`inhibit_rules`）、静默（`Silence`）与多渠道投递**。解耦后多台 Prometheus 高可用集群可共同向同一套 Alertmanager 上报并去重，避免值班人员收到重复风暴。

> **面试官连环追问**：Alertmanager 里总有一条永远 `Firing` 的 `Watchdog` 告警，应该把它删掉吗？
> 回答要点：**绝对不要删！** 它是“死人开关（Dead Man's Switch）”心跳灯，专门用于周期性验证「Prometheus → Alertmanager → 通知通道」整条链路自己没哑火；如果哪天收不到 `Watchdog` 了，反而说明监控系统本身挂了。

### Q2. Alertmanager 的抑制（`Inhibition`）和静默（`Silence`）有什么本质区别？
**标准答法**：**抑制**是自动化的因果压制规则（如本项目 `KubeForgeServiceNoEndpoints` 触发时，自动压制同命名空间的 `KubeForgeHighErrorRate`，只暴露根因闭嘴症状）；**静默**是人工按标签与时间窗主动屏蔽通知（如计划内发布维护 30 分钟，告警依然记录在 Prometheus 历史中但不吵醒值班手机）。

> **面试官连环追问**：`PrometheusRule` 里的 `for: 30s` / `for: 1m` 防抖窗口有什么意义？
> 回答要点：告警状态机需经过 `Inactive → Pending → Firing`。`for` 要求表达式连续满足规定时长才升为 `Firing`，能过滤掉瞬间网络毛刺或单次抖动造成的误报。

### Q3. 为什么绝不能把 `request_id`、`user_id` 或 IP 做成 Prometheus 或 Loki 的索引 Label？
**标准答法**：因为二者都按 **Label 组合**建立独立索引流（Time Series / Log Stream）。枚举字段（如 `level=info/warning/error`、`status=200/500`）基数极低，仅生成少量流；若将每条请求唯一的 `request_id` 当成 Label，100 万次请求就会引发**高基数爆炸**（100 万个 Stream），瞬间撑爆内存与磁盘。正确做法是在 Loki 查询期用 LogQL `| json` 动态解包过滤 `request_id`。

> **面试官连环追问**：那相比 ELFK（Elasticsearch），Loki 凭什么省下 5~10 倍内存？
> 回答要点：Elasticsearch 对全文每个分词构建庞大倒排索引，写入与内存开销极高；Loki **只索引极少量低基数元数据 Label**，日志正文按块压缩存储，查询时按时间窗并发扫描解密，牺牲了一部分冷门全文检索速度换取极致性价比。

### Q4. 写 PromQL 计算 HTTP 5xx 错误率与 P95 延迟时，最容易犯哪两个致命错误？
**标准答法**：① 计算 5xx 百分比时若深夜零流量，分母 `rate()` 为 `0` 会导致除零变 `NaN` 断开告警——必须套 **`clamp_min(..., 0.001)`**；② 计算 P95 延迟时绝不能对各 Pod 已算好的分位数求 `avg`（统计学错误！），必须先保留 `le` 分桶标签执行 `sum by (le, route) (rate(..._bucket[5m]))`，最后再套 **`histogram_quantile(0.95, ...)`**。

> **面试官连环追问**：排查 Pod 内存是否快 OOM 时，为什么推荐用 `container_memory_working_set_bytes` 而不是 `container_memory_usage_bytes`？
> 回答要点：`usage_bytes` 包含了内核可以随时回收的 Page Cache（文件缓存），容易虚高误报；`working_set_bytes` 剔除了可回收缓存，**最接近 Linux 内核 cgroup OOM Killer 的真实判定口径**。

### Q5. 讲清你真实踩过的 Grafana `256Mi → 512Mi` OOMKilled 事故与 `emptyDir` 教训？
**标准答法**：早期为省资源将 Grafana `limits.memory` 设在 `256Mi`，同时查询 Prometheus + Loki 并发渲染 RED 大盘时实际工作集峰值冲到 `200~350Mi`，触发内核 `SIGKILL`（Exit `137`）连续重启 **4 次**；且由于默认 SQLite 存在 `emptyDir` 里，重启后手动 Import 的看板直接蒸发。最终将 `requests/limits` 提升至 `192Mi / 512Mi` 根治，并推荐生产改用带 `grafana_dashboard: "1"` 标签的 ConfigMap sidecar 自动持久化加载。

> **面试官连环追问**：如何快速验证 Prometheus 已经通过 `ServiceMonitor` 成功抓到了某个业务 Pod？
> 回答要点：第一看 `ServiceMonitor` 是否带齐 **`release: kube-prom-stack`** 标签且 `endpoints[].port` 写了命名端口 `http`（不是数字 80）；第二打开 Prometheus `Status → Target health` 确认池内显示 `2/2 UP` 且目标地址是**真实 Pod IP:8080/metrics**（不是 Service ClusterIP）。

### Q6. 部署 Loki `3.6.x` 时报 `mkdir /var/loki: read-only file system`，根因和解法是什么？
**标准答法**：Loki `3.6.x` Chart 默认启用了只读根文件系统安全加固，但我们初版关闭了 `persistence.enabled`，导致它启动初始化 `ruler-storage` 和 TSDB 目录时无处可写而 `CrashLoopBackOff`。在 `loki-values.yaml` 中开启 `singleBinary.persistence.enabled: true, size: 5Gi` 动态挂载 `standard-rwo` 云盘 PVC 即可恢复。

> **面试官连环追问**：为什么同时尝试关闭 `lokiCanary.enabled: false` 会导致 Helm 安装报错？
> 回答要点：Chart 模板内置了 Helm Test 依赖校验（`Helm test requires the Loki Canary to be enabled`）。保持默认的 `lokiCanary` 开启，还能自动端到端验证日志写入与查询链路健康。

### Q7. 为什么在 Grafana `Explore → Loki` 看到 855 条 `unknown` 级别日志？里面怎么还有 `GoogleHC/1.0`？
**标准答法**：因为 `alloy` 同时采集了 `kubeforge` 命名空间下的 Go 后端和 Nginx 前端。Go 后端输出结构化 JSON（含 `level` 字段），而 Nginx 默认输出**纯文本 access log**，`| json` 解析不出 `level` 故归类为 `unknown`；其中的 `GoogleHC/1.0` 正是第 07 册 GCP 托管 L7 负载均衡器周期性发来的健康检查探测请求。

> **面试官连环追问**：如何让前端 Nginx 访问日志也变成可被 Loki 按 `status` / `request_id` 精确检索的结构化日志？
> 回答要点：在 `kubeforge-frontend-nginx` ConfigMap 里自定义 JSON 格式的 `log_format json_combined escape=json ...`，并将 `/healthz` 与 `/readyz` 保持 `access_log off`，避免探针噪声淹没业务日志。

### Q8. 为什么接口响应突然变慢，但看 CPU 使用率图却远远没到 100%？该查哪条 PromQL？
**标准答法**：大概率遭遇了 **CPU CFS 节流（Throttling）**——瞬时突发线程在单周期配额（如 100ms 内 `limits.cpu: 150m` 只分到 15ms）耗尽后被内核暂停到下一周期，导致平均 CPU 不高但尾延迟（P95/P99）飙升。应立刻查：`sum by (pod) (rate(container_cpu_cfs_throttled_periods_total[5m])) / clamp_min(sum by (pod) (rate(container_cpu_cfs_periods_total[5m])), 1)`。

> **面试官连环追问**：发现严重 CFS 节流后，调优时是应该盲目加大 `requests.cpu` 还是评估调整 `limits.cpu`？
> 回答要点：应先区分问题源——`requests.cpu` 影响调度预留和 HPA 扩缩灵敏度；`limits.cpu` 才是引发 CFS 节流的硬天花板。对延迟敏感的 Web/API 服务可适当放宽 `limits.cpu`（或配合 `GOMAXPROCS` 对齐 CPU 配额）。

---

> **双版本采集修复、灰度漏报对照与 `99.9%` SLO 演算（`T04 / T09 / T24`）**：
> - **修复漏采**：`templates/servicemonitor.yaml` 已改为按 `kubeforge.io/monitor: "true"` 同时发现稳定版（`track: stable`）与灰度版（`track: canary`）Service，并经 `targetLabels: [track, app]` 写入指标维度，消除此前仅选 `app: kubeforge-go` 导致灰度漏采的盲区。
> - **为什么不能只看全局 `5%` 告警**：
>
> | 同一窗口合成样本 | 稳定版 | 灰度版 | 整体错误率 | 灰度错误率 | 告警判断 |
> | --- | --- | --- | --- | --- | --- |
> | 正常 | 900 成功 | 100 成功 | `0.0%` | `0.0%` | 全部健康（双目标活跃） |
> | **灰度异常（经典漏报）** | 900 成功 | 80 成功 / 20 失败 | **`2.0%`** | **`20.0%`** | 全局 `5%` 沉默！**`KubeForgeCanaryHighErrorRate` 与 `KubeForgeSLOBurnRateFast` 立即触发** |
> | 灰度漏采 | 可见 900 成功 | 入口 100 请求，应用无指标 | 失真 | 无数据 | **`KubeForgeCanaryMetricsAbsent`** 报警（绝不当作“零错误”） |
> | 无请求 | 0 次 | 0 次 | 未定义 | 未定义 | `clamp_min(..., 0.001)` 防除零 `NaN`，另看主动探测 |
>
> - **错误预算与燃烧率验算**：按 30 天可用性 SLO **`99.9%`**（允许错误率 `0.1%`），100 万有效请求允许失败 **`1,000` 次**。上述 `20` 次失败消耗该月度预算的 **`2.0%`**；短窗口整体错误率 `2.0%` 相对允许比例 `0.1%` 的燃烧率 = **`20x`**（高于快速报警阈值 `14.4x`）。可用 `python scripts/verify_manifests_and_rules.py` 离线复算全部 4 组样本。

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学**：`bash scripts/pause_lab.sh --detach-lb`（保留 `etcd` 与 `storage-loki-0` 5Gi 云盘仅约 `$0.20/月`，算力费用归 `$0/h`；次日 2 分钟恢复）。
> - **跨周超过 3 天不用**：执行 `bash scripts/down_gke.sh`（注意脚本会**先删 `statefulset loki` 解锁，再删 `pvc --all`**，严防 5Gi 孤儿云盘持续计费！），再停 `k8s-mgr`。

---

> **导航**：← 上一册：[第 08 册：CI/CD 持续交付演进 从 Jenkins 直连到 Helm 与 Argo CD GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md) →
>
> **KubeForge 全链路位置**：**第 9 站（指标与轻量日志观测）** · 上一站：[08 CI/CD 与 GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) → 本站产出：Prometheus/Alertmanager/Grafana + Alloy/Loki 联动大盘 → 下一站：[10 混沌故障演练](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md)
