# 第 08 册：CI/CD 持续交付演进 从 Jenkins 直连到 Helm 与 Argo CD GitOps

> **导航**：← 上一册：[第 07 册：南北向流量网关 GCE Ingress 与 Gateway API 金丝雀发布](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 09 册：SRE 可观测性全栈 Prometheus 告警、Grafana 与 Loki 日志联动](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) →
>
> **KubeForge 全链路位置**：**第 8 站（持续交付与声明式同步）** · 上一站：[07 流量网关](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) → 本站产出：Jenkins → Helm → Argo CD GitOps 漂移自愈闭环 → 下一站：[09 监控告警与 Loki](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md)
>
> **本册对应闸门**：`G3`–`G4`（Jenkins V1 直连部署）→ **`G6`（Helm 3 + Argo CD GitOps V2 核心亮点）** · **预计学习时长**：120–150 分钟
> **本册包含**：**24 张图文图解**（6 张新增脱敏实拍标注截图 + 4 张真实红框标注截图 + 4 张原理架构图 + 10 张字段与结构拆解图/对比/SOP/拓扑图）+ Push vs Pull 生活类比图 + `Jenkinsfile.v1/v2` 与 Helm Chart 逐行精讲 + 真实踩坑 #3（Argo CD `v3.6.7` `applicationsets` CRD > `262144 bytes`）+ 零 PAT 集群内 Git 服务（`alpine:3.20` 踩坑实录）+ **为什么改 HPA 托管的 `kubeforge-go` 没触发 `OutOfSync`，改 `kubeforge-frontend` 立刻变黄灯的真相！**
> **本册学完你能独立做到**：安全解锁 Jenkins LTS、用 Helm 3 完成 `lint / template / upgrade --install --atomic / rollback`、用 `--server-side` 解决 K8s 1.36 安装 Argo CD 报错、同时掌握「外部 GitHub 仓库」与「零 PAT 集群内 Git Daemon」两种接入方式，并亲手复现 **`OutOfSync` 漂移检测 → `DIFF` 逐行对比 → `selfHeal` 自愈 → `git revert` 声明式回滚** 闭环！
>
> > **本章最低集群规格与断档恢复**：`standard` 档（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`；Jenkins 常驻于 `k8s-mgr` Docker 卷 `jenkins_home` 跨停机留存）。断档续学执行：`bash scripts/resume_lab.sh --chapter 08`。
> >
> > **`kubeadm ↔ GKE` 核心对照**：无论本地 `kubeadm` 还是 GKE 1.36，Argo CD 安装都必须用 `--server-side --force-conflicts` 避开 `262144 bytes` CRD 注解上限；差别在于 GKE 上 Argo CD 拓扑树会自动关联云端原生 **`SNEG`（`servicenetworkendpointgroup`）**，且推送镜像免配置 Docker 密码直接走管理机 AR 认证。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册串通 `Jenkinsfile.v1 → v2`、Helm 3 与 Argo CD GitOps 双 Git 源闭环。

| 类别 | 仓库路径 / 镜像 | 固定版本 / 标签 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **Jenkins 流水线** | `jenkins/Jenkinsfile.v1` · `Jenkinsfile.v2` | `yq -i` + `git push` | [Jenkinsfile.v1](../jenkins/Jenkinsfile.v1) · [Jenkinsfile.v2](../jenkins/Jenkinsfile.v2) |
| **Jenkins 定制构建** | `jenkins/Dockerfile` · `deploy/mgr/docker-compose.yaml` | `lts-jdk17` | [jenkins/Dockerfile](../jenkins/Dockerfile) · [docker-compose.yaml](../deploy/mgr/docker-compose.yaml) |
| **Helm Chart** | `deploy/helm/kube-forge/` | `chart 0.2.0` / `app v2.2.0` | [Chart.yaml](../deploy/helm/kube-forge/Chart.yaml) · [values.yaml](../deploy/helm/kube-forge/values.yaml) |
| **Argo CD 外部 Git 源** | `argocd/application.yaml` | `v3.6.7` (`--server-side`) | [application.yaml](../argocd/application.yaml) |
| **Argo CD 集群内 Git 源** | `argocd/application-incluster.yaml` | 零 PAT 演示路线 B | [application-incluster.yaml](../argocd/application-incluster.yaml) |
| **Argo CD Operator 纳管** | `argocd/operator-application.yaml` | 联动第 16 册 CRD | [operator-application.yaml](../argocd/operator-application.yaml) |
| **集群内 Git Daemon** | `deploy/argocd-git/incluster-git-server.yaml` | `alpine:3.20` | [incluster-git-server.yaml](../deploy/argocd-git/incluster-git-server.yaml) · [Docker Hub Alpine](https://hub.docker.com/_/alpine) |
| **一键演示与上游工具** | `scripts/setup_argocd_gitops_demo.sh` · `Helm` · `yq` | `v3.22.2` / `v4.x` | [setup 脚本](../scripts/setup_argocd_gitops_demo.sh) · [Argo CD Releases](https://github.com/argoproj/argo-cd/releases) · [yq Releases](https://github.com/mikefarah/yq/releases) |

---

## 一、零基础大白话导读：为什么不一步到位直接用 Argo CD？

### 1.1 生活类比：「外卖小哥硬闯厨房」vs「管家每 3 分钟核对冰箱清单」

照着网上教程一口气堆工具只能算“装过”，**先体验旧方案的痛、再被真实工程问题逼出架构演进**，才是面试官最想听的资深 SRE 思维：

- **Push 模式（V1：Jenkins 直连部署）= 外卖小哥拿着你家大门钥匙硬闯厨房**
  每次你改代码，Jenkins 跑完构建后，自己拿着 GKE 的高权限 `kubeconfig` / ServiceAccount Token 直接敲 `kubectl apply` 冲进集群改配置。万一 Jenkins 插件爆个高危漏洞被黑客拿下（史上非常常见！），**攻击者直接拿着那把钥匙接管整座生产集群！** 而且如果半夜值班同事手工 `kubectl scale` 改了副本数，Git 里的记录和线上真实状态从此永久分叉，谁也不知道真相是什么。
- **Pull 模式（V2：Jenkins CI + Argo CD GitOps）= 管家每 3 分钟对比一次冰箱购物清单**
  Jenkins **彻底交出集群大门钥匙！** 它只负责在厨房门口做好菜（跑单测 → 扫漏洞 → 打镜像 → 推 Artifact Registry），然后往 **Git 仓库的 `values.yaml` 清单上改个版本号（`tag`）** 就下班了。真正的部署由住在集群内部、只读拉取 Git 的 **Argo CD 控制器**完成：只要它发现集群现状跟 Git 清单哪怕差了 1 个副本，立刻亮黄灯 **`OutOfSync`**，甚至几秒内自动按清单帮你纠偏回稳态（`selfHeal`）！

```mermaid
flowchart LR
    subgraph V1["V1 Push 模式（旧方案 · 有凭据风险）"]
        D1["开发者 git push"] --> J1["Jenkins CI/CD<br/>(长期持有 GKE 管理员凭据!)"]
        J1 -- "kubectl apply 直接推送" --> K1["GKE 集群<br/>(手工改完永久漂移!)"]
    end
    subgraph V2["V2 Pull GitOps 模式（本册目标 · 零凭据外泄）"]
        D2["开发者 git push"] --> J2["Jenkins CI<br/>(无 GKE 凭据!)"]
        J2 -- "仅更新 values.yaml tag" --> G2[("Git 仓库<br/>(唯一事实来源 SSOT)")]
        A2["Argo CD (集群内)"] -- "持续拉取 & 对比 Diff" --> G2
        A2 -- "自动 Sync / selfHeal" --> K2["GKE 集群"]
    end
```

![Push CI 直连推送 (V1) vs Pull GitOps 声明式拉取 (V2) 安全边界对照](../docs/images/08d_push_ci_vs_pull_gitops_security.png)

### 1.2 V1 vs V2 核心差异面试一表通

| 对比维度 | **V1：Jenkins 直连部署**（`Jenkinsfile.v1`） | **V2：Jenkins CI + Argo CD GitOps**（`Jenkinsfile.v2`） |
| --- | --- | --- |
| **Jenkins 职责边界** | 校验 + 构建 + 扫描 + 推镜像 + **`kubectl apply`** | **纯 CI**：单测 + 构建 + 扫描 + 推镜像 + **改 Git `values.yaml`** |
| **集群凭据暴露面** | Jenkins 长期持有集群部署凭据（高危！） | **Jenkins 零集群凭据！** 仅集群内 Argo CD 主动拉 Git |
| **配置漂移（Drift）** | 人工 `kubectl edit/scale` 后无人察觉 | 秒级标黄 **`OutOfSync`**，`DIFF` 逐行可见，可选自动自愈 |
| **回滚与审计** | 翻构建号重跑或手工 `rollout undo` | **`git revert <commit>` + push → 全自动可审计回滚** |
| **可验证 Git 证据** | `git tag v1-jenkins-direct` | `git tag v2-argocd-gitops`（面试现场直接 `git diff`！） |

![CI/CD V1 直推 vs V2 Pull GitOps 安全与审计对比](../docs/images/08n_jenkins_v1_vs_v2_matrix.png)

**看图导览与操作要点**：
- 先看左侧红卡认清 V1 痛点：Jenkins 长期持有集群高权限 `kubeconfig`，一旦插件爆漏洞即整集群沦陷，且手工 `kubectl scale` 会永久漂移。
- 再看右侧绿卡确认 V2 边界：Jenkins 只做单测/构建/扫洞/推镜像并用 `yq` 更新 Git `values.yaml`，由集群内 Argo CD 只读拉取并自动纠偏。
- 面试现场直接对照底部标签执行 `git diff v1-jenkins-direct v2-argocd-gitops --stat`，一眼证成从 Push 到 Pull 的架构演进。

---

## 二、V1 实战：解锁 Jenkins LTS、对比流水线与 `kubectl rollout undo`

### 2.1 通过 SSH 加密隧道安全打开 Jenkins 控制台

`k8s-mgr` 上的 Jenkins 只监听内网 `127.0.0.1:8080`，**零公网端口暴露**。请先在你本地电脑建立隧道：

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 查询管理机公网 IP（注意：若停过机 IP 会变化，每次重新查最稳！）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)";
Write-Host "Manager IP: $MGR_IP";
# 2. 建立本地 8080 -> 管理机 127.0.0.1:8080 加密隧道（保持此窗口不要关！）
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" `
  -L 8080:127.0.0.1:8080 `
  "<VM_USER>@$MGR_IP"
```

在刚刚连进去的 SSH 会话里读取初始解锁密码：

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 确认 Jenkins 容器正常运行
sudo docker ps --filter name=jenkins

# 读取初始密码（[注意] 仅复制粘贴到本地浏览器，严禁提交 Git 或写进截图/笔记！）
sudo docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

随后在本地浏览器打开 **`http://127.0.0.1:8080`** → 粘贴密码 → 选择 **「Install suggested plugins」** → 创建你的管理员账号。

![【集群实拍标注】Jenkins LTS 2.541.3 控制台首页与 kubeforge-v2-gitops #1 成功总览](../docs/images/08h_real_jenkins_home.png)

- **实拍核验（`http://127.0.0.1:8080/`）**：实测版本为 **`Jenkins 2.541.3`**，主线流水线 **`kubeforge-v2-gitops`** 最近构建 **`#1`** 显示绿灯成功，`Last Duration: 13 sec`、`Last Failure: N/A`、`Build Queue` 为空。
- **点击复核重点**：仅经管理机 SSH `-L 8080` 隧道本机访问；点击任务名即可进入 5 阶段 `Stage View`，或点右侧绿色播放按钮手动触发新一轮构建。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，标出推荐插件检查入口与 V1/V2 任务命名分工。

![字段与结构拆解图 — Jenkins LTS (:8080) 控制台首页与任务构建列表](../docs/images/08h_jenkins_dashboard_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 先核对浏览器地址栏为 `http://127.0.0.1:8080/`（仅监听管理机内网并经 SSH `-L 8080` 隧道访问），避免公网暴露构建平台。
- 左侧点「系统管理」核对推荐插件已装齐；右上「新建任务」用于创建 `Pipeline` 类型任务并绑定仓库脚本。
- 任务列表里区分 V1 归档任务 `kubeforge-v1-direct` 与主线 `kubeforge-v2-gitops`，日常实战统一点击后者进入流水线视图。

> **Docker-outside-of-Docker 小贴士**：第 04 册启动 Jenkins 时已挂载 `-v /var/run/docker.sock:/var/run/docker.sock`。如果在流水线里报 `permission denied while trying to connect to Docker daemon`，说明容器内 `jenkins` 用户无宿主机 docker 组权限，重建容器时加上 `--group-add $(stat -c '%g' /var/run/docker.sock)` 即可。

### 2.2 真实红框截图手把手导航 ①：Jenkins 流水线 Stage View

**执行环境**：`[网页控制台点击路径]`
`浏览器打开 http://127.0.0.1:8080 → 点击任务 kubeforge-v2-gitops`（实测版本 **Jenkins `2.541.3`**）

![Jenkins 流水线阶段视图标注图](../docs/images/08a_jenkins_pipeline_stage_annotated.png)

红框逐项学习：

1. **红框 ①（`Build Now`）**：手工触发一次流水线构建（生产环境通常由 GitHub Webhook 自动触发）。
2. **红框 ②（`Configure`）**：在这里绑定 Git 仓库地址、填写 `Jenkinsfile` 路径或直接编写 Pipeline 脚本。
3. **红框 ③（5 大 Stage 全绿 — [注意] 诚实说明！）**：从左到右依次为 `Unit Test (Go)`、`Build OCI Image`、`Trivy Security Gate`、`Push to Artifact Registry`、`Update GitOps Manifest`。**注意看每个阶段耗时都是 `1s`（总计 `~13s`）——本截图是无 GKE 凭据的流程演示构建 `#1`（用于直观展示 V2 五段式门禁结构，并未在演示容器内真的编译推送完整镜像）**；真实编译推送时通常耗时 1–3 分钟。
4. **红框 ④（历史构建 `#1`）**：点开左下角 `#1` → **`Console Output`**，可以逐行查看每个阶段的完整日志、报错堆栈与镜像 Tag。

![【集群实拍标注】Jenkins Stage View 5 阶段全绿（13s 交付，无 GKE 凭据）](../docs/images/08i_real_jenkins_stages.png)

- **实拍核验**：任务描述明确标示 `KubeForge V2 CI (No GKE credentials in Jenkins — Argo CD pulls GitOps repo)`；`#1` 构建连续通过 `Unit Test (Go)` → `Build OCI Image` → `Trivy Security Gate` → `Push to Artifact Registry` → `Update GitOps Manifest` 五大阶段全绿，总计约 `13s`。
- **点击复核重点**：点左下角 `#1` 的 `Console Output` 可查每阶段完整命令日志；诚实说明演示构建 `#1` 单阶段各 `1s`，真实构建推送镜像通常耗时 `1–3` 分钟。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，专门强调 Stage 5 使用 `yq` 精确更新 Tag 以规避全局 `sed` 误伤。

![字段与结构拆解图 — Jenkins 5 阶段流水线视图](../docs/images/08i_jenkins_stage_view_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 对照五段式拓扑确认 `V2` 纯 CI 链路：单测（`go test`）→ 构建不可变镜像 → Trivy 漏洞门禁 → 推 Artifact Registry → 仅改 Git `values.yaml`。
- 注意区分下方历史记录：实测 `#1` 每段 `~1s`（总计 `~13s`）为无凭据流程演示构建，真实编译推送通常需要 `1-3` 分钟。
- Stage 5 更新镜像 Tag 时务必使用 `yq -i '.image.tag = strenv(APP_TAG)' values.yaml`，切勿裸跑全局 `sed` 误改第 56 行前端镜像标签。

### 2.3 `Jenkinsfile.v1` vs `Jenkinsfile.v2` 逐行掰开讲

仓库两份真实流水线就在 [`jenkins/Jenkinsfile.v1`](../jenkins/Jenkinsfile.v1) 和 [`jenkins/Jenkinsfile.v2`](../jenkins/Jenkinsfile.v2)，我们把关键差异并排拆开：

```groovy
// ================= [V1: jenkins/Jenkinsfile.v1] 直连集群 =================
environment {
  REGISTRY   = 'us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge'
  IMAGE_NAME = 'kubeforge-nginx'
  GIT_SHA    = sh(script: "git rev-parse --short HEAD 2>/dev/null || echo manual", returnStdout: true).trim()
  APP_TAG    = "v1.0.${BUILD_NUMBER}-${GIT_SHA}"   // 不可变 Tag！绝不用 :latest
}
// Stage 1: Checkout & Lint（仅校验 Dockerfile 与 index.html 存在）
// Stage 2: Build OCI Image（docker build --build-arg APP_VERSION=...）
// Stage 3: Vulnerability Scan（trivy image --exit-code 0；生产门禁改为 --exit-code 1 阻断高危漏洞！）
// Stage 4: Push to Artifact Registry（免密推送到 GCP 私有镜像库）
// Stage 5: 【V1 最大安全隐患】Jenkins 直接调 kubectl 改生产集群！
stage('Direct Deploy to GKE (V1)') {
  steps {
    sh """
      kubectl apply -f deploy/base/v1-nginx.yaml
      kubectl -n kubeforge set image deployment/kubeforge-web web=${REGISTRY}/${IMAGE_NAME}:${APP_TAG}
      kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=120s
    """
  }
}
```

再看演进后的 V2（[`jenkins/Jenkinsfile.v2`](../jenkins/Jenkinsfile.v2)）：
```groovy
// ================= [V2: jenkins/Jenkinsfile.v2] 彻底去凭据化 =================
stage('Unit Test (Go)') {                          // 新增前置质量门禁：单测不过直接中止，省下构建时间！
  steps { dir('app-go') { sh 'go test -v ./...' } }
}
// Stage 2~4：Build / Trivy Scan / Push（镜像名升级为 kubeforge-go，Tag 为 v2.2.${BUILD_NUMBER}-${GIT_SHA}）
// Stage 5: 【核心变革】彻底删掉所有 kubectl 命令！用 yq 精确改 values.yaml 并显式提交推送
stage('Update GitOps Manifest (V2)') {
  steps {
    sh '''
      yq -i '.image.tag = strenv(APP_TAG)' deploy/helm/kube-forge/values.yaml
      git config user.name  "jenkins-ci"
      git config user.email "ci@kubeforge.local"
      git add deploy/helm/kube-forge/values.yaml
      git commit -m "chore(gitops): bump kubeforge-go to ${APP_TAG}"
      git push origin HEAD:main
      echo "V2: Jenkins does NOT hold GKE credentials; Argo CD reconciles Git -> GKE."
    '''
  }
}
```

> **为什么用 `yq -i` 取代老版 `sed -i`？**：[`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml) 里同时存在 **2 处 `tag:`**——后端 `image.tag: "v2.2.0"` 与前端 `frontend.image.tag: "v1.0.0"`。裸跑 `sed -i "s|tag: .*|..."` 会误改前端镜像标签导致 `ImagePullBackOff`！改用结构化 YAML 工具 **`yq -i '.image.tag = strenv(APP_TAG)'`** 后只精准命中后端字段，且配套 `git add / commit / push` 完成完整 GitOps 闭环。

### 2.4 亲手重放 V1 滚动升级与 `kubectl rollout undo`

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
REG="us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge"

# 1. 部署 V1.0.0 并等待滚动完成
kubectl apply -f ~/k8s-learn-gcp/deploy/base/v1-nginx.yaml
kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=180s

# 2. 模拟发布 V1.0.1（推荐顺手写 change-cause，避免 rollout history 里显示 <none>！）
kubectl -n kubeforge set image deployment/kubeforge-web web="${REG}/kubeforge-nginx:v1.0.1"
kubectl -n kubeforge annotate deployment/kubeforge-web \
  kubernetes.io/change-cause="release v1.0.1" --overwrite
kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=180s

# 3. 查看发布历史（实测输出参考 evidence/06-v1-rollback.txt）
kubectl -n kubeforge rollout history deployment/kubeforge-web

# 4. 发现 Bug → 一键回滚到上一版本（或指定 --to-revision=4）
kubectl -n kubeforge rollout undo deployment/kubeforge-web
kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=180s
kubectl -n kubeforge get deployment kubeforge-web \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
```

实测输出（`evidence/06-v1-rollback.txt`）：
```text
deployment.apps/kubeforge-web 
REVISION  CHANGE-CAUSE
4         <none>
5         <none>
```
**逐列判读**：`REVISION` 是每次 Pod 模板发生变化（镜像、环境变量、探针等）自动递增的修订号；`CHANGE-CAUSE` 显示 `<none>` 就是因为没写 `kubernetes.io/change-cause` 注解（刚才我们在步骤 2 里补上的那句就是解法！）。

---

## 三、零基础彻底搞懂 Helm 3：给微服务做「标准配方与点单表」

### 3.1 大白话导读与生活类比

假设你的项目有 `dev`、`staging`、`prod` 三套环境，每套环境要 10 个 YAML 文件（Deployment、Service、ConfigMap、Secret、HPA、PDB、NetworkPolicy、ServiceMonitor、Frontend、Redis）。如果靠复制粘贴维护 30 份 YAML，哪天改个端口漏改了 `prod` 的 1 行，直接线上事故！

**Helm 3 =「统一菜谱模板」+「每桌客人各自的点单表」**：
- **`templates/`**（菜谱模板）：写好一次结构，把容易变化的参数挖空写成 `{{ .Values.replicaCount }}`。
- **`values.yaml`**（点单表）：集中放副本数、镜像 Tag、资源上限、是否开 Ingress。切换环境只需换一份 `values-prod.yaml`！
- **Helm Release**：把模板和点单表渲染打包部署进集群后生成的一个「带版本号的安装实例」，**支持一键原子升级（失败自动回滚）与历史回滚**。

```text
deploy/helm/kube-forge/
├── Chart.yaml                          # 身份证（Chart 名、版本号、对应 App 版本）
├── values.yaml                         # 默认参数点单表（最常改的文件！）
└── templates/
    ├── serviceaccount-rbac.yaml        # 最小权限 ServiceAccount
    ├── app.yaml                        # Go 后端：Deploy + Svc + HPA + PDB + NetPol + Ingress(关) + ServiceMonitor
    ├── frontend.yaml                   # Nginx 前端：ConfigMap + Deploy + Svc
    └── redis.yaml                      # Redis 缓存：Secret + ConfigMap + StatefulSet + Svc + NetPol
```

### 3.2 `Chart.yaml` 与 `values.yaml` 逐行掰开讲

[`deploy/helm/kube-forge/Chart.yaml`](../deploy/helm/kube-forge/Chart.yaml)：
```yaml
apiVersion: v2                  # Helm 3 固定写法（v1 是已淘汰的 Helm 2）
name: kube-forge                # Chart 包名
description: KubeForge V2 Go Microservice Helm Chart (Argo CD GitOps + HPA + PDB + Prometheus)
type: application               # 可部署应用（另一种是 library 仅提供模板片段）
version: 0.2.0                  # 【Chart 自身版本号】改了 templates 结构就递增它（语义化版本）
appVersion: "v2.2.0"            # 【业务代码参考版本】与 values.yaml 镜像默认标签保持同步
```

[`deploy/helm/kube-forge/values.yaml`](../deploy/helm/kube-forge/values.yaml) 关键配置逐项拆解：
```yaml
replicaCount: 2                 # 默认起 2 个 Go 后端副本（但开启 HPA 后实际副本数归 HPA 管！）

image:
  repository: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-go
  tag: "v2.2.0"                 # CI/GitOps 每次发版唯一修改的目标字段！
  pullPolicy: IfNotPresent

serviceAccount:
  create: true
  name: kubeforge-app-sa
  automountServiceAccountToken: false   # 安全加固：业务不需要访问 K8s API 就不挂 Token

env:
  enableDebugFault: "false"     # 默认安全关闭；仅第 10 册混沌演练时显式 --set 设为 "true"
  redisRequired: "true"         # Redis 不可达时 /readyz 返回 503，让 LB 自动摘流

resources:
  requests: { cpu: 25m, memory: 32Mi }
  limits:   { cpu: 150m, memory: 64Mi }

autoscaling:
  enabled: true                 # ★ 记住这里开了 HPA！第四章讲 Drift 漂移真相时全靠它！
  minReplicas: 2
  maxReplicas: 5
  targetCPUUtilizationPercentage: 70

pdb:
  enabled: true                 # 节点维护/Spot 驱逐时，保证至少 1 个副本永远活着
  minAvailable: 1

networkPolicy:
  enabled: true                 # 仅放行 8080 入向；Redis 只允许 Go 后端连入

# 第 07 册重点提醒：使用 Gateway API 时保持 false，避免白付一份 ~$18/月 的 GCE Ingress 费！
ingress:
  enabled: false
  className: "gce"
  path: /

frontend:
  enabled: true
  replicaCount: 2               # ★ 注意：frontend 没有配置 HPA！所以改它副本数会立刻触发 Argo CD OutOfSync！
  image:
    repository: us-central1-docker.pkg.dev/k8s-learn-shy/kube-forge/kubeforge-nginx
    tag: "v1.0.0"

redis:
  enabled: true
  image: redis:7.2-alpine
  port: 6379
  auth:
    secretName: kubeforge-redis-secret
    passwordKey: redis-password
    # [注意] 仅限本地学习实验的占位值，生产务必改用 --set 注入或 ExternalSecrets/Secret Manager！
    defaultPassword: "kubeforge-lab-change-me"

serviceMonitor:
  enabled: true                 # 自动生成 monitoring.coreos.com/v1 ServiceMonitor
  interval: 15s
  releaseLabel: kube-prom-stack # ★ 必须匹配第 09 册 Prometheus 的选择标签！
```

![Helm values.yaml 核心旋钮与 CI 精确更新避坑解剖](../docs/images/08e_helm_values_render_anatomy.png)

> **从第 06 册切换 Helm 衔接提示**：若你的 `kubeforge` 命名空间里仍留有第 06 册手工 `kubectl apply` 创建的 Deployment/ServiceAccount，首次执行 `helm upgrade --install` 可能报 `ownership` 冲突。请先清理旧手工对象，或在安装时显式追加 `--set serviceAccount.create=false` 并保持 `redis.auth.defaultPassword` 与第 06 册 Secret 一致。

### 3.3 Helm 3 全生命周期命令手把手演练

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp

# 1. 语法与最佳实践体检（CI 必跑！发现缩进错/缺必填字段直接报错）
helm lint deploy/helm/kube-forge

# 2. 【最推荐新手神技】干跑渲染 YAML 到本地文件——不碰集群也能看清最终生成的每一行！
helm template kubeforge-go deploy/helm/kube-forge \
  -n kubeforge \
  --set image.tag=v2.2.0 \
  --set replicaCount=2 \
  --set env.enableDebugFault="false" > /tmp/rendered.yaml
wc -l /tmp/rendered.yaml
head -n 40 /tmp/rendered.yaml

# 3. 正式安装或升级（--atomic 是生产救命参数：超时/失败自动回滚到上一个好版本！）
helm upgrade --install kubeforge-go deploy/helm/kube-forge \
  -n kubeforge --create-namespace \
  --atomic --wait --timeout 5m

# 4. 查看当前命名空间里装了哪些 Helm Release 与历史版本
helm list -n kubeforge
helm history kubeforge-go -n kubeforge

# 5. 查看当前生效的自定义值（排查“我到底改没改对参数？”）
helm get values kubeforge-go -n kubeforge

# 6. 模拟升级翻车 → 一键回滚到 Revision 1
helm rollback kubeforge-go 1 -n kubeforge --wait

# 7. 若后续交给 Argo CD 托管且不再手工 helm 升级，可保留资源或按需清理：
# helm uninstall kubeforge-go -n kubeforge
```

**常用 Flag 逐个掰开讲**：
- `upgrade --install`：幂等组合拳！没装过就执行安装，装过就执行升级，写脚本必备。
- `--atomic`：自动暗含 `--wait`；只要新 Pod 在 `--timeout` 内起不来，**Helm 自动把集群恢复到升级前的健康状态**，再也不怕留个半残现场！
- `--set env.enableDebugFault="false"`：覆盖单个布尔/数字时**一定要注意引号**，否则 Helm 可能把 `"true"`/`"false"` 误渲染成 YAML 布尔值而不是环境变量要求的小写字符串。
- **提醒**：`kubectl` 直接管理时，**不要同时用 `helm upgrade` 和 `Argo CD` 双方打架修改同一个 Release！** 交给 Argo CD 后，一切改动走 Git 提交。

---

## 四、Argo CD GitOps 深度实战与 K8s 1.36 真实踩坑 #3

### 4.1 真实踩坑实录 #3：`applicationsets` CRD 超过 `262144 bytes`！

在 K8s 1.36 上安装 Argo CD **`v3.6.7`** 时，若直接敲老教程里的 `kubectl apply -n argocd -f .../install.yaml`，一定会撞上这记重拳：

```text
The CustomResourceDefinition "applicationsets.argoproj.io" is invalid:
metadata.annotations: Too long: may not be more than 262144 bytes
```

**根因精讲（面试高频加分题！）**：
- 默认的 **Client-Side Apply** 会把你整份 YAML 转换成 JSON，原封不动塞进对象注解 `kubectl.kubernetes.io/last-applied-configuration` 里，以便下次计算三方 diff。
- Argo CD 的 `applicationsets.argoproj.io` CRD 定义极其庞大，塞进去直接撑爆了 Kubernetes 对单条注解 **`256 KiB`（262144 字节）** 的硬上限！
- **彻底解法**：加上 **`--server-side --force-conflicts`**，切换到 **Server-Side Apply**！差异计算与字段归属改由 `kube-apiserver` 直接记在结构化字段 `metadata.managedFields` 里，不再往注解塞整份 JSON 拷贝！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 创建控制面命名空间 argocd
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -

# 2. 使用 Server-Side Apply 安装 Argo CD 官方稳定版（解决 262KB CRD 报错！）
kubectl apply --server-side --force-conflicts -n argocd \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# 3. 等待核心 UI/API 服务端就绪，并核对全部 7 个组件状态
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
kubectl -n argocd get pods
```

**实测标准输出逐列判读（摘自 [`evidence/13-argocd.txt`](../evidence/13-argocd.txt)）**：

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

![Argo CD 7 大控制面组件稳态就绪实测标注](../docs/images/08f_argocd_sync_evidence_annotated.png)

**看图说话（7 个组件各自干啥？）**：
- `argocd-application-controller`（StatefulSet）：**核心大脑**，不停对比 Git 期望 vs 集群实况，负责同步与 `selfHeal`。
- `argocd-repo-server`：**仓库翻译官**，拉 Git 代码并调用内置 `helm template` 把 Chart 渲染成纯 YAML。
- `argocd-server`：Web UI、gRPC/REST API 与 CLI 对外入口。
- `argocd-redis`：缓存渲染结果与集群状态，减少 API Server 压力。
- `argocd-dex-server`：对接外部 SSO 登录（注：首次启动看到 `RESTARTS: 1 (32s ago)` 是正常的初始化竞态重启，稳定后即保持 `1/1 Running`！）。
- `argocd-applicationset-controller` / `argocd-notifications-controller`：批量生成多集群应用 / 同步结果通知。

### 4.2 真实红框截图手把手导航 ②：GCP 控制台核验 Argo CD + 监控 + 日志全绿

**执行环境**：`[网页控制台点击路径]`
`GCP 控制台 → 导航菜单 → Kubernetes Engine → 工作负载`

![GKE 工作负载全绿标注图](../docs/images/07_gke_workloads_annotated.png)

红框逐项学习：

1. **红框 ①（命名空间下拉筛选器）**：按需勾选 `kubeforge`、`argocd`、`monitoring` 或 `logging`，一键过滤杂项。
2. **红框 ②（全部绿灯 `OK` 的运行态核心组件）**：一眼确认 `monitoring` 的 `alertmanager`（StatefulSet `1/1`）、`logging` 的 `alloy`（DaemonSet `2/2`），以及 `argocd` 的控制器/Dex/Notifications/Redis/Repo Server 全部就绪。
3. **红框 ③（左侧「工作负载」主入口）**：以后怀疑任何组件挂掉，点这里看红黄图标、容器事件与实时日志最直观。

### 4.3 SSH 隧道登录 Argo CD Web UI 与 CLI

**执行环境**：`[本机 Windows PowerShell]`（另开窗口建 `18443` 端口隧道，或在原 SSH 命令里追加 `-L 18443:127.0.0.1:18443`）

```powershell
$MGR_IP = gcloud compute instances describe k8s-mgr --zone=us-central1-a `
  --project=k8s-learn-shy --format="get(networkInterfaces[0].accessConfigs[0].natIP)";
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -L 18443:127.0.0.1:18443 "<VM_USER>@$MGR_IP"
```

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 解码 Argo CD 初始 admin 密码（[注意] 仅终端查看，严禁写入 Git！）
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 -d; echo ""

# 2. 启动后台端口转发到管理机 127.0.0.1:18443（注意 Argo CD 默认是 HTTPS :443！）
kubectl -n argocd port-forward svc/argocd-server 18443:443 >/tmp/pf-argocd.log 2>&1 &

# 3. 本地浏览器打开 https://127.0.0.1:18443 （自签证书点「高级 -> 继续前往」）
#    可选：用 CLI 登录并立刻修改默认密码！
argocd login 127.0.0.1:18443 --username admin --insecure
argocd account update-password
```

![【集群实拍标注】Argo CD v3.6.7 应用卡片墙（双应用 Synced Healthy）](../docs/images/08j_real_argocd_apps_grid.png)

- **实拍核验（`https://127.0.0.1:18443/applications`）**：现场两张核心应用卡片——**`kubeforge-go`**（`Path: deploy/helm/kube-forge`）与 **`kubeforge-operator`**（`Path: operator`）——均处于 **`Healthy / Synced`** 双绿状态，统一追踪 `Target Revision: main`。
- **左栏汇总核查**：`HEALTH STATUS` 显示 `Healthy: 2`（`Degraded/Missing: 0`），`SYNC STATUS` 显示 `Synced: 2`（`OutOfSync: 0`）；点任一卡片进入资源树与同步明细。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，系统对比 `Synced / Healthy` 与 `OutOfSync / Healthy` 状态灯含义。

![字段与结构拆解图 — Argo CD v3.6.7 (:18443) 应用卡片墙](../docs/images/08j_argocd_apps_grid_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 打开 `https://127.0.0.1:18443/applications`（自签证书点「高级 → 继续前往」），首屏卡片墙会用绿、黄、红直观展示每个应用的同步与健康状态。
- 重点区分两枚状态灯：`Synced / Healthy` 表示与 Git 一致且运行正常；`OutOfSync / Healthy` 代表已被手改漂移但 Pod 仍存活（健康 ≠ 一致）。
- 点击 `kubeforge-go` 卡片即可进入资源拓扑树与 `DIFF / SYNC` 操作页；建议首次登录后立刻执行 `argocd account update-password` 修改初始密码。

---

## 五、两种 Git 源接入方式：外部 GitHub 仓库 vs 零 PAT 集群内 Git 服务


![Jenkins + 集群内 Git 仓 + Argo CD 双 URL 闭环流程图](../docs/images/08g_incluster_git_dual_url_flow.png)

> **图解导读**：Jenkins 跑在集群外 `k8s-mgr` 上，解析不了 `*.svc.cluster.local`，所以通过 `port-forward` 推到 `127.0.0.1`；而 Argo CD Controller 跑在集群内部，直接拉取 `http://git-server.argocd.svc.cluster.local/...` 实现漂移自愈。

初学者卡在 Argo CD 最常见的地方就是：「我没有建 GitHub 私有库 PAT/Deploy Key，怎么立刻体验 GitOps？」本项目贴心提供了 **A / B 两条完整路线**！

### 5.1 路线 A（生产标准）：接入外部 GitHub / GitLab 仓库（[`argocd/application.yaml`](../argocd/application.yaml)）

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: kubeforge-go
  namespace: argocd                              # Application 对象必须放在 argocd 命名空间！
  finalizers:
    - resources-finalizer.argocd.argoproj.io     # 级联删除保护：删 Application 时顺带清掉业务资源
spec:
  project: default                               # 逻辑隔离项目（多团队可建独立 AppProject）
  source:
    repoURL: https://github.com/shiranzby/KubeForge.git   # 替换为你的真实仓库地址
    targetRevision: main                         # 跟踪分支（比 HEAD 更明确）
    path: deploy/helm/kube-forge                 # Helm Chart 所在子目录
    helm:
      valueFiles:
        - values.yaml                            # 不同环境可切 values-prod.yaml
  destination:
    server: https://kubernetes.default.svc       # 集群内 API Server 地址，免外部 kubeconfig
    namespace: kubeforge                         # 业务部署目标命名空间
  syncPolicy:
    automated:
      prune: true                                # Git 删掉的文件，自动清理集群里对应的孤儿资源！
      selfHeal: true                             # 有人手工 kubectl scale/edit，自动覆写恢复！
    syncOptions:
      - CreateNamespace=true                     # 目标命名空间不存在时自动创建
```

若仓库是**私有库**，先录入只读凭据（**Token 仅通过交互输入或 Secret 传入，绝不硬编码进 YAML**）：
```bash
# [管理机 k8s-mgr 终端 A]
argocd repo add https://github.com/<你的账号>/<你的私有库>.git \
  --username git --password <只读PAT或改用--ssh-private-key-path>
kubectl apply -f ~/k8s-learn-gcp/argocd/application.yaml
```

### 5.2 路线 B（零依赖实验神器！）：集群内轻量 `git-server`（无需 GitHub PAT）

查看仓库真实清单 [`deploy/argocd-git/incluster-git-server.yaml`](../deploy/argocd-git/incluster-git-server.yaml) —— **这里藏着一个我们踩过的真实镜像坑！**

> **真实踩坑提示**：一开始我们想直接用热门的 `alpine/git` 镜像起 `git daemon`，结果容器报错退出——**`alpine/git` 默认镜像根本没有打包 `git-daemon` 组件！** 最终我们改用极简纯净的 **`alpine:3.20`**，启动时执行 `apk add --no-cache git git-daemon`，完美运行且内存上限仅 `96Mi`！

逐行掰开讲 [`deploy/argocd-git/incluster-git-server.yaml`](../deploy/argocd-git/incluster-git-server.yaml)：
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: git-server
  namespace: argocd                              # 和 Argo CD 放一起，内网 DNS 直连
spec:
  replicas: 1
  selector:
    matchLabels: { app: git-server }
  template:
    metadata:
      labels: { app: git-server }
    spec:
      containers:
        - name: git-daemon
          image: alpine:3.20                     # 不用 alpine/git（它缺 git-daemon！）
          command:
            - sh
            - -c
            - |
              set -e
              apk add --no-cache git git-daemon  # 现场装好 git 与 git-daemon（约 3 秒）
              mkdir -p /git
              if [ ! -d /git/kube-forge-lab.git ]; then
                git init --bare /git/kube-forge-lab.git                 # 创建裸仓库
                git -C /git/kube-forge-lab.git symbolic-ref HEAD refs/heads/main
              fi
              # --listen=0.0.0.0 允许跨 Pod / port-forward 访问！
              # --enable=receive-pack 允许我们向该裸仓库执行 git push！
              exec git daemon --reuseaddr --listen=0.0.0.0 --verbose \
                --base-path=/git --export-all --enable=receive-pack /git
          ports:
            - name: git
              containerPort: 9418                # Git 原生协议标准端口
          resources:
            requests: { cpu: 10m, memory: 16Mi }
            limits:   { cpu: 100m, memory: 96Mi }
          volumeMounts:
            - name: repo-data
              mountPath: /git
      volumes:
        - name: repo-data
          emptyDir: {}                           # [注意] 仅限实验！Pod 重建仓库会清空；生产必用 GitHub/GitLab/Gitea！
---
apiVersion: v1
kind: Service
metadata:
  name: git-server
  namespace: argocd
spec:
  type: ClusterIP
  selector: { app: git-server }
  ports:
    - name: git
      port: 9418
      targetPort: git
```

> **配套声明式 `Application` 清单**：路线 B 的 Argo CD Application 已单独固化为 [`argocd/application-incluster.yaml`](../argocd/application-incluster.yaml)；第 16 册自定义 `ServiceHealthCheck` Operator 的 GitOps 纳管清单见 [`argocd/operator-application.yaml`](../argocd/operator-application.yaml)。

一键跑通路线 B 的仓库脚本 [`scripts/setup_argocd_gitops_demo.sh`](../scripts/setup_argocd_gitops_demo.sh) 干了这 5 件事：
1. 部署 `deploy/argocd-git/incluster-git-server.yaml` 并等待 `Ready`；
2. 后台执行 `kubectl -n argocd port-forward svc/git-server 19418:9418`（用 `trap` 保证脚本退出时自动清理转发进程！）；
3. 把 `deploy/helm/kube-forge` 拷到 `/tmp/kube-forge-gitops-push`，初始化 `main` 分支，提交 `"feat: initial KubeForge 3-tier Helm chart v2.1.0"`，然后 `git push -f -u origin main` 推入集群内 `git://127.0.0.1:19418/kube-forge-lab.git`；
4. 下发指向 **`git://git-server.argocd.svc.cluster.local:9418/kube-forge-lab.git`** 的 `Application/kubeforge-go`（开启 `prune: true` + `selfHeal: true`）；
5. 循环最多 30 次等待状态变成 **`Synced/Healthy`**！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
cd ~/k8s-learn-gcp
bash scripts/setup_argocd_gitops_demo.sh
```

想进 `git-server` 容器亲眼确认裸仓库在不在？

**执行环境**：`[Pod 容器内调试终端]`

```bash
kubectl -n argocd exec -it deploy/git-server -- sh
# 进入容器内后执行：
ls -la /git/kube-forge-lab.git
git --git-dir=/git/kube-forge-lab.git log --oneline -n 5
exit
```

![k8s-mgr Jenkins 与 GKE 内 Argo CD / git-server 协作边界与端口映射拓扑](../docs/images/08q_argocd_server_side_topology.png)

**看图导览与操作要点**：
- 沿顶部端口条理清三条 SSH `-L` 隧道：`:8080` 连管理机 Jenkins，`:18443` 转发至 GKE 内 `argocd-server:443`，`:19418` 转发至 `git-server:9418`。
- 牢记底部双 URL 协作机制：集群外 Jenkins 通过 `git://127.0.0.1:19418/...` 推变更，集群内 Argo CD 通过 `git://git-server.argocd.svc.cluster.local:9418/...` 拉清单。
- Argo CD 控制面务必以 `--server-side --force-conflicts` 安装绕开 `262144 bytes` CRD 注解上限，实验用 `git-server` 的 `emptyDir` 生产须替换为外部托管 Git。

---

## 六、Argo CD 稳态拓扑、`OutOfSync` 漂移真相与 `git revert` 回滚！

### 6.1 真实红框截图手把手导航 ③：绿灯稳态 `Synced/Healthy` + 自动发现 SNEG！

**执行环境**：`[网页控制台点击路径]`
`浏览器打开 https://127.0.0.1:18443 → Applications → 点击卡片 kubeforge-go`（实测版本 **Argo CD `v3.6.7`**）

![Argo CD 稳态同步拓扑标注图](../docs/images/08b_argocd_synced_topology_annotated.png)

红框逐项学习：

1. **红框 ①（`Healthy` + `Synced to main (e196dc3)`）**：左侧绿心 `Healthy` 代表所有 K8s 资源运行健康；右侧绿勾 `Synced` 代表集群现状与 Git Commit `e196dc3` 一字不差，下方写着 `Auto sync is enabled.`、`feat: initial KubeForge 3-tier Helm chart v2.1.0`（此为初版 `e196dc3` 实拍截图历史记录；现行仓库默认镜像已升级至 **`v2.2.0`**）。
2. **红框 ②（惊喜亮点！自动关联 GKE 原生 `SNEG`）**：注意看 `kubeforge-frontend` 和 `kubeforge-go` 两个 Service 右边自动挂出了 **`SNEG servicenetworkendpointgroup`**（`k8s1-48a14490-kubeforge-ku...`）！它就是第 07 册讲的 GKE 容器原生负载均衡端点组——Argo CD 拓扑树把云端原生资源也串联得清清楚楚！
3. **红框 ③（`Synced 15 / OutOfSync 0`）**：左边栏汇总 15 个受管对象全部已同步，零漂移。
4. **红框 ④（稳态 2 个 Pod）**：`kubeforge-frontend-65b7548c...` 下面稳稳挂着 2 个绿心 Pod。

![【集群实拍标注】Argo CD kubeforge-go 资源树与 SNEG 自动同步（main 7cc09c5）](../docs/images/08k_real_argocd_tree.png)

- **实拍核验（`APPLICATION DETAILS TREE`）**：顶部确认 `APP HEALTH: Healthy`、`SYNC STATUS: Synced to main (7cc09c5)` 且 `Auto sync is enabled`（`Sync OK`）；左栏合计 `Synced 15 / OutOfSync 0`、`Healthy 15 / Progressing 2`。
- **受管对象联动**：资源树内清晰可见 `kubeforge-frontend-nginx` / `kubeforge-redis-conf`（CM）、`kubeforge-redis-secret`（Secret）、`kubeforge-app-sa`（SA）以及三个 `Service` 后方自动关联的 2 个 GKE **`SNEG`（`servicenetworkendpointgroup`）**。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，按从左到右拓扑链拆解点击 Pod 节点查看 Logs/Events 的路径。

![字段与结构拆解图 — Argo CD 应用拓扑资源树](../docs/images/08k_argocd_resource_tree_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 顺着拓扑链从左向右排障：`Deployment`（Git 期望声明）→ `ReplicaSet`（版本哈希）→ `Pod`（绿心运行态）→ `Service / HTTPRoute` → `GKE SNEG`。
- 点击任意绿心 `Pod` 节点即可在网页内直接看实时 `Logs` 与 `Events`，无需反复敲 `kubectl logs` 与 `describe`。
- 留意受管表格里的 HPA 归属列：`kubeforge-go` 受 HPA（`2..5`）托管，只有无 HPA 的 `kubeforge-frontend` 适合用来复现漂移黄灯。

### 6.2 重大实测发现！为什么扩缩 `kubeforge-go` 没变黄灯，而改 `kubeforge-frontend` 立刻 `OutOfSync (1)`？

很多新手照着旧教程敲 `kubectl -n kubeforge scale deployment kubeforge-go --replicas=4`，结果死等 Argo CD 却发现它**根本不亮黄灯 `OutOfSync`**，以为 Argo CD 坏了！

**真相就在 [`deploy/helm/kube-forge/templates/app.yaml`](../deploy/helm/kube-forge/templates/app.yaml) 里**：
- **`kubeforge-go` 挂了 `HorizontalPodAutoscaler (HPA)`**（`minReplicas: 2, maxReplicas: 5, targetCPU: 70%`）！在 Argo CD + HPA 协作的集群里，一旦 CPU 处于 `0%/70%` 空闲态，**HPA 控制器会在几秒内抢先把它压回 `minReplicas: 2`**（而且生产 Argo CD 还常配置忽略 HPA 托管的 `spec.replicas` 字段），你很难肉眼抓到漂移黄灯。
- **`kubeforge-frontend` 没有挂 HPA！** 它完全受 Git 里 `frontend.replicaCount: 2` 管辖。只要手工把它 `scale` 到 `4`，集群里会稳稳多出 2 个「野生的」Pod，Argo CD 瞬间抓住现行、立刻亮黄灯 **`OutOfSync (1)`**！

![手改 kubectl scale 触发漂移 → Argo CD 标黄 → Self-Heal 拉回闭环](../docs/images/08o_gitops_drift_selfheal_flow.png)

**看图导览与操作要点**：
- 上半行演示漂移产生：对无 HPA 的 `kubeforge-frontend` 执行 `scale --replicas=4` 后，Controller 对比 Git（`2`）立即标黄 `OutOfSync (1)`。
- 注意右上卡片里的 `Healthy 17`：多出来的 2 个野生 Pod 本身运行正常，这就是「健康 ≠ 一致（Healthy ≠ Synced）」的核心区别。
- 下半行演示自动收敛：开启 `selfHeal: true`（或手动 `SYNC`）后，API Server 被 Patch 拉回 `2` 副本，恢复 `Synced 15 / Healthy 15` 绿灯稳态。

### 6.3 真实红框截图手把手导航 ④：亲眼捕获黄灯 `OutOfSync` 漂移现场！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 为了肉眼看清漂移差异（不被 selfHeal 5 秒拉回！），先临时关闭自动同步
kubectl -n argocd patch application kubeforge-go --type=merge \
  -p '{"spec":{"syncPolicy":{"automated":null}}}'

# 2. 模拟凌晨值班同事误操作：把没有 HPA 托管的 kubeforge-frontend 手工扩到 4 副本！
kubectl -n kubeforge scale deployment kubeforge-frontend --replicas=4

# 3. 刷新 Argo CD 状态，观察它立刻标黄 OutOfSync！
kubectl -n argocd annotate application kubeforge-go argocd.argoproj.io/refresh=hard --overwrite
kubectl -n argocd get application kubeforge-go -o jsonpath='{.status.sync.status} / {.status.health.status}{"\n"}'
```

![Argo CD OutOfSync 漂移标注图](../docs/images/08c_argocd_outofsync_drift_annotated.png)

红框逐项学习：

1. **红框 ①（黄灯 `OutOfSync from main(e196dc3)`）**：下方写着 `Auto sync is not enabled.`（正是我们刚刚临时暂停自动同步的效果！），黄色向上箭头醒目报警：集群与 Git `e196dc3` 已经不一致！
2. **红框 ②（`DIFF` 按钮 & `SYNC` 按钮）**：**先点 `DIFF`**，你能逐行看到 `replicas: 2`（Git 期望，绿底）与 `replicas: 4`（集群现场，红底）的差异；确认无误后点 **`SYNC`** 就能手动拉回！
3. **红框 ③（`Synced 14 / OutOfSync 1`）**：精准定位到 15 个资源里只有 **1 个**发生了漂移。注意下面 `Healthy 17` 变多了——因为多出来的 2 个 Pod 本身也是健康运行的，**这就是「健康 ≠ 一致（Healthy ≠ Synced）」的经典概念！**
4. **红框 ④（4 个真实运行中的 Pod）**：`kubeforge-frontend` 右侧已经肉眼可见 4 个 Pod 卡片（与 Git 清单声明的 `2` 严重冲突！）。

![【集群实拍标注】Argo CD kubeforge-go 资源列表视图（HPA、ServiceMonitor 与 NetworkPolicy 已同步）](../docs/images/08l_real_argocd_diff_sync.png)

- **实拍核验（`APPLICATION DETAILS LIST`）**：同在 `Synced to main (7cc09c5)` 状态下，资源清单明确确认 `hpa/kubeforge-go`（`Healthy / Synced`）、`servicemonitor/kubeforge-go`（`monitoring...`，`Synced`）、`deploy`、`rs`、`pdb/kubeforge-go` 及 `kubeforge-go-allow-http`（`NetworkPolicy`，`Synced`）全部受 GitOps 纳管。
- **点击复核重点**：漂移发生时点顶部 `DIFF` 按钮即可切入期望 vs 实况逐行比对；未漂移时切到 `LIST` 视图最适合批量核查 CRD 对象（如 `ServiceMonitor`、`PDB`）是否齐备。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，专门展示手工 `scale` 触发 `OutOfSync (1)` 时的 `APP DIFF` 比对与一键 `SYNC` 界面布局。

![字段与结构拆解图 — Argo CD Diff 漂移比对视图与一键 SYNC / AUTO-SYNC 操作](../docs/images/08l_argocd_diff_sync_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 动手纠偏前先点 `APP DIFF` 逐行核对：减号 `replicas: 2` 是 Git `main (e196dc3)` 期望值，加号 `replicas: 4` 是集群里手工改出的实况。
- 对照顶部三张 KPI 卡：确认只有 1 个对象漂移（`Synced 14 / OutOfSync 1`）且确认不是同事正在线上紧急止血后再执行同步。
- 点击右上 `SYNC` 完成单次拉回，或恢复 `automated.prune + selfHeal` 让 Argo CD 持续守护声明式稳态。

### 6.4 开启 `selfHeal` 见证自动自愈 + `git revert` 声明式回滚！

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 重新开启 automated.prune + selfHeal——几秒内亲眼看 4 个 Pod 被自动砍回 2 个！
kubectl -n argocd patch application kubeforge-go --type=merge \
  -p '{"spec":{"syncPolicy":{"automated":{"prune":true,"selfHeal":true}}}}'

# 2. 观察恢复过程（按 Ctrl+C 退出 watch）
watch -n 2 "kubectl -n kubeforge get deploy kubeforge-frontend; echo '---'; kubectl -n argocd get app kubeforge-go -o jsonpath='{.status.sync.status} / {.status.health.status}{\"\n\"}'"

# 3. 【声明式 Git 回滚演练】修改 values.yaml -> push -> 看 Argo CD 滚动升级 -> git revert 回滚！
kubectl -n argocd port-forward svc/git-server 19418:9418 >/tmp/pf-gitserver.log 2>&1 &
PF_PID=$!
sleep 2

cd /tmp/kube-forge-gitops-push
# 例：把前端副本数从 2 正式通过 Git 改为 3，提交并推送
# 切勿裸跑全局 sed（会同时改坏 Go 后端与前端的 replicaCount: 2！），只精准修改 frontend 段落：
sed -i '/^frontend:/,/^redis:/ s/replicaCount: 2/replicaCount: 3/' deploy/helm/kube-forge/values.yaml
git diff
git commit -am "chore: scale frontend to 3 via GitOps"
git push origin main

# 喝口水看 Argo CD 同步完成（若不想等 3 分钟轮询，直接点 Refresh 或执行 hard refresh）：
kubectl -n argocd annotate application kubeforge-go argocd.argoproj.io/refresh=hard --overwrite
sleep 10
kubectl -n kubeforge get deploy kubeforge-frontend

# 4. 一键声明式回滚：绝不强推覆盖历史，用 git revert 留下审计记录！
git revert --no-edit HEAD
git push origin main
kubectl -n argocd annotate application kubeforge-go argocd.argoproj.io/refresh=hard --overwrite

kill "${PF_PID}" 2>/dev/null || true
```

> **重要运维忠告（面试常问！）**：线上大促故障时，如果你想手工 `kubectl scale` 临时扩容止血，**必须先临时关掉 `selfHeal`**（`argocd app set kubeforge-go --self-heal=false`），否则你刚扩到 10 个副本，5 秒后 Argo CD 又一脸诚恳地帮你缩回 2 个，直接二次事故！止血完立刻再把结果补进 Git 并重开 `selfHeal`。

![【集群实拍标注】Argo CD 三层微服务网络拓扑视图（Frontend → Go → Redis 全绿）](../docs/images/08m_real_argocd_history.png)

- **实拍核验（`APPLICATION DETAILS NETWORK`）**：顶部保持 `Synced to main (7cc09c5)`，画布直观串联三层调用关系——`kubeforge-frontend` SVC → 2 个前端 Pod，`kubeforge-go` SVC → 2 个 Go API Pod，`kubeforge-redis` SVC → `kubeforge-redis-0`，全部 `running 1/1` 健康在线。
- **点击复核重点**：点击顶部 `HISTORY AND ROLLBACK` 按钮可按 Deployment ID 追溯每次 Git Commit；应急手动回滚前务必先关掉 `Auto-Sync`。
- **配套关系说明**：下方 **字段与结构拆解图**是对上方实拍截图的补充，逐步拆解 `History` 版本列表与 `git revert` 声明式回滚操作流程。

![字段与结构拆解图 — Argo CD History 与 git revert 秒级回滚历史版本操作页](../docs/images/08m_argocd_history_rollback_webui.png)

**字段与结构拆解图要点（配合上方实拍截图互补阅读）**：
- 优先使用 `git revert --no-edit HEAD && git push origin main` 声明式回滚：新增反向 Commit 保留完整故障历史，严禁 `git push -f` 篡改审计链。
- 历史列表中每个 Deployment ID 均对应一条独立 Git Commit，方便团队复盘故障变更来源、操作人与回滚时间点。
- 若应急情况想直接点击网页 `ROLLBACK` 或运行 `argocd app rollback`，必须**先关闭 Auto-Sync**，否则几秒内又会被同步回 `HEAD`。

### 6.5 留下面试一击必杀的 `git diff` 证据

在你自己的仓库里按阶段打两个 Git Tag：
```bash
# [管理机 k8s-mgr 终端 A]
git tag v1-jenkins-direct    # V1 Jenkins 直连形态
git tag v2-argocd-gitops     # V2 Argo CD GitOps 形态
git diff v1-jenkins-direct v2-argocd-gitops --stat
```

![新手首次跑通「改代码 → 推镜像 → 改 values.yaml → Argo CD 同步」四步 SOP](../docs/images/08p_cicd_gitops_step_guide.png)

**看图导览与操作要点**：
- 严格按 1→2→3→4 卡片顺序实操：前置单测过关再构建扫洞，推完不可变镜像后再改 `values.yaml`，全程避免手敲 `kubectl apply`。
- 第 3 步改版本务必核对 `git diff` 仅命中目标 `image.tag` 一行，避免误伤同文件内的 `frontend.image.tag`。
- 交给 Argo CD 托管后不要再同时手动跑 `helm upgrade`，所有配置演进与版本回滚统一经 Git 提交触发收敛。

---

## 七、Argo CD 高频 CLI、GUI ↔ CLI 总对照与新手急救箱

### 7.1 Argo CD 日常排障必背 CLI

**执行环境**：`[管理机 k8s-mgr 终端 A]`

```bash
# 1. 列出全部应用与同步/健康状态
argocd app list

# 2. 在终端里直接看「Git 期望」与「集群现状」的逐行 Diff
argocd app diff kubeforge-go

# 3. 查看历史每次同步对应的 Git Commit SHA
argocd app history kubeforge-go

# 4. 紧急止血前关闭/事后恢复 selfHeal
argocd app set kubeforge-go --self-heal=false
argocd app set kubeforge-go --self-heal=true

# 5. 仅同步单个资源（比如只刷新前端 Nginx ConfigMap）
argocd app sync kubeforge-go --resource :ConfigMap:kubeforge-frontend-nginx

# 6. 回滚到某个历史同步 ID（注意：如果开着 auto-sync，先关掉否则又被拉回 HEAD！）
argocd app rollback kubeforge-go 1
```

### 7.2 GUI ↔ CLI 双视角对照表

| Argo CD 网页操作 | 等价 CLI / `kubectl` 命令 |
| --- | --- |
| 卡片上点 `REFRESH`（Hard Refresh） | `kubectl -n argocd annotate app kubeforge-go argocd.argoproj.io/refresh=hard --overwrite` |
| 点顶部 `DIFF` 按钮 | `argocd app diff kubeforge-go` |
| 点顶部 `SYNC` 按钮 | `argocd app sync kubeforge-go` |
| 点 `HISTORY AND ROLLBACK` | `argocd app history kubeforge-go` / `argocd app rollback ...` |
| 在 App Details 里切换 Auto-Sync | `argocd app set kubeforge-go --sync-policy automated` / `none` |

### 7.3 新手急救箱（6 大常见踩坑秒解）

| 报错 / 症状 | 根因 | 秒解动作 |
| --- | --- | --- |
| `applicationsets.argoproj.io ... more than 262144 bytes` | Client-Side Apply 往注解塞 JSON 超 256 KiB | 改用 `kubectl apply --server-side --force-conflicts` |
| `git-server` 启动后 `CrashLoopBackOff` 报 `git: 'daemon' is not a git command` | 误用 `alpine/git`（缺 `git-daemon` 包） | 改用 `alpine:3.20` + `apk add --no-cache git git-daemon` |
| `scale kubeforge-go` 后没变黄灯 `OutOfSync` | `kubeforge-go` 受 HPA 管辖，空闲 CPU 自动压回 2 副本 | 改测无 HPA 托管的 `kubeforge-frontend` 即可立刻看到黄灯 |
| 浏览器打开 `127.0.0.1:18443` 提示不安全证书 | Argo CD 默认启用自签 TLS | 实验环境点「继续前往」；CLI 登录加 `--insecure` |
| `argocd-server` 转发断开或提示 `connection refused` | `port-forward` 后台进程因网络抖动退出 | 重新运行 `kubectl -n argocd port-forward svc/argocd-server 18443:443 >/tmp/pf-argocd.log 2>&1 &` |
| `git-server` Pod 重启后仓库空了 | 实验清单用了 `emptyDir: {}` | 重跑一遍 `bash scripts/setup_argocd_gitops_demo.sh` 恢复；生产务必改用外部 Git 平台 |
| Argo CD 渲染跳过 `ServiceMonitor` | 离线/先装应用时 `.Capabilities.APIVersions.Has` 为假 | 先装监控栈（推荐）再同步应用，或在确认 CRD 已存在后显式设置 `serviceMonitor.forceRender: true` |

> **Helm / Argo CD 与监控栈安装顺序双路线（`T05`）**：
> 1. **路线 A（推荐）**：先安装 `kube-prometheus-stack` 确认 `ServiceMonitor` CRD 就绪 → 再同步 `kubeforge-go` Chart，自动渲染 `ServiceMonitor` 并抓取 `track=stable` / `track=canary` 双版本。
> 2. **路线 B（先应用后监控）**：先装应用时因缺少 CRD 模板会静默跳过 `ServiceMonitor`（不报错）；补装监控栈后必须重跑 `helm upgrade` 或触发 Argo CD 刷新重新渲染（或离线阶段开启 `serviceMonitor.forceRender: true`），切勿同时手工再建重复 `ServiceMonitor`。

### 7.4 一键清理回滚（恢复到接入 GitOps 前）

```bash
# [管理机 k8s-mgr 终端 A]
# [注意] 注意：因为 Application 配了 finalizer，直接 delete 会连带删除 kubeforge 命名空间里的受管资源！
# 若只想卸 Argo CD 控制面但保留业务运行，请先摘掉 finalizers：
kubectl -n argocd patch application kubeforge-go -p '{"metadata":{"finalizers":null}}' --type=merge
kubectl -n argocd delete application kubeforge-go
kubectl -n argocd delete -f ~/k8s-learn-gcp/deploy/argocd-git/incluster-git-server.yaml --ignore-not-found
```

---

## 八、本册自检清单

- [ ] 能用「外卖闯厨房 vs 管家对清单」讲清 Push CI 与 Pull GitOps 的核心安全差异。
- [ ] 能指出 `Jenkinsfile.v2` 相比 `v1` 的三大进步（Go 单测门禁、去集群凭据、仅改 Git `values.yaml`），以及用 `yq` 替代全局 `sed` 的细节。
- [ ] 熟练运用 `helm lint`、`helm template`、`helm upgrade --install --atomic`、`helm history` 和 `helm rollback`。
- [ ] 能脱口而出 K8s 1.36 安装 Argo CD 报错 `262144 bytes` 的根因与 `--server-side` 解法。
- [ ] 知道为什么 `alpine:3.20` 装 `git-daemon` 替代了缺包的 `alpine/git`，以及 `emptyDir` 仅限实验环境。
- [ ] 彻底理解为什么改 HPA 托管的 `kubeforge-go` 没变黄灯、而改 `kubeforge-frontend` 立刻触发 `OutOfSync (1)`，且明白 `Healthy ≠ Synced`。
- [ ] 牢记大促紧急手工止血前要**先关 `selfHeal`**，事后再补进 Git 并重新开启。

---

## 本章高频面试真题与深挖追问

### Q1. Push 模式（Jenkins 直连）与 Pull GitOps 模式（Argo CD）的本质安全差异是什么？
**标准答法**：Push 模式下 CI 服务器必须长期持有生产集群高权限 `kubeconfig` / SA Token，一旦 CI 插件爆漏洞（如 Jenkins 历史 RCE），整座集群瞬间失守，且人工 `kubectl edit` 后配置永久漂移。Pull GitOps 模式下 Jenkins **零集群凭据**，只把构建好的不可变镜像 Tag 提交到 Git；集群内的 Argo CD 主动只读拉取 Git 并自动收敛纠偏，实现最小攻击面与可审计回滚。

> **面试官连环追问**：GitOps 场景下回滚为什么推荐 `git revert` 而不是 `git reset --hard && git push -f`？
> 回答要点：`git revert` 会新增一条反向 Commit，完整保留故障发布的历史审计证据链且不破坏协作分支；强推 `push -f` 会篡改历史并导致团队本地仓库与 CI 记录错乱。

### Q2. 在 K8s 1.36 上安装 Argo CD 为什么报 `metadata.annotations: Too long (262144 bytes)`？
**标准答法**：传统 Client-Side Apply 会把整份原始 YAML 序列化成 JSON 写入 `kubectl.kubernetes.io/last-applied-configuration` 注解，而 `applicationsets.argoproj.io` CRD 定义庞大，直接撑爆 etcd/API Server 对单条注解 **`256 KiB`（262144 字节）** 的硬上限。加上 `--server-side --force-conflicts` 切到 Server-Side Apply 后，字段归属改存进结构化 `metadata.managedFields`，彻底根治。

> **面试官连环追问**：为什么还要加 `--force-conflicts`，只加 `--server-side` 经常会报什么错？
> 回答要点：如果此前曾用半残缺的 Client-Side Apply 创建过部分字段（字段管理员记为 `kubectl-client-side-apply`），切到 SSA 时会触发 `Apply failed with conflict`，加 `--force-conflicts` 强制移交字段管理权给服务端。

### Q3. 如果同一个 Deployment 同时开启了 HPA 和 Argo CD `selfHeal: true`，会发生什么？
**标准答法**：会产生“副本数拔河震荡”！流量上来后 HPA 把 `replicas` 从 `2` 扩到 `4`，Argo CD 随即检测到与 Git 中 `replicas: 2` 不一致亮黄灯 `OutOfSync`，然后 `selfHeal` 又强行缩回 `2`。这正是本册实验里扩缩 `kubeforge-go` 没能稳定抓到黄灯、而改无 HPA 的 `kubeforge-frontend` 立刻触发 `OutOfSync (1)` 的原因。

> **面试官连环追问**：生产环境怎么优雅解决 Argo CD 与 HPA 的冲突？
> 回答要点：二选一或并用——① 在 Helm 模板中仅当 `not .Values.autoscaling.enabled` 时才渲染 `spec.replicas` 字段；② 在 Argo CD `Application` 里配置 `ignoreDifferences`，明确忽略 `/spec/replicas` 字段。

### Q4. Argo CD 界面显示 `Healthy 17` 却同时是 `OutOfSync 1`，如何解释「健康 ≠ 一致」？
**标准答法**：本册手工把 `kubeforge-frontend` 扩到 4 个副本后，多出来的 2 个 Pod 本身正常运行并通过了探针，所以 K8s 健康度判定为 `Healthy`（绿心）；但集群现状（4 副本）违背了 Git 声明（2 副本），所以同步态标黄 `OutOfSync`（漂移）。

> **面试官连环追问**：大促高峰期线上紧急手工扩容止血时，Argo CD 的哪一个开关必须最先操作？
> 回答要点：必须**先临时关闭 `selfHeal`**（`argocd app set kubeforge-go --self-heal=false`），否则你刚扩到 10 副本几秒内就被自动砍回 2 副本造成二次事故；止血完毕立即提 PR 把变更固化进 Git 再重开 `selfHeal`。

### Q5. `Jenkinsfile.v2` 里直接用 `sed -i "s|tag: .*|..."` 更新 `values.yaml` 藏着什么真实 Bug？
**标准答法**：本项目 `values.yaml` 里存在 **2 处 `tag:`**（第 5 行 Go 后端 `image.tag` 与第 56 行 Nginx 前端 `frontend.image.tag`）。全局 `sed` 会误把前端镜像 Tag 也改写成后端版本导致 `ImagePullBackOff`。生产 CI 必须使用结构化 YAML 工具 **`yq -i '.image.tag = strenv(APP_TAG)' values.yaml`** 精准更新。

> **面试官连环追问**：为什么 CI 流水线镜像 Tag 严禁使用 `:latest` 而必须用 `v2.0.${BUILD_NUMBER}-${GIT_SHA}`？
> 回答要点：`:latest` 是可变标签，不仅节点 `IfNotPresent` 策略可能拉到旧缓存，还无法精确追溯线上运行的是哪一次提交，且 Argo CD 看不到 `values.yaml` 变化不会触发同步。不可变 Tag 配合镜像 `sha256` Digest 才是可复现发布的基础。

### Q6. `helm upgrade --install --atomic --wait` 这几个参数组合分别解决了什么问题？
**标准答法**：`upgrade --install` 实现幂等安装/升级（脚本重跑不报错）；`--wait` 等待所有 Pod 就绪才返回成功；`--atomic` 是救命开关——一旦超时或新版本起不来，Helm **自动回滚至升级前的健康 Revision**，杜绝半残上线现场。

> **面试官连环追问**：用 Helm 装好应用后再交给 Argo CD 托管，后续还可以同时手工跑 `helm upgrade` 吗？
> 回答要点：**不建议！** 双写控制器会互相覆盖状态引发漂移冲突。移交给 Argo CD 后，一切配置与版本升级都必须统一通过修改 Git 仓 `values.yaml` 完成。

### Q7. 集群内轻量 `git-server` 为什么用 `alpine:3.20` 现场装包，而不用现成的 `alpine/git` 镜像？
**标准答法**：实测踩坑发现热门镜像 `alpine/git` **并未内置 `git-daemon` 组件**，启动报 `git: 'daemon' is not a git command` 直接 `CrashLoopBackOff`。改用 `alpine:3.20` 执行 `apk add --no-cache git git-daemon` 仅耗时约 3 秒且内存上限仅 `96Mi`，稳定跑通零 PAT GitOps 演示。

> **面试官连环追问**：为什么这套 `git-server` 严禁用于真实生产环境？
> 回答要点：① 清单挂的是 `emptyDir: {}`，Pod 重建即清空仓库历史；② `git://` 协议是明文无鉴权的，开启 `--enable=receive-pack` 允许任意集群内 Pod 推送篡改生产清单。生产必须使用 GitHub/GitLab/Gitea 等带 RBAC、分支保护与 HTTPS/SSH 鉴权的托管 Git 平台。

### Q8. Argo CD `Application` 里的 `resources-finalizer` 有什么风险？怎么安全卸载控制面但保留业务？
**标准答法**：带 `resources-finalizer.argocd.argoproj.io` 时，执行 `kubectl delete application kubeforge-go` 会触发**级联删除**，连带把 `kubeforge` 命名空间里的线上业务 Pod、Service 和 Redis 全部删光！若只想卸除 Argo CD 托管而不伤业务，必须先 `kubectl patch` 把 `metadata.finalizers` 设为 `null`，再删除 `Application`。

> **面试官连环追问**：Argo CD 的 `syncPolicy.automated.prune: true` 在日常升级时又可能带来什么误删隐患？
> 回答要点：如果某次 PR 不小心删掉或重命名了一个 YAML 文件（例如把旧 StatefulSet 模板移除了），`prune: true` 会自动删除线上对应资源甚至连带 PVC。关键有状态资源建议显式加注解 `argocd.argoproj.io/sync-options: Prune=false` 保护。

---

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学**：`bash scripts/pause_lab.sh --detach-lb`（保留 `etcd` 里全部 Argo CD App 与集群内 `git-server` 对象声明，停机 `k8s-mgr` 保留 `jenkins_home` 卷，算力归 `$0/h`；次日 2 分钟续学）。
> - **跨周超过 3 天不用**：执行 `bash scripts/down_gke.sh`（先删 Argo CD `Application` 防 `selfHeal` 阻碍删除，再逆序清 LB/PVC 删集群），再停 `k8s-mgr`。

---

> **导航**：← 上一册：[第 07 册：南北向流量网关 GCE Ingress 与 Gateway API 金丝雀发布](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 09 册：SRE 可观测性全栈 Prometheus 告警、Grafana 与 Loki 日志联动](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md) →
>
> **KubeForge 全链路位置**：**第 8 站（持续交付与声明式同步）** · 上一站：[07 流量网关](./07-南北向流量网关_GCE-Ingress与Gateway-API金丝雀发布.md) → 本站产出：Jenkins → Helm → Argo CD GitOps 漂移自愈闭环 → 下一站：[09 监控告警与 Loki](./09-SRE可观测性全栈_Prometheus告警_Grafana与Loki日志联动.md)
