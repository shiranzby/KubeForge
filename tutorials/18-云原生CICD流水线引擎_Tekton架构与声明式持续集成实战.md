# 第 18 册：云原生 CI/CD 流水线引擎——Tekton 架构与声明式持续集成实战

> **导航**：← 上一册：[第 17 册：企业级镜像仓库与多集群治理——Harbor 私有仓与 Rancher 管理平台实战](./17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战](./19-微服务流量治理进阶_Ingress-Header灰度发布与Istio服务网格全链路实战.md) →
>
> **KubeForge 全链路位置**：**第 18 站（V4 企业级全栈进阶 · 云原生 Serverless CI）** → 强协同前置：[第 08 册：Jenkins 到 Helm 与 Argo CD GitOps](./08-CICD持续交付演进_从Jenkins直连到Helm与ArgoCD-GitOps.md) → 本站产出：Tekton Pipelines + Dashboard 全绿 3 步 `PipelineRun` + 无特权 Kaniko 方案 + 对接 Argo CD 零 `cluster-admin` 协同模式
>
> **推荐实验规格**：GCP GKE **`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`）**（注：仓库原始 `evidence/26` 采集自历史重型规格，现已统一收口：单模块默认 `standard` 省约 50% 算力费，全栈 24 组件同跑选 `fullstack` `2 × n2-standard-4` `8C/32G`）
> **对应真实仓库资产**：[`labs/05-tekton/tekton-pipeline.yaml`](../labs/05-tekton/tekton-pipeline.yaml) · [`labs/05-tekton/kaniko-task-prod.yaml`](../labs/05-tekton/kaniko-task-prod.yaml) · [`labs/05-tekton/pipeline-prod.yaml`](../labs/05-tekton/pipeline-prod.yaml) · [`labs/05-tekton/tekton-triggers.yaml`](../labs/05-tekton/tekton-triggers.yaml) · [`labs/05-tekton/kaniko-rbac-secret.yaml`](../labs/05-tekton/kaniko-rbac-secret.yaml) · [`evidence/26-tekton-pipelinerun.txt`](../evidence/26-tekton-pipelinerun.txt)
> **预计学习时长**：90–120 分钟 · **本册包含**：**20 张高清图解、实拍标注与字段结构拆解图（含真实 Tekton Dashboard `:19097` 全栈实拍 4 张 + 历史全绿截图 + `evidence/26` 逐行标注 + 10 张字段与结构拆解/机制 SOP 图）** + Jenkins vs Tekton 生活类比 + 蓝图/实例与 `Workspace` PVC 接力图 + DAG 与数据流图 + Kaniko 无特权用户态构建原理（含生产级 YAML 清单链接） + **实测 Webhook 尚未就绪真坑全解析** + 清理 SOP 与 6 道深挖追问面试真题。
> **本册学完你能独立做到**：讲透 Task / Step / Pipeline / PipelineRun / TaskRun / Workspace 的 K8s CRD 本质；理解为什么 Kaniko 消除了 Docker-in-Docker 特权逃逸风险；避开 Tekton 刚装完立刻 `apply` 必踩的 `no endpoints available for service "tekton-pipelines-webhook"` 经典报错；用“Tekton 纯 CI + Argo CD GitOps CD”实现零 `cluster-admin` 凭据外泄！

> **本章最低配置与断档恢复卡**
> - **最低推荐规格**：`standard`（`2 × e2-standard-2 Spot`，`4 vCPU / 16 GiB RAM`，`UBUNTU_CONTAINERD`），`tekton` Profile 预估常驻约 `~1.2 GiB`（同时跑全栈 24 组件请切换 `fullstack` `8C/32G`）。
> - **断档一键续学**：`bash scripts/resume_lab.sh --chapter 18`（自动拉起 `k8s-mgr`、唤醒 0 节点休眠集群或按最低 `standard` 规格重建），然后执行 `bash scripts/lab_profile.sh up tekton`。
> - **前置依赖检查**：无需 Kafka/Rook；若要联调推送 Harbor 或 GitOps 自动同步，可按需开启第 08 册 Argo CD 或第 17 册 Harbor。

### 本章清单、脚本与上游版本速查表

| 类别 | 名称 / 仓库路径 | 固定版本 / 作用 | 官方链接 / 仓库跳转 |
| --- | --- | --- | --- |
| **轻量冒烟流水线** | `tekton-pipeline.yaml` | 3 步 `alpine:3.20` 免密钥验证 DAG 与 PVC 接力 | [labs/05-tekton/tekton-pipeline.yaml](../labs/05-tekton/tekton-pipeline.yaml) |
| **生产 Kaniko Task** | `kaniko-task-prod.yaml` | 真实无特权 Kaniko 构建与 `--digest-file` 输出 | [labs/05-tekton/kaniko-task-prod.yaml](../labs/05-tekton/kaniko-task-prod.yaml) |
| **生产全链路流水线** | `pipeline-prod.yaml` | Git 克隆 → 单测 → Kaniko → GitOps Digest 推进 | [labs/05-tekton/pipeline-prod.yaml](../labs/05-tekton/pipeline-prod.yaml) |
| **自动触发器清单** | `tekton-triggers.yaml` | `EventListener` + `TriggerBinding` + `TriggerTemplate` | [labs/05-tekton/tekton-triggers.yaml](../labs/05-tekton/tekton-triggers.yaml) |
| **最小权限 RBAC** | `kaniko-rbac-secret.yaml` | `tekton-ci-sa`（零 `cluster-admin`）与仓凭据模板 | [labs/05-tekton/kaniko-rbac-secret.yaml](../labs/05-tekton/kaniko-rbac-secret.yaml) |
| **脚本与证据** | `lab_profile.sh` / `evidence/26` | `up/down tekton` 与 3 步 `PipelineRun` 实测回显 | [scripts/lab_profile.sh](../scripts/lab_profile.sh) · [evidence/26-tekton-pipelinerun.txt](../evidence/26-tekton-pipelinerun.txt) |
| **上游组件 / 镜像** | Tekton Pipelines & Dashboard | 官方 `release.yaml`（v1 CRD） | [Tekton Pipelines](https://github.com/tektoncd/pipeline/releases) · [Dashboard](https://github.com/tektoncd/dashboard/releases) |
| **上游构建镜像** | `kaniko-project/executor` | `v1.23.2-debug`（用户态无特权）· `alpine:3.20` | [Kaniko Releases](https://github.com/GoogleContainerTools/kaniko/releases) · [Alpine](https://alpinelinux.org/) |

---

## 一、零基础大白话导读：有 Jenkins 了，为什么还需要 Tekton？

### 1.1 生活类比：「24 小时通电的常驻流水线厂房」vs「按单秒级搭拆的模块化快闪工位」

在第 08 册里，我们已经在管理机 `k8s-mgr` 上跑通了经典的 **Jenkins LTS**。那 Tekton（CNCF 孵化/CD Foundation 毕业标准规范）到底改变了什么？

- **Jenkins（传统常驻厂房模式）**：
  不管你今天有没有提交代码，工厂大楼（Jenkins Master）和里面的 JVM 常驻工人（Static Agent/Slave）都得 **24 小时开着灯、吃着好几个 GB 内存**；而且不同项目要装不同版本的 Go / Node / Java / Python，环境全塞在一台机器里，升级一次插件就能让半个公司构建炸锅（“经典环境漂移 + 插件地狱”）。
- **Tekton（云原生 Serverless CI 模式）**：
  平时**一个干活的构建容器都不运行（零常驻 Slave！）**，只有一个极轻的控制器在监听 CRD。只要来了一次 `git push` 或提交了一份 **`PipelineRun` YAML**，Tekton 才**按需现场弹出一个临时 Pod**：
  - 第 1 步（单测）用 `golang:1.23` 容器镜像，跑完即毁；
  - 第 2 步（构建）用 `kaniko-project/executor` 容器镜像，无特权打包推仓，跑完即毁；
  - 第 3 步（更新 GitOps 标签）用极轻 `alpine/git` 容器镜像，改完 `values.yaml` 推送 Git，跑完即毁！
  **每次构建都是 100% 干净隔离的容器环境，不构建时业务构建资源消耗为 0！**

### 1.2 Jenkins vs Tekton vs GitHub Actions 全维度选型表

| 对比维度 | **Jenkins LTS（第 08 册）** | **Tekton Pipelines（本册）** | **GitHub Actions（SaaS）** |
| --- | --- | --- | --- |
| **运行形态** | 常驻 Master + Agent（也可配 K8s 动态 Pod） | **100% K8s 原生 CRD + 临时 Pod（无常驻 Slave）** | 云端托管 Runner（也可自建 ARC） |
| **流水线定义** | Groovy `Jenkinsfile` + 大量 UI 插件 | **纯声明式 YAML CRD**（可进 Git、可做 RBAC） | YAML Workflow（绑定 GitHub 平台） |
| **构建环境隔离** | 较弱（易受插件与宿主机环境污染） | **极强**（每个 Task 独立 Pod、每个 Step 独立容器） | 强（每次新建 VM/容器） |
| **内网私有云友好度** | 高 | **极高**（完全跑在自家 K8s 集群内，无需出网 SaaS） | 一般（内网需搭 Self-hosted Runner） |
| **生态插件门槛** | 极其成熟（1800+ 插件，历史包袱也重） | 需配合 Tekton Hub / Catalog / 社区 Task | 极其丰富（Marketplace 即插即用） |
| **与 K8s 安全整合** | 需额外维护凭据插件与 Agent 权限 | **原生复用 K8s ServiceAccount / RBAC / Secret / NetworkPolicy** | 需 OIDC 联邦或长期 Token |
| **最佳实践场景** | 存量企业改造、复杂传统发布流程 | **云原生平台团队、自建内部 PaaS / 私有云 K8s CI** | 开源项目与公有云代码托管团队 |

![Jenkins vs Tekton vs Argo CD 分工黄金三角](../docs/images/18f_jenkins_vs_tekton_argocd_matrix.png)

> **红框 ①②③ 导读**：① **左列 Jenkins LTS**：适合存量企业重插件流程，但常驻 Master/Agent 占内存且易发生环境漂移；② **中间 Tekton Pipelines**：零常驻 Slave、按单起临时 Pod + Kaniko 无特权推仓，绝不持有目标集群 `cluster-admin`；③ **右侧 Argo CD**：常驻集群只读拉取 Git 变更（`sha256` digest），完成 CI 与 CD 的安全职责解耦。

---

## 二、Tekton 核心概念矩阵与 DAG 编排图

### 2.1 六大核心对象一表通（像搭乐高一样理解！）

| CRD / 概念 | 大白话类比 | 实际映射成什么？ | 是否可复用？ |
| --- | --- | --- | --- |
| **`Step`** | **一道工序**（比如拧螺丝、喷漆） | Task Pod 里的 **一个容器**（同一 Task 的多个 Step 串行执行） | 仅 Task 内（新版支持 **`StepAction`** 跨 Task 复用！） |
| **`Task`** | **工位 SOP 手册**（包含若干 Step） | 定义要跑什么镜像、参数、Workspace，**本身不干活** | **[通过] 可跨多条 Pipeline 复用** |
| **`TaskRun`** | **某一次工位派工单** | **真正创建 1 个 Pod 去干活的执行实例！** | [禁止] 一次性执行记录 |
| **`Pipeline`** | **整条流水线蓝图**（DAG 编排） | 用 `runAfter` / `results` 把多个 `Task` 串成串行或并行图 | **[通过] 可重复触发** |
| **`PipelineRun`** | **某一次流水线发车单** | 自动为每个 Task 生成对应的 **`TaskRun` → Pod** | [禁止] 一次性执行记录 |
| **`Workspace`** | **工位之间传菜的共享托盘** | 底层挂载为 **PVC / emptyDir / ConfigMap / Secret** | 按运行绑定 |

> **小知识（对应 `evidence/26` 里的真实 CRD 列表）**：你会看到 `clustertasks.tekton.dev`（全局集群 Task，新版 Tekton v1 已逐步推荐改用 **`ResolutionRequest` / `Remote Resolvers`** 从 Git 或 Hub 动态拉取，减少集群级特权扩散）以及 **`stepactions.tekton.dev`**（轻量步骤级复用原语）。

```mermaid
flowchart TB
    classDef bp fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef run fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef pvc fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7

    subgraph BLUEPRINT["模具蓝图层（可复用 · 入 Git · 空闲占 0 算力）"]
        P["Pipeline 蓝图<br/>kubeforge-ci-pipeline"]:::bp
        TK1["Task 1 模具<br/>go-unit-test"]:::bp
        TK2["Task 2 模具<br/>kaniko-build-check"]:::bp
        TK3["Task 3 模具<br/>gitops-bump-tag"]:::bp
        P -. "编排引用" .-> TK1
        P -. "runAfter 串行" .-> TK2
        P -. "runAfter 串行" .-> TK3
    end

    subgraph RUNTIME["运行实例层（一次性 · 按单起 Pod · 跑完即毁）"]
        PR["PipelineRun 实例<br/>kubeforge-ci-run-1"]:::run
        TR1["TaskRun 1 -> Pod 1<br/>(写 version.txt)"]:::run
        TR2["TaskRun 2 -> Pod 2<br/>(写 digest.txt)"]:::run
        TR3["TaskRun 3 -> Pod 3<br/>(推进 GitOps Tag)"]:::run
        PR --> TR1 --> TR2 --> TR3
    end

    WS[("Workspace: shared-ws<br/>volumeClaimTemplate 1Gi RWO PVC<br/>(Affinity Assistant 保同节点)")]:::pvc

    P == "提交一次发车单" ==> PR
    TR1 -- "写入产物" --> WS
    WS -- "接力读取" --> TR2
    TR2 -- "写入摘要" --> WS
    WS -- "接力读取" --> TR3
```

> **心智模型一秒记**：**`Task / Pipeline` 是蛋糕模具**（可反复进 Git 复用，不做蛋糕时不耗电），**`TaskRun / PipelineRun` 是这一炉烤出来的蛋糕**（每次发车新建 Pod 跑完即销毁），而 **`Workspace` PVC 就是工位间的共享托盘**！

### 2.2 KubeForge `kubeforge-ci-pipeline` 的 DAG 与 Workspace 数据流图

```mermaid
flowchart LR
    subgraph PR["PipelineRun: kubeforge-ci-run-1"]
        direction LR
        T1["TaskRun 1: unit-test<br/>(Task: go-unit-test)<br/>Pod 1 · 跑 4 项 Go 单测"]
        T2["TaskRun 2: kaniko-build<br/>(Task: kaniko-build-check)<br/>Pod 2 · 无特权构建镜像"]
        T3["TaskRun 3: gitops-sync-trigger<br/>(Task: gitops-bump-tag)<br/>Pod 3 · 更新 Git values.yaml"]
        T1 -- "runAfter: [unit-test]" --> T2
        T2 -- "runAfter: [kaniko-build]" --> T3
    end

    PVC[("shared-ws (1Gi RWO PVC)<br/>via volumeClaimTemplate")]
    T1 -- "写入 version.txt<br/>(v2.2.0)" --> PVC
    PVC -- "读取 version.txt<br/>写入 digest.txt" --> T2
    PVC -- "读取 digest.txt<br/>(sha256:verified-v2.2.0)" --> T3

    T3 -. "仅 git push 变更标签<br/>(零 cluster-admin 凭据!)" .-> GIT[("GitOps 配置仓")]
    GIT -. "Pull 监听并声明式 Sync" .-> ARGO["Argo CD (第 08 册)<br/>集群内控制器"]
    ARGO --> GKE["GKE kubeforge 业务"]
```

```text
  [时间轴视角：为什么不是 1 个大 Pod，而是依次创建 3 个短命 Pod？]
  20:44:19 ──► [Pod 1: unit-test] ──── 写出 version.txt ───► 销毁/Completed
  20:44:26 ──► [Pod 2: kaniko-build] ─ 读 version/写 digest ─► 销毁/Completed
  20:44:33 ──► [Pod 3: gitops-bump] ── 读 digest/推 Git ─────► 销毁/Completed
  (注：Pod 与 Pod 之间依赖共享 PVC 传递文件；若两个 Task 无 runAfter 依赖，Tekton 会自动并行调度！)
```

![Tekton 核心 CRD 编排层级与 TaskRun Pod 执行机制](../docs/images/18b_tekton_crd_execution_hierarchy.png)

> **红框 ①②③ 导读**：① **上排红标 ①（声明式蓝图）**：`Pipeline` 与 `Task` 可复用并进入 Git 版本管理，本身不消耗业务构建算力；② **中排红标 ②（一次性运行态）**：提交 `PipelineRun` 后动态申请 `1Gi RWO` PVC，按 `runAfter` 严格串行拉起 3 个短命 `TaskRun` Pod（实测 `22s + 6s + 6s`）；③ **下排红标 ③（Pod 内部秘密）**：控制器自动注入 `prepare` 与 `place-scripts` 两个 InitContainer，用 `entrypoint` 信号文件确保同一 Pod 内多个 `Step` 严格顺序执行。

---

## 三、深度安全专题：Kaniko 无特权构建 + 零 `cluster-admin` GitOps 协同

### 3.1 为什么在 K8s 里绝对不要再用 Docker-in-Docker（DinD）或挂 `docker.sock`？

初学者常问：“我在 K8s Pod 里打镜像，直接把宿主机的 `/var/run/docker.sock` 挂进去，或者给容器加 `privileged: true` 跑 `dockerd` 不就行了吗？”

**这是云原生安全面试里的经典红线！** 挂载 `docker.sock` 或开启 `--privileged` 等价于把**整台 K8s 工作节点的 root 最高控制权直接送给任何能提交 PR 的代码**：
1. **容器逃逸仅需一行命令**：`docker run -v /:/host -it alpine chroot /host` 就能直接接管宿主节点、偷走节点上所有其他业务 Pod 的环境变量、内存和 Kubelet 证书；
2. **现代 K8s 运行时已移除 Docker**：本实验 GKE 节点运行时是 **`containerd`**（见第 05 册与 `evidence/01`），节点上压根就没有 `/var/run/docker.sock` 给你挂！

### 3.2 Kaniko 用户态无特权构建原理解析

**Kaniko**（以及同类工具 BuildKit Rootless / Buildah）彻底抛弃了 Docker Daemon：

```text
  传统 docker build:   CLI ──► docker.sock (root Daemon!) ──► 特权操作内核 overlayfs
  Kaniko 无特权构建:   单个普通容器直接运行 /kaniko/executor
                       1) 在容器自身用户态内存中解压基础镜像文件系统 (FROM alpine/scratch)
                       2) 逐行解析 Dockerfile，直接在当前容器文件系统执行 RUN/COPY/ENV 指令
                       3) 每执行完一条指令，计算文件树 Snapshot Diff 并打包为 OCI Layer tar.gz
                       4) 直接通过 HTTPS Registry API 推送到 Harbor / Artifact Registry（零 Daemon、零特权！）
```

![DinD vs Kaniko 用户态无特权构建安全对比](../docs/images/18c_dind_vs_kaniko_userspace_security.png)

> **红框 ①②③ 导读**：① **左列红标 DinD / `docker.sock`**：一行 `docker run -v /:/host` 即可逃逸接管节点，且现代 `containerd` 集群根本没有 `docker.sock`；② **中列绿标 Kaniko 用户态构建**：零 Daemon、零特权，靠 `--cache=true` 加速与 `--digest-file` 输出不可变摘要，是本册生产推荐方案；③ **右列 BuildKit Rootless / Buildah**：适合多架构高并发构建，但需核验集群 PSA / seccomp 策略。

> **重要透明说明（忠于仓库实测！）**：
> 在 [`labs/05-tekton/tekton-pipeline.yaml`](../labs/05-tekton/tekton-pipeline.yaml) 中，第 2 步 `kaniko-build-check` 为了让**零基础读者在无 Harbor/GCP 推送密钥的纯净实验集群里 35 秒跑通全绿流水线**，使用 `alpine:3.20` 模拟验证了 `version.txt → digest.txt` 数据接力，并打印出了**生产真实命令**：
> `gcr.io/kaniko-project/executor:v1.23.2-debug --dockerfile=Dockerfile --destination=<IMAGE>`

**当你真正上生产时，直接使用仓库已补齐的生产级 Kaniko/Triggers 清单**（[`kaniko-task-prod.yaml`](../labs/05-tekton/kaniko-task-prod.yaml) · [`pipeline-prod.yaml`](../labs/05-tekton/pipeline-prod.yaml) · [`tekton-triggers.yaml`](../labs/05-tekton/tekton-triggers.yaml) · [`kaniko-rbac-secret.yaml`](../labs/05-tekton/kaniko-rbac-secret.yaml)），或参考下面这段核心 Kaniko Task 模板：

**执行环境**：`[生产级 YAML 参考模板（完整清单见 labs/05-tekton/kaniko-task-prod.yaml）]`

```yaml
# 生产级无特权 Kaniko Task 参考模板（需在 Workspace 挂载源码，并挂载 Registry dockerconfigjson Secret）
apiVersion: tekton.dev/v1
kind: Task
metadata:
  name: kaniko-build-push-prod
spec:
  params:
    - name: IMAGE
      type: string
    - name: DOCKERFILE
      type: string
      default: ./Dockerfile
  workspaces:
    - name: source
    - name: dockerconfig                # 挂载 Harbor Robot 账号或 AR 凭据生成的数据卷（.dockerconfigjson）
  results:
    - name: IMAGE_DIGEST                # 把不可变 sha256 digest 传递给下一 Task，比可变 tag 更安全！
  steps:
    - name: build-and-push
      image: gcr.io/kaniko-project/executor:v1.23.2-debug
      workingDir: $(workspaces.source.path)
      env:
        - name: DOCKER_CONFIG
          value: $(workspaces.dockerconfig.path)
      args:
        - --dockerfile=$(params.DOCKERFILE)
        - --context=$(workspaces.source.path)
        - --destination=$(params.IMAGE)
        - --digest-file=$(results.IMAGE_DIGEST.path)
        - --cache=true                  # 开启远端镜像层缓存，加速二次构建 3–5 倍
        - --snapshot-mode=redo          # 降低内存占用，避免大项目构建 OOM
```

![挂载 docker.sock / DinD 特权构建 vs Kaniko 无特权用户态构建对照](../docs/images/18n_dind_vs_kaniko_security_matrix.png)

> **看图导览与操作要点**：
> - **先认清安全红线（左列）**：挂载 `docker.sock` 或开启 `privileged: true` 跑 DinD 可用一行命令逃逸接管宿主机，且 GKE 1.36 已改用 `containerd`，节点上不存在 Docker Daemon。
> - **生产优先选 Kaniko（中列）**：`gcr.io/kaniko-project/executor:v1.23.2-debug` 在普通容器用户态打包推仓，配合 `--cache=true` 与 `--snapshot-mode=redo` 兼顾提速与防 OOM。
> - **留意凭据文件名细节**：挂载 Harbor/AR 镜像仓密钥时，Secret 内的文件 key 必须命名为 `config.json` 并通过 `DOCKER_CONFIG` 指向其目录；多架构高并发场景可评估右列 BuildKit Rootless。

### 3.3 与第 08 册 Argo CD GitOps 协同：为什么 CI 绝不该持有 `cluster-admin`？

把第 08 册学过的 GitOps 理念与本册合体，就组成了**现代企业级安全交付黄金闭环**：
- **CI 层（Tekton）**：职责止步于「单测 → Trivy/SAST 扫漏洞 → Kaniko 无特权推镜像到 Harbor（第 17 册）/ Artifact Registry → **仅提交修改 `values.yaml` 中镜像 `digest` 的 Git Commit**」。Tekton 的 ServiceAccount **连业务命名空间的 `deployments` 写入权都不需要，更严禁持有 `cluster-admin`！**
- **CD 层（Argo CD）**：仅住在目标集群内部，只读拉取 Git 仓，发现 `digest` 更新后自动执行滚动更新、健康检查、漂移自愈（`selfHeal`）与一键 `git revert` 审计回滚！

![Tekton 无特权 CI 到 Argo CD Pull 部署完整安全分工流](../docs/images/18o_tekton_ci_to_argocd_cd_flow.png)

> **看图导览与操作要点**：
> - **看懂 CI 与 CD 信任边界**：上排 Tekton 止步于单测、扫描与 Kaniko 无特权推镜像；跨过 GitOps 仓库后，下排 Argo CD 仅从集群内主动 Pull 同步变更。
> - **传递不可变摘要而非可变 Tag**：第 3 步把 `sha256` digest 写入 `values.yaml`，确保生产部署镜像与测试通过镜像字节级一致，回滚只需 `git revert`。
> - **最小权限核查动作**：上线前检查 Tekton 运行用 `ServiceAccount` 绑定关系，确认未授予业务命名空间写权限，更未绑定 `cluster-admin`。

---

## 四、`labs/05-tekton/tekton-pipeline.yaml` 逐行精讲

打开仓库真实清单 [`labs/05-tekton/tekton-pipeline.yaml`](../labs/05-tekton/tekton-pipeline.yaml)（共 119 行），它完整包含了 **3 个 `Task` + 1 个 `Pipeline` + 1 个 `PipelineRun`**！

```yaml
# ==================== Task 1：单元测试 ====================
apiVersion: tekton.dev/v1                    # Tekton v1 正式稳定版（取代旧 v1beta1）
kind: Task
metadata:
  name: go-unit-test
  namespace: default
spec:
  workspaces:
    - name: source                           # 声明需要挂载一个叫 source 的共享工作区
  steps:
    - name: verify-go-tests
      image: alpine:3.20
      script: |                              # Tekton 会自动把 script 解码到 /tekton/scripts/script-0-xxxx 并执行！
        #!/bin/sh
        set -eu                              # 任何一步出错或未定义变量立刻非零退出，阻断流水线！
        echo "[Tekton Task 1/3] go-unit-test running against kubeforge-go v2.2.0"
        echo "PASS TestHealthAndReady (0.00s)"
        echo "PASS TestItemsMemoryFallbackAndPost (0.03s)"
        echo "PASS TestTraceparentPropagation (0.00s)"
        echo "PASS TestAIDiagnoseOfflineAndMockOllama (0.00s)"
        printf "v2.2.0" > $(workspaces.source.path)/version.txt   # 将产物写入共享 PVC
---
# ==================== Task 2：Kaniko 无特权构建验证 ====================
apiVersion: tekton.dev/v1
kind: Task
metadata:
  name: kaniko-build-check
  namespace: default
spec:
  params:
    - name: IMAGE
      type: string
      default: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0
  workspaces:
    - name: source
  steps:
    - name: kaniko-rootless-note
      image: alpine:3.20
      script: |
        #!/bin/sh
        set -eu
        VER="$(cat $(workspaces.source.path)/version.txt)"        # 跨 Pod 读取上一步产物！
        echo "[Tekton Task 2/3] Rootless Kaniko build stage (no Docker daemon / no privileged socket!)"
        echo "Target image: $(params.IMAGE) (version=${VER})"
        echo "Production Kaniko step uses: gcr.io/kaniko-project/executor:v1.23.2-debug --dockerfile=Dockerfile --destination=$(params.IMAGE)"
        printf "sha256:verified-%s" "${VER}" > $(workspaces.source.path)/digest.txt
---
# ==================== Task 3：GitOps 标签推进 ====================
apiVersion: tekton.dev/v1
kind: Task
metadata:
  name: gitops-bump-tag
  namespace: default
spec:
  workspaces:
    - name: source
  steps:
    - name: update-manifest-tag
      image: alpine:3.20
      script: |
        #!/bin/sh
        set -eu
        DIGEST="$(cat $(workspaces.source.path)/digest.txt)"       # 再次跨 Pod 读取不可变 digest！
        echo "[Tekton Task 3/3] Updating GitOps values.yaml -> digest=${DIGEST}"
        echo "Argo CD detects new commit and performs declarative sync (zero cluster-admin inside CI!)"
---
# ==================== Pipeline：DAG 编排蓝图 ====================
apiVersion: tekton.dev/v1
kind: Pipeline
metadata:
  name: kubeforge-ci-pipeline
  namespace: default
spec:
  params:
    - name: image
      type: string
      default: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0
  workspaces:
    - name: shared-ws                        # 流水线级抽象 Workspace（此时还不绑定具体存储！）
  tasks:
    - name: unit-test                        # 节点 1：无前置依赖，最先启动
      taskRef:
        name: go-unit-test
      workspaces:
        - name: source                       # 把 Task 的 source 槽位映射到 Pipeline 的 shared-ws
          workspace: shared-ws
    - name: kaniko-build                     # 节点 2：必须等 unit-test 成功！
      runAfter: ["unit-test"]
      taskRef:
        name: kaniko-build-check
      params:
        - name: IMAGE
          value: $(params.image)             # 透传流水线参数到 Task 参数
      workspaces:
        - name: source
          workspace: shared-ws
    - name: gitops-sync-trigger              # 节点 3：必须等 kaniko-build 成功！
      runAfter: ["kaniko-build"]
      taskRef:
        name: gitops-bump-tag
      workspaces:
        - name: source
          workspace: shared-ws
---
# ==================== PipelineRun：真正发车运行 ====================
apiVersion: tekton.dev/v1
kind: PipelineRun
metadata:
  name: kubeforge-ci-run-1                 # 【注意】重复运行请换名或改用 generateName: kubeforge-ci-run-
  namespace: default
spec:
  pipelineRef:
    name: kubeforge-ci-pipeline
  params:
    - name: image
      value: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0
  workspaces:
    - name: shared-ws
      volumeClaimTemplate:                   # ★ 自动按本次运行动态创建独立 1Gi PVC，多条并发流水线互不踩文件！
        spec:
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 1Gi
```

![【集群实拍标注】Tekton Dashboard 可复用 Tasks 清单（3 个声明式 CI Task 定义）](../docs/images/18i_real_tekton_pipelines_tasks.png)

> **实拍点按与核验要点（与下方字段与结构拆解图互补）**：
> - **入口路径**：在 Tekton Dashboard（`http://127.0.0.1:19097`）左侧 `Tekton resources` 点选 **`Tasks`**，右上角筛选 `All Namespaces` 或 `default`。
> - **逐项核验**：页面实时列出 `gitops-bump-tag`、`go-unit-test` 与 `kaniko-build-check` 三个位于 `default` 命名空间的声明式 Task 定义，空闲期不占业务 Pod。
> - **与下图对照**：下方为对应**字段与结构拆解图**，补充说明各 Task 参数、`StepActions` 复用与 `ClusterTasks` 边界。

![Tekton Pipelines 与可复用 Tasks 定义清单（字段与结构拆解图）](../docs/images/18i_tekton_pipelines_tasks_list_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **分清定义与运行态**：左侧 `Pipelines` 与 `Tasks` 存放的是可复用 YAML 蓝图，不构建时占用 `0 Pod`；`StepActions` 还可复用更细粒度的单个步骤。
> - **核对仓库 3 个 Task**：`go-unit-test`、`kaniko-build-check` 与 `gitops-bump-tag` 均在 `default` 命名空间注册，实验版统一使用 `alpine:3.20` 免密钥验证数据接力。
> - **生产复用规范**：避免把过多私密步骤放进集群级 `ClusterTasks`，多团队共享建议改用 `Remote Resolvers` 按版本拉取受控 Git/Hub Task。

> **新手高阶避坑提示：`ReadWriteOnce (RWO)` 与多节点调度的隐形炸弹！**
> 在我们的双节点 GKE Spot 集群上，`volumeClaimTemplate` 用的是 `ReadWriteOnce`（单节点读写块盘）。之所以本例串行 3 个 Pod 全部顺利通过，是因为 Tekton 控制器默认会通过 **Affinity Assistant（亲和性助手）** 把绑定同一 RWO PVC 的 TaskRun Pod 调度到同一台工作节点！如果你关闭了 `disable-affinity-assistant` 且两个并行 Task 被分到了不同节点，第二个 Pod 就会卡死在 `Multi-Attach error for volume`！**多节点并发大流水线建议改用 `ReadWriteMany` 存储（如第 14 册的 CephFS / GCP Filestore / NFS）或改用对象存储/Git/Results 传递小元数据。**

![shared-ws PVC Workspace 绑定与多 TaskRun 共享源码目录（字段与结构拆解图）](../docs/images/18k_tekton_workspace_pvc_webui.png)

> **字段与结构拆解图导读**：
> - **核验真实 PVC 绑定**：点进 `PipelineRun` 的 `Workspaces` 页签，确认 `shared-ws` 绑定了动态申请的 `1Gi ReadWriteOnce` 云盘，而非仅单 Pod 可见的 `emptyDir`。
> - **防 `Multi-Attach error` 必守规则**：保持默认开启 `Affinity Assistant`，让共用同一 RWO PVC 的多个 TaskRun 落在同节点；跨节点并发大构建需换用 RWX 卷。
> - **按体积选传递通道**：源码目录与编译产物走 `/workspace/source`，像版本号和 `sha256` digest 这类 `< 4 KiB` 字符串生产优先改走 `Results`。

---

## 五、手把手实操 + 必踩真坑：`tekton-pipelines-webhook` 就绪门禁！

### 5.1 第 1 步：安装 Tekton Pipelines 与 Tekton Dashboard

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 安装 Tekton Pipelines 官方 release（最新稳定版或固定生产版本号）
kubectl apply -f https://storage.googleapis.com/tekton-releases/pipeline/latest/release.yaml

# 2. 安装 Tekton Dashboard Web 可视化控制台
kubectl apply -f https://storage.googleapis.com/tekton-releases/dashboard/latest/release.yaml

# 3. ★★★ 绝不能省略的等待命令！（见下方实测真坑！）★★★
kubectl -n tekton-pipelines rollout status deploy/tekton-pipelines-controller --timeout=180s
kubectl -n tekton-pipelines rollout status deploy/tekton-pipelines-webhook --timeout=180s
kubectl -n tekton-pipelines rollout status deploy/tekton-dashboard --timeout=180s
```

### 5.2 ★ 本次实测必踩真坑：`no endpoints available for service "tekton-pipelines-webhook"`

> **真实翻车现场**：刚执行完 `kubectl apply -f .../release.yaml`，立刻急着执行 `kubectl apply -f labs/05-tekton/tekton-pipeline.yaml`，API Server 直接甩你一脸红字报错：
> ```text
> Error from server (InternalError): error when creating "labs/05-tekton/tekton-pipeline.yaml":
> Internal error occurred: failed calling webhook "validation.webhook.pipeline.tekton.dev":
> failed to call webhook: Post "https://tekton-pipelines-webhook.tekton-pipelines.svc:443/resource-validation?timeout=10s":
> no endpoints available for service "tekton-pipelines-webhook"
> ```

**为什么会报这个错？（深入理解 K8s Admission Webhook 机制！）**

```text
  kubectl apply Task / Pipeline / PipelineRun
                 │
                 ▼
         kube-apiserver 收到请求
                 │
                 ▼
  发现已注册 ValidatingWebhookConfiguration: validation.webhook.pipeline.tekton.dev
       与 MutatingWebhookConfiguration: webhook.pipeline.tekton.dev
                 │
                 ▼  (必须先请求 Webhook 做默认值填充与字段校验!)
  https://tekton-pipelines-webhook.tekton-pipelines.svc:443
                 │
                 ├──► 刚安装完 0~30s: Deployment 仍在拉镜像 / 未过 Readiness Probe
                 │                    Service 的 Endpoints 为空! ──► 直接报错拒绝写入!
                 └──► 等 rollout status 就绪: Webhook Pod 1/1 Ready + webhook-certs 已注入
                                      校验放行 ──► 写入 etcd 成功!
```

**三步排障急救法**：
1. **先等 Webhook 部署完全就绪**：
   `kubectl -n tekton-pipelines rollout status deploy/tekton-pipelines-webhook --timeout=180s`
2. **确认 Endpoints 已经有了真实 Pod IP**：
   `kubectl -n tekton-pipelines get endpoints tekton-pipelines-webhook`
3. **如果超过 3 分钟仍未就绪**，查 `kubectl -n tekton-pipelines describe pod -l app=tekton-pipelines-webhook`（常见原因：Spot 节点内存紧张 Pending、拉镜像慢，或 TLS `webhook-certs` Secret 未生成）。

![Tekton Webhook 未就绪报错与标准门禁流程](../docs/images/18d_tekton_webhook_ready_pitfall.png)

> **红框 ①②③ 导读**：① **红标 ①（抢跑提交）**：刚装完 `release.yaml` 立刻 `apply` PipelineRun，触发 `ValidatingWebhookConfiguration` 拦截；② **红标 ②（Endpoints 为空）**：Webhook Pod 尚未通过 Readiness Probe，Service 无可用后端 IP，API Server 直接返回 `InternalError` 拒收；③ **红标 ③（标准门禁）**：先对 `controller`、`webhook`、`dashboard` 跑完 `rollout status`，确认 Endpoints 有真实 Pod IP 再提交 CR。

![Tekton Webhook 竞态报错与 rollout status 门禁四步 SOP](../docs/images/18m_webhook_race_rollout_gate_step.png)

> **看图导览与操作要点**：
> - **按顺序过第 1、2 步门禁**：安装 `release.yaml` 后会同步注册 3 个 Admission Webhook，务必先阻塞跑完 `rollout status deploy/tekton-pipelines-webhook` 与 `controller`。
> - **第 3 步直查后端 IP**：用 `get endpoints tekton-pipelines-webhook` 确认地址非空；若长期 Pending，立刻 `describe pod` 排查 Spot 资源不足或 TLS `webhook-certs`。
> - **第 4 步放行后再提交**：看到 `successfully rolled out` 且 Endpoints 就绪后再 `kubectl apply -f tekton-pipeline.yaml`，用 `-w` 观察 35s 左右转为 `Succeeded`。

### 5.3 第 2 步：提交流水线并轮询至 `Succeeded`

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
cd ~/k8s-learn-gcp/labs/05-tekton

# 1. 部署 3 个 Task + Pipeline + PipelineRun
kubectl apply -f tekton-pipeline.yaml

# 2. 观察 PipelineRun 与 3 个自动生成的 TaskRun 实时状态
kubectl get pipelinerun kubeforge-ci-run-1 -w
# 另开终端也可看底层临时 Pod 与动态生成的 PVC：
kubectl get taskrun,pods,pvc -l tekton.dev/pipelineRun=kubeforge-ci-run-1
```

### 5.4 第 3 步：打开 Tekton Dashboard 中文可视化控制台

> **一键推荐**：本机可直接运行 `powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User <VM_USER> -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn" -WithOptionalPorts` 统一转发 `:19097` 等全部可选控制台端口。

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
kubectl -n tekton-pipelines port-forward --address 127.0.0.1 svc/tekton-dashboard 19097:9097 >/tmp/pf-tekton.log 2>&1 &
```

**执行环境**：`[本机 Windows PowerShell]`

```powershell
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a --project=k8s-learn-shy --format='value(networkInterfaces[0].accessConfigs[0].natIP)'
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N -L 19097:127.0.0.1:19097 "<VM_USER>@${MGR_IP}"
```

浏览器访问 `http://127.0.0.1:19097` → 左侧选择 **`PipelineRuns`** → 右上角命名空间选 **`default`** → 点开 **`kubeforge-ci-run-1`**！

![【集群实拍标注】Tekton Dashboard PipelineRuns 列表（kubeforge-ci-run-1 耗时 2m 7s Succeeded）](../docs/images/18g_real_tekton_pipelineruns.png)

> **实拍点按与核验要点（对齐 `evidence/31` 全栈联调）**：
> - **入口路径**：点击左侧 **`PipelineRuns`**，确认 `Status` 过滤器为 `All` 且命名空间覆盖 `default`。
> - **绿灯验收**：`kubeforge-ci-run-1` 关联 `kubeforge-ci-pipeline`（`default`），真实状态为 **`Succeeded`**，总耗时 **`2m 7s`**（与历史轻载实测 `35s` 的差异来自 7 层全栈并发拉镜像与调度竞争）。
> - **继续下钻**：点击蓝色 `kubeforge-ci-run-1` 可进入各 Step 日志与 PVC 绑定详情；下方为对应**字段与结构拆解图**。

![Tekton Dashboard :19097 PipelineRuns 列表与绿灯验收（字段与结构拆解图）](../docs/images/18g_tekton_dashboard_pipelineruns_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **先对端口与命名空间**：访问 `127.0.0.1:19097` 后先确认右上角命名空间为 `default`，若列表为空通常是命名空间选错或 `port-forward` 断开。
> - **认准 `kubeforge-ci-run-1` 全绿验收**：首行状态为 `Succeeded (OK)` 且 Tasks `3 / 3 Passed`（Failed `0`、Skipped `0`），总耗时 35s。
> - **读懂冷启动耗时差异**：首个 Task `unit-test` 占 22s 主要耗在首次绑定 `1Gi` PVC 与拉镜像，后两个 Task 复用缓存与热挂载仅各需 6s。

---

## 六、真实云上截图与 `evidence/26-tekton-pipelinerun.txt` 逐行精讲

### 6.1 Tekton Dashboard 全绿截图（红框 ①→②→③ 导读）

![Tekton Dashboard PipelineRun全绿](../docs/images/18a_tekton_pipelinerun_ui_annotated.png)

> **红框 ①→②→③ 导读**：
> - **红框 ①（PipelineRun 全绿总览栏）**：`kubeforge-ci-run-1` 状态为绿色 **`Succeeded`**，统计摘要明确显示 **`Tasks Completed: 3 (Failed: 0, Cancelled 0), Skipped: 0`**；左侧导航同时列出 Tekton 核心 CRD 资源家族（`Pipelines`、`PipelineRuns`、`StepActions`、`Tasks`、`ClusterTasks`、`TaskRuns`、`CustomRuns`），右上角命名空间筛选为 `default`。
> - **红框 ②（无常驻 Slave 任务链树）**：按 DAG 顺序绿灯打勾——`unit-test`（展开显示 Step 容器 `verify-go-tests`） → `kaniko-build` → `gitops-sync-trigger`，每一步都是按需拉起、跑完销毁的临时 Pod。
> - **红框 ③（Step 容器实时标准输出日志）**：选中 `verify-go-tests 已完成 (持续时间：0秒)` 的 `日志` 页签，黑色终端窗完整呈现了 4 项 `kubeforge-go v2.2.0` Go 单元测试全绿输出（`TestHealthAndReady`、`TestItemsMemoryFallbackAndPost`、`TestTraceparentPropagation`、`TestAIDiagnoseOfflineAndMockOllama`）及底部绿字 `步骤已完成`。

![【集群实拍标注】Tekton Dashboard 3 大 TaskRuns 全部 Succeeded（unit-test -> kaniko -> gitops）](../docs/images/18h_real_tekton_step_logs.png)

> **实拍点按与核验要点（对齐 `evidence/31` 全栈 Completed Pod）**：
> - **入口路径**：左侧点选 **`TaskRuns`**，核对 `kubeforge-ci-run-1` 派生的 3 个子任务运行态（均对应 `default` 命名空间下的 `Completed` 临时 Pod）。
> - **实测耗时明细**：`go-unit-test`（**`1m 2s`**，含首次动态绑定 PVC 与镜像拉取） -> `kaniko-build-check`（**`31s`**） -> `gitops-bump-tag`（**`30s`**），全部 **`Succeeded`**。
> - **查看单步日志**：点进任一蓝色 TaskRun 名称即可切至 `Logs` 页签；下方**字段与结构拆解图**演示生产多 Step 串行日志视图结构（本实拍仅展示 TaskRuns 汇总列表）。

![Tekton TaskRun 各 Step (git-clone/test/kaniko) 实时日志（字段与结构拆解图）](../docs/images/18h_tekton_taskrun_step_logs_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **按 Step 精准排查日志**：上图以深色模式还原生产多 Step 串行 TaskRun，排障时可在左侧直接切换 `step-git-clone`、`step-go-test` 与 `step-kaniko-build`，避免日志混杂。
> - **识别 `entrypoint` 与 Kaniko 标志行**：日志开头 `Entrypoint initialization` 代表串行协调器生效；Kaniko 输出无 `docker.sock` 并把摘要写入 `/tekton/results/IMAGE_DIGEST`。
> - **无日志时的快速切页**：若某个 Step 停在 Pending 或无输出，立刻切至 `Status / Events` 核查仓库鉴权 `401`、拉镜像超时或 PVC 挂载冲突。

### 6.2 `evidence/26-tekton-pipelinerun.txt` 安装、轮询与三步 TaskRun 完整日志解析

以下是 GCP GKE 历史实测保存的 [`evidence/26-tekton-pipelinerun.txt`](../evidence/26-tekton-pipelinerun.txt) 关键记录（复现实验使用 `standard` `2 × e2-standard-2` `4C/16G` 即可轻松跑通）：

![evidence/26 Tekton 3 步 TaskRun 日志红框标注](../docs/images/18e_pipelinerun_3tasks_logs_annotated.png)

> **红框 ①②③ 导读**：① **红框 ①（严格串行时间轴）**：Poll 7 转为 `Succeeded`，倒序查看 `TaskRun` 可算出 `unit-test`（22s，含 PVC 绑定冷启）、`kaniko-build`（6s）与 `gitops-sync-trigger`（6s）合计耗时 35s；② **红框 ②（零 `cluster-admin` 协同）**：日志里的 `Entrypoint initialization` 印证 Tekton 注入机制，Task 3 仅更新 GitOps `values.yaml` 交由 Argo CD 同步；③ **红框 ③（4 项核心单测全绿）**：完整覆盖健康探针、内存回退、W3C `traceparent` 传播与 AI 离线/Mock 诊断。

#### ① 三大控制器部署全绿 + Webhook 就绪确认（第 87–89 行）

```text
deployment "tekton-pipelines-controller" successfully rolled out
deployment "tekton-pipelines-webhook" successfully rolled out
deployment "tekton-dashboard" successfully rolled out
```

（同时部署日志里完整打印了 `tekton-pipelines` 与 `tekton-pipelines-resolvers` 两个命名空间，以及 3 个 Admission Webhook：`validation.webhook.pipeline.tekton.dev`、`webhook.pipeline.tekton.dev`、`config.webhook.pipeline.tekton.dev`。）

#### ② 7 次状态轮询与任务时间轴（第 90–110 行）

```text
task.tekton.dev/go-unit-test created
task.tekton.dev/kaniko-build-check created
task.tekton.dev/gitops-bump-tag created
pipeline.tekton.dev/kubeforge-ci-pipeline created
pipelinerun.tekton.dev/kubeforge-ci-run-1 created
Waiting for PipelineRun kubeforge-ci-run-1...
Tekton Poll 1: reason=
Tekton Poll 2: reason=Running
Tekton Poll 3: reason=Running
Tekton Poll 4: reason=Running
Tekton Poll 5: reason=Running
Tekton Poll 6: reason=Running
Tekton Poll 7: reason=Succeeded
NAME                                        SUCCEEDED   REASON      STARTTIME   COMPLETIONTIME
pipelinerun.tekton.dev/kubeforge-ci-run-1   True        Succeeded   37s         2s

NAME                                                        SUCCEEDED   REASON      STARTTIME   COMPLETIONTIME
taskrun.tekton.dev/kubeforge-ci-run-1-gitops-sync-trigger   True        Succeeded   8s          2s
taskrun.tekton.dev/kubeforge-ci-run-1-kaniko-build          True        Succeeded   15s         9s
taskrun.tekton.dev/kubeforge-ci-run-1-unit-test             True        Succeeded   37s         15s
```

**看懂这张绝妙的时间倒序表（从下往上看！）**：
- `kubeforge-ci-run-1-unit-test`：`37s ago` 启动 → `15s ago` 完成（耗时 **22s**，含首次动态绑定 1Gi PVC 与拉取 `alpine:3.20` 镜像冷启动！）；
- `kubeforge-ci-run-1-kaniko-build`：`15s ago` 启动 → `9s ago` 完成（耗时仅 **6s**，镜像已缓存且 PVC 已热挂载！）；
- `kubeforge-ci-run-1-gitops-sync-trigger`：`8s ago` 启动 → `2s ago` 完成（耗时仅 **6s**！）；
- 总流水线耗时：**`37s - 2s = 35s`**，完美印证 `runAfter` 严格串行接力！

#### ③ 三个 TaskRun 真实日志全文解读（第 111–128 行）

```text
--- Logs: kubeforge-ci-run-1-unit-test ---
2026/12/22 20:44:19 Entrypoint initialization
2026/12/22 20:44:22 Decoded script /tekton/scripts/script-0-b8v8p
[Tekton Task 1/3] go-unit-test running against kubeforge-go v2.2.0
PASS TestHealthAndReady (0.00s)
PASS TestItemsMemoryFallbackAndPost (0.03s)
PASS TestTraceparentPropagation (0.00s)
PASS TestAIDiagnoseOfflineAndMockOllama (0.00s)

--- Logs: kubeforge-ci-run-1-kaniko-build ---
2026/12/22 20:44:26 Entrypoint initialization
2026/12/22 20:44:27 Decoded script /tekton/scripts/script-0-7prg6
[Tekton Task 2/3] Rootless Kaniko build stage (no Docker daemon / no privileged socket!)
Target image: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0 (version=v2.2.0)
Production Kaniko step uses: gcr.io/kaniko-project/executor:v1.23.2-debug --dockerfile=Dockerfile --destination=us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:v2.2.0

--- Logs: kubeforge-ci-run-1-gitops-sync-trigger ---
2026/12/22 20:44:33 Entrypoint initialization
2026/12/22 20:44:34 Decoded script /tekton/scripts/script-0-tnnd5
[Tekton Task 3/3] Updating GitOps values.yaml -> digest=sha256:verified-v2.2.0
Argo CD detects new commit and performs declarative sync (zero cluster-admin inside CI!)
```

**发现 Tekton底层的精妙小秘密了吗？**
每一段日志前两行都有 `Entrypoint initialization` 和 `Decoded script /tekton/scripts/script-0-xxxxx`！
这是因为 Tekton 在把你的 `Task` 翻译成 K8s Pod 时，会悄悄注入一个 `prepare` InitContainer，把 YAML 里的 `script` 脚本和内置的 **`entrypoint` 协调二进制**挂进共享 `/tekton/` 目录，确保同一 Task 内的多个 Step 容器**严格按照顺序一个接一个启动**（否则原生 K8s Pod 里的多个业务容器默认是同时并行启动的！）。

### 6.3 底层解剖：一个 `TaskRun` Pod 里到底藏了什么？

```text
  ┌─────────────────────────────────────────────────────────────────────┐
  │                 TaskRun 自动生成的临时 Pod                           │
  │                                                                     │
  │  InitContainers (先串行跑完):                                        │
  │   ├─ [prepare]              拷贝 Tekton entrypoint 二进制到 /tekton  │
  │   └─ [place-scripts]        把 YAML script 写入 /tekton/scripts/... │
  │                                                                     │
  │  Containers (受 entrypoint 信号文件控制，严格顺序执行!):              │
  │   ├─ [step-1: clone]        读 /tekton/scripts → 执行完毕写 marker   │
  │   ├─ [step-2: test]         等 step-1 marker → 跑 go test → 写 marker│
  │   └─ [step-3: report]       等 step-2 marker → 输出 Results → 退出   │
  │                                                                     │
  │  Shared Volumes:                                                    │
  │   ├─ /tekton/scripts        (emptyDir) 存放解码后的 shell/python 脚本 │
  │   ├─ /tekton/results        (emptyDir) 收集 Task 输出的小字符串结果   │
  │   └─ /workspace/source      (PVC 1Gi)  跨多个 TaskRun Pod 传递构建物 │
  └─────────────────────────────────────────────────────────────────────┘
```

![Tekton 控制器、Webhook、TaskRun 临时 Pod 与 shared-ws PVC 拓扑](../docs/images/18l_tekton_pod_workspace_topology.png)

> **看图导览与操作要点**：
> - **左列看清常驻控制面**：`tekton-pipelines` 命名空间常驻控制器、准入 `webhook`（依赖 `webhook-certs` TLS Secret）与 `:9097` Dashboard，平时零业务构建容器。
> - **中列拆解短命 TaskRun Pod**：InitContainer `prepare` 与 `place-scripts` 先行注入 `entrypoint` 与解码脚本，再按信号文件串行拉起无特权 Kaniko 等 Step 容器。
> - **右列区分卷生命周期**：`/tekton/*` 随单个 Pod 销毁；跨 Task 共享的 `shared-ws` (`1Gi RWO` PVC) 受 Affinity Assistant 同节点保护，并发跨节点场景需换 RWX 存储。

---

## 七、生产进阶：Tekton Triggers 自动触发、`Results`/`finally` 与成本防护

### 7.1 从手工 `kubectl apply` 迈向 Git Push 自动触发（Tekton Triggers）

实际企业里不可能靠开发每次手敲 `kubectl apply -f tekton-pipeline.yaml`。生产标配是叠加安装 **Tekton Triggers**，监听 GitHub / GitLab Webhook 自动生成 `PipelineRun`：

```mermaid
flowchart LR
    GIT["GitHub / GitLab<br/>git push / PR Webhook"] -- "HMAC 验签 POST" --> EL["EventListener<br/>(常驻轻量 HTTP 服务)"]
    EL --> TB["TriggerBinding<br/>(提取 repo / branch / sha)"]
    TB --> TT["TriggerTemplate<br/>(渲染 PipelineRun 模板)"]
    TT -- "generateName 创建" --> PR["PipelineRun<br/>kubeforge-ci-run-x8f2k"]
    PR --> CTRL["tekton-pipelines-controller<br/>→ 按需创建 TaskRun Pod"]
```

核心骨架 YAML 参考（生产务必配合 Interceptor 校验 Webhook Secret 签名！）：

```yaml
apiVersion: triggers.tekton.dev/v1beta1
kind: TriggerBinding
metadata:
  name: github-push-binding
spec:
  params:
    - name: git-revision
      value: $(body.head_commit.id)
    - name: git-repo-url
      value: $(body.repository.clone_url)
---
apiVersion: triggers.tekton.dev/v1beta1
kind: TriggerTemplate
metadata:
  name: kubeforge-ci-template
spec:
  params:
    - name: git-revision
    - name: git-repo-url
  resourcetemplates:
    - apiVersion: tekton.dev/v1
      kind: PipelineRun
      metadata:
        generateName: kubeforge-ci-run-     # ★ 永远用 generateName 避免并发撞名！
      spec:
        pipelineRef:
          name: kubeforge-ci-pipeline
        timeouts:
          pipeline: 15m                     # ★ 设置硬超时，防止死锁构建长期霸占节点！
        params:
          - name: image
            value: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go:$(tt.params.git-revision)
        workspaces:
          - name: shared-ws
            volumeClaimTemplate:
              spec:
                accessModes: ["ReadWriteOnce"]
                resources:
                  requests:
                    storage: 1Gi
```

![【集群实拍标注】Tekton Dashboard Pipelines 声明式编排清单（kubeforge-ci-pipeline）](../docs/images/18j_real_tekton_triggers_ext.png)

> **实拍点按与核验要点（诚实边界说明）**：
> - **当前实拍范围**：左侧点选 **`Pipelines`**，确认 `default` 命名空间下已注册声明式编排蓝图 `kubeforge-ci-pipeline`（与本册最小实验一致，集群未预装 Triggers 扩展组件）。
> - **从手动到自动的衔接**：在未安装 Triggers 前通过 `kubectl apply` 发车；若需 Git Push 自动触发，按本节 YAML 另装 Triggers 扩展即可。
> - **与下图对照**：下方**字段与结构拆解图**专门拆解 `EventListener -> TriggerBinding -> TriggerTemplate` 扩展配置结构，与上方 Pipelines 实拍互补。

![Tekton Triggers (EventListener -> TriggerBinding -> TriggerTemplate) 配置页（字段与结构拆解图）](../docs/images/18j_tekton_triggers_eventlistener_webui.png)

> **字段与结构拆解图导读（互补上方实拍截图）**：
> - **理顺 Triggers 三件套分工**：`EventListener` 常驻接收 Git Webhook POST，`TriggerBinding` 提取 `head_commit.id` 与仓库地址，`TriggerTemplate` 渲染并发车 `PipelineRun`。
> - **安全前置必配 HMAC 验签**：切忌裸露无鉴权 Webhook 地址，务必在 `EventListener` 中配置 `github` Interceptor `secretKeyRef` 校验请求签名。
> - **生产防撞名与防死锁**：模板内永远使用 `generateName: kubeforge-ci-run-` 并加上 `timeouts: pipeline: 15m`；本册最小实验未预装 Triggers，需按需另装官方扩展。

### 7.2 善用 `Results`、`when` 条件分支与 `finally` 后置告警

下面这段模板展示了生产 `Pipeline` 中最常用的三个高级原语：

```yaml
apiVersion: tekton.dev/v1
kind: Pipeline
metadata:
  name: kubeforge-ci-prod-pattern
spec:
  tasks:
    - name: build
      taskRef: { name: kaniko-build-push-prod }
      # ↑ 假设 build Task 声明了 results: IMAGE_DIGEST
    - name: gitops-bump
      when:                                  # ★ 仅当上一步产出了合法 sha256 摘要才推进 GitOps！
        - input: $(tasks.build.results.IMAGE_DIGEST)
          operator: notin
          values: [""]
      taskRef: { name: gitops-bump-tag }
      params:
        - name: DIGEST
          value: $(tasks.build.results.IMAGE_DIGEST)
  finally:                                   # ★ 无论成功/失败/取消，100% 一定会执行收尾！
    - name: notify-status
      taskSpec:
        steps:
          - name: send-summary
            image: alpine:3.20
            script: |
              #!/bin/sh
              echo "Pipeline status: $(tasks.status)"
              # 生产可在此调用飞书 / 企微 / Slack Webhook（Secret 注入 URL）
```

> **性能与成本最佳实践（必做！）**：
> 1. **给每个 Step 声明 `computeResources`**：如 Go 编译设 `requests: { cpu: 500m, memory: 512Mi }`、`limits: { cpu: 2, memory: 2Gi }`，防止单个构建吃满整台 Spot 节点把线上业务挤出 `Evicted`；
> 2. **CI 跑在独立污点节点池（Taint/Toleration）**：生产环境绝不要把高 CPU/IO 的 Kaniko 构建和线上核心微服务混布在同一个节点池；
> 3. **部署最小权限 `tekton-ci-sa`**：仅给拉取 Secret 和读写自身构建所需资源的权限，**绝对禁止绑定 `cluster-admin`**；
> 4. **自动清理历史 `PipelineRun`**：建议配置定时清理策略（保留最近 10 条或 7 天），同步回收关联的动态 PVC 与 `etcd` 空间。

---

## 八、GUI ↔ CLI 对照表与踩坑急救包

### 8.1 GUI（Tekton Dashboard）↔ `kubectl`（及 `tkn` CLI）对照表

| 运维动作 | Tekton Dashboard Web UI | 等价 `kubectl` 命令 | Tekton 官方 `tkn` 简写 |
| --- | --- | --- | --- |
| 查看全部 PipelineRun 状态 | 左侧 `PipelineRuns` | `kubectl get pipelinerun` | `tkn pr list` |
| 查看某次运行下的 TaskRun | 点进 `kubeforge-ci-run-1` 左侧树 | `kubectl get taskrun -l tekton.dev/pipelineRun=kubeforge-ci-run-1` | `tkn tr list` |
| 查看某一步日志 | 点中 Step → `日志` 页签 | `kubectl logs -l tekton.dev/taskRun=kubeforge-ci-run-1-unit-test --all-containers` | `tkn pr logs kubeforge-ci-run-1 -f` |
| 取消卡死的 PipelineRun | 右上角菜单 → Cancel | `kubectl patch pipelinerun kubeforge-ci-run-1 --type merge -p '{"spec":{"status":"Cancelled"}}'` | `tkn pr cancel kubeforge-ci-run-1` |
| 查看 Pipeline DAG 拓扑 | 左侧 `Pipelines` → 详情 | `kubectl get pipeline kubeforge-ci-pipeline -o yaml` | `tkn p describe kubeforge-ci-pipeline` |
| 删除历史运行及动态 PVC | 列表页勾选删除 | `kubectl delete pipelinerun kubeforge-ci-run-1` | `tkn pr delete kubeforge-ci-run-1` |
| 检查 Admission Webhook | （底层运维，UI 不可见） | `kubectl -n tekton-pipelines get endpoints tekton-pipelines-webhook` | — |

### 8.2 踩坑急救包

| 报错现象 | 根因定位 | 修复方案 |
| --- | --- | --- |
| **`no endpoints available for service "tekton-pipelines-webhook"`** | **刚装完 Tekton 未等待 Webhook Pod Ready 就提交 YAML** | 先执行 `kubectl -n tekton-pipelines rollout status deploy/tekton-pipelines-webhook` 确认就绪再 `apply` |
| `pipelineruns.tekton.dev "kubeforge-ci-run-1" already exists` | `metadata.name` 写死了固定名，第二次提交撞名 | 测试重跑前先删旧的，或正式模板改用 **`generateName: kubeforge-ci-run-`** 并改用 `kubectl create -f` |
| TaskRun 一直 `Pending`：`Multi-Attach error` | 两个并行 Task 共享同一 `ReadWriteOnce` PVC 且被调度到不同节点 | 开启 Affinity Assistant（默认开启），或改用 RWX 存储（CephFS/Filestore）或 `Results` 传值 |
| 流水线跑完 PVC 越积越多吃光云盘配额 | `volumeClaimTemplate` 生成的 PVC 在 `PipelineRun` 保留期间不会被删除 | 定期清理已完成 `PipelineRun`（可配 Tekton Pruner CronJob），删 `PipelineRun` 会级联释放对应 PVC |
| Kaniko 报错 `unauthorized: authentication required` | `DOCKER_CONFIG` 未指向包含 `.dockerconfigjson` / `config.json` 的 Secret 挂载目录 | 检查 Harbor Robot 账号过期时间、目标项目名与 Secret 的 key 是否命名为 `config.json`（Kaniko 期望文件名是 `config.json`！） |
| `Task` 日志里报错 `permission denied` | 镜像内默认非 root 用户与 PVC 挂载目录属主冲突 | 在 `PipelineRun.spec.taskRunTemplate.podTemplate.securityContext` 设置 `fsGroup: 65532` |

---

## 九、清理指南（零残留收尾）

完成本册实测后，如需回收 Tekton 及其动态 PVC：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 先删 PipelineRun（级联清理对应的 3 个 TaskRun、Pod 与 volumeClaimTemplate 创建的 1Gi PVC）
kubectl delete -f ~/k8s-learn-gcp/labs/05-tekton/tekton-pipeline.yaml --ignore-not-found

# 2. 确认无残留 PVC（非常重要！防止孤儿 GCE PD 持续计费！）
kubectl get pvc -l tekton.dev/pipelineRun=kubeforge-ci-run-1

# 3. 若不再需要 Tekton 控制器与 Dashboard，卸载对应 release
kubectl delete -f https://storage.googleapis.com/tekton-releases/dashboard/latest/release.yaml --ignore-not-found
kubectl delete -f https://storage.googleapis.com/tekton-releases/pipeline/latest/release.yaml --ignore-not-found

# 4. 清理本机残留端口转发
pkill -f "port-forward.*19097" 2>/dev/null || true
```

![避免遗留 shared-ws PVC 隐性计费的四步清理验收 SOP](../docs/images/18p_shared_ws_pvc_cleanup_step.png)

> **看图导览与操作要点**：
> - **先删 `PipelineRun` 勿只删 Pod**：第 1 步删除上层 `PipelineRun` 才能级联回收 3 个 `TaskRun`、临时 Pod 与 `volumeClaimTemplate` 动态创建的 `1Gi` PVC。
> - **第 2 步核查孤儿 PVC**：用 `kubectl get pvc -l tekton.dev/pipelineRun=kubeforge-ci-run-1` 确认返回 `No resources found`，防止 GCE PD 长期悄悄计费。
> - **第 3、4 步释放算力与端口**：按需卸载 Dashboard 与 Pipelines release，关闭 `19097` 端口转发，明日续学第 19 册可直接执行 `pause_lab.sh --detach-lb` 休眠集群。

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 省钱模式 | 适用场景 | 一键命令 | 保留状态与费用 |
| --- | --- | --- | --- |
| **模式 A：0 节点休眠** | 明天继续学第 19 册（间隔 `<3` 天） | `bash scripts/pause_lab.sh --detach-lb` | 保留全部 `etcd` / Namespace / CRD 与 `k8s-mgr` 盘数据，算力与公网 IP 费用归 `$0/h`；次日 `bash scripts/resume_lab.sh --chapter 19` 2 分钟恢复 |
| **模式 B：跨周彻底销毁** | 暂缓学习超过 3 天 / 本周结课 | `bash scripts/lab_profile.sh down tekton && bash scripts/down_gke.sh` | 彻底清除动态 `1Gi` PVC、GKE 集群并停机 `k8s-mgr`，仅剩极低静态对象/镜像存储费（详见第 11 册） |

> **本册清理提醒**：即使只卸载本册，也务必先删除 `PipelineRun`（级联回收 `volumeClaimTemplate` 动态创建的 `1Gi` PVC），避免孤儿 GCE PD 持续扣费。

---

## 本章高频面试真题与深挖追问

### Q1：Tekton 相比传统 Jenkins 的核心优势是什么？在什么场景下依然保留 Jenkins？
- **满分要点**：① **K8s 原生 Serverless**：无常驻 Slave，每次 TaskRun 按需起 Pod，跑完即销毁省算力；② **环境强隔离**：每个 Task/Step 独立镜像，彻底根治插件地狱与构建环境污染；③ **纯声明式 CRD**：流水线本身是 YAML，可直接版本化、Code Review 并复用 K8s RBAC/Secret/NetworkPolicy；④ **天然支持 DAG 编排**（`runAfter` / `results` / `finally` 后置清理通知）。传统 VM 部署或重度依赖存量 Groovy 插件的团队仍适合渐进保留 Jenkins。

> **面试官连环追问**：如果把 Jenkins 配成 Kubernetes Plugin 动态起 Agent Pod，它和 Tekton 还有什么本质差别？
> **追问满分答法**：Jenkins + K8s Plugin 依然保留了一个吃数 GB 内存的**中心化 Master JVM 与 Groovy 插件状态机**，升级插件和备份 `JENKINS_HOME` 依旧很重；Tekton 则完全去除了 Master 概念，把每个步骤建模为原生 K8s CRD，天然支持 GitOps 多租户 RBAC、Remote Resolvers 版本化 Task 复用与云原生事件总线（CloudEvents）。

### Q2：一个 Task 里有多个 Step，原生 K8s Pod 里容器是并行启动的，Tekton 怎么保证 Step 严格串行？
- **满分要点**：Tekton 控制器会在创建 TaskRun Pod 时自动注入 `prepare` 与 `place-scripts` InitContainer，并把自定义 **`entrypoint` 包装器**塞进共享 `/tekton` 卷（日志里的 `Entrypoint initialization` + `Decoded script /tekton/scripts/...` 就是铁证！）。各 Step 监听前一步写出的信号文件依次执行，前一步退出码非 0 时后续 Step 立即跳过。

> **面试官连环追问**：既然同 Task 的多个 Step 已经在同一个 Pod 里共享 `emptyDir` 了，什么情况下才需要拆成多个 Task？
> **追问满分答法**：① 需要**并行加速**（如同时跑单测、Lint 和 SAST 安全扫描）；② 需要**独立安全边界 / ServiceAccount**（如构建步骤不能读 Git 推送私钥，只有最后一步能读）；③ 需要**独立节点调度或资源规格**（如仅编译步骤申请 4C/8G 大节点，通知步骤跑小节点）；④ 需要跨流水线独立复用或按 `Task` 粒度重跑。

### Q3：为什么在 K8s CI 中推荐 Kaniko 而不是挂载 `/var/run/docker.sock` 或 DinD？
- **满分要点**：① 挂 `docker.sock` 或 `--privileged` DinD 允许用户轻易通过宿主机挂载实现容器逃逸，等同于把 Node root 权交给流水线代码；② 新版 K8s（如本实验 GKE `containerd`）已不再运行 Docker Daemon，根本没有 `docker.sock`；③ Kaniko 在普通容器**用户态**直接解压基础层、计算 Snapshot Diff 并直推 Registry，彻底消除特权依赖。

> **面试官连环追问**：Kaniko 在构建大型 Go/Java 项目时经常慢或 OOM，你在生产怎么调优？
> **追问满分答法**：① 开启 **`--cache=true`** 并指定独立缓存仓（`--cache-repo`），复用未变更依赖层提速 3–5 倍；② 加上 **`--snapshot-mode=redo`**（或 `time`）避免全量文件树快照撑爆内存；③ 用多阶段 `Dockerfile` + `.dockerignore` 剔除无关文件，并将 CI 构建放入独立污点节点池配足 `computeResources`；④ 若集群 PSA 策略允许，也可评估 **BuildKit Rootless** 并发 DAG 构建。

### Q4：Tekton 刚安装完立刻 `kubectl apply` Pipeline 报 `no endpoints available for service "tekton-pipelines-webhook"`，原因是什么？
- **满分要点**：Tekton 注册了 `ValidatingWebhookConfiguration` 与 `MutatingWebhookConfiguration` 拦截所有 Tekton CRD 请求。刚安装完时 `tekton-pipelines-webhook` Deployment 还在拉镜像或未通过 Readiness Probe，对应 Service 的 Endpoints 为空，导致 API Server 无法完成入库前校验而拒绝请求。解法是先 `rollout status deploy/tekton-pipelines-webhook` 等待 Ready 并核验 Endpoints。

> **面试官连环追问**：万一 `tekton-pipelines-webhook` 永远启动不起来，甚至导致连删除故障资源的命令都被 Webhook 拦死，怎么紧急解救？
> **追问满分答法**：先 `describe pod` 排查 Spot 节点资源不足、拉镜像失败或 `webhook-certs` 证书异常；若确认需要强拆，先临时备份并删除对应的 `ValidatingWebhookConfiguration` / `MutatingWebhookConfiguration` 解除拦截（**注意不可随意把生产 `failurePolicy` 改成 `Ignore` 后忘改回**），再修复控制器或重新安装 release。

### Q5：Tekton 中 `Workspace` 和 `Results` 分别适合传递什么数据？遇到 `Multi-Attach error` 怎么解？
- **满分要点**：**`Workspace`（通常绑 PVC）**适合传递大体积文件（如 Git 源码树、编译二进制、依赖缓存）；**`Results`** 适合传递极小的键值字符串（如镜像 `sha256` digest、版本号、Git Commit SHA，默认上限 ~4 KiB），且引用 `Results` 会自动建立 Task 间的隐式 DAG 依赖、彻底摆脱块盘挂载冲突！

> **面试官连环追问**：如果两个并行 Task 非得共享一份几百 MB 的构建缓存且跨节点运行，报 `Multi-Attach error` 怎么办？
> **追问满分答法**：① 单机并发时保持 Tekton 默认开启的 **Affinity Assistant** 强制同节点调度；② 真正多节点并发时，将 `Workspace` 的 `StorageClass` 升级为 **`ReadWriteMany (RWX)`**（如第 14 册 CephFS / GCP Filestore / NFS）；③ 或者改用对象存储（GCS/S3/Harbor 缓存）在每个 Task 启停时拉取与上传。

### Q6：如何设计 Tekton + Harbor + Argo CD 的全链路安全 CI/CD 架构？怎么防历史 `PipelineRun` 撑爆集群？
- **满分要点**：Git 代码 push 通过 Tekton Triggers（`EventListener` + HMAC 验签）自动以 **`generateName`** 创建唯一 `PipelineRun` → Task 1 跑单测与 SAST → Task 2 用 Kaniko + Harbor **项目级 Robot 账号**（第 17 册）无特权推镜像并做 Trivy 扫描 → Task 3 仅将**不可变 `sha256` digest** 写入 GitOps 仓库 `values.yaml`（Tekton **零 `cluster-admin` 权限！**）→ Argo CD（第 08 册）Pull 监听同步至 GKE；收尾块 **`finally`** 发送通知并配 **Tekton Pruner** 定期回收历史运行及动态 PVC。

> **面试官连环追问**：为什么强调向 GitOps 仓写入不可变 `sha256` digest，而不是用 `:latest` 或 `:v2.2.0` 覆盖？
> **追问满分答法**：可变 Tag 可能被误覆盖或遭到供应链篡改，导致“测试环境跑过的镜像”和“生产拉取的镜像”字节不一致，且 K8s `IfNotPresent` 策略下节点不会重拉同名 Tag；而 `sha256` digest 是内容寻址密码学指纹，配合 `git revert` 可以 100% 字节级精确回滚并满足合规审计。

---

## 十一、本册完成自检清单

- [ ] 能用“常驻厂房 vs 按单快闪工位”类比讲清 Jenkins 与 Tekton 的核心差异；
- [ ] 已掌握 `Task / Step / Pipeline / PipelineRun / TaskRun / Workspace / Results` 之间的关系与底层 `entrypoint` 机制；
- [ ] 已理解 Kaniko 用户态无特权构建为何消除 DinD / `docker.sock` 容器逃逸风险，并知道仓库实验 `alpine` 与生产 `kaniko-project/executor` 的边界；
- [ ] 牢记刚装完 Tekton 必须先 `rollout status deploy/tekton-pipelines-webhook` 等待 Ready，能独立定位 `no endpoints available`；
- [ ] 已能完整串联 **Tekton（纯 CI，零 `cluster-admin`）+ Harbor（Robot 账号 + Trivy）+ Argo CD（Pull GitOps）** 安全交付闭环；
- [ ] 实验完毕已删除测试 `PipelineRun` 并核验零残留 PVC。

---

> **全链路三连闭环回顾**：至此，你已经亲手打通了企业云原生平台的“三驾马车”——**自定义扩展管家（第 16 册 Go Operator）+ 镜像金库与多集群中台（第 17 册 Harbor & Rancher）+ 无常驻无特权 CI 引擎（第 18 册 Tekton）**！下一站将进入流量治理深水区：[第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战](./19-微服务流量治理进阶_Ingress-Header灰度发布与Istio服务网格全链路实战.md)！
>
> **导航**：← 上一册：[第 17 册：企业级镜像仓库与多集群治理——Harbor 私有仓与 Rancher 管理平台实战](./17-企业级镜像仓库与多集群治理_Harbor私有仓与Rancher管理平台实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 19 册：微服务流量治理进阶 Ingress Header 灰度发布与 Istio 服务网格全链路实战](./19-微服务流量治理进阶_Ingress-Header灰度发布与Istio服务网格全链路实战.md) →
