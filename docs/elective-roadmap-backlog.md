# KubeForge 选修扩展专题规划与待做台账（Planned Elective Backlog）

> 本文件遵循 **「必修主线极简闭环 × 同类组件独立选修 × 未实测绝不冒充正文」** 的课程架构原则：
> - **P0 必修主线（14 册：`00–12`、`23`）**：每层固定唯一标准栈，保证初学者零分叉跑通完整闭环与面试复盘。
> - **P1/P2 已实测同类与进阶选修（10 册：`13–22`）**：已在 GKE `1.36` 上完成真机验证与脱敏实拍，在门户目录与七层架构图中以 **「同类选修」** 标识，不影响主线学习。
> - **下方待做扩展选修（`T11 / T19–T21 / T25–T32`）**：记录后续重新开启云端实验环境后，按需独立新增/深化的扩展专题，避免未经真机实测的纸面 YAML 混入主线正文。

---

## 一、待实测选修扩展队列

| 任务编号 | 选修专题 | 对应主线同类组件（不重复堆入主线） | 定位 | 后续开云实测所需最低规格 | 验收标准（实测通过后才升入正式选修册） |
| --- | --- | --- | --- | --- | --- |
| **T11** | Linux 底层、抓包与 SQL 慢查询排障 | 第 10 册基础排障 + Go 服务 | 进阶排障选修 | `standard` (`2×e2-std-2`) + 独立测试 MySQL | `ss`/`iostat`/`pprof`、`dig`/`curl` 分段计时与抓包、两会话 SQL 锁等待与 `EXPLAIN` 正常/异常对照实拍 |
| **T19** | 业务事务与异步可靠性（MySQL + 事务发件箱 + RabbitMQ/Kafka） | 第 06/15 册（内存/Redis/MQ 轻量演示） | 后端可靠性选修 | `fullstack` (`2×n2-std-4`) | 并发下单不超卖、重复投递幂等、断消费积压排空、DLX 死信隔离与重启持久化真实输出 |
| **T20** | OpenTelemetry + Tempo 端到端链路追踪 | 第 21 册 `SkyWalking` / `Pinpoint` | 同类可观测选修 | `fullstack` (`2×n2-std-4`) | 同一请求贯穿 HTTP + DB + MQ + 日志 `trace_id` 瀑布图，验证采样缺失与 Collector 故障降级 |
| **T21** | 数据库高可用、主从切换与 Binlog 时间点恢复 | 第 14 册 `Rook-Ceph` 块/文件容灾 | 进阶存储选修 | `standard` + 独立空测试库 | 备份后持续写入并恢复至新实例，核对行数/关键键/校验和、RTO/RPO 时间线与损坏备份失败用例 |
| **T25** | `k6` 阶梯压测、性能定位与 5 倍容量规划 | 第 06 册 HPA 基础实验 | SRE 性能选修 | `standard`（**严禁压测公开站点**） | 预热/升压/峰值/恢复脚本、p50/p95/p99 + CPU 限流对齐、5 倍流量副本推导与实测校准 |
| **T26** | Terraform + Ansible 完整 IaC 编排 | 第 11 册 `infra/terraform` 基础模板 | 自动化运维选修 | 本地 VM / 临时隔离 VPC | 重复执行零意外漂移、单参数变更预览/回退、与 `cleanup_gcp_api.py` 归属标签打通 |
| **T27** | Argo Rollouts 渐进式交付控制器 | 第 07/08 册 `Gateway API` + `Argo CD` | 同类发布选修 | `standard` | 配合 `AnalysisTemplate` 自动验证金丝雀指标：健康放量、20% 故障自动中止、指标缺失绝不放行 |
| **T28** | Cilium + eBPF + Hubble 网络观测 | 第 13 册 `Flannel` / `Calico` | 同类 CNI 选修 | 独立支持 eBPF 的兼容集群（**禁直接替换共享集群**） | 允许/拒绝/未执行三组策略证据与 Hubble 流日志判读，区分 DNS、空端点与策略丢弃 |
| **T29** | 安全基线、SBOM、镜像签名与 Kyverno/Falco | 第 03/04 册 IAM/RBAC/Trivy | 云原生安全选修 | `standard` | 合规放行 vs 不合规拦截样例、Cosign 摘要签名校验、Kyverno 准入与 Falco 运行时事件实测 |
| **T30** | Backstage 内部开发者平台（IDP） | 第 12/17 册 `Kuboard` / `Rancher` | 平台工程选修 | `fullstack`（独立部署，**不改造主站**） | Go 服务目录、负责人占位、Scaffolder 模板生成可测可部署服务、告警与手册关联 |
| **T31** | OpenCost 容器成本分摊与 FinOps | 第 01/11 册 GCP 账单与 `cost-and-destroy.md` | 成本治理选修 | `standard` + 脱敏账单样本 | 复算申请/闲置/共享成本与千次成功请求单价，对比 OpenCost 分摊与账单/赠金差额 |
| **T32** | 生产级 GPU 推理服务（vLLM + KEDA 弹性） | 第 22 册 CPU `Ollama qwen2.5:0.5b` | AI Infra 进阶选修 | 需独立 GPU 配额（如 L4） | 设备调度/污点容忍、首 Token 延迟/吞吐/队列积压实测、无 GPU 模拟降级路径 |

---

## 二、为什么不直接混入当前 24 册主线？

1. **避免信息过载**：初学者同时面对 `Flannel + Calico + Cilium`、`Gateway API + Ingress + Istio + Argo Rollouts`、`SkyWalking + Pinpoint + OTel/Tempo` 会迷失主线；分层为「必修主线 + 同类选修」能同时兼顾新手友好与生态完整度。
2. **严守实测信誉**：当前 24 册核心内容均基于 GKE `1.36` 真实部署、终端日志与脱敏截图验证；未开启对应云资源实测前，把这 12 项明确归档在选修规划队列，确保已上线正文零注水、零虚构实测数据。
