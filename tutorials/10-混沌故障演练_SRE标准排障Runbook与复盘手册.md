# 第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册

> **导航**：← 上一册：[第 09 册：SRE 可观测性全栈 Prometheus 告警、Grafana 与 Loki 日志联动](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 11 册：云资源生命周期、日常启停 SOP、零残留销毁与面试通关指南](./11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md) →
>
> **KubeForge 全链路位置**：**第 10 站（故障响应与复盘证据）** · 上一站：[09 可观测性](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) → 本站产出：5 分钟排障决策树、8 大故障复盘与巡检脚本 → 下一站：[11 生命周期与销毁](./11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md)
>
> **本册对应闸门**：`G5`（三类核心故障必修）+ `G7`（增强故障演练） · **预计学习时长**：120–150 分钟 *(注：`G5`/`G7` 为本课程内部里程碑验收编号，分别对应「核心故障闭环」与「增强可观测演练」，非 Kubernetes 术语)*
> **本册包含**：**20 张高清图解与实拍红框标注图**（含 2 张新增脱敏实拍标注截图） + 1 张零基础 5 分钟万能排障决策树 + **8 大亲手注入/定位/修复/验真故障演练**（含 Grafana `256Mi → 512Mi` OOM 真实踩坑与 Kuboard v3 导入 3 连坑加餐） + 只读巡检脚本 [`scripts/ops-doctor.sh`](../scripts/ops-doctor.sh) + 无指责 9 段式 Postmortem 填空模板。
> **本册学完你能独立做到**：线上再遇到 `Pending`、`ImagePullBackOff`、`CrashLoopBackOff`、`OOMKilled`、`Running 0/1`、`502/空端点`、Loki 只读文件系统、Argo CD CRD 超限或 Kuboard 导入报错时，不再慌乱重启 Pod，而是像老练 SRE 一样在 **5 分钟内按证据链精准锁定根因并写出一份能直接放进简历的复盘报告**！
>
> > **本章最低集群规格与断档恢复**：`standard` 档（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`）。断档续学执行：`bash scripts/resume_lab.sh --chapter 10`。
> >
> > **`kubeadm ↔ GKE` 核心对照**：本地 `kubeadm` 排障可直接 SSH 上 Master 看 `journalctl -u kubelet` 与 `/var/log/pods`；GKE 托管控制面无法 SSH Master，需改看 `kubectl get events`、`Cloud Logging / Audit Log` 及托管 LB 后端健康状态（如 `0/0` 空端点与 NEG `UNHEALTHY`）。

### 本册资产、镜像与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **故障演示清单** | [`deploy/base/v1-faults.yaml`](../deploy/base/v1-faults.yaml) | 预设错 Tag / OOM / 错 Selector 三类靶机 | 仓库清单 |
| **后端故障注入源码** | [`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go) | 内置 `/debug/fault` 与 `/healthz`、`/readyz` 隔离 | 仓库源码 |
| **LB 健康检查策略** | [`deploy/gateway/03-healthcheck-policy.yaml`](../deploy/gateway/03-healthcheck-policy.yaml) | NEG 直探 `:8080/readyz` | 仓库清单 |
| **监控与日志 Values** | [`monitoring/prom-stack-values.yaml`](../monitoring/prom-stack-values.yaml) · [`logging/loki-values.yaml`](../logging/loki-values.yaml) | Grafana `512Mi` 修复值 + Loki `5Gi` PVC | 仓库清单 |
| **辅助脚本** | [`scripts/ops-doctor.sh`](../scripts/ops-doctor.sh) · [`scripts/finish_v2_verify.sh`](../scripts/finish_v2_verify.sh) · [`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh) · [`scripts/gen_kuboard_kubeconfig.sh`](../scripts/gen_kuboard_kubeconfig.sh) | 只读巡检脚本、Argo CD SSA 修复、Kuboard `:10088` 与 Token | 仓库脚本 |
| **复盘范本与证据** | [`docs/postmortems/01-three-core-faults.md`](../docs/postmortems/01-three-core-faults.md) · [`evidence/07-faults-status.txt`](../evidence/07-faults-status.txt) · [`evidence/08-fault-imagepull.txt`](../evidence/08-fault-imagepull.txt) · [`evidence/09-fault-oom.txt`](../evidence/09-fault-oom.txt) · [`evidence/10-fault-svc.txt`](../evidence/10-fault-svc.txt) | 三类核心故障原始取证与复盘模板 | 仓库证据 |
| **压测/OOM 测试镜像** | `python:3.12-alpine` | `fault-oom-pod` 触发 Exit 137 内存超限 | [Docker Hub: python](https://hub.docker.com/_/python) |
| **Argo CD 清单** | `argoproj/argo-cd` (`stable` / 实测 `v3.6.7`) | 演示 K8s 1.36 `--server-side --force-conflicts` 修复 | [argoproj/argo-cd Releases](https://github.com/argoproj/argo-cd/releases) |

---

## 一、零基础大白话导读：为什么 SRE 要“自己把系统搞崩”？

### 1.1 生活类比：消防演习 ≠ 真的着火，第一现场就是“破案线索”

把你刚搭好的 `kubeforge` 三层微服务想象成一家刚开业的连锁咖啡店：
- **新手店长（盲目重启党）**：顾客喊“咖啡机出不了水”，立刻拔电源重插。结果机器一时好了，**但压力表读数、报错灯代码、监控录像全被清空**，明天高峰期再炸一次还是抓瞎。
- **SRE 工程师（证据链党）**：拉起警戒线（**先止血/摘流，不要急着删现场**）→ 拍仪表盘（Prometheus / Grafana）→ 查机器报错小票（`kubectl describe` / Events）→ 翻店内监控日志（Loki `request_id`）→ 定位坏零件并更换 → **事后做一次消防演习（混沌故障演练）**，把应急动作写成照着念就能救火的 **Runbook（运维应急手册）**。

> **本册安全声明**：以下所有演练均只在独立实验命名空间 `kubeforge`（或对应组件安装命令）中受控执行，**每次演练结束立即执行清理命令**，不代表任何真实生产事故。

### 1.2 终端提示符阅读约定（动手前先看清“在哪敲命令”！）

| 标记 | 实际执行位置 | 换行与串联规则 |
| --- | --- | --- |
| **`[本机 Windows PowerShell]`** | 你自己电脑的 PowerShell 5.1 | 换行用反引号 `` ` ``；串联多条用 `;`（不支持 `&&`） |
| **`[管理机 k8s-mgr 终端 A]`** | SSH 登录后长期保持端口转发的终端 | 跑 `port-forward` 或隧道，保持打开不要关 |
| **`[管理机 k8s-mgr 终端 B]`** | SSH 新开的第二个日常操作终端 | 换行用 `\`；支持 `&&` / `||`；从 Windows 拷贝 `.sh` 前先跑 `sed -i 's/\r$//'` |
| **`[Pod 容器内调试终端]`** | `kubectl exec -it` 进入的 `/ #` | 精简 Alpine 镜像通常只有 `/bin/sh` 没有 `/bin/bash` |
| **`[网页控制台点击路径]`** | Chrome 浏览器（Kuboard / Grafana / GCP） | 如通过 SSH 隧道访问，先确认终端 A 仍在运行 |

### 1.3 开演前的双视图就绪检查（GUI ↔ CLI）

在注入任何故障之前，先确认目标集群 `k8s-learn-gke` 与你的观测/可视化入口都处于健康绿灯状态：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 查看 kubeforge 当前所有核心工作负载、Service 与入口是否健康
kubectl -n kubeforge get deploy,sts,pods,svc,endpointslices -o wide
```

**参数逐项拆解**：
- `-n kubeforge`：锁定实验命名空间（避免误删 `monitoring` / `logging` / `argocd` 组件）。
- `deploy,sts,pods,svc,endpointslices`：一次性把 Deployment、StatefulSet、Pod、Service 和端点切片全拉出来做“健康基线快照”。
- `-o wide`：多显示 `IP`、`NODE`、`SELECTOR` 等关键排查列。

**实测正常基线参考**（摘自 [`evidence/01-nodes.txt`](../evidence/01-nodes.txt) 与 [`evidence/14-v2-resources.txt`](../evidence/14-v2-resources.txt)）：
- 节点层：两台 Spot 节点 `gke-k8s-learn-gke-spot-pool-fe91e0ef-1q4t`（`10.10.0.4`）与 `...-wf9q`（`10.10.0.5`）均为 `Ready`、`v1.36.6-gke.1146000`、`containerd://2.2.7`。
- 业务层：`kubeforge-go` `2/2 Running`（ClusterIP `10.30.7.54`），HPA `2~5`，PDB `minAvailable: 1`，`kubeforge-frontend` / `kubeforge-go-canary` / `kubeforge-redis`（部署 V2.1 三层版后）全部 `Ready`。

---

## 二、零基础 5 分钟万能 SRE 排障决策树（背下来，面试现场照着走！）


![SRE 故障 5 分钟标准排障决策树海报](../docs/images/10h_5min_sre_triage_decision_poster.png)

> **图解导读**：值班/面试直接按这张决策树走：**① 看 Pod 状态分流**（`Pending` / `ImagePull` 404 vs 403 / `Crash/OOM 137` / `0/1`）→ **② 保留现场（`logs --previous` + `describe`）** → **③ 先止血恢复（回滚/切流 100:0）** → **④ Blameless 复盘根治**。

线上报「服务打不开 / 502 / 报错飙高 / 延迟翻倍」时，**严禁一上来就 `kubectl delete pod` 或重启节点**，严格按下方 **从外到内、先状态后日志** 的决策树收敛：

```mermaid
flowchart TD
    A["收到告警 / 用户报障: 打不开 / 502 / 5xx 飙高"] --> B["第 1 步: 看大盘状态<br/>kubectl get pods,svc,ingress,gateway -n kubeforge"]
    B --> C{"Pod STATUS 与 READY 是什么?"}

    C -- "Pending (卡在调度中)" --> C1["kubectl describe pod &lt;pod&gt;<br/>看 Events: 资源不足(CPU/Mem)? 污点? PVC 未绑定(WaitForFirstConsumer)?"]
    C -- "ImagePullBackOff / ErrImagePull" --> C2["describe pod 看底层错误码:<br/>NotFound=Tag写错 | 403=节点SA缺权限 | timeout=VPC/NAT网络"]
    C -- "CrashLoopBackOff (反复崩)" --> C3["kubectl logs &lt;pod&gt; --previous<br/>+ describe 看 lastState.reason / exitCode<br/>(137=OOMKilled | 1/2=程序报错退出)"]
    C -- "Running 但 0/1 (存活未就绪)" --> C4["describe pod 查 Readiness probe failed<br/>例如 /readyz 检测到 Redis 断连返 503 (优雅摘流不重启!)"]
    C -- "1/1 Running (看着全绿却不通!)" --> D["第 2 步: 查 Service 与 EndpointSlice"]

    D --> D1["kubectl get endpointslices -l kubernetes.io/service-name=&lt;svc&gt;<br/>+ describe svc &lt;svc&gt;"]
    D1 --> E{"ENDPOINTS 为 &lt;unset&gt; / 0/0?"}
    E -- "是 (空端点黑洞)" --> E1["核对 Service selector vs Pod --show-labels<br/>再查 targetPort 是否等于容器监听端口"]
    E -- "否 (有 Pod IP)" --> F["第 3 步: 查链路与依赖层<br/>1) NetworkPolicy 是否误拦截?<br/>2) Ingress/Gateway HealthCheckPolicy 与 NEG?<br/>3) Grafana 5xx/P95 + Loki request_id 查根因<br/>4) CPU CFS 节流(throttled_periods)?"]
```

![线上告警响起后前 180 秒黄金排障 4 条命令速查卡](../docs/images/10r_mttr_3min_command_step.png)

**看图导览与操作要点**：
- **按时间窗分四段执行**：先花 0–30 秒跑 `get deploy,pods,svc,endpointslices -o wide` 锁定范围，再在 30–130 秒查 `describe` 事件与 `--previous` 临终日志，最后 130–180 秒核对端点切片。
- **前 180 秒严禁手快重启**：不要一上来执行 `kubectl delete pod`，否则会清空重启前的日志与现场上下文。
- **口述面试通用模板**：值班排查或面试被问「服务挂了前 3 分钟做什么」，直接按卡片 ①→②→③→④ 的证据链顺序回答即可覆盖 90% 常见故障。

### 2.1 六大常见故障症状 30 秒速查表（贴在工位显示器边！）

| 你看到的现象 | 大白话含义 | 第一条必敲 `kubectl` 命令 | 对应 Kuboard 界面入口 |
| --- | --- | --- | --- |
| **`Pending`** | 房子还没租到，人站在大街上 | `kubectl -n kubeforge describe pod <pod>` | 详情页 → `Events` 看 `FailedScheduling` |
| **`ImagePullBackOff`** | 快递员找不到或没权拿包裹（镜像） | `kubectl -n kubeforge describe pod <pod>` | 详情页 → 右侧 `Events` 看 `Failed/BackOff` |
| **`CrashLoopBackOff`** | 人刚进屋就昏倒，救护车拉起又昏倒 | `kubectl -n kubeforge logs <pod> --previous` | 详情页 → `Events` + 容器 `日志/终端` |
| **`OOMKilled (137)`** | 吃撑了爆出餐盒限额（`limits.memory`） | `kubectl -n kubeforge get pod <pod> -o jsonpath='{.status.containerStatuses[0].lastState}'` | 详情页 → 容器状态 `Terminated: OOMKilled` |
| **`Running 0/1`** | 人还醒着（存活），但医生不让接待顾客（摘流） | `kubectl -n kubeforge describe pod <pod> \| grep -A6 Readiness` | 详情页 → 橙色 `Not Ready` + `ContainersNotReady` |
| **`502` / `0/0 Endpoints`** | 前台把电话转给了空房间 | `kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=<svc>` | 左侧 `应用路由` / `服务` → 检查端点 IP |

![故障演练第一站：工作负载 Events 与 Exit Code 识别导览](../docs/images/10i_triage_events_dashboard_webui.png)

**看图导览与操作要点**：
- **先看左侧「事件」聚合同命名空间告警**：不确定哪个服务故障时，在 Kuboard 筛选 Warning 级事件先完成范围隔离。
- **用 4 类状态与 Exit Code 快速分流**：`ImagePullBackOff` 和 `Running 0/1` 的 `RESTARTS` 都是 `0`；`Exit 137` 是内核 `SIGKILL` 强杀内存超限，`Exit 1/2` 才是程序异常退出。
- **GUI 与 CLI 双重核验**：控制台看到异常后，用图底部 3 条 `kubectl get events / describe / jsonpath` 命令留存可粘贴进复盘报告的文本铁证。

---

## 三、8 大故障全流程演练（注入 → 现象 → 定位 → 修复 → 验真 → 清理）

![混沌演练爆炸半径护栏：隔离副本到恢复验收闭环](../docs/images/10p_chaos_drill_safety_flow.png)

**看图导览与操作要点**：
- **每次只改一个变量并隔离范围**：仅在 `-n kubeforge` 使用独立 `fault-*` 对象注入单点故障，严禁误删 `monitoring`、`logging` 或 `argocd` 组件。
- **先拍健康基线再计时取证**：注入前先记录 `Ready` 状态与正常 ClusterIP，演练中保留第一现场截图与 `describe / logs / request_id` 输出。
- **演练结束必须做双保险复原**：不仅要删除 `fault-*` 对象和复位 `error_pct=0`，还要跑 `ops-doctor.sh` 验真 `exit_code=0` 才算闭环。

---

### 演练 1：`ImagePullBackOff`（发布类 · 区分 Tag 拼错 `NotFound` vs 权限 `403`）

#### 1) 大白话类比与原理
你点了一份外卖，餐厅压根没这道菜（`NotFound`）、保安不让你进厨房拿菜（`403 Forbidden`）、还是路上堵车超时（`i/o timeout`），表面上在状态栏里全都显示 **`ErrImagePull` / `ImagePullBackOff`**！
- **`ErrImagePull`**：kubelet 第一次拉镜像失败。
- **`ImagePullBackOff`**：为了不把镜像仓库打爆，kubelet 启动**指数退避等待**（10s → 20s → 40s → … 上限 5 分钟）反复重试。

#### 2) 故障注入

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 方式 A：单独注入故障 1（也可直接 kubectl apply -f ~/k8s-learn-gcp/deploy/base/v1-faults.yaml）
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fault-bad-image
  namespace: kubeforge
spec:
  replicas: 1                                      # 期望保持 1 个健康副本
  selector:
    matchLabels: { app: fault-bad-image }          # 必须与 template.metadata.labels 一致
  template:
    metadata:
      labels: { app: fault-bad-image }
    spec:
      containers:
        - name: web
          # 故意写一个 Artifact Registry 里根本不存在的 Tag：nonexistent-tag-999
          image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:nonexistent-tag-999
          ports: [{ containerPort: 8080 }]
EOF
sleep 15
```

**YAML 关键行避坑说明**：
- 这个 Deployment 刻意没有写 `resources`，因此调度后会被判为 `BestEffort` QoS（见下方 `evidence/08-fault-imagepull.txt`）。
- 生产环境若配了 `rollingUpdate.maxUnavailable: 0`，旧 Pod 不会被杀掉，新 Pod 卡在 `ImagePullBackOff` 保护线上不中断！

#### 3) 真实红框截图手把手导航（Kuboard GUI 定位）

**执行环境**：`[网页控制台点击路径]` → Chrome 打开 `http://127.0.0.1:10088` → 选择集群 `k8s-learn-gke` → 身份 `kuboard-admin` → 左侧进入 **`名称空间 → kubeforge`**。

![Kuboard kubeforge 命名空间故障告警与健康对照红框标注图](../docs/images/10a_fault_pods_ui_annotated.png)

请按上图红色编号逐个看：
1. **红框 ①（红色警告卡片 `fault-bad-image`）**：显示 **`当前副本: 0 / 计划副本: 1`**（运行时长 `29 分钟`），在一排蓝色健康卡片里异常扎眼！新手不用记命令，一眼就锁定故障对象，直接**点击这张红框卡片**钻取详情。
2. **红框 ②（健康对照卡片组）**：旁边的 `kubeforge-frontend`（`2/2`）、`kubeforge-go`（`2/2`）、`kubeforge-go-canary`（`1/1`）、以及带数据库机架图标的 `kubeforge-redis` StatefulSet（`1/1`）全都稳稳达标——证明**不是整个集群挂了，而是单个发布对象的局部问题**（排障先做“范围隔离”！）。
3. **红框 ③（左侧「事件」菜单）**：如果你连是哪个服务红了都不确定，点这里可以一站式汇总整个 `kubeforge` 命名空间里的全部异常 Warning 事件。

点进 `fault-bad-image` 的 **「运行时」** 标签页后，核心铁证一目了然：

![Kuboard fault-bad-image 详情页 ImagePullBackOff 与 ContainersNotReady 红框标注图](../docs/images/10b_fault_events_describe_annotated.png)

逐框判读上图 3 处铁证：
1. **红框 ①（右上 `Events` 事件流）**：清晰记录了从调度到失败退避的完整时间线——
   - `Scheduled | 29 分钟 | Count 1`：调度成功，证明不是节点不够；
   - `Pulling | 26 分钟 | Count 5`：开始拉取 `us-central1-docker.pkg.dev/...`；
   - `Failed | 26 分钟 | Count 5 | Error: ErrImagePull`：拉取失败；
   - `BackOff | 4 分钟 | Count 110` 与 **`Failed | 4 分钟 | Count 110 | Error: ImagePullBackOff`**：已经退避重试了整整 **110 次**！
2. **红框 ②（橙色 `Not Ready` Pod 卡片）**：Pod 名 `fault-bad-image-84887767fc-sqqt5`，上面标着两个超实用的小蓝牌——**`C 10.20.0.29`**（Pod IP，来自 `gke-pods` 次要网段）与 **`H 10.10.0.7`**（所在节点 Host IP，来自主子网）。
3. **红框 ③（右下容器组详情框）**：状态显示 `Pending`，`已调度` 与 `已初始化` 为绿勾，下面两项标红叉 **`容器未就绪 / 容器组未就绪：ContainersNotReady containers with unready status: [web]`**，底部 `容器 web` 的状态胶囊为灰色 **`waiting`**（镜像都没拉下来，容器根本没机会启动！）。

#### 4) CLI 定位取证与实测输出逐列判读

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
kubectl -n kubeforge get pods,svc | grep -E 'NAME|fault-bad-image'
BAD_POD=$(kubectl -n kubeforge get pods -l app=fault-bad-image -o jsonpath='{.items[0].metadata.name}')
kubectl -n kubeforge describe pod "$BAD_POD" | tail -n 25
```

**本次云上真实输出**（逐字摘自 [`evidence/07-faults-status.txt`](../evidence/07-faults-status.txt) 与 [`evidence/08-fault-imagepull.txt`](../evidence/08-fault-imagepull.txt)）：

```text
NAME                                   READY   STATUS         RESTARTS   AGE
pod/fault-bad-image-84887767fc-p9cft   0/1     ErrImagePull   0          11s
```

```text
QoS Class:                   BestEffort
Events:
  Type     Reason     Age   From               Message
  ----     ------     ----  ----               -------
  Normal   Scheduled  11s   default-scheduler  Successfully assigned kubeforge/fault-bad-image-84887767fc-p9cft to gke-k8s-learn-gke-spot-pool-fe91e0ef-wf9q
  Normal   Pulling    11s   kubelet            spec.containers{web}: Pulling image "us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:nonexistent-tag-999"
  Warning  Failed     10s   kubelet            spec.containers{web}: Failed to pull image ".../kubeforge-nginx:nonexistent-tag-999": rpc error: code = NotFound desc = failed to pull and unpack image "...:nonexistent-tag-999": ...: not found
  Warning  Failed     10s   kubelet            spec.containers{web}: Error: ErrImagePull
  Normal   BackOff    10s   kubelet            spec.containers{web}: Back-off pulling image "...:nonexistent-tag-999"
  Warning  Failed     10s   kubelet            spec.containers{web}: Error: ImagePullBackOff
```

![故障 1 取证：ImagePullBackOff 与底层 code=NotFound 精准定位](../docs/images/10d_fault_imagepull_evidence_annotated.png)

**逐列判读**：
- `READY = 0/1`：容器未就绪（未启动成功）。
- `STATUS = ErrImagePull`（11s 时）→ 稍后变成 `ImagePullBackOff`（如上方 `10b` 图）。
- `RESTARTS = 0`：**注意！** 拉镜像失败还没跑过进程，所以 `RESTARTS` 一直是 `0`（别和 `CrashLoopBackOff` 搞混）。
- `Events` 列里最有价值的不是 `Error: ImagePullBackOff`，而是上一条的 **`rpc error: code = NotFound ...: not found`**！

#### 5) 三类根因速查鉴别表（含本仓库新建 GCP 项目真实 `403` 踩坑！）

| Event 底层关键字 | 真正根因 | 本项目是否踩过？ | 标准修复命令 |
| --- | --- | --- | --- |
| **`code = NotFound`** / `manifest unknown` | Tag 拼错、镜像被删、仓库名写错 | 主动演练（`nonexistent-tag-999`） | 先查 `gcloud artifacts docker images list us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge --include-tags`，再 `set image` 或 `rollout undo` |
| **`403 Forbidden`** / `failed to fetch oauth token` | 节点默认 SA 缺 `roles/artifactregistry.reader` 或私仓缺 `imagePullSecret` | **真实踩坑！**（见第 03 册，`v1.0.0` 明明存在却拉不动） | `gcloud projects add-iam-policy-binding k8s-learn-shy --member="serviceAccount:<PROJECT_NUMBER>-compute@developer.gserviceaccount.com" --role="roles/artifactregistry.reader"` |
| **`i/o timeout`** / `connection refused` | 子网没开 `Private Google Access`、防火墙拦截或缺 NAT | 架构预防已开启 | 检查子网 `--enable-private-ip-google-access` 与 VPC 出站防火墙 |

#### 6) 修复、验真与清理（一键回滚）

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 模拟修复（将错误 Tag 改为仓库真实存在的 v1.0.0）
kubectl -n kubeforge set image deploy/fault-bad-image \
  web=us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx:v1.0.0
kubectl -n kubeforge rollout status deploy/fault-bad-image --timeout=90s

# 如果是线上错误发布，直接一键秒回滚上一版本！
# kubectl -n kubeforge rollout undo deploy/kubeforge-web

# 演练结束彻底清理
kubectl -n kubeforge delete deploy fault-bad-image
```

---

### 演练 2：`OOMKilled` Exit Code `137`（`fault-oom-pod` + 真实 Grafana `256Mi → 512Mi` OOM 重启×4 复盘！）

#### 1) 大白话类比与原理
K8s 的 `limits.memory` 就像你给租客定的电表硬限额——**只要他一脚踩超限额（哪怕只超 1 MB），房东（Linux 内核 OOM Killer）不会温柔劝说，直接发 `SIGKILL`（信号编号 `9`）瞬间拉闸断电！**
- 为什么退出码永远是 **`137`**？Linux 约定被信号终止时退出码 = `128 + 信号编号`，即 **`128 + 9 = 137`**！

#### 2) 演练 A：主动注入 `fault-oom-pod`

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: fault-oom-pod
  namespace: kubeforge
  labels: { app: fault-oom-pod }
spec:
  restartPolicy: Never                             # 一次性 Pod，挂了不重启，方便留住第一现场！
  containers:
    - name: oom-worker
      image: python:3.12-alpine
      # 一口气分配 128 MiB 字节数组，必然冲破下方 48Mi 内存上限
      command: ["python3", "-c", "x = bytearray(128 * 1024 * 1024); print(len(x))"]
      resources:
        requests: { memory: "32Mi", cpu: "25m" }   # 调度担保（Burstable QoS）
        limits:   { memory: "48Mi", cpu: "100m" }  # cgroup 硬天花板
EOF
sleep 12
```

**定位取证命令**：

```bash
kubectl -n kubeforge get pod fault-oom-pod -o jsonpath='{.status.containerStatuses[0]}' | jq '{state, lastState, restartCount, resources}'
```

**本次云上真实输出**（摘自 [`evidence/09-fault-oom.txt`](../evidence/09-fault-oom.txt)）：

```json
{
  "resources": {
    "limits": { "cpu": "100m", "memory": "48Mi" },
    "requests": { "cpu": "25m", "memory": "32Mi" }
  },
  "restartCount": 0,
  "state": {
    "terminated": {
      "containerID": "containerd://69e89c79c8a26f79ef57e4b22bd6d9b90cfb9aee11e5a753877dd2e78aba00ba",
      "exitCode": 137,
      "finishedAt": "2026-12-22T14:58:39Z",
      "reason": "OOMKilled",
      "startedAt": "2026-12-22T14:58:34Z"
    }
  }
}
```

![故障 2 取证：OOMKilled Exit 137 内核 SIGKILL 铁证](../docs/images/10e_fault_oom_137_evidence_annotated.png)

**关键字段逐行判读**：
- `startedAt: 14:58:34Z` → `finishedAt: 14:58:39Z`：容器只活了 **5 秒** 就被内核杀掉。
- `reason: "OOMKilled"` + `exitCode: 137`：确凿无疑是内存硬超限，**不是 Python 语法错误（那会是 `exitCode: 1`）**。
- `restartCount: 0`：因为我们设了 `restartPolicy: Never`；如果是 `Deployment`（默认 `Always`），`RESTARTS` 会不断累加并进入 `CrashLoopBackOff`，此时必须用 `lastState` + `--previous` 取证！

#### 3) 真实事故案例 B：Grafana 从 `256Mi` 到 `512Mi` 的真实 `OOMKilled` 重启 ×4 实录！

> **这不是模拟演练，而是搭建本项目监控栈时真实踩到的生产级痛点！**

- **故障现场**：早期我们为了在两台 `e2-standard-2` Spot 节点上省内存，给 `kube-prom-stack-grafana` 配置了偏紧的 `limits.memory: 256Mi`。结果在加载 Grafana 大盘、渲染 `KubeForge SRE RED & Logs Dashboard` 面板以及执行 Loki `Explore` 查询并发解析 JSON 日志时，Grafana 进程工作集内存瞬间冲破 `256Mi`！
- **典型现象**：浏览器刚点开 Dashboards 就突然弹出 `Bad Gateway / connection refused`，同时 `kubectl -n monitoring get pods` 显示 Grafana Pod `RESTARTS` 已经涨到 **`4`**（`kubectl describe pod` 与 `lastState` 均指向 **`OOMKilled / Exit 137`**），**但直接看 `logs` 却看不出 panic 报错**（因为被内核 `SIGKILL` 杀掉前进程根本来不及打印遗言！）。
- **根因定位**：Grafana 本体（Go 后端 + 插件运行时 + 内存缓存 + dashboard SQLite/渲染缓冲区）在同时加载 Prometheus 与 Loki 两个数据源时，正常峰值就在 `200~350Mi` 之间，`256Mi` 上限严重低估了实际工作集。
- **永久修复（已固化进 [`monitoring/prom-stack-values.yaml`](../monitoring/prom-stack-values.yaml) 第 53–59 行）**：

```yaml
grafana:
  adminPassword: "<见本仓库 monitoring/prom-stack-values.yaml，生产务必用 Secret 注入>"
  resources:
    requests:
      cpu: 50m
      memory: 192Mi      # 由偏低值调高，保障调度预留更接近真实基线
    limits:
      cpu: 500m
      memory: 512Mi      # 由 256Mi 翻倍至 512Mi，彻底消除重启 ×4 的 OOMKilled！
```

- **修复验真命令**：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
helm upgrade kube-prom-stack prometheus-community/kube-prometheus-stack \
  -n monitoring -f ~/k8s-learn-gcp/monitoring/prom-stack-values.yaml --wait --timeout 8m
kubectl -n monitoring get pods -l app.kubernetes.io/name=grafana
kubectl -n monitoring top pods -l app.kubernetes.io/name=grafana
```

#### 4) 面试必考：三兄弟对比（`OOMKilled` vs `CPU Throttling` vs `Node Eviction`）

| 对比维度 | `OOMKilled`（Exit 137） | `CPU Throttling`（CPU 节流） | `Node Eviction`（节点驱逐） |
| --- | --- | --- | --- |
| **触发条件** | 单容器突破自身 `limits.memory` | 单容器突破自身 `limits.cpu` | **整台节点**内存/磁盘压力告急 |
| **内核/组件动作** | Linux OOM Killer 发 `SIGKILL` | CFS 调度器强制暂停时间片 | kubelet 驱逐 Pod 保全宿主机 |
| **Pod 会重启吗？** | 会（`restartCount++`） | **通常不会！** 表现为 P95/P99 延迟飙升 | 原 Pod 标为 `Evicted` 终止，Controller 另建新 Pod |
| **排查铁证** | `lastState.terminated.reason == OOMKilled` | PromQL `container_cpu_cfs_throttled_periods_total` | `kubectl describe pod` 见 `Status: Evicted` + 驱逐顺序 `BestEffort → Burstable → Guaranteed` |

![OOMKilled (137) vs CrashLoopBackOff 四步取证与止血 SOP](../docs/images/10n_oom_vs_crashloop_step_guide.png)

**看图导览与操作要点**：
- **第 1–2 步先看 `lastState` 再看日志**：退出码 `137` 常无 panic 遗言，退出码 `1/2` 才会在 `--previous` 日志里直接打印报错堆栈（如只读文件系统）。
- **第 3 步别把驱逐和限流混成 OOM**：整节点压力驱逐会标 `Status: Evicted`，CPU 节流通常不重启只会让 P99 变慢，只有单容器破 `limits.memory` 才是 `OOMKilled`。
- **第 4 步止血后再固化长效防复发**：先 `rollout undo` 或扩容止血，再把 `limits.memory`（如 Grafana `256Mi → 512Mi`）与 Go 的 `GOMEMLIMIT` 写入 GitOps 仓。

#### 5) 进阶：用 Go 服务自身触发受控 OOM & 急救命令

```bash
# 查看正在 CrashLoopBackOff 的 Deployment 上一次临死前日志与退出原因
kubectl -n kubeforge logs deploy/kubeforge-go --previous --tail=50
kubectl -n kubeforge get pods -l app=kubeforge-go \
  -o jsonpath='{range .items[*]}{.metadata.name}{" => "}{.status.containerStatuses[0].lastState.terminated.reason}{" (exit="}{.status.containerStatuses[0].lastState.terminated.exitCode}{")\n"}{end}'

# （可选体验）向 kubeforge-go 注入 80MB 内存分配（其 limit 为 64Mi，会立刻触发 OOM 重启！）
# 需先在终端 A 执行 port-forward: svc/kubeforge-go 18080:80
curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"alloc_mb":80}'

# 演练完毕清理 fault-oom-pod
kubectl -n kubeforge delete pod fault-oom-pod
```

> **Go 服务防 OOM 小技巧**：在 `Deployment` 环境变量中设置 **`GOMEMLIMIT`**（例如 `limits.memory: 64Mi` 时配 `GOMEMLIMIT=52MiB`），让 Go GC 在逼近容器硬上限前主动回收，显著降低被内核强杀的概率！

![Kuboard 故障 Pod 上一容器日志 Previous Logs 定位导览](../docs/images/10k_kuboard_fault_pod_logs_webui.png)

**看图导览与操作要点**：
- **必切「上一容器 (Previous)」实例**：容器刚重启时当前日志往往为空，勾选 Previous（等价 `--previous`）才能留住崩溃前最后输出。
- **对比无遗言与有报错两种信号**：若上一容器日志仍干干净净，立刻核对 `lastState.reason` 是否为 `OOMKilled / Exit 137`；若有 `read-only file system` 等报错则按堆栈定位。
- **多容器 Pod 记得指定容器名**：排查 `loki-0` 或带 sidecar 的工作负载时，CLI 必须带 `-c <container>`，或在控制台上方下拉框先选对目标容器。

---

### 演练 3：Service Selector 错配导致 `0/0` 空 `EndpointSlice`（链路黑洞）

#### 1) 大白话类比与原理
Service 就像公司总机号码（ClusterIP），**`EndpointSlice` 就是前台通讯录**，上面动态记录着哪些正常接单的员工（Ready Pod IP）能接电话。如果你把总机的搜索条件 `selector` 写错了（哪怕只多一个字母或少一个横杠），通讯录里就是 **0 个人（`<unset>`）**——外面流量打进来全掉进黑洞！

#### 2) 故障注入

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Service
metadata:
  name: fault-broken-svc
  namespace: kubeforge
spec:
  selector:
    app: wrong-selector-label                      # 故意写一个没有任何 Pod 拥有的标签！
  ports:
    - port: 80                                     # Service 对外暴露端口
      targetPort: 8080                             # 转发到后端容器端口
EOF
sleep 11
```

#### 3) 三步定位取证 + 实测输出逐列判读

```bash
# ① 看 Service 的 Selector、ClusterIP、Endpoints
kubectl -n kubeforge describe svc fault-broken-svc
# ② 看 K8s 1.21+ 推荐的 EndpointSlice（替代老 Endpoints，避免大集群更新风暴）
kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=fault-broken-svc
# ③ 对照集群里 Pod 真正挂着的标签
kubectl -n kubeforge get pods --show-labels
```

**本次云上真实输出**（摘自 [`evidence/10-fault-svc.txt`](../evidence/10-fault-svc.txt)）：

```text
Name:                     fault-broken-svc
Namespace:                kubeforge
Annotations:              cloud.google.com/neg: {"ingress":true}
Selector:                 app=wrong-selector-label
Type:                     ClusterIP
IP:                       10.30.14.124
Port:                     <unset>  80/TCP
TargetPort:               8080/TCP
Endpoints:                
Events:
  Type    Reason  Age   From                   Message
  ----    ------  ----  ----                   -------
  Normal  ADD     11s   sc-gateway-controller  kubeforge/fault-broken-svc

NAME                     ADDRESSTYPE   PORTS     ENDPOINTS   AGE
fault-broken-svc-p7qvs   IPv4          <unset>   <unset>     11s
```

![故障 3 取证：Service Selector 错配与空 EndpointSlice 黑洞](../docs/images/10f_fault_svc_endpoints_evidence_annotated.png)

**逐列判读**：
- `IP: 10.30.14.124`：Service 本身成功从 `gke-services`（`10.30.0.0/20`）分到了虚拟 IP，所以 `kubectl get svc` **看着一切正常，非常迷惑新手！**
- `Endpoints:` 空空如也，下面 `EndpointSlice` 的 `PORTS` 和 `ENDPOINTS` 双双显示 **`<unset>`**——这正是“电话转空房间”的铁证！
- 在 Prometheus 监控栈里，本仓库的 `KubeForgeServiceNoEndpoints` 告警规则（`kube_endpoint_address_available{namespace="kubeforge"} == 0` 持续 `30s`）会自动变为 `FIRING`，并通过 Alertmanager `inhibit_rules` **自动抑制下游 `KubeForgeHighErrorRate` 症状告警**，避免告警风暴！

#### 4) 修复、GUI 对照与清理

- **GUI 对照**：打开 Kuboard → `kubeforge` → `应用程序 → 服务` → 点 `fault-broken-svc` → 对比「选择器」与「关联容器组（0 个）」。
- **CLI 修复**：`kubectl -n kubeforge patch svc fault-broken-svc -p '{"spec":{"selector":{"app":"kubeforge-go"}}}'` → 立即复查 `get endpointslices` 应出现两个 `10.20.x.x` Pod IP！
- **清理**：`kubectl -n kubeforge delete svc fault-broken-svc`

![Service Endpoints none 标签错配图形化核对导览](../docs/images/10l_endpoints_empty_webui.png)

**看图导览与操作要点**：
- **别被正常的 ClusterIP 迷惑**：`fault-broken-svc` 虽已拿到 `10.30.14.124`，但后端 `Endpoints` 为 `<none>`（`EndpointSlice` 显示 `<unset>`）同样会把请求扔进黑洞。
- **逐字母核对 Selector 与 targetPort**：把 `wrong-selector-label` 与 `kubectl get pods --show-labels` 的真实标签（`app=kubeforge-go`）逐字对齐，并确认 `targetPort: 8080` 等于容器监听端口。
- **修复后验真出现 Pod IP**：执行 `patch` 后立即复查 `EndpointSlice` 是否挂回 2 个 `10.20.x.x` 健康 IP，并留意 `KubeForgeServiceNoEndpoints` 告警自动解除。

---

### 演练 4：受控 80% HTTP 5xx 故障飙升 → Grafana 指标曲线 + Loki `request_id` 日志闭环

#### 1) 大白话类比与原理
当用户骂“刚才页面突然报错了！”，光看“全天 5xx 错误率升了”不够——SRE 必须在 **1 分钟内把「大盘红峰（Metric）」和「那一条报错请求的现场小票（Log + `request_id`）」串起来**。本项目 `app-go/cmd/server/main.go` 专门内置了 `POST /debug/fault`（仅当 `ENABLE_DEBUG_FAULT="true"` 开启）和结构化 JSON 日志（带 `request_id`、`version`、`git_sha`、`latency_ms`），让你不用真写 Bug 也能演练完整链路！

#### 2) 端口转发与故障注入

**执行环境**：`[管理机 k8s-mgr 终端 A]`（保持打开，同时转发 Go API、Grafana、Loki）

```bash
kubectl -n kubeforge port-forward svc/kubeforge-go 18080:80 >/tmp/pf-v2.log 2>&1 &
kubectl -n monitoring port-forward svc/kube-prom-stack-grafana 13000:80 >/tmp/pf-graf.log 2>&1 &
kubectl -n logging port-forward svc/loki 13100:3100 >/tmp/pf-loki.log 2>&1 &
```

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 1. 注入 80% HTTP 500 故障（源码用 time.Now().UnixNano()%100 < ep 决定是否返回 500）
curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":80}'
echo ""

# 2. 连续发请求制造报错样本（这里用 5 次演示；要让 Grafana 曲线拉得更饱满可发 30~60 次）
for i in $(seq 1 5); do
  curl -s -o /dev/null -w "code=%{http_code}\n" http://127.0.0.1:18080/api/items
done

# 3. 演练完成立刻复位 error_pct=0！（千万别忘复位！）
curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":0}'
echo ""
```

**本次云上真实输出**（摘自 [`evidence/16-v2-fault-log.txt`](../evidence/16-v2-fault-log.txt)）：

```text
{"alloc_chunks":0,"delay_ms":0,"error_pct":80,"ready":true}
# 说明：alloc_chunks 表示当前 /debug/fault 累积的内存块数（单次 alloc_mb 限 0..256 MiB，传 reset_alloc:true 清零）。

code=200
code=200
code=500
code=500
code=500
{"alloc_chunks":0,"delay_ms":0,"error_pct":0,"ready":true}
```

#### 3) 真实红框截图手把手导航（Grafana 5xx 尖峰与秒级自愈）

**执行环境**：`[网页控制台点击路径]` → Chrome 打开 `http://127.0.0.1:13000` → `Dashboards → KubeForge SRE RED & Logs Dashboard` → 点开 **`HTTP 5xx Error Ratio (%)`** 面板大图。

![Grafana HTTP 5xx Error Ratio 故障注入飙升至约 38% 与复位归零红框标注图](../docs/images/10c_fault_grafana_5xx_spike_annotated.png)

逐号看懂这幅教科书级的指标曲线：
1. **红框 ①（注入 `error_pct=80` 后 5xx 飙升至 ~38%！）**：大约 `17:33–17:35` 窗口内，绿色/红色阴影尖峰直冲 **`~38%`**！
   - **初学者常问的好问题**：为什么注入了 `error_pct=80`，曲线峰值却只有 **`~38%`** 而不是 `80%`？
   - **大白话答案**：因为该面板 PromQL 使用了 **`[2m]` 滚动速率窗口**（`100 * sum(rate(kubeforge_http_requests_total{status=~"5.."}[2m])) / clamp_min(sum(rate(...[2m])), 0.001)`），把同一 2 分钟窗口里的 `200` 正常请求（首页 `/`、`/debug/fault` 控制请求、复位前后的健康 `/api/items` 请求）都算进了分母！**真实线上的错误率面板同样如此——看到 38% 就说明瞬时故障比例可能远高于 38%，必须立刻下钻日志！**
2. **红框 ②（复位 `error_pct=0` 后瞬时归零恢复）**：在 `17:35` 执行复位指令后，滑过 `2m` 窗口曲线瞬间砸回 **`0%`**，并在 `17:35–17:43` 持续平贴基线！

#### 4) 用 `request_id` 下钻 Pod JSON 日志与 Loki API 验真

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 方式 A：直接看 Pod stdout JSON 日志
kubectl -n kubeforge logs -l app=kubeforge-go --tail=10

# 方式 B：查 Loki HTTP API 验证 Alloy 已把日志低基数入库（实测输出见 evidence/18-loki-query.txt）
sleep 8
curl -fsS -G "http://127.0.0.1:13100/loki/api/v1/query_range" \
  --data-urlencode 'query={namespace="kubeforge",level="error"}' \
  --data-urlencode 'limit=5' | jq '.status, (.data.result | length)'
```

**本次云上真实 JSON 日志**（摘自 [`evidence/17-v2-json-logs.txt`](../evidence/17-v2-json-logs.txt)）：

```json
{"git_sha":"gitops200","latency_ms":0,"level":"info","method":"GET","path":"/api/items","request_id":"d09a9715422549b7","status":200,"timestamp":"2026-12-22T15:10:14.339538766Z","version":"v2.0.0"}
{"git_sha":"gitops200","latency_ms":0,"level":"info","method":"POST","path":"/debug/fault","request_id":"3e2a2a3f6107cb8e","status":200,"timestamp":"2026-12-22T15:10:14.41308958Z","version":"v2.0.0"}
{"git_sha":"gitops200","latency_ms":0,"level":"error","method":"GET","path":"/api/items","request_id":"714b6249704fcc46","status":500,"timestamp":"2026-12-22T15:10:14.509536999Z","version":"v2.0.0"}
{"git_sha":"gitops200","latency_ms":0,"level":"error","method":"GET","path":"/api/items","request_id":"3241877dceb2022b","status":500,"timestamp":"2026-12-22T15:10:14.539409325Z","version":"v2.0.0"}
{"git_sha":"gitops200","latency_ms":0,"level":"info","method":"POST","path":"/debug/fault","request_id":"d9ac28673f5cfe78","status":200,"timestamp":"2026-12-22T15:10:14.597847627Z","version":"v2.0.0"}
```

![故障 4 取证：结构化 JSON 日志串联 5xx 注入、request_id 与复位](../docs/images/10g_fault_json_log_trace_annotated.png)

而 Loki 查询 [`evidence/18-loki-query.txt`](../evidence/18-loki-query.txt) 实测返回：`"success"`、`2`（两条日志流匹配）。
在 Grafana `Explore → Loki` 输入下方 LogQL 即可像查数据库一样秒级定位单条请求：

```logql
{namespace="kubeforge"} | json | request_id="714b6249704fcc46"
```

- **清理/复位提醒**：确保再次 `curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":0,"delay_ms":0,"ready":true}'` 确认全绿！

![【集群实拍标注】Grafana kubeforge 命名空间 CPU 与内存实时监控（CPU 4.49% / 内存 22.5%）](../docs/images/10j_real_grafana_5xx_loki_split.png)

- **实拍核验（`Dashboards → Kubernetes / Compute Resources / Namespace (Pods)`，`namespace: kubeforge`）**：顶部四张核心水位卡显示 `CPU Utilisation (from requests): 4.49%`（limits 占比 `0.809%`）、`Memory Utilisation (from requests): 22.5%`（limits 占比 `10.4%`）。
- **同屏识别故障靶机与业务组件**：下方图表与 Quota 表同框捕获 **`fault-bad-image-84887767fc-qd6dt`**（CPU 实耗为 **`0`**）、**`kubeforge-go-canary-84b98bdbbb-gz4lh`**、**`kubeforge-redis-0`**（占 request `14.8%`）以及 **`kubeforge-shc-operator`**，可一键排查谁在空转、谁在吃资源。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，拆解如何把 RED 5xx `[2m]` 尖峰时间窗同步带入 Loki Explore 锁定单条 `request_id`。

![字段与结构拆解图 — Grafana RED 5xx 尖峰联动 Loki 错误日志定位故障](../docs/images/10j_grafana_spike_correlate_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **理解 `[2m]` 滚动窗口的摊平效应**：注入 `error_pct=80` 后曲线峰值为 `~38%`，因为同窗口混入了正常 `/` 与 `/debug/fault` 控制请求，线上看到 38% 时瞬时报错可能更高。
- **先框时间窗再切 Explore 查日志**：在 Grafana RED 面板记住 `17:33–17:35` 红峰时段，切到 Loki Explore 保持同一时间范围做指标到日志下钻。
- **低基数过滤 + `| json` 精确锁定**：先用 `{namespace="kubeforge",level="error"}` 收窄流，再用 `| json | request_id="714b6249704fcc46"` 秒级串起单条 500 现场并及时复位 `error_pct=0`。

---

### 演练 5：Readiness `/readyz` 下游 Redis 断连演练（优雅摘流而不重启！）

#### 1) 大白话类比与原理
如果厨房没米了（Redis 宕机），**正确做法是在门口挂“暂停接单”牌子（`readinessProbe` 返 `503`），等送米车来了立刻摘牌继续营业**——而不是把所有厨师开除再重新招一批（把 Redis `Ping()` 写错进 `livenessProbe` 导致全集群 Pod 雪崩重启风暴）！

看看本项目 [`app-go/cmd/server/main.go`](../app-go/cmd/server/main.go) 第 216–238 行的教科书写法：
- **`/healthz`（存活探针 `livenessProbe`）**：永远只检查 Go 进程本身能否响应 HTTP，**绝对不耦合 Redis**，返回 `200 ok`。
- **`/readyz`（就绪探针 `readinessProbe`）**：当 `REDIS_REQUIRED="true"` 时调用 `s.redis.Ping()`，连不上立即返回 **`503 Service Unavailable`**，同时指标 `kubeforge_dependency_calls_total{target="redis",outcome="error"}` +1！
- **配合 GKE Gateway `HealthCheckPolicy`**（[`deploy/gateway/03-healthcheck-policy.yaml`](../deploy/gateway/03-healthcheck-policy.yaml)）：云端 L7 负载均衡的 NEG 探测器也直连 **`/readyz:8080`**，所以 Redis 断了不仅 K8s `EndpointSlice` 会摘流，**公网 LB 也会同步摘流！**

![livenessProbe 误绑下游 Redis 级联雪崩 vs readinessProbe 优雅摘流对比](../docs/images/10q_probe_deadlock_anatomy_flow.png)

**看图导览与操作要点**：
- **红线反例：切勿在 `/healthz` 检测 Redis**：若 `livenessProbe` 误调 `redis.Ping()`，缓存一抖就会触发 kubelet 强杀全部业务 Pod，造成级联重启雪崩。
- **正确示范：`/healthz` 与 `/readyz` 职责解耦**：`/healthz` 只测进程存活保住 `RESTARTS=0`，`/readyz` 在 Redis 断连时返回 `503` 让 Pod 保持 `0/1 Running` 优雅摘流。
- **双端摘流与单 Pod 直连调试**：`EndpointSlice` 和 GKE `HealthCheckPolicy` 会同步摘除 `0/1` 实例；演练时若要绕过 Service 调该 Pod，直接用 `port-forward pod/<name> 18080:8080`。

#### 2) 故障注入与观察

**执行环境**：`[管理机 k8s-mgr 终端 B]`（前提：已部署含 Redis 的三层微服务且 `REDIS_REQUIRED="true"`）

```bash
# 1. 把 Redis StatefulSet 缩容到 0，模拟缓存层突发宕机！
kubectl -n kubeforge scale statefulset kubeforge-redis --replicas=0

# 2. 等待 15 秒（覆盖 readinessProbe periodSeconds: 5 × failureThreshold: 3）
sleep 15

# 3. 检查 kubeforge-go 状态、EndpointSlice 与事件
kubectl -n kubeforge get pods -l app=kubeforge-go
kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=kubeforge-go
kubectl -n kubeforge describe pod -l app=kubeforge-go | grep -A 5 "Readiness probe failed"
```

**预期健康行为判读（面试最爱追问！）**：
- `READY` 变成 **`0/1`**（停止接新流量，Kuboard 里卡片变橙色 `Not Ready`）；
- `STATUS` **依然是 `Running`**，`RESTARTS` **依然是 `0`**（零重启风暴！）；
- `EndpointSlice` 里的两个 Pod IP 变为 `ready=false` / 自动摘除；
- **对比**：若是不含 Redis 的 `kubeforge-frontend`，静态页仍能打开，只有 `/api/` 会返回 `502/503`。

#### 3) 一键恢复与验收

```bash
# 恢复 Redis StatefulSet 为 1 副本
kubectl -n kubeforge scale statefulset kubeforge-redis --replicas=1
kubectl -n kubeforge rollout status statefulset/kubeforge-redis --timeout=90s

# 10 秒内检查 kubeforge-go 自动恢复 1/1 Running 且挂回 EndpointSlice！
sleep 10
kubectl -n kubeforge get pods -l app=kubeforge-go
kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=kubeforge-go
```

> **替代无损测试法**：如果不想缩 Redis，也可以只调 `curl -X POST http://127.0.0.1:18080/debug/fault -d '{"ready":false}'` 让单个 Go Pod 手动摘流，验完再传 `'{"ready":true}'` 立即恢复！

---

### 演练 6：Loki `3.6.x` 报错 `mkdir /var/loki: read-only file system`（PVC 修复实录）

#### 1) 大白话类比与原理
这就像你给图书管理员配了一间“水泥封死地板不准摆书架”的办公室（只读根文件系统 `readOnlyRootFilesystem: true`），结果管理员一上班想在 `/var/loki` 建个文件柜直接报错罢工！**解法不是拆掉安全墙，而是单独挂载一块正规的“外接文件柜”（GKE 动态供给 `standard-rwo` 持久化云盘 PVC）！**

#### 2) 真实故障现象与根因
首次在 GKE 上设置 `persistence.enabled: false` 安装 `grafana/loki` Chart `7.7.0`（Loki `3.6.20`）时，`loki-0` 反复 `CrashLoopBackOff`，查 `kubectl -n logging logs pod/loki-0 -c loki` 报错：

```text
level=error caller=log.go:223 msg="error running loki"
  err="mkdir /var/loki: read-only file system\nerror initialising module: ruler-storage"
```

#### 3) 修复配置逐行拆解（[`logging/loki-values.yaml`](../logging/loki-values.yaml)）

```yaml
deploymentMode: SingleBinary      # 实验省钱模式：单进程合一（避免分布式 10+ Pod 撑爆 Spot 内存）
loki:
  auth_enabled: false
  storage:
    type: filesystem
singleBinary:
  replicas: 1
  resources:
    requests: { cpu: 50m, memory: 128Mi }
    limits:   { cpu: 300m, memory: 384Mi }
  persistence:
    enabled: true                 # 【关键修复！】启用 StatefulSet volumeClaimTemplates 动态挂载 PVC
    size: 5Gi                     # GKE 默认走 standard-rwo StorageClass（WaitForFirstConsumer）
```

> **连环踩坑提示（`lokiCanary`）**：修 PVC 时千万不要顺手加 `lokiCanary.enabled: false`——会直接触发 Helm Chart 校验报错 `Helm test requires the Loki Canary to be enabled`！**保持 `lokiCanary` 开启即可**（实测见下方 `loki-canary` 两个 DaemonSet Pod 仅占很少资源）。

#### 4) 修复命令与实测标准输出判读

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
helm upgrade --install loki grafana/loki -n logging --create-namespace \
  -f ~/k8s-learn-gcp/logging/loki-values.yaml --wait --timeout 6m
kubectl -n logging get pods,pvc
```

**本次云上真实输出**（摘自 [`evidence/12-logging.txt`](../evidence/12-logging.txt)）：

```text
NAME                    READY   STATUS    RESTARTS   AGE
pod/alloy-f7cfk         2/2     Running   0          52s
pod/alloy-q5klg         2/2     Running   0          53s
pod/loki-0              2/2     Running   0          113s
pod/loki-canary-5fsjm   1/1     Running   0          113s
pod/loki-canary-9qwq4   1/1     Running   0          113s

NAME                                   STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS   AGE
persistentvolumeclaim/storage-loki-0   Bound    pvc-7db1782b-ddff-4708-9efc-d9a00949c935   5Gi        RWO            standard-rwo   113s
```

**销毁必记**：`storage-loki-0` 是真实 GCP `pd-standard` 云盘！第 11 册下课销毁时必须**先删 `statefulset loki` 再删 `pvc --all`**，否则云盘变成孤儿持续扣费！

---

### 演练 7：K8s 1.36 安装 Argo CD 报错 `annotations: Too long (262144 bytes)`（SSA 修复实录）

#### 1) 大白话类比与原理
你用传统 `kubectl apply -f` 部署资源时，K8s 客户端（Client-Side Apply）会傻乎乎地把**整份原始 YAML** 塞进对象注解 `kubectl.kubernetes.io/last-applied-configuration` 里存起来方便下次对比。但 **Argo CD 的 CRD（如 `applicationsets.argoproj.io`）超级庞大**，超过 etcd/API Server 注解长度硬上限 **`262144` 字节（256 KiB）**，直接被拒绝！
- **解法**：改用 **Server-Side Apply（`--server-side --force-conflicts`）**，不再塞超大注解，而是由 API Server 在 `metadata.managedFields` 里按字段归属精准做合并！

#### 2) 真实报错与一键修复

**复现症状**（执行普通 `kubectl apply -n argocd -f .../install.yaml` 时）：

```text
The CustomResourceDefinition "applicationsets.argoproj.io" is invalid:
  metadata.annotations: Too long: may not be more than 262144 bytes
```

**标准修复命令**（已固化在 [`scripts/finish_v2_verify.sh`](../scripts/finish_v2_verify.sh) 第 12–16 行）：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --server-side --force-conflicts -n argocd \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
kubectl -n argocd get pods
```

**参数逐项拆解**：
- `--server-side`：启用服务端应用，彻底绕开 262KB `last-applied-configuration` 限制。
- `--force-conflicts`：当之前残缺的 `kubectl apply` 已经给字段打上了 `kubectl-client-side-apply` 归属权时，强制由服务端接管，防止 `Apply failed with conflict` 报错。

**本次云上真实输出**（摘自 [`evidence/13-argocd.txt`](../evidence/13-argocd.txt)）：

```text
NAME                                                READY   STATUS    RESTARTS      AGE
argocd-application-controller-0                     1/1     Running   0             56s
argocd-applicationset-controller-7bf64f955d-pcjzt   1/1     Running   0             58s
argocd-dex-server-67b6f7c565-qvlpw                  1/1     Running   1 (32s ago)   58s
argocd-notifications-controller-64fd94f776-9dkmv    1/1     Running   0             58s
argocd-redis-5d7468676c-s2lq4                       1/1     Running   0             58s
argocd-repo-server-79866699d6-6z7z4                 1/1     Running   0             57s
argocd-server-6767bc4c84-29frk                      1/1     Running   0             57s
```

> **Argo CD 漂移演练补充**：安装完成后如果手工 `kubectl -n kubeforge scale deploy kubeforge-go --replicas=4`，开了 `selfHeal: true` 的 Argo CD 会在几秒内把副本打回 Git 的 `2`。大促应急止血必须先 `argocd app set kubeforge-go --self-heal=false`，并同步补 PR！

---

### 演练 8（加餐彩蛋）：Kuboard v3 部署与 GKE 导入三大真实连环坑！

> 完整图文详见 [第 12 册：Kuboard 可视化面板部署、GKE 接入与图形化运维实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)。在日常排障前把面板先救活，这 3 个真实踩坑 **90% 的初学者都会原地卡死**：

| 坑号 | 真实报错现象 | 真正根因 | 本仓库一招解法 |
| --- | --- | --- | --- |
| **坑 ①** | Chrome 打开 `http://127.0.0.1:10080` 报错 **`net::ERR_UNSAFE_PORT`** | Chrome / Edge 内核把 TCP `10080` 列入高危禁用端口黑名单（历史 Amanda 协议 + NAT Slipstreaming 防护） | **改用安全端口 `10088`**：[`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh) 绑定 `-p 127.0.0.1:10088:80/tcp`，SSH 隧道同步用 `-L 10088:127.0.0.1:10088` |
| **坑 ②** | 填入 GKE 地址 `https://34.x.x.x` 红字报错 **`必须包含端口号`** | GKE 默认 `~/.kube/config` 省略 HTTPS 默认端口 `443`，而 Kuboard v3 前端校验正则强制要求显式端口 | **手动补全 `:443`**（形如 `https://34.x.x.x:443`）；`scripts/gen_kuboard_kubeconfig.sh` 已内置正则自动补齐 |
| **坑 ③** | 在 `KubeConfig` 选项卡粘贴不含 `exec` 的静态 Token 配置报 **`【创建 X509KeyPair 失败】 tls: failed to find any PEM data in certificate input`** | Kuboard v3 的 `KubeConfig` 选项卡硬编码要求双向 TLS 客户端证书（`client-certificate-data` / `client-key-data`），**不支持 `token:` 字段**！ | **改点第一个 `Token` 选项卡**，粘贴 `:443` 地址 + `kuboard`/`kuboard-admin-token` 解码后的 JWT！ |

**一键验证 Kuboard 健康与静态 Token 生成**：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 1. 启动或检查 Kuboard（绑定 127.0.0.1:10088，零公网暴露）
bash ~/k8s-learn-gcp/scripts/start_kuboard.sh
curl -s -o /dev/null -w "kuboard_http=%{http_code}\n" http://127.0.0.1:10088/   # 应返回 303

# 2. 签发 kuboard-admin 与只读 kuboard-viewer Token 并自动补 :443
bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh
grep 'server:' /tmp/kuboard-gke.kubeconfig                                      # 确认末尾带 :443！
# 读取 admin Token 到本机终端剪贴板（严禁贴进 Git 或未打码截图！）
kubectl -n kuboard get secret kuboard-admin-token -o jsonpath='{.data.token}' | base64 -d; echo ""
```

![8 大混沌故障现象与铁证速查矩阵](../docs/images/10m_8faults_injection_matrix.png)

**看图导览与操作要点**：
- **按四类故障域横纵对照**：将 403 拉取 / 137 OOM、探针死锁 / Selector 错配、DNS / NetPol 拦截、PVC 只读 / 配额 Pending 集中在一张速查卡上，覆盖 `G5` 与 `G7` 核心场景。
- **优先抓底层铁证而非猜症状**：同为连接失败，DNS 看 `no such host` 与 `53` 端口，NetPol 看 `i/o timeout` 与标签规则，空端点看 `EndpointSlice <unset>`。
- **统一收口到三步止血铁律**：任何演练或真实事故都遵循「保现场留铁证 → 先止血恢复 → 改 Git/配置根治」的顺序，避免重复踩坑。

---

## 四、一键只读集群健康巡检脚本（[`scripts/ops-doctor.sh`](../scripts/ops-doctor.sh)）

> **可直接运行**：仓库已预置 [`scripts/ops-doctor.sh`](../scripts/ops-doctor.sh)，直接执行 `bash ~/k8s-learn-gcp/scripts/ops-doctor.sh kubeforge` 即可（下方保留完整脚本原型便于精读或后续用 Go `client-go` 重构）。

每次故障演练完，用下面这段零依赖只读脚本 3 秒检查是否留有“暗病”：

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
cat <<'EOF' > ~/k8s-learn-gcp/scripts/ops-doctor.sh
#!/usr/bin/env bash
set -euo pipefail
NS="${1:-kubeforge}"
RC=0

echo "=== [1] 非 Running/Succeeded Pod 检查 (${NS}) ==="
BAD_PODS=$(kubectl -n "$NS" get pods --field-selector=status.phase!=Running,status.phase!=Succeeded --no-headers 2>/dev/null || true)
if [ -n "$BAD_PODS" ]; then echo "$BAD_PODS"; RC=1; else echo "OK: 全部 Pod 正常"; fi

echo "=== [2] 容器重启次数 > 0 检查 ==="
RESTARTS=$(kubectl -n "$NS" get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}={.restartCount}{" "}{end}{"\n"}{end}' | grep -E '=[1-9]' || true)
if [ -n "$RESTARTS" ]; then echo "$RESTARTS"; RC=1; else echo "OK: 无容器异常重启"; fi

echo "=== [3] 缺少 memory limits 的 Deployment 检查 ==="
NO_LIM=$(kubectl -n "$NS" get deploy -o json | jq -r '.items[] | .metadata.name as $d | .spec.template.spec.containers[] | select(.resources.limits.memory == null) | "\($d)/\(.name)"' || true)
if [ -n "$NO_LIM" ]; then echo "$NO_LIM"; RC=1; else echo "OK: 所有 Deployment 均已配置 limits.memory"; fi

echo "=== [4] 空 EndpointSlice Service 检查 ==="
EMPTY_EP=$(kubectl -n "$NS" get endpointslices -o json | jq -r '.items[] | select((.endpoints // []) | length == 0) | .metadata.labels["kubernetes.io/service-name"] // .metadata.name' || true)
if [ -n "$EMPTY_EP" ]; then echo "$EMPTY_EP"; RC=1; else echo "OK: 无空端点 Service"; fi

echo "=== 巡检结论 exit_code=${RC} ==="
exit "$RC"
EOF
chmod +x ~/k8s-learn-gcp/scripts/ops-doctor.sh
bash ~/k8s-learn-gcp/scripts/ops-doctor.sh kubeforge
```

- **返回值判读**：`exit_code=0` 代表 4 项全绿；任意一项告警则返回 `exit_code=1`，可直接挂进 CI/CD 发布后门禁或 cron 巡检！

---

## 五、无指责 SRE 复盘（Blameless Postmortem）填空模板

> **为什么强调“无指责”？** 如果复盘结论只写“张三手滑打错了标签”，明天李四还会犯同样的错！好的复盘一定把根因追到 **CI 校验、权限边界、监控盲区、默认值坑** 上。每次完成演练后，复制下面模板保存到 `docs/postmortems/0X-xxx.md`（参考已写好的范本 [`01-three-core-faults.md`](../docs/postmortems/01-three-core-faults.md)）：

```markdown
# Postmortem-0XX：[一句话故障标题，如 Grafana 256Mi OOMKilled 重启 ×4]

- **类型声明**：[ ] 受控混沌演练  /  [ ] 真实实验踩坑  /  [ ] 生产事故
- **发生日期**：YYYY-MM-DD（UTC / 北京时间）
- **影响分级**：P0 / P1 / P2 / P3（演练可填 Lab）
- **负责人 / 复盘人**：`<你的名字>`
- **涉及环境**：`k8s-learn-shy` / `k8s-learn-gke` / Namespace: `<ns>`

## 1. 摘要（3 句话说清：发生了什么、持续多久、怎么好的）
> 例：受控注入 `error_pct=80` 导致 `/api/items` 5xx 错误率峰值达 ~38%，持续约 2 分钟，复位 `error_pct=0` 后瞬时恢复。

## 2. 影响范围与用户可见现象
- 受影响服务 / 接口：`<例如 GET /api/items>`
- 持续时长：`<MM 分 SS 秒>`
- 错误率 / 延迟 / 重启次数：`<填写实测数值>`
- 是否触发用户投诉或下游级联故障：`<是 / 否，说明>`

## 3. 检测方式与响应速度
- 最先发现的途径：[ ] Prometheus 告警  [ ] Grafana 曲线  [ ] Loki 日志  [ ] Kuboard 红框  [ ] 人工发现
- 触发的告警名称：`<例如 KubeForgeServiceNoEndpoints>`
- **MTTD**（故障发生到发现耗时）：`<X 分钟>`
- **MTTR**（发现到恢复服务耗时）：`<X 分钟>`

## 4. 精确时间线（UTC 或北京时间统一标注）
| 时间 | 动作 / 事件 | 执行人 / 组件 |
| --- | --- | --- |
| HH:MM:SS | 故障注入或触发变更 | ... |
| HH:MM:SS | 告警进入 Pending / Firing | Prometheus / Alertmanager |
| HH:MM:SS | 人工介入定位根因 | SRE |
| HH:MM:SS | 执行止血动作（摘流 / 回滚 / 扩容） | ... |
| HH:MM:SS | 指标与日志恢复基线 | Grafana / Loki |

## 5. 关键证据链（严禁只靠口头描述！）
- 指标截图 / PromQL 查询结果：`<粘贴图片路径或文本>`
- `kubectl describe` / Events 摘录：`<粘贴关键行>`
- Loki / Pod JSON 日志样本（脱敏）：`<粘贴含 request_id 的单行>`
- 配置 / 代码 `diff`：`<粘贴修复前后对比>`

## 6. 根本原因分析（5-Why 追到底！）
1. **Why 1**（直接症状）：为什么服务不可用 / 重启了？→ `<...>`
2. **Why 2**：为什么会出现上述错误码？→ `<...>`
3. **Why 3**：为什么这个错误配置/容量不足能进入集群？→ `<...>`
4. **Why 4**：为什么没有提前被告警/测试拦住？→ `<...>`
5. **Why 5**（流程/制度根因）：`<例如 Helm Chart 缺少资源压测门禁 / 缺少 CI 镜像存在性校验>`

## 7. 临时止血 vs 永久修复
- **临时止血（恢复业务优先）**：`<例如 rollout undo / 摘除故障副本 / error_pct=0>`
- **永久修复（根治复发）**：`<例如 将 Grafana limits.memory 由 256Mi 调整至 512Mi 并提交 Git>`

## 8. 什么做得好 / 什么有运气成分？
- 做得好的：`<例如 /healthz 与 /readyz 分离避免了重启风暴>`
- 值得警惕的：`<例如 当时只依赖人肉看大盘，Alertmanager Webhook 未接真飞书/钉钉>`

## 9. 可验证的预防行动项（Action Items）
| 编号 | 改进行动 | 负责人 | 截止日期 | 验收标准（怎么证明真做了？） |
| --- | --- | --- | --- | --- |
| AI-1 | `<如在 CI 加 trivy + helm lint + kubeconform>` | `<name>` | `YYYY-MM-DD` | `<PR 流水线截图>` |
| AI-2 | `<如为该类故障补一条 PrometheusRule>` | `<name>` | `YYYY-MM-DD` | `<rules API state=ok>` |
```

![【GitHub 实拍标注】仓库真实三类核心故障复盘报告（docs/postmortems/01-three-core-faults.md）](../docs/images/10o_real_github_postmortem.png)

- **实拍核验**：GitHub 仓库 `main` 分支在线呈现 `docs/postmortems/01-three-core-faults.md`，直观示范 **故障 001（`ImagePullBackOff`）** 的复盘写法——先写清影响与现象，再原样引用 `evidence/08-fault-imagepull.txt` 的 `rpc error: code = NotFound` 铁证，并补充 `403 Forbidden` 鉴权失败的真实踩坑对比。
- **点击复核重点**：浏览 `docs/postmortems/` 与 `evidence/` 目录时，确认每条根因结论都有可复核的脱敏原始输出佐证，杜绝只凭口头回忆复盘。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，把这套实战复盘抽象为可套用于任何故障的 9 段式无指责复盘模板。

![字段与结构拆解图 — SRE 无指责复盘报告 Blameless Postmortem 9 段式填写](../docs/images/10o_postmortem_9sections_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- **按 1–9 段完整留痕**：从摘要、影响范围、量化 `MTTD / MTTR` 到精确时间线和脱敏证据链，最后通过 5-Why 落到制度与门禁改进。
- **直接复用真实案例练手**：参考图中 Grafana `256Mi → 512Mi` OOM 重启 4 次的填法，明确区分「临时止血动作」与「永久改 Git 根治」。
- **行动项必须绑定客观验收标准**：每条 Action Item 都写清负责人、截止日及可查验的证据（如 PR 链接、`rules API state=ok`），绝不写空泛口号。

---

## 本章高频面试真题与深挖追问

### Q1. 线上突然报警某微服务发布后一直 `ImagePullBackOff`，给你 10 秒怎么定位根因？
**标准答法**：绝不盲目重启 Pod，直接执行 `kubectl -n <ns> describe pod <pod>` 看 `Events` 里的底层错误码（而非仅看 `ImagePullBackOff`）：① `rpc error: code = NotFound` = 镜像 Tag 拼错或仓库不存在；② `403 Forbidden / failed to fetch oauth token` = 节点 SA 缺 `roles/artifactregistry.reader` 或私仓缺 `imagePullSecret`；③ `i/o timeout` = VPC 缺 Private Google Access / 防火墙阻断 / NAT 异常。同时注意 `RESTARTS` 一直是 `0` 因为容器压根没跑起来。

> **面试官连环追问**：如何防止这种错 Tag 故障导致正在服务的老版本被全部顶掉？
> 回答要点：在 `Deployment.spec.strategy.rollingUpdate` 中配置 `maxUnavailable: 0`（并设 `maxSurge: 1`）以及合理 `readinessProbe`。新 Pod 卡在 `ImagePullBackOff` 时老 Pod 全量保留服务，线上零中断。

### Q2. 某个线上 Deployment 反复 `CrashLoopBackOff`，日志里却找不到任何报错或 panic，怎么办？
**标准答法**：这是 **`OOMKilled`（Exit Code `137`）** 的最典型特征！进程踩超 `limits.memory` 后被 Linux 内核直接发送 `SIGKILL`（信号 9，`128+9=137`）拉闸，根本来不及往 stdout 吐遗言。必须查 `kubectl get pod <pod> -o jsonpath='{.status.containerStatuses[0].lastState}'` 看 `reason: OOMKilled`，同时补看 `kubectl logs <pod> --previous` 核验上一次崩溃前最后一行日志（本仓库 Grafana `256Mi → 512Mi` 事故即此场景）。

> **面试官连环追问**：对于 Go 微服务，除了单纯把 `limits.memory` 调大，还有什么更优雅的防 OOM 手段？
> 回答要点：在环境变量中设置 **`GOMEMLIMIT`**（例如 `limits.memory: 64Mi` 时配 `GOMEMLIMIT=52MiB`），让 Go GC 在逼近容器 cgroup 硬上限前提前积极回收，配合 Prometheus 监控 `working_set_bytes / limits.memory > 85%` 提前预警。

### Q3. 为什么线上报警“502 Bad Gateway”，但 `kubectl get pods` 显示全绿 `1/1 Running`、`get svc` 也有 ClusterIP？
**标准答法**：这是经典的 **空 `EndpointSlice` 黑洞故障**（如演练 3 `fault-broken-svc`）。`Service` 拿到 ClusterIP 只代表对象创建成功，不代表后端有活人接单。立刻执行 `kubectl -n <ns> get endpointslices -l kubernetes.io/service-name=<svc>`，若显示 `<unset>`，逐项比对 `Service.spec.selector` vs Pod `--show-labels` 拼写，以及 `targetPort` 是否等于容器监听端口。

> **面试官连环追问**：如果 `EndpointSlice` 里确实有健康 Pod IP 但外网依然 502，接下来怎么查第 3 层？
> 回答要点：① 检查 `NetworkPolicy` 是否误拦入向/DNS 端口；② 检查 GKE `HealthCheckPolicy` 的端口（应写容器 `8080` 而非 Service `80`）与 GCP 防火墙是否放通健康检查网段 `130.211.0.0/22` 和 `35.191.0.0/16`；③ 下钻 Grafana 5xx/P95 面板与 Loki `request_id` 日志锁定应用层报错。

### Q4. 模拟 Redis 宕机把 `kubeforge-redis` 缩容到 `0` 后，为什么 `kubeforge-go` 变成 `0/1 Running` 但 `RESTARTS` 一直是 `0`？
**标准答法**：这是我们刻意验证的**三探针隔离设计**。`/healthz`（`livenessProbe`）只测 Go 进程存活不碰 Redis，所以 kubelet 绝不重启 Pod 防止雪崩风暴；`/readyz`（`readinessProbe`）在 `REDIS_REQUIRED=true` 时主动 `redis.Ping()`，断连返 `503` 让 K8s `EndpointSlice` 和 GCP `HealthCheckPolicy` 同步将其摘流保护用户，等 Redis 恢复后秒级自动挂回接流。

> **面试官连环追问**：既然摘流后通过 `Service` 已经连不上那个 `0/1` 的 Pod，演练时怎么调用它的 `/debug/fault` 把 `ready` 改回 `true`？
> 回答要点：绕过 `Service` 直接针对单 Pod 转发：`kubectl -n kubeforge port-forward pod/<UNREADY_POD> 18080:8080` 后再 POST `{"ready":true}`——这恰恰从侧面印证了 `Service` 摘流机制完全生效！

### Q5. 演练 4 里我们往 `/debug/fault` 注入了 `error_pct=80`，为什么 Grafana 面板峰值只显示 `~38%` 而不是 `80%`？
**标准答法**：因为面板 PromQL 使用了 **`[2m]` 滚动速率窗口**计算错误占比：`sum(rate(...{status=~"5.."}[2m])) / clamp_min(sum(rate(...[2m])), 0.001)`。同一 2 分钟窗口里混入了首页 `/`、`/debug/fault` 控制请求以及复位前后的正常 `200` `/api/items` 请求，拉低了平均值。**实战启示**：看到监控 2m 均值 38% 时，瞬时真实错误率可能高达 80%！

> **面试官连环追问**：大盘看到红峰后，怎么在 30 秒内抓到那一条报错请求的完整上下文？
> 回答要点：切到 Grafana `Explore → Loki`，先用低基数标签 `{namespace="kubeforge", level="error"}` 过滤错误流，再用 **`| json`** 解包取出 `request_id`，反过来搜 `{namespace="kubeforge"} | json | request_id="<id>"` 就能串起前后端同一次请求！

### Q6. 收到报警后，为什么强调“绝不能一上来就 `kubectl delete pod` 强行重启”？
**标准答法**：盲目重启会**立刻毁灭第一现场**（容器崩溃前的 `--previous` 日志、内存快照、网络连接现场、临时文件与 `Events` 上下文），让问题从“可定位故障”变成“无法复现的幽灵 Bug”。SRE 铁律是**先止血保护业务（摘流 / 切回稳定权重 / 扩容），同时保留至少 1 个现场 Pod 取证复盘**。

> **面试官连环追问**：如何写出一份高质量的“无指责复盘报告（Blameless Postmortem）”？
> 回答要点：核心不是追责“谁手滑输错了命令”，而是用 **5-Why 分析法**一路追到流程与制度防呆（CI 缺什么 Lint、RBAC 为什么能直接改生产、监控少了哪条告警），并输出带负责人、截止日期与可验证验收标准的 **Action Items**（见上方 9 段式模板）。

### Q7. 排查 `Pending` 状态的 Pod 时，最常见的 4 类 `FailedScheduling` 原因是什么？
**标准答法**：执行 `kubectl describe pod <pod>` 看 `Events`：① 节点剩余 CPU/内存不足以放下 `requests`；② `nodeSelector` / 节点亲和性 / `taints & tolerations` 污点不匹配；③ 绑定了 `ReadWriteOnce` PVC 但可用区或节点不匹配（或 `WaitForFirstConsumer` 等调度器选点失败）；④ 超过了命名空间 `ResourceQuota` 配额上限。

> **面试官连环追问**：为什么有时集群总体还有 50% 空闲内存，新 Pod 却还是报 `Insufficient memory` 调度失败？
> 回答要点：调度器只看**单台节点**的剩余可分配容量（而不是全集群总和！）。例如两台节点各剩 `3Gi`，总量虽有 `6Gi`，但一个申请 `requests.memory: 4Gi` 的大 Pod 哪台都塞不下，必须扩容更大规格节点或拆分 Pod 副本。

---

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学**：演练完先运行 `bash scripts/ops-doctor.sh kubeforge` 确认 `exit_code=0`（无残留故障 Pod/Service 与 `error_pct=0`），再执行 `bash scripts/pause_lab.sh --detach-lb` 缩 `0` 节点停管理机归 `$0/h`。
> - **跨周超过 3 天不用**：执行 `bash scripts/down_gke.sh` 彻底销毁集群与孤儿资源，再停 `k8s-mgr` 或本机跑 `python scripts/cleanup_gcp_api.py` 验真全空。

---

## 六、新手急救箱（8 条演练高频误操作一键救命！）

| 演练后遗症 | 一键恢复命令 |
| --- | --- |
| 忘了关故障开关，`/api/items` 一直报 500 | `curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":0,"delay_ms":0,"ready":true,"reset_alloc":true}'` |
| 忘了删故障测试对象 | `kubectl -n kubeforge delete deploy fault-bad-image --ignore-not-found; kubectl -n kubeforge delete pod fault-oom-pod --ignore-not-found; kubectl -n kubeforge delete svc fault-broken-svc --ignore-not-found` |
| 忘了把 Redis 缩回来，Go 一直是 `0/1` | `kubectl -n kubeforge scale statefulset kubeforge-redis --replicas=1` |
| `port-forward` 报 `address already in use` | `pkill -f 'kubectl.*port-forward' \|\| true` 后重开 |
| Argo CD 一直把你手改的测试副本缩回去 | 改之前先 `argocd app set kubeforge-go --self-heal=false`，练完记得改回 `--self-heal=true`！ |
| `kuboard` 页面报 `ERR_CONNECTION_REFUSED` | 回到 PowerShell 重开 `-L 10088:127.0.0.1:10088` 隧道，并在管理机 `sudo docker start kuboard` |
| 误删 `kubeforge-go` Deployment | 若装了 Argo CD，数秒内自动重建！否则重跑 `helm upgrade --install kubeforge-go ~/k8s-learn-gcp/deploy/helm/kube-forge -n kubeforge` |
| 怀疑集群里藏着别的暗病 | 直接跑 `bash ~/k8s-learn-gcp/scripts/ops-doctor.sh kubeforge` |

---

## 七、本册自检清单（全打勾就能去面 SRE 排障轮！）

- [ ] 不看笔记能画清 5 分钟排障决策树（`Pending` / `ImagePullBackOff` / `CrashLoopBackOff` / `Running 0/1` / `0/0 Endpoints`）。
- [ ] 能用真实证据区分 `ImagePullBackOff` 下 `NotFound`、`403 Forbidden` 和 `i/o timeout`。
- [ ] 能讲出 `fault-oom-pod`（Exit 137）和 **Grafana `256Mi → 512Mi` 重启 ×4** 两个 OOM 故事，并区分 CPU 节流与 Node Eviction。
- [ ] 知道为什么 `error_pct=80` 时 Grafana `2m` 窗口曲线峰值约 **`~38%`**，并能拿 `request_id` 去 Loki 捞 JSON 日志。
- [ ] 能用代码说明 `/healthz` 和 `/readyz` 分离如何避免 Redis 宕机触发重启风暴。
- [ ] 记住了 Loki PVC 修复、Argo CD `--server-side` 修复、以及 Kuboard `10088` / `:443` / `Token` 三大真实踩坑。
- [ ] 已对照模板完整写下（或脱稿复述 90 秒）至少 1 份无指责 Postmortem 复盘。

---

> **导航**：← 上一册：[第 09 册：SRE 可观测性全栈 Prometheus 告警、Grafana 与 Loki 日志联动](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 11 册：云资源生命周期、日常启停 SOP、零残留销毁与面试通关指南](./11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md) →
>
> **KubeForge 全链路位置**：**第 10 站（故障响应与复盘证据）** · 上一站：[09 可观测性](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) → 本站产出：5 分钟排障决策树、8 大故障复盘与巡检脚本 → 下一站：[11 生命周期与销毁](./11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md)
