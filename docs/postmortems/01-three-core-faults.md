# 三类核心故障演练复盘（GKE 1.36.6 真实实验证据）

> 声明：以下均为受控实验环境（`k8s-learn-shy` / `k8s-learn-gke` / `kubeforge` 命名空间）中按 [`deploy/base/v1-faults.yaml`](../../deploy/base/v1-faults.yaml) 主动注入的演练故障，不代表生产事故。

---

## 故障 001：发布类故障 — 错误镜像 Tag（`ImagePullBackOff`）

- **故障目标**：区分“镜像不存在（`NotFound`）”“网络超时”与“仓库鉴权失败（`403 Forbidden`）”。
- **注入方式**：Deployment `fault-bad-image` 指向不存在的镜像标签 `kubeforge-nginx:nonexistent-tag-999`。
- **用户可见现象**：新 Pod 始终处于 `0/1 ErrImagePull / ImagePullBackOff`，Deployment 无法完成更新。
- **关键证据**（摘自 `evidence/08-fault-imagepull.txt`）：
  ```text
  Warning  Failed   kubelet  Failed to pull image ".../kubeforge-nginx:nonexistent-tag-999":
    rpc error: code = NotFound ... nonexistent-tag-999: not found
  Warning  Failed   kubelet  Error: ErrImagePull
  Normal   BackOff  kubelet  Back-off pulling image ...
  Warning  Failed   kubelet  Error: ImagePullBackOff
  ```
- **附加实战对照（本次部署真实踩坑）**：新建项目初期 `kubeforge-web` 拉取**真实存在的 `v1.0.0`** 时同样触发 `ImagePullBackOff`，但底层报错是：
  `failed to authorize: failed to fetch oauth token ... 403 Forbidden`
  -> **结论**：同是 `ImagePullBackOff`，必须看 Event 里的 gRPC/HTTP 错误码！`NotFound` = 标签/路径错；`403 Forbidden` = 节点 SA 缺少 `roles/artifactregistry.reader`。
- **修复与回滚**：`kubectl -n kubeforge rollout undo deployment/kubeforge-web`，或将 Tag 修正为 Artifact Registry 中存在的不可变 Tag/Digest。
- **预防措施**：CI 阶段推送后立即校验 Digest，使用 Git SHA 或语义化版本替代 `latest`/手写 Tag；部署阶段设置 `--timeout=120s` 与 `maxUnavailable: 0`。

---

## 故障 002：运行时故障 — 内存超限触发 `OOMKilled`（Exit Code 137）

- **故障目标**：理解 cgroup 内存硬限制触发内核 OOM Killer 的表现，区分 `OOMKilled`、`CPU throttling` 与节点级驱逐（Eviction）。
- **注入方式**：Pod `fault-oom-pod`（`restartPolicy: Never`）设置 `requests.memory: 32Mi` / `limits.memory: 48Mi`，容器内执行 `python3 -c "x = bytearray(128 * 1024 * 1024)"`。
- **关键证据**（摘自 `evidence/09-fault-oom.txt`）：
  ```json
  "resources": {
    "limits": { "cpu": "100m", "memory": "48Mi" },
    "requests": { "cpu": "25m", "memory": "32Mi" }
  },
  "state": {
    "terminated": {
      "exitCode": 137,
      "reason": "OOMKilled",
      "startedAt": "2026-12-22T14:58:34Z",
      "finishedAt": "2026-12-22T14:58:39Z"
    }
  }
  ```
- **根因**：进程尝试分配 128 MiB 连续内存，超过容器 cgroup 上限 `48Mi`，被 Linux 内核以 `SIGKILL`（信号 `9`，退出码 `128 + 9 = 137`）强制终止。
- **核心区分（面试高频追问）**：
  - `OOMKilled`：单容器突破自身 `limits.memory`，被内核杀掉（Pod 仍留在该节点，`restartPolicy: Always` 时会触发 `CrashLoopBackOff` + `restartCount` 递增）。
  - `CPU throttling`：突破 `limits.cpu` 通常**不会重启容器**，只会造成 CPU CFS 时间片节流、请求延迟飙升。
  - `Node Eviction`：整台节点内存/磁盘压力过大，由 kubelet 按 QoS 顺序（BestEffort → Burstable → Guaranteed）驱逐 Pod，Pod 状态为 `Evicted`。
- **预防措施**：合理评估业务内存基线设置 `requests/limits`；Go 服务可配置 `GOMEMLIMIT`；配合 `KubeForgeHighMemoryUsage` 规则在达到 85% limit 时提前告警。

---

## 故障 003：链路类故障 — Service Selector 错配导致空 `EndpointSlice`

- **故障目标**：掌握从入口 → Service → `EndpointSlice` → Pod 标签/端口逐层排查的标准化流程。
- **注入方式**：Service `fault-broken-svc` 设置 `selector: app=wrong-selector-label`，集群内无任何 Pod 携带该标签。
- **关键证据**（摘自 `evidence/10-fault-svc.txt`）：
  ```text
  Name:        fault-broken-svc
  Selector:    app=wrong-selector-label
  IP:          10.30.14.124
  Port:        80/TCP
  TargetPort:  8080/TCP
  Endpoints:   <empty>

  NAME                     ADDRESSTYPE   PORTS     ENDPOINTS   AGE
  fault-broken-svc-p7qvs   IPv4          <unset>   <unset>     11s
  ```
- **根因**：EndpointSlice 控制器按 `Service.spec.selector` 匹配 Ready Pod，因标签拼写错误未匹配到任何 Pod，导致转发规则为空、流量黑洞。
- **逐层定位命令**：
  1. `kubectl -n kubeforge get svc fault-broken-svc -o wide`（看 Selector 与 TargetPort）
  2. `kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=fault-broken-svc`（看 `ENDPOINTS` 是否 `<unset>`）
  3. `kubectl -n kubeforge get pods --show-labels`（核对 Pod 标签与 `READY` 状态）
- **预防措施**：通过 Helm 模板统一引用同一套 label helper；配置 `KubeForgeServiceNoEndpoints` 告警（`kube_endpoint_address_available{namespace="kubeforge"} == 0` 持续 30s 触发 critical）。
