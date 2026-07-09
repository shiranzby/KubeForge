# 第 12 册：Kuboard v3 可视化面板部署、GKE 接入与图形化运维实战

> **导航**：← 上一册：[第 11 册：云资源生命周期、日常启停 SOP、零残留销毁与面试通关指南](./11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 13 册：容器网络 CNI 深度剖析：Flannel 与 Calico 原理对比及 GKE 网络实战](./13-容器网络CNI深度剖析_Flannel与Calico原理对比及GKE网络实战.md) →
>
> **KubeForge 全链路位置**：**第 12 站（核心闭环收官 & 图形化运维双修）** → 你已通关 `P0` 全部基础与 SRE 闭环 → 下一站正式进入 **`V4` 企业级全栈进阶**：[第 13 册：Flannel 与 Calico CNI 深度实战](./13-容器网络CNI深度剖析_Flannel与Calico原理对比及GKE网络实战.md)
>
> **本册定位**：专为 **Kubernetes 零基础初学者** 打造的中文可视化管理实战手册（基于真实部署在 `k8s-mgr` 上的 **Kuboard `v3.5.2.9`** 接入 **GKE `v1.36.6-gke.1146000`**）。
> **预计学习时长**：90 分钟 · **本册包含**：**24 张高清图解与真实中文界面红框箭头标注图** + 3 大真实踩坑实录 + 20 行 GUI ↔ `kubectl` 毕业对照表。
> **本册学完你能独立做到**：在 `k8s-mgr` 上安全部署 Kuboard v3（避开 Chrome `10080` 高危端口拦截）、用 RBAC `ServiceAccount` 签发 **管理员 + 只读** 两套静态 Token 并成功接入 GKE（避开 `X509KeyPair` 与缺 `:443` 两大真坑！）、像看微信群一样轻松管理命名空间/三层微服务/ConfigMap/Secret/PVC/NetworkPolicy、一键伸缩副本/改 YAML/看实时日志/进容器 Web 终端，并完成从“点鼠标”到“敲 `kubectl`”的丝滑过渡！
>
> > **本章最低集群规格与断档恢复**：Kuboard v3 本身常驻管理机 `k8s-mgr` Docker 容器，**`kuboard_data` 持久化卷在 `k8s-mgr` 停机/开机后完好留存无需重装！** 接入 GKE 实战时推荐 `standard` 档（`2×e2-standard-2` Spot，**4C/16G**，`UBUNTU_CONTAINERD` 镜像，约 `$0.04/h`）。断档续学执行：`bash scripts/resume_lab.sh --chapter 12`（若重建过集群，重跑 `gen_kuboard_kubeconfig.sh` 刷新 `:443` 地址与 Token）。
> >
> > **`kubeadm ↔ GKE` 核心对照**：本地 `kubeadm` 自建集群的 `kubeconfig` 内含 X509 双向 TLS 客户端证书且自带 `:6443` 端口，可直接走 Kuboard **`KubeConfig` 选项卡**导入；而 GKE 默认 `kubeconfig` 依赖 `gke-gcloud-auth-plugin` 且省略端口，**必须切到 `Token` 选项卡、显式补全 `:443` 并传入 SA JWT**！

### 本册资产、镜像与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **RBAC 双身份清单** | [`deploy/kuboard/kuboard-sa.yaml`](../deploy/kuboard/kuboard-sa.yaml) | `kuboard-admin` (`cluster-admin`) + `kuboard-viewer` (`view` 只读) | 仓库清单 |
| **启停与 Compose 清单** | [`deploy/mgr/docker-compose.yaml`](../deploy/mgr/docker-compose.yaml) · [`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh) · [`scripts/gen_kuboard_kubeconfig.sh`](../scripts/gen_kuboard_kubeconfig.sh) · [`scripts/tunnel_helper.ps1`](../scripts/tunnel_helper.ps1) | 绑定 `127.0.0.1:10088`、自动补 `:443`、一键 8 核心 + 12 可选端口隧道 | 仓库清单/脚本 |
| **Kuboard 镜像** | `eipwork/kuboard:v3`（实测 `v3.5.2.9`） | 生产建议固定小版本 Tag；国内备选华为云 SWR 镜像 | [Docker Hub: eipwork/kuboard](https://hub.docker.com/r/eipwork/kuboard) |
| **实验 A 演示镜像** | `nginx:1.27-alpine` · `curlimages/curl:8.10.1` | 纯鼠标部署 `nginx-demo` 与一次性 DNS 验收 | [Docker Hub: nginx](https://hub.docker.com/_/nginx) · [curlimages/curl](https://hub.docker.com/r/curlimages/curl) |
| **冷备工具镜像** | `alpine:3.20` | 打包备份 `kuboard_data` Docker 命名卷 | [Docker Hub: alpine](https://hub.docker.com/_/alpine) |

---

## 一、零基础大白话导读：Kuboard 是什么？为什么初学者强烈需要它？

### 1.1 生活类比：终端 `kubectl` 是「写代码控灯」，Kuboard 是「带平面图的中控面板」

想象你刚接手一栋 10 层写字楼的空调与电梯系统（这就是你的 K8s 集群 `k8s-learn-gke`）：
- **纯命令行 `kubectl`**：像是让你摸黑记 50 个字母指令去查 3 楼 B 室的空调坏没坏——高效、能写自动化脚本，但**新手根本不知道楼里到底有几个房间、哪个灯亮着红灯、哪根管子连着哪台主机**。
- **Kuboard v3 可视化面板**：直接把整栋楼变成一张**全中文彩色平面图**——谁是红灯（`0/1` 异常）、谁连着谁（Service → Deployment → ReplicaSet → Pod）、每个房间占多少 CPU/内存、点一下鼠标就能看日志甚至直接打开容器黑框终端！

```mermaid
flowchart LR
    USER["你的笔记本 Chrome<br/>http://127.0.0.1:10088"] -- "SSH -L 加密隧道<br/>(零公网暴露!)" --> MGR["管理机 k8s-mgr<br/>Docker: kuboard:v3<br/>(绑定 127.0.0.1:10088)"]
    MGR -- "HTTPS :443 +<br/>静态 ServiceAccount JWT" --> API["GKE API Server<br/>(&lt;GKE_API_ENDPOINT&gt;:443)"]
    API --> KADMIN["kuboard-admin SA<br/>(ClusterRole: cluster-admin)"]
    API --> KVIEW["kuboard-viewer SA<br/>(ClusterRole: view 只读)"]
    KADMIN --> NS["kubeforge / argocd / monitoring / logging"]
```

![Kuboard v3 集群外安全接入 GKE 1.36 全链路](../docs/images/12g_kuboard_gke_token_443_flow.png)

### 1.2 主流 K8s 可视化工具怎么选？（面试也能聊！）

| 对比维度 | **Kuboard v3（本册）** | 官方 K8s Dashboard | Lens / OpenLens | `k9s` | GCP GKE 控制台 |
| --- | --- | --- | --- | --- | --- |
| **界面语言** | **原生全中文**，极友好 | 英文为主 | 英文为主 | 终端 TUI（英文） | 中文（部分术语生硬） |
| **多集群管理** | **原生支持**（一个面板纳管多云集群） | 单集群 | 支持 | 跟 `kubeconfig` 切换 | 仅限 GCP 集群 |
| **RBAC 权限联动** | **内置双阶段授权 + SA 身份切换** | 基础 Token 登录 | 依赖本地权限 | 依赖本地权限 | 耦合 GCP IAM |
| **新手上手门槛** | **最低**（卡片分层、一键伸缩、中文报错提示） | 中等 | 较低（需装客户端） | 中高（纯快捷键） | 较低 |
| **内置日志/Web 终端** | **有！一键 `追踪日志` / `bash` / 文件浏览器** | 有基础版 | 有 | 有 | 仅跳 Cloud Logging/Shell |
| **资源占用 & 免费** | **开源免费**（实测仅 ~376 MiB RAM） | 免费（占集群资源） | 桌面商业化限制多 | 极轻（几十 MB） | 免费（依赖外网控制台） |

> **学习策略建议（非常重要！）**：初学者**先在 Kuboard 上点一遍看清关系，再对照本册第六章的 20 行对照表把等价 `kubectl` 命令敲一遍**。千万不要只点鼠标不背命令——面试现场通常是敲终端或讲原理；也不要死背命令不看画面——Kuboard 能帮你的大脑迅速建立 K8s 对象关系的“空间记忆”！

---

## 二、在 `k8s-mgr` 上安全部署 Kuboard v3（含真实踩坑 #1：`10080` 端口拦截！）

### 2.1 为什么把 Kuboard 装在管理机 `k8s-mgr`，而不是装进 GKE 集群里？

初学者常问：“Kuboard 不能直接用 YAML 部署到 K8s 里面吗？”——**可以，但本项目刻意装在管理机 `k8s-mgr` 的 Docker 里**，理由有 3 个：
1. **省钱 & 永不丢失**：每次学习结束我们都会销毁 GKE 集群省钱（见第 11 册），装在 `k8s-mgr` 持久化卷 `kuboard_data` 里的数据跟着管理机保留，开机 2 秒恢复；
2. **故障隔离（鸡生蛋问题）**：万一哪天集群节点资源打满或网络插件挂了，装在集群里的面板也会跟着打不开，而集群外的管理机面板依然能连上 API Server 帮你救火！
3. **零公网攻击面**：我们把它死死绑定在 `127.0.0.1:10088`，云端防火墙根本不开 `10088` 端口，外网黑客连扫描都扫不到，只有持有你 SSH 私钥的电脑通过加密隧道才能访问！

![Kuboard 集群外部署安全隔离与零集群内存占用拓扑](../docs/images/12p_kuboard_external_mgr_topology.png)

**看图导览与操作要点**：
- 顺着顶部横条核对防火墙基线：`10088` 与 `10081` 均不对公网放行，必须通过 `SSH -L` 加密隧道才能触达管理机。
- 对比中间两列：`kuboard:v3`（约 `376 MiB`）与持久化卷 `kuboard_data` 都落在集群外 `k8s-mgr`，GKE 业务节点面板开销为 `0 MiB`。
- 当 GKE 节点资源打满或网络故障时，集群外面板依然能经 `:443` 带外连入控制面救火，销毁集群也不丢历史配置。

### 2.2 真实踩坑实录 #A：为什么不能用网上的默认端口 `10080`？

> **真实报错**（我们在 Chrome 里亲测踩中！）：
> `net::ERR_UNSAFE_PORT at http://127.0.0.1:10080/`

许多老教程都写着 `-p 10080:80`。但 **Chrome / Edge / Firefox 浏览器内核默认将 TCP `10080` 列入高危禁用端口黑名单**（历史遗留的 Amanda 备份服务与 NAT Slipstreaming 攻击防护），直接访问会被浏览器无情拦截！
**彻底解法**：本项目统一改用安全端口 **`10088`**（见 [`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh)），任何浏览器开箱直通，无需加任何启动参数！

![Chrome ERR_UNSAFE_PORT 10080 拦截与改绑 10088 四步排查 SOP](../docs/images/12q_chrome_10080_err_unsafe_step.png)

**看图导览与操作要点**：
- 第 1 步先确认 Chrome 报的是 `net::ERR_UNSAFE_PORT`，这说明浏览器拦截了 `10080` 端口，不要误判为容器崩溃。
- 第 2-3 步重跑 `start_kuboard.sh` 改绑 `127.0.0.1:10088`（保留 `kuboard_data` 数据卷），同时把 SSH `-L` 隧道同步切换到 `10088`。
- 第 4 步先在 `k8s-mgr` 用 `curl` 验收返回 `303`，切勿给浏览器强加放行参数绕过安全策略。

### 2.3 手把手启动 Kuboard v3 容器

**执行环境**：`[管理机 k8s-mgr 终端]`（SSH 登录 `<VM_USER>@<MGR_PUBLIC_IP>` 后执行）

```bash
# 直接运行仓库内置的一键脚本（幂等，重复执行也不会报错！）
bash ~/k8s-learn-gcp/scripts/start_kuboard.sh
```

脚本背后实际执行的核心命令逐行拆解（推荐初学者亲眼看懂每个参数！）：

```bash
# 1. 检测管理机在 VPC 内的内网 IP（例如 10.10.0.2）
INTERNAL_IP="$(hostname -I | awk '{print $1}')"

# 2. 创建持久化 Docker 数据卷，用来保存导入的集群列表、用户密码与操作审计日志
sudo docker volume create kuboard_data

# 3. 拉取 Kuboard v3 镜像
#    美国 GCE 节点从 Docker Hub 拉 eipwork/kuboard:v3 只需 ~20 秒；
#    如果你在国内自建服务器，可改用华为云镜像加速：swr.cn-east-2.myhuaweicloud.com/kuboard/kuboard:v3
sudo docker pull eipwork/kuboard:v3

# 4. 启动容器
sudo docker run -d \
  --restart=unless-stopped \
  --name=kuboard \
  -p 127.0.0.1:10088:80/tcp \
  -p "${INTERNAL_IP}:10081:10081/tcp" \
  -e KUBOARD_ENDPOINT="http://${INTERNAL_IP}:10088" \
  -e KUBOARD_AGENT_SERVER_TCP_PORT="10081" \
  -v kuboard_data:/data \
  eipwork/kuboard:v3
```

**关键参数逐行精讲表**：

| 参数 | 大白话作用 | 不这样写会出什么事？ |
| --- | --- | --- |
| `--restart=unless-stopped` | 下次 `k8s-mgr` 关机再开机后，Kuboard 自动随 Docker 拉起 | 每次学习都得手工 `docker start kuboard` |
| `-p 127.0.0.1:10088:80/tcp` | **安全关键！** 仅监听本机回环 `127.0.0.1:10088` 并转发进容器 `80` 端口 | 若写成 `-p 10088:80` 且防火墙误放行，等于把 K8s 控制台裸露在公网！若写成 `10080` 则触发 Chrome `ERR_UNSAFE_PORT` |
| `-p "${INTERNAL_IP}:10081:10081/tcp"` | Agent 模式的通信端口，仅绑定 VPC 内网 IP，不对外暴露 | 仅使用 Token 模式时其实用不到，但保留方便未来扩展 |
| `-e KUBOARD_ENDPOINT=...` | 告诉 Kuboard 自身的回调地址 | 影响 Agent 模式生成安装命令里的回调 URL |
| `-v kuboard_data:/data` | 把 Kuboard 内置 `etcd` 数据库挂载到宿主机持久化卷 | 删除/升级容器时，辛苦导入的集群和修改的密码会全部清零！ |

**实测标准输出判读**：

```text
CONTAINER ID   IMAGE                COMMAND            CREATED          STATUS          PORTS                                                          NAMES
ac7e339a6ab7   eipwork/kuboard:v3   "/entrypoint.sh"   21 seconds ago   Up 20 seconds   443/tcp, 10.10.0.2:10081->10081/tcp, 127.0.0.1:10088->80/tcp   kuboard
```

- 看到 `STATUS` 写着 **`Up`** 且 `PORTS` 严格显示 **`127.0.0.1:10088->80/tcp`**（前面不是 `0.0.0.0`！）就代表部署成功且安全达标。
- **排障命令**：如果打不开页面，先查容器日志：`sudo docker logs kuboard --tail 50`；再本机自检 HTTP 状态：`curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:10088/`（返回 **`303`** 代表正常跳转登录页！）。

---

## 三、建立 SSH 加密隧道并首次登录 Kuboard v3（图文步骤）

### 3.1 建立本地加密隧道（保持这个窗口不要关！）

**执行环境**：`[本机 Windows PowerShell（终端 A，专门负责隧道，打开后最小化别关！）]`

```powershell
# 第一步：获取 k8s-mgr 最新公网 IP（每次 stop/start 后临时公网 IP 可能会变）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)"

# 第二步：一条命令打通全部 8 个核心端口（Kuboard + Jenkins + Grafana + Go API + 前端 + Argo CD + Prometheus + Alertmanager）
#        推荐直接调用仓库脚本：powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User "<VM_USER>" -KeyPath "$env:USERPROFILE\.ssh\id_k8s_learn"
ssh -i "$env:USERPROFILE\.ssh\id_k8s_learn" -N `
  -L 10088:127.0.0.1:10088 `
  -L 8080:127.0.0.1:8080 `
  -L 13000:127.0.0.1:13000 `
  -L 18080:127.0.0.1:18080 `
  -L 18086:127.0.0.1:18086 `
  -L 18443:127.0.0.1:18443 `
  -L 19090:127.0.0.1:19090 `
  -L 19093:127.0.0.1:19093 `
  "<VM_USER>@${MGR_IP}"
```

> **新手防呆提示**：加上 `-N` 参数后终端会“安安静静停在那里不动”，**这不是卡死了！** 这是 SSH 正在后台安静地给你当加密搬运工。保持这个窗口开着，新开一个 PowerShell（终端 B）敲操作命令，同时打开你的 Chrome 浏览器访问 **`http://127.0.0.1:10088`**！

> **跨洋网速小贴士**：从中国大陆直连美国 `us-central1-a` 首次加载 Kuboard 前端 SPA 静态 JS（约 2–3 MB）可能需要等待 **15–40 秒**，浏览器可能短暂白屏，这是正常现象；加载完一次后浏览器会本地缓存，后续切换页面秒开！

### 3.2 图解步骤 ①：首次登录并立即修改默认密码

**执行环境**：`[网页控制台点击路径]` → Chrome 打开 `http://127.0.0.1:10088`

![Kuboard v3 登录页面红框箭头标注图](../docs/images/12a_kuboard_login_annotated.png)

请按图上红色编号顺序操作：

1. **红框 ①（`用户名` 输入框）**：输入 Kuboard 官方默认超级管理员账号 **`admin`**。
2. **红框 ②（`密码` 输入框）**：输入 Kuboard 官方默认初始密码 **`Kuboard123`**。
   - **安全铁律**：`Kuboard123` 是全世界都知道的开源镜像默认密码！虽然本项目绑定在 `127.0.0.1` 外网访问不到，但养成职业习惯：**首次登录后立即点击右上角头像 `admin` → `个人设置` → 修改密码**！
   - 若未来某天自己改忘密码了，可以在 `k8s-mgr` 上官方方式重置：`sudo docker exec kuboard rm -rf /data/user-admin`（或查看页面右下角「重置密码」链接的官方说明）。
3. **红框 ③（`登录` 按钮）**：点击蓝底「登录」按钮进入 **Kuboard v3.5.2.9** 多集群管理首页。

![【集群实拍标注】Kuboard v3.5.2.9 中文多集群登录入口 (:10088)](../docs/images/12j_real_kuboard_login.png)

**实拍核验要点**：
- Kuboard **`v3.5.2.9`** 运行在集群外管理机 `k8s-mgr` 上，且端口仅绑定回环 `127.0.0.1:10088`（零公网暴露，须经 SSH `-L 10088:127.0.0.1:10088` 隧道访问）。
- 红框 ① 为管理员登录表单（用户名、密码、「7天内保持登录」与「重置密码」），首次登录后应立即修改默认口令。
- 下方 `12j_kuboard_login_init_webui.png` 为**字段与结构拆解图**，用来补充说明首次登录改密路径与 `kuboard_data` 持久化卷位置。

![Kuboard v3 首次登录与修改默认密码字段与结构拆解图](../docs/images/12j_kuboard_login_init_webui.png)

**看图导览与操作要点**：
- 打开浏览器先核对红框 ① 地址栏为 `127.0.0.1:10088`，跨洋首屏加载前端静态包约 15–40 秒，耐心等待勿连按 F5。
- 使用官方默认 `admin` / `Kuboard123` 登录后，立即从红框 ③「个人设置」把初始密码替换为强密码，防止默认口令留存。
- 修改后的密码持久化在 `kuboard_data` 卷中；若日后遗忘，可在 `k8s-mgr` 按官方命令清理 `/data/user-admin` 重置。

---

## 四、将 GKE `k8s-learn-gke` 安全接入 Kuboard（2 大真坑避雷！）

### 4.1 深度原理：为什么不能把管理机的 `~/.kube/config` 直接粘贴进 Kuboard？

这是初学者接入云厂商托管 K8s（GKE / EKS / AKS）时**99% 都会卡死的地方**！
如果你在 `k8s-mgr` 上执行 `cat ~/.kube/config`，会看到里面**根本没有静态密码或客户端证书**，而是一段类似这样的配置：

```yaml
users:
- name: gke_k8s-learn-shy_us-central1-a_k8s-learn-gke
  user:
    exec:
      command: gke-gcloud-auth-plugin    # <-- 问题就在这里！
```

它依赖宿主机上安装的 `gke-gcloud-auth-plugin` 二进制动态换取短期 OAuth Token；**但 Kuboard Docker 容器里并没有装 Google Cloud SDK 和这个插件**，所以直接粘贴进去必然连不上！

**正确的生产级解法**：在 GKE 集群里利用 **Kubernetes 原生 RBAC** 创建专用 `ServiceAccount` + 长效 Token Secret（[`deploy/kuboard/kuboard-sa.yaml`](../deploy/kuboard/kuboard-sa.yaml)）！这样既不依赖任何云厂商插件，还能顺便演示“**管理员 SA + 只读 SA 双身份隔离**”！

### 4.2 逐行拆解 `deploy/kuboard/kuboard-sa.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kuboard                              # 专门把面板身份放进独立 kuboard 命名空间，整洁易审计
---
# ① 管理员身份：用于全功能学习、排查与演示
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kuboard-admin
  namespace: kuboard
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: kuboard-admin-crb
subjects:
  - kind: ServiceAccount
    name: kuboard-admin
    namespace: kuboard
roleRef:
  kind: ClusterRole
  name: cluster-admin                        # 绑定集群内置超级管理员角色
  apiGroup: rbac.authorization.k8s.io
---
# 重点知识：K8s 1.24+ 起不再自动为 ServiceAccount 创建永久 Token Secret，必须手动声明！
apiVersion: v1
kind: Secret
metadata:
  name: kuboard-admin-token
  namespace: kuboard
  annotations:
    kubernetes.io/service-account.name: kuboard-admin   # 绑定给上面这个 SA，控制面会自动签发 JWT！
type: kubernetes.io/service-account-token
---
# ② 只读访客身份（最小权限范例！给新人/测试/实习生排查问题，绝不让误点“删除”！）
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kuboard-viewer
  namespace: kuboard
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: kuboard-viewer-crb
subjects:
  - kind: ServiceAccount
    name: kuboard-viewer
    namespace: kuboard
roleRef:
  kind: ClusterRole
  name: view                                 # 内置只读角色：能看 Pod/Logs/Svc，不能改/删，也不能看 Secret 明文！
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Secret
metadata:
  name: kuboard-viewer-token
  namespace: kuboard
  annotations:
    kubernetes.io/service-account.name: kuboard-viewer
type: kubernetes.io/service-account-token
```

![K8s 1.24+ 显式创建 ServiceAccount Token Secret 认证链路](../docs/images/12s_k8s_124_token_secret_flow.png)

**看图导览与操作要点**：
- 从 K8s 1.24 起不再自动为新建 `ServiceAccount` 创建永久 Secret，必须显式声明 `type: kubernetes.io/service-account-token` 并带上 `kubernetes.io/service-account.name` 注解。
- 控制面 Token Controller 监听到该 Secret 后自动写入 `data.token`（JWT）与 `data.ca.crt`，无需任何云厂商插件即可验签。
- 脚本 `gen_kuboard_kubeconfig.sh` 会等两个 Secret 就绪、自动补齐 `:443` 并生成权限 `600` 的临时文件，严禁把 Token 提交进 Git。

### 4.3 一键生成地址、验证权限并读取 Token

**执行环境**：`[管理机 k8s-mgr 终端 B]`

```bash
# 运行仓库脚本：自动 apply 上面的 RBAC 清单、等待 Token 签发、自动补全 :443 并验证权限！
bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh
```

**实测标准输出判读**：

```text
=== 3. Verify static kubeconfigs work without gke-gcloud-auth-plugin ===
Admin kubeconfig OK (*/* allowed)
Viewer kubeconfig: get pods=yes, delete deployments=no

Standalone kubeconfigs generated (mode 600, NOT in git):
  Admin : /tmp/kuboard-gke.kubeconfig
  Viewer: /tmp/kuboard-gke-viewer.kubeconfig
APISERVER: https://34.122.254.195:443
```

接下来在终端里打印出要粘贴进 Kuboard 的 **`APISERVER`** 和 **`kuboard-admin-token` JWT**（只在自己终端看一眼复制到剪贴板，**严禁发群、截图未打码或提交进 Git！**）：

```bash
# 1. 打印 ApiServer 地址（脚本已自动补齐 :443 端口！）
grep 'server:' /tmp/kuboard-gke.kubeconfig

# 2. 解码并打印 admin Token JWT（复制整行 eyJhbGci... 开头的一大长串）
kubectl -n kuboard get secret kuboard-admin-token -o jsonpath='{.data.token}' | base64 -d; echo ""

# （可选）如果要体验“只读模式防误删”，复制这一串：
# kubectl -n kuboard get secret kuboard-viewer-token -o jsonpath='{.data.token}' | base64 -d; echo ""
```

### 4.4 真实踩坑实录 #B & #C：别选错选项卡、别漏写 `:443`！

我们在把 `k8s-learn-gke` 导入 Kuboard v3 时**亲手撞上了两个超典型报错**，专门留图给你避雷：

![Kuboard v3 导入 GKE 真实踩坑标注图](../docs/images/12b2_kuboard_port443_pitfall_annotated.png)

逐号看懂这两个致命真坑：

1. **红框 ①（误选 `KubeConfig` 选项卡）**：即使你手工拼出了不带 `exec` 插件的 `kubeconfig`，点确定后 Kuboard 后端依然会报：
   `【创建 X509KeyPair 失败】 tls: failed to find any PEM data in certificate input`
   **原因**：Kuboard v3 的 `KubeConfig` 选项卡硬编码要求文件里必须包含 `client-certificate-data` 与 `client-key-data`（客户端 X509 双向 TLS 证书，像 `kubeadm` 自建集群那样），**不支持 `token:` 字段**！
2. **红框 ②（正确切换为 `Token` 选项卡！）**：所有使用 **ServiceAccount JWT Token** 接入的云托管集群（尤其是 GKE），**必须点第一个 `Token` 选项卡！**
3. **红框 ③（`必须包含端口号` 红字报错）**：GKE 的 `~/.kube/config` 里 `server:` 默认写成 `https://34.122.254.195`（省略了 HTTPS 默认端口 `443`），而 Kuboard v3 前端正则校验**强制要求写明端口号**——必须手补成 **`https://34.122.254.195:443`**（我们的 `gen_kuboard_kubeconfig.sh` 已内置正则自动帮你补全）！

![自建 kubeadm vs 托管 GKE 接入 Kuboard v3 对照矩阵](../docs/images/12h_kubeadm_vs_gke_kuboard_import.png)

### 4.5 图解步骤 ②：用 `Token` 模式正确导入 `k8s-learn-gke`

点击首页大按钮 **`+ 添加集群`**，对照下方标注图逐项填写：

![Kuboard v3 Token 模式正确导入 GKE 标注图](../docs/images/12b_kuboard_add_cluster_annotated.png)

1. **红框 ①（`名称` 与 `描述`）**：名称填 **`k8s-learn-gke`**（注意红框右侧灰字：**创建后不可修改**！）；描述填 `GCP GKE 1.36 云原生 SRE 实战集群 (us-central1-a)`。
2. **红框 ②（顶部单选选项卡）**：确认高亮橙色圆点在 **`Token`** 上（不要选 `KubeConfig`！）。
3. **红框 ③（`ApiServer 地址`）**：填入 **`https://34.122.254.195:443`**（换成你每次 `up_gke.sh` 新建集群时打印的 `APISERVER`，**务必带 `:443`！**）。
4. **红框 ④（`Token` 输入框）**：粘贴刚才解码出的 `kuboard-admin-token` JWT 字符串（图中为保障教学文档安全已做模糊脱敏处理）。
5. **红框 ⑤（`✓ 确定`）**：点击确定！Kuboard 会立即测试连通 GKE `healthz`（实测延迟仅 ~6–20 ms），成功后返回集群列表并显示绿标「**已连接**」。

> **重装集群提醒（Day-2 必看）**：每次执行 `down_gke.sh` 销毁再 `up_gke.sh` 重建 GKE 后，**新的 GKE 集群 IP 和 Token 都会彻底换新！** 这时旧的 `k8s-learn-gke` 会变红不可达——在 Kuboard 集群卡片右上角「编辑」或删除重导，重新跑一遍 `gen_kuboard_kubeconfig.sh` 贴入新的 `:443` 地址与 Token 即可 30 秒复活！

![【集群实拍标注】Kuboard 已纳管 GKE 1.36.6 集群信息页 (Imported)](../docs/images/12k_real_kuboard_import_443.png)

**实拍核验要点**：
- 实拍确认 Kuboard `v3.5.2.9` 已成功接入 `k8s-learn-gke`：导入状态显示橙底 **`Imported`**，实测版本回显 `Kubernetes gitVersion: v1.36.6-gke.1146000`、`platform: linux/amd64`（当前实测导入方式栏显示 `Kuboard Agent`）。
- 详情页记录描述 `GCP GKE 1.36 云原生 SRE 实战集群 (us-central1-a)`，右上角可核对登录身份 `kuboard-admin` 与双向版本号。
- 说明：本实拍呈现已纳管集群的信息页；下方 `12k_kuboard_import_gke_token_webui.png` 为**字段与结构拆解图**，专门互补拆解导入表单中的 `Token` 选项卡与显式 `:443` 必填字段。

![导入 GKE 集群填写显式 :443 APIServer 地址与 SA Token 字段与结构拆解图](../docs/images/12k_kuboard_import_gke_token_webui.png)

**看图导览与操作要点**：
- 红框 ① 填写 `k8s-learn-gke`（创建后不可改名），红框 ② 务必高亮 **`Token`** 选项卡（避开 `KubeConfig` 的 `X509KeyPair` 报错）。
- 红框 ③ 地址末尾必须显式带 **`:443`**，否则会被前端正则拦下；直接使用 `gen_kuboard_kubeconfig.sh` 打印的 `APISERVER` 最稳妥。
- 红框 ④ 粘贴解码后的 `kuboard-admin-token` JWT 点「确定」，注意图中与文档内 Token 均已脱敏占位。

### 4.6 图解步骤 ③：选择 RBAC 访问身份（亲眼见证 `admin` vs `viewer`！）

点击集群列表中绿标的 **`k8s-learn-gke`** 卡片，会弹出一个**超级实用的身份选择窗口**：

![Kuboard v3 选择 ServiceAccount 访问身份标注图](../docs/images/12b3_kuboard_select_identity_annotated.png)

1. **红框 ①（`使用 ServiceAccount kuboard-admin`）**：拥有 `cluster-admin` 全部权限，用于跟着本套课程创建、伸缩、排障与实验。
2. **红框 ②（`使用 ServiceAccount kuboard-viewer`）**：Kuboard 自动扫出了我们在 `kuboard` 命名空间创建的只读账号！平时给队友/实习生排查线上日志时选它，点任何「删除」「修改」按钮都会被 API Server 的 RBAC **直接拦截返回 `403 Forbidden`**，完美体现第 03 册最小权限原则！
3. **红框 ③（`集群概要`）**：选中 `kuboard-admin` 后点击左侧「集群概要」正式进入集群大屏！

---

## 五、全界面手把手巡游：用 Kuboard 管理你的 GKE 三层微服务

### 5.1 图解步骤 ④：读懂集群概览大屏（节点、CPU/内存与命名空间）

![Kuboard v3 集群概览页标注图](../docs/images/12c_kuboard_cluster_overview_annotated.png)

1. **红框 ①（右上角版本信息）**：一眼确认 **`Kubernetes: v1.36.6-gke.1146000`** 与 **`Kuboard: v3.5.2.9`**——当遇到新老版本 API 兼容问题时，这是最先核对的地方。
2. **红框 ②（顶部命名空间卡片）**：横向列出集群内全部命名空间（`argocd`、`default`、`kubeforge`、`monitoring`、`logging`、`kuboard` 等）。点击「创建」可以图形化新建命名空间。
3. **红框 ③（`计算资源` 监控面板）**：
   - **`就绪节点 2/2`**（绿圈 100%）：相当于 `kubectl get nodes`；
   - **`CPU core 1.13 / 3.86`（29.3%）** 与 **`内存 GiB 8.56 / 11.77`（72.8%）**：注意这是两台 `e2-standard-2` 节点减去 GKE 系统预留后真正**可分配（Allocatable）**的总容量！如果某个新 Pod 长期 `Pending`，先来这里看是不是内存快逼近 100% 了！
   - 右侧 **`存储资源`** 显示 `SC 10/10`、`PV 1/1`（那个唯一的 PV 正是第 09 册 Loki 的 `5Gi standard-rwo` 持久化盘！）。
4. **红框 ④（左侧 `名称空间 - 选择`）**：点击这里可以像切文件夹一样秒切 `kubeforge`、`argocd`、`monitoring`、`logging`、`kuboard`。

> **小提示**：首次进入如果右下角弹出了橘黄色「常见问题」悬浮窗，点里面的 **`隐藏`** 即可收起，视野更清爽。

![【集群实拍标注】Kuboard Token 轮换与 API Server (:443) 接入管理页](../docs/images/12l_real_kuboard_ns_overview.png)

**实拍核验要点**：
- 实拍展示 `Import -> Base Info` 下方的 `token` 管理页签：`ApiServer URL` 已带显式端口 **`https://34.122.254.195:443`**，敏感 `Token` 内容已隐藏脱敏。
- 当 Token 过期或重建 GKE 集群后 API 地址变更时，点击红框 ① 蓝底 **`Update token`** 按钮即可快速续期恢复连接（同页还提供 `安装 metrics-scraper` 与 `删除` 页签）。
- 说明：本实拍聚焦集群级 Token 轮换与接入管理视角；下方 `12l_kuboard_namespace_overview_webui.png` 为**字段与结构拆解图**，用于补充拆解进入命名空间后的资源水位与 Pod 监控卡片结构。

![Kuboard 命名空间资源总览与 Pod 实时 CPU/内存监控卡片字段与结构拆解图](../docs/images/12l_kuboard_namespace_overview_webui.png)

**看图导览与操作要点**：
- 切进 `kubeforge` 后先看顶部内存可分配水位（红框 ①）：若新 Pod 长期 `Pending`，优先检查是否逼近 `11.77 GiB` 上限。
- 红框 ② 把健康副本（`2/2 Ready`）与故障负载（`fault-bad-image` `0/1`）并排展示，不用敲命令就能第一时间锁死红卡。
- 对照红框 ③ 监控卡片里的 `C`（Pod IP）和 `H`（节点 IP）小标，确认两个副本分散在不同 `H` 节点上以实现高可用。

### 5.2 图解步骤 ⑤：进入 `kubeforge` 命名空间俯瞰三层微服务与故障对比

点击 **`kubeforge`** 进入该命名空间首页：

![Kuboard v3 kubeforge 命名空间工作负载标注图](../docs/images/12d_kuboard_kubeforge_workloads_annotated.png)

这张图把第 06 册的三层微服务架构和第 10 册的故障演练**全部摆在一张桌上**，初学者一眼就能分清谁正常、谁挂了：

1. **红框 ①（红框虚线卡片 `fault-bad-image`）**：**`当前副本: 0 / 计划副本: 1`**——红色警报！不用敲命令，隔着两米远就知道这个服务起不来了（点进去看原因正是第 10 册 `10b` 的 `ImagePullBackOff`）。
2. **红框 ②（蓝框健康卡片）**：
   - **`kubeforge-frontend`**（Tier 1 Nginx 反向代理）：`当前副本: 2 / 计划副本: 2`；
   - **`kubeforge-go`**（Tier 2 Go API 后端）：`当前副本: 2 / 计划副本: 2`。
3. **红框 ③（灰度 + 有状态层）**：
   - **`kubeforge-go-canary`**（第 07 册 Gateway API 10% 金丝雀灰度版本）：`当前副本: 1 / 计划副本: 1`；
   - **`kubeforge-redis`**（Tier 3 StatefulSet，注意右上角图标是叠起来的数据库机架，和前面 Deployment 的立方体图标区分开！）：`当前副本: 1 / 计划副本: 1`。
4. **红框 ④（左侧资源中心菜单）**：
   - **`配置中心`**：可视化查看与编辑 **`ConfigMap`**（如 `kubeforge-frontend-nginx` 的 Nginx 反向代理配置、`kubeforge-redis-conf`）和 **`Secret`**（如 `kubeforge-redis-secret`，支持自动 Base64 解码查看！）；
   - **`存储`**：管理 PVC 与存储卷挂载；
   - **`网络策略`**：查看第 06 册保护 Redis 的 `kubeforge-redis-only-from-go` 零信任策略；
   - **`事件`**：汇总整个 `kubeforge` 命名空间里最新发生的所有 Warning / Normal 事件。

### 5.3 图解步骤 ⑥：可视化扩缩容、改镜像、改 YAML 与看实时 Events

点击 **`kubeforge-go`** 卡片进入工作负载详情页：

![Kuboard v3 kubeforge-go 详情与可视化伸缩标注图](../docs/images/12e_kuboard_scale_and_yaml_annotated.png)

1. **红框 ①（顶部操作工具栏 — 新手最爱！）**：
   - **`编辑`**：用可视化表单增删环境变量、改 CPU/内存 Request/Limit、调整探针路径（不用怕 YAML 少敲两个空格！）；
   - **`预览/编辑 YAML`**：带语法高亮和字段校验的在线 YAML 编辑器（改完点保存立刻生效，建议学完 GUI 后常点开它对照学习！）；
   - **`调整镜像版本`**：弹窗里把 `v2.1.0` 改成 `v2.0.0` 点确定就能体验滚动更新；
   - **`日志/终端`**：直达下面的容器文件浏览器/日志/Web 终端弹窗；
   - **`重启` / `删除`**：滚动重启（相当于 `kubectl rollout restart`）或删除该工作负载。
   > **与第 08 册 Argo CD 联动提醒！** 如果 `argocd` 的 `selfHeal: true` 处于开启状态，你在 Kuboard 里手工点按钮把副本数改成 `4` 或把镜像改成 `v2.0.0`，**几秒钟内会被 Argo CD 自动覆盖拉回 Git 声明的 `2` / `v2.1.0`！** 生产环境下推荐**“Kuboard 只看状态和日志，改配置永远走 Git PR → Argo CD”**！
2. **红框 ②（`伸缩 < 2/2 >` 快捷条）**：点左箭头缩容到 1，点右箭头扩容到 3，下方绿色 ReplicaSet 卡片瞬间变出新 Pod。左侧还可以直接看到历史修订版本号 **`#1`**（点开能一键回滚！）。
3. **红框 ③（`Pod` 实时列表）**：清楚列出了两个就绪的绿色 `Ready` Pod——注意里面两个超实用的小蓝标：**`C 10.20.0.26`** 代表 **Container/Pod IP**（来自第 02 册 `gke-pods` 子网），**`H 10.10.0.7`** 代表 **Host 节点内网 IP**（来自主子网 `10.10.0.0/20`）！一眼看出两个副本已经跨节点分散在 `10.10.0.7` 和 `10.10.0.8` 两台机器上了，一台挂了另一台顶住！
4. **红框 ④（右侧 `Events` 事件流）**：实时展示 `Scheduled` → `Pulling` → `Pulled` → `Created` → `Started` 完整生命周期，连刚才 **Readiness probe 短暂抖动的 `Unhealthy`（红色底色）** 都抓得清清楚楚！

![Kuboard 图形表单改副本/镜像与底层 YAML Diff 实时对照编辑器导览](../docs/images/12n_kuboard_yaml_visual_editor_webui.png)

**看图导览与操作要点**：
- 把红框 ① 的副本伸缩条和红框 ② 的镜像版本表单当成「YAML 学习器」：每改一项立即看下面 Diff 对应的 `spec.replicas` 与 `image` 字段。
- 保存前在红框 ③ 逐行核对 `-`（原值）与 `+`（新值），避免手误改错缩进或误用 `:latest` 导致回滚困难。
- 开启 Argo CD `selfHeal: true` 的生产环境里，网页手改几秒后会被拉回 Git 声明；请在 `kuboard-lab` 练习场放心实验。

### 5.4 图解步骤 ⑦：免 SSH 一键看容器文件、追日志与进 Web 终端

点击红框 ① 里的 **`日志/终端`** 按钮，会弹出容器选择框：

![Kuboard v3 日志、文件浏览器与 Web 终端标注图](../docs/images/12f_kuboard_logs_web_terminal_annotated.png)

三个超级好用的运维神器全排成一排：

1. **红框 ①（绿色 `文件浏览器`）**：不用敲 `kubectl cp` 就能直接在网页上浏览容器里的 `/etc/nginx/conf.d/`、`/data/`，甚至直接上传下载配置文件（注意 `kubeforge-go` 是精简安全镜像，文件很少是正常的！）。
2. **红框 ②（蓝色 `下载日志` / `追踪日志`）**：点 `追踪日志` 立刻在浏览器里实时滚动 `stdout` JSON 日志（等价于 `kubectl logs -f`），方便边压测边看报错 `request_id`！点 `下载日志` 把整份日志存回电脑发给后端同学排查。
3. **红框 ③（红色 `bash ▼` Web 终端）**：点一下直接在浏览器打开交互式黑框终端进到容器内部！
   - **初学者必记的小细节**：如果点击 `bash` 后黑屏提示 `executable file not found`，点旁边的小箭头 **`▼`** 改选 **`sh`**！（因为我们第 04 册用的精简 `alpine:3.20` 镜像为了安全与瘦身只有 `/bin/sh`，没有装 `/bin/bash`！**这就是多阶段安全镜像的真实特征！**）

![Kuboard 网页端容器终端 Web Shell 与双屏实时日志追踪导览](../docs/images/12m_kuboard_pod_web_exec_logs_webui.png)

**看图导览与操作要点**：
- 左屏「追踪日志」等价 `kubectl logs -f`，适合边压测边实时盯住 JSON 日志里的 `req_id` 与错误等级，必要时一键下载发给后端同学。
- 右屏进精简 `alpine:3.20` 容器遇到 `bash` 报 `executable file not found` 时，直接改选红框 ③ **`sh`** 即可打开交互终端。
- 进终端执行 `id` 可验明容器以非 root（`UID 10001`）运行；切记排查完关闭终端，不要在容器内长期手改文件。

---

## 六、零基础动手实验：全程纯鼠标跑通 4 个高频运维场景


![初学者 Kuboard 图形界面 vs kubectl YAML 双轨学习桥](../docs/images/12i_kuboard_mouse_to_yaml_bridge.png)

> **图解导读**：新手最聪明的学法是「**先在 Kuboard 里点出直觉，再切 YAML 标签看声明式字段，最后回到终端跑 `kubectl` 验证**」；切记生产环境禁用 Kuboard 手改副本数（开启 Argo CD `selfHeal` 后会被自动覆盖还原！）。

> 光看图不等于学会！下面 4 个实验**专门为从未亲手管过 K8s 的初学者设计**，建议把 `k8s-learn-gke` 开起来（按第 11 册 `up_gke.sh`），跟着一步一步点完，做完立刻删掉临时命名空间即可，**零额外花钱**！

### 6.1 实验 A：全程不敲 YAML，用 Kuboard 鼠标创建一个完整 `nginx-demo`（ConfigMap + Deployment + Service）

在 K8s 里，“部署一个带自定义网页的 Nginx 服务”通常要写 3 段共 ~80 行 YAML。下面我们用 Kuboard 的中文表单在 3 分钟内点出来，**最后再反过来看 Kuboard 替你生成的 YAML，瞬间打通“图形表单 ↔ YAML 字段”的任督二脉！**

```mermaid
flowchart LR
    W0["前置: 新建隔离空间<br/>kuboard-lab"] --> W1["① 基本信息<br/>Deployment: nginx-demo<br/>副本数 = 2"]
    W1 --> W2["② 容器与端口<br/>nginx:1.27-alpine<br/>port 80 + Requests/Limits"]
    W2 --> W3["③ 挂载 ConfigMap<br/>welcome-html (index.html)<br/>-&gt; /usr/share/nginx/html"]
    W3 --> W4["④ 同步创建 Service<br/>ClusterIP :80 -&gt; :80<br/>(免开公网 LB 计费!)"]
```

**第 1 步：新建隔离练习命名空间 `kuboard-lab`**
1. 回到集群概览页，点击顶部「名称空间」卡片里的 **`创建`** 按钮。
2. 名称填 **`kuboard-lab`**，描述填 `Kuboard 初学者纯界面练习场，用完即删`。
3. 点击 **`确定`**（等价命令：`kubectl create namespace kuboard-lab`）。
4. 在左侧菜单点击 `名称空间 - 选择`，切进刚刚建好的 **`kuboard-lab`**。

**第 2 步：创建一个 `ConfigMap` 存放自定义中文网页**
1. 左侧菜单依次点 **`配置中心` → `配置字典 (ConfigMap)` → `创建`**。
2. 填写：
   - **名称**：`welcome-html`
   - **数据项**：点「添加」→ 键（Key）填 **`index.html`**，值（Value）粘贴下面这段极简 HTML：
     ```html
     <!doctype html>
     <html lang="zh-CN">
     <head><meta charset="utf-8"><title>Kuboard Lab</title></head>
     <body style="font-family:sans-serif;padding:40px">
       <h1>你好，K8s！这是我用 Kuboard 纯鼠标部署的第一个微服务！</h1>
     </body>
     </html>
     ```
3. 点 **`保存`**。你刚刚做完的动作，等价于 `kubectl -n kuboard-lab create configmap welcome-html --from-file=index.html`。

**第 3 步：创建 `Deployment` 工作负载并挂载刚才的网页**
1. 左侧点 **`常用操作` → `工作负载` → `创建工作负载`**。
2. **「基本信息」标签页**：
   - 类型保持默认 **`Deployment`（无状态工作负载）**；
   - 服务名称填 **`nginx-demo`**；
   - **副本数量**填 **`2`**（让 K8s 帮你同时跑两份，感受高可用）；
   - 服务分层选「**展现层**」（这是 Kuboard 独有的可视化分类标签，不影响 K8s 内核行为，只是让卡片排列更直观！）。
3. **「容器信息」标签页** → 点 **`添加工作容器`**：
   - 容器名称：`web`
   - 镜像：`nginx:1.27-alpine`（精简安全镜像，体积仅 ~45 MB，拉取只需 3 秒）
   - 端口：点「添加端口」→ 容器端口填 **`80`**，协议选 **`TCP`**，名称填 `http`
   - 资源限制（养成生产好习惯！）：CPU 请求 **`50m`** / 上限 **`200m`**；内存请求 **`64Mi`** / 上限 **`128Mi`**
   - **挂载数据卷**（把第 2 步的 HTML 挂进容器！）：
     - 先切到上方 **`存储挂载`** 标签页 → 点「添加数据卷」→ 类型选 **`ConfigMap`** → 名称填 `html-vol` → ConfigMap 选择 **`welcome-html`**；
     - 回到容器 `web` 的 **`存储挂载`** → 选择刚才的 `html-vol` → 挂载路径填 **`/usr/share/nginx/html`**（把容器原本的默认英文欢迎页替换成你的中文网页！）。
4. **「服务/应用路由」标签页**（顺便把 `Service` 一起建了！）：
   - 勾选 **`创建 Service`**；
   - 类型保持 **`ClusterIP`**（仅集群内部访问，避免产生按小时计费的公网 LoadBalancer！）；
   - 服务端口填 **`80`**，目标端口填 **`80`**。
5. 点击底部 **`保存并应用`**！等待 10 秒，你会在 `kuboard-lab` 里看到绿框卡片 **`nginx-demo (2/2)`**！

**第 4 步：对照阅读 Kuboard 替你生成的标准 YAML（最值钱的一步！）**
1. 点进 **`nginx-demo`** 详情页 → 点击顶部工具栏 **`预览/编辑 YAML`**。
2. 用肉眼找一找这 5 个你刚才在表单里填的关键词，从此再也不怕看 YAML：
   - `spec.replicas: 2` ← 就是「副本数量 2」
   - `spec.template.spec.containers[0].image: nginx:1.27-alpine` ← 就是「镜像」
   - `resources.requests / limits` ← 就是「CPU/内存请求与上限」
   - `volumes[0].configMap.name: welcome-html` ← 就是「选 ConfigMap 数据卷」
   - `volumeMounts[0].mountPath: /usr/share/nginx/html` ← 就是「容器内挂载路径」

**第 5 步：验证自定义中文网页生效（免开公网 LB！）**
在 `[管理机 k8s-mgr 终端]` 里用 `port-forward` 验一眼（或者直接在 Kuboard 里开 `nginx-demo` 的 **`sh` Web 终端** 执行 `wget -qO- http://127.0.0.1/`）：

```bash
# 方式一：在集群里起一个一次性 curl 容器按 Service DNS 名访问（顺便验证第 06 册 CoreDNS！）
kubectl -n kuboard-lab run curl-check --rm -it --restart=Never --image=curlimages/curl:8.10.1 -- \
  curl -s http://nginx-demo.kuboard-lab.svc.cluster.local/

# 预期输出里能看到：你好，K8s！这是我用 Kuboard 纯鼠标部署的第一个微服务！
```

**第 6 步：实验完一键清理练习场（保持集群整洁）**
在 Kuboard 集群概览 → 命名空间列表找到 `kuboard-lab` → 点 **删除**，或执行：

```bash
kubectl delete namespace kuboard-lab
```

---

### 6.2 实验 B：亲手触发 RBAC `403 Forbidden`，眼见为实“最小权限保护”

很多初学者背过“要遵循最小权限原则”，但从来没亲眼见过拦截是什么样。我们用刚才导入的 **`kuboard-viewer`** 做个 2 分钟实验：

1. 点击 Kuboard 左上角集群名称旁边的切换按钮，回到集群列表页。
2. 再次点击 **`k8s-learn-gke`** 卡片，这次**不要选** `kuboard-admin`，改选红框 ② 的 **`使用 ServiceAccount kuboard-viewer`**。
3. 切到 `kubeforge` 命名空间，你会发现：
   - 查看 Pod、Deployment、Service、事件流、**追踪日志**：**全部丝滑正常！**
   - 点左侧 `配置中心` → **`保密字典 (Secret)`**：发现列表被拦截报错或提示无权查看！（因为内置 `view` 角色**刻意禁止读取 `Secret`**，防止实习生/访客偷看数据库密码！）
   - 点进任意 Deployment（如 `kubeforge-frontend`）→ 尝试点击「删除」或拖动伸缩箭头改副本数：**右上角立即弹出红色拦截提示 `Forbidden`（HTTP 403）**，例如：
     `deployments.apps "kubeforge-frontend" is forbidden: User "system:serviceaccount:kuboard:kuboard-viewer" cannot patch resource "deployments"`
4. 用 CLI 一行命令验证同一个权限结论（**面试时演示这行命令超级加分！**）：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 验证 kuboard-viewer 能干什么、不能干什么（--as= 模拟身份，无需私钥！）
kubectl auth can-i get pods -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer
# 输出：yes

kubectl auth can-i get secrets -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer
# 输出：no

kubectl auth can-i delete deploy/kubeforge-go -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer
# 输出：no

# 进阶练习：列出 kuboard-viewer 在 kubeforge 空间下的完整权限清单
kubectl auth can-i --list -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer | head -n 25
```

> **测试完记得切回 `kuboard-admin`！** 如果你发现某个按钮突然变灰或报 `403`，第一反应先看顶部是否误留在了 `kuboard-viewer` 身份上。

![切换 kuboard-viewer 只读令牌删除 Pod 触发 403 Forbidden 验权导览](../docs/images/12o_kuboard_viewer_403_banner_webui.png)

**看图导览与操作要点**：
- 红框 ① 确认右上角当前身份已切换为 `kuboard-viewer`（绑定只读角色 `view`），读 Pod 与追日志均正常放行。
- 尝试删除 Pod 时弹出的红框 ② `403 Forbidden` 横幅是 API Server 直接拒签的结果，准确标明缺失 `delete` 动词权限。
- 红框 ③ 提醒内置 `view` 角色默认禁止读取 `Secret`，做完验权后点红框 ④ 返回集群列表切回 `kuboard-admin`。

---

### 6.3 实验 C：多集群纳管原理与 `Token` vs `Kuboard Agent` 两种接入方式对比

真实企业里通常同时有 **开发（dev）**、**测试（staging）**、**生产（prod）** 三套集群，甚至跨 AWS + GCP + 机房混合云。Kuboard v3 的杀手锏就是**一个面板同时纳管多套集群**。

| 对比维度 | **`Token` 直连模式（本册接入 GKE）** | **`Kuboard Agent` 反向代理模式** |
| --- | --- | --- |
| **网络方向** | **Kuboard 主动连 K8s API Server**（要求 `k8s-mgr` 能访问 `https://<IP>:443`） | **集群内 Agent 主动连 Kuboard `:10081`**（内网/NAT 后的私有集群也能纳管！） |
| **典型场景** | 公有云集群（GKE/EKS/ACK）或同 VPC 内网直连集群 | 公司机房防火墙后、家里树莓派/笔记本 `kind` 等**无公网 IP 集群** |
| **要不要在集群里装组件** | **零额外组件！** 只需一个 `ServiceAccount` + RBAC Secret（0 内存开销） | 需要在目标集群部署 `kuboard-agent` Deployment（约占 100–200 MiB 内存） |
| **权限切换能力** | 支持在弹窗中选 `kuboard-admin` / `kuboard-viewer` 等多个 SA | 同样支持绑定用户组与多 RBAC 身份 |
| **本课程为什么选 `Token`** | `k8s-mgr` 与 GKE 同处 `us-central1-a`，直连仅 ~6ms，且**省下 Agent 内存与公网暴露面** | 本脚本 `start_kuboard.sh` 已预留 `10.10.0.2:10081` 端口，想试时随时可启用 |

> **如何把你的第二套集群（例如将来在家练手的 `minikube` / `kind`）也加进来？**
> 只需要回到 Kuboard 首页再点一次 **`+ 添加集群`**，起名 `local-kind-dev`，选择 **Agent** 或 **Token** 接入即可！两个集群会在首页并排成两张卡片，一眼切换，互不干扰。

---

### 6.4 实验 D：查看 Kuboard 操作审计日志 & 备份/升级 `kuboard_data` 数据卷

当团队里有 3 个人共用一套 Kuboard 时，某天测试环境服务突然少了 1 个副本，第一件事就是查**「谁在什么时候点了哪个按钮？」**：

1. 在 Kuboard 右上角或首页导航进入 **`系统设置` → `审计日志`**。
2. 你会看到按时间倒序记录的每一次关键动作：操作人（如 `admin`）、来源 IP、目标集群（`k8s-learn-gke`）、命名空间、资源类型（`Deployment`）、动作（`PUT/PATCH/DELETE`）以及变更前后的 YAML 摘要。
3. **备份持久化卷 `kuboard_data`（运维基本功！）**：由于 Kuboard 把所有集群配置、用户账号与审计日志都存放在 Docker 命名卷 `kuboard_data`（容器内 `/data` 目录），在升级镜像或重装 `k8s-mgr` 前建议做一次冷备：

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 查看卷真实大小与位置
sudo docker system df -v | grep kuboard_data

# 一键打包备份到当前目录（先停 2 秒确保内置 etcd 数据一致）
sudo docker stop kuboard
sudo docker run --rm -v kuboard_data:/data -v "$PWD":/backup alpine:3.20 \
  tar czf /backup/kuboard_data_$(date +%Y%m%d).tar.gz -C /data .
sudo docker start kuboard

# 检查备份文件（注意：内含集群 Token，严禁提交到 Git！）
ls -lh kuboard_data_*.tar.gz
```

```bash
# 如果以后想平滑升级到最新 Kuboard v3 小版本（不丢数据！）：
sudo docker pull eipwork/kuboard:v3
sudo docker rm -f kuboard
bash ~/k8s-learn-gcp/scripts/start_kuboard.sh
# start_kuboard.sh 会自动重新挂载已有的 kuboard_data 卷！
```

---

## 七、初学者术语速查字典（Kuboard 中文界面 ↔ K8s 英文原词）

第一次打开全中文 Kuboard 时，很多中文翻译和英文教程对不上号，查这张表一秒打通：

| Kuboard 界面中文名 | K8s 官方英文原词 | 大白话一句解释 |
| --- | --- | --- |
| **名称空间** | `Namespace` | 把一个大集群隔成“业务 A / 监控 / 日志”等独立房间，防同名冲突 |
| **无状态工作负载** | `Deployment` | 像前端、Go API 这种随便挂掉重建、谁都一样的副本组（最常用！） |
| **有状态工作负载** | `StatefulSet` | 像 Redis、MySQL 这种有固定编号（`-0`, `-1`）和专属硬盘的服务 |
| **守护进程集** | `DaemonSet` | 保证**每台节点不多不少正好跑 1 份**（如日志采集 `Alloy`） |
| **定时任务 / 任务** | `CronJob` / `Job` | 跑完即退的一次性脚本或每天凌晨 2 点自动备份的任务 |
| **容器组** | `Pod` | K8s 调度的最小单位，里面装 1 个或多个共享 IP/硬盘的容器 |
| **服务** | `Service` | 给一组随时换 IP 的 Pod 套上一个固定“前台总机号”（VIP + 域名） |
| **应用路由** | `Ingress` | 把外网 HTTP/HTTPS 请求按域名/路径转发到内部 Service（新一代用 Gateway API） |
| **配置字典** | `ConfigMap` | 存放**非敏感**配置文件（如 Nginx 配置、HTML、环境变量） |
| **保密字典** | `Secret` | 存放密码、API Key、TLS 证书（Base64 编码 + RBAC 单独隔离保护） |
| **存储卷声明** | `PVC (PersistentVolumeClaim)` | 向云厂商“打报告申请一块 5Gi 硬盘”，Pod 挂了数据还在 |
| **网络策略** | `NetworkPolicy` | 集群内部的“东西向防火墙”，规定谁能连 Redis 6379、谁不准连 |
| **水平自动扩缩** | `HPA` | 盯住 CPU/内存，访问量暴涨自动加 Pod，夜深人静自动缩回去省钱 |
| **服务账户** | `ServiceAccount` | 给“程序/容器/Kuboard”发的工作证，配合 RBAC 决定它能调用哪些 API |

---

## 八、初学者毕业神器：Kuboard 鼠标点击 ↔ `kubectl` 命令 20 行对照总表

> **练习方法**：每周在 Kuboard 上点一遍左侧操作，就遮住右列试着默写等价的 `kubectl` 命令！全部通关后你就正式从“图形界面新手”毕业为“CLI + GUI 双修 SRE”了！

![Kuboard 图形巡检 vs kubectl CLI vs Argo CD GitOps 职责边界矩阵](../docs/images/12r_gui_vs_kubectl_gitops_matrix.png)

**看图导览与操作要点**：
- 三者各司其职而非二选一：**Kuboard** 主打中文图形巡检、看红绿卡与只读查日志，降低新手理解成本。
- **`kubectl` CLI** 主打脚本化批处理、`auth can-i` 验权与现场急诊排障，仍是面试与值班硬技能。
- **Argo CD GitOps** 是生产一切配置变更的唯一入口（绑定 Git PR 审批与 `selfHeal`），严禁在 Kuboard 中直接手改生产。

| 序号 | 在 Kuboard 界面怎么点 | 等价的 `kubectl` 终端命令 | 所在分册 |
| --- | --- | --- | --- |
| 1 | 集群概览 → 就绪节点 `2/2` | `kubectl get nodes -o wide` | 第 05 册 |
| 2 | 集群概览 → CPU/内存仪表盘 | `kubectl top nodes` | 第 05 册 |
| 3 | 命名空间卡片 → `+ 创建` | `kubectl create namespace demo` | 第 05 册 |
| 4 | 左侧 `名称空间` → `kubeforge` | `kubectl config set-context --current --namespace=kubeforge` | 第 05 册 |
| 5 | `kubeforge` 概览看全部服务卡片 | `kubectl -n kubeforge get deploy,sts,svc,pods` | 第 06 册 |
| 6 | 详情页 → `伸缩 < 2/2 >` 点右箭头 | `kubectl -n kubeforge scale deploy/kubeforge-go --replicas=3` | 第 06 册 |
| 7 | 详情页 → `调整镜像版本` | `kubectl -n kubeforge set image deploy/kubeforge-go app=...:v2.1.0` | 第 08 册 |
| 8 | 详情页 → 左侧历史版本回滚 | `kubectl -n kubeforge rollout undo deploy/kubeforge-go` | 第 08 册 |
| 9 | 详情页 → `重启`（橙色按钮） | `kubectl -n kubeforge rollout restart deploy/kubeforge-go` | 第 05 册 |
| 10 | 详情页 → `预览/编辑 YAML` | `kubectl -n kubeforge edit deploy/kubeforge-go` | 第 06 册 |
| 11 | 详情页 → 右侧 `Events` 事件流 | `kubectl -n kubeforge describe deploy/kubeforge-go` | 第 10 册 |
| 12 | 左侧 `事件` 菜单看全空间异常 | `kubectl -n kubeforge get events --sort-by=.lastTimestamp` | 第 10 册 |
| 13 | 弹窗 → `追踪日志` | `kubectl -n kubeforge logs -f deploy/kubeforge-go --tail=50` | 第 09 册 |
| 14 | 弹窗 → 红色 `bash ▼` 选 `sh` | `kubectl -n kubeforge exec -it <pod> -- /bin/sh` | 第 06 册 |
| 15 | 弹窗 → `文件浏览器` 下载文件 | `kubectl -n kubeforge cp <pod>:/etc/nginx/conf.d/default.conf ./default.conf` | 第 06 册 |
| 16 | 左侧 `配置中心` → `ConfigMap` | `kubectl -n kubeforge get cm kubeforge-frontend-nginx -o yaml` | 第 06 册 |
| 17 | 左侧 `配置中心` → `Secret` 明文解码 | `kubectl -n kubeforge get secret kubeforge-redis-secret -o jsonpath='{.data.redis-password}' \| base64 -d` | 第 03/06 册 |
| 18 | 左侧 `网络策略` 查看隔离规则 | `kubectl -n kubeforge get networkpolicy -o yaml` | 第 06 册 |
| 19 | 集群 → `存储` → `PV/PVC` | `kubectl get pv,pvc -A` | 第 09 册 |
| 20 | 切换 `kuboard-viewer` 验只读 | `kubectl auth can-i delete deploy -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer` | 第 03 册 |

---

## 九、新手常见报错急救箱与安全清理命令

| 症状 / 报错 | 真正原因 | 一招解决 |
| --- | --- | --- |
| Chrome 打不开 `http://127.0.0.1:10080`，报 `ERR_UNSAFE_PORT` | Chrome 禁用 TCP `10080` 高危端口 | 改用本项目端口 **`10088`**（重跑 `bash ~/k8s-learn-gcp/scripts/start_kuboard.sh` + `-L 10088:127.0.0.1:10088`） |
| 浏览器打开 `127.0.0.1:10088` 报 `ERR_CONNECTION_REFUSED` | SSH 隧道窗口关了，或 `k8s-mgr` 没开机 | 回到第 3.1 节重开隧道窗口（记得先重查最新 `MGR_IP`！） |
| 登录后长期白屏超过 15 秒 | 跨洋 SSH 隧道首次下载 SPA 静态包较慢 | 耐心等 20–40 秒，切勿连按 F5 刷新（会中断下载重头来！） |
| 导入 GKE 时 `ApiServer 地址` 红字报 `必须包含端口号` | GKE 默认地址省略了 `:443` | 末尾手动加上 **`:443`**（形如 `https://34.x.x.x:443`） |
| 导入 GKE 报 `【创建 X509KeyPair 失败】` | 错选了 `KubeConfig` 选项卡（不支持 Token） | 改选第一个 **`Token`** 选项卡填 `:443` 地址与 JWT |
| 点击 Web 终端 `bash` 报 `executable file not found` | 精简 Alpine 镜像未装 `bash` | 点按钮右侧 `▼` 改选 **`sh`** |
| 重建 GKE 后 Kuboard 里的 `k8s-learn-gke` 连不上 | 重建后 API Server IP 与 Token 全换了 | 重跑 `bash ~/k8s-learn-gcp/scripts/gen_kuboard_kubeconfig.sh` 更新地址与 Token |
| 在 Kuboard 里手工扩到 4 副本，5 秒后自己缩回 2 了 | Argo CD 的 `selfHeal: true`（或 HPA）自动纠偏 | 去第 08 册改 GitOps 仓库 `values.yaml`，别跟 GitOps 控制器硬碰硬！ |
| 页面点哪儿都报 `403 Forbidden` 且看不到 Secret | 当前身份停留在只读 `kuboard-viewer` | 回集群列表重进 `k8s-learn-gke`，改选 `kuboard-admin` |
| 忘记修改后的 `admin` 密码 | 密码存在 `kuboard_data` 内置数据库中 | 按官方重置指令在 `k8s-mgr` 上清理 admin 密码并重启容器 |

### 一键停用与卸载（仅当你不再需要 Kuboard 时执行）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 仅停掉容器（保留 kuboard_data 卷里的数据，下次 docker start 秒恢复）
sudo docker stop kuboard

# 若想彻底删除集群内的 Kuboard RBAC 身份与权限
kubectl delete -f ~/k8s-learn-gcp/deploy/kuboard/kuboard-sa.yaml

# 彻底删除容器（仍保留卷）
# sudo docker rm -f kuboard
# 彻底清空所有 Kuboard 数据（谨慎！）
# sudo docker volume rm kuboard_data
```

---

## 本章高频面试真题与深挖追问

### Q1. 为什么把 Kuboard v3 部署在集群外 `k8s-mgr` Docker 中，而不是部署在 GKE 集群内部？
**标准答法**：有三大工程考量——① **故障隔离（避免鸡生蛋问题）**：当 GKE 节点资源打满或网络故障时，集群内面板也跟着打不开，而集群外 `k8s-mgr` 依然能带外连上 ApiServer 救火；② **跨销毁持久化**：每次学完销毁 GKE 省钱，挂载在 `k8s-mgr` 上的 **`kuboard_data` Docker 卷随虚拟机系统盘保留**，停机重启后历史配置、账号与审计记录全在；③ **零公网暴露**：绑定 `127.0.0.1:10088` 经 SSH 隧道访问，防火墙零开放端口。

> **面试官连环追问**：升级 Kuboard 镜像或删掉旧容器重跑 `start_kuboard.sh`，里面的集群配置会丢吗？
> 回答要点：**不会。** 容器数据通过命名卷 `-v kuboard_data:/data` 持久化保存在宿主机上，重跑 `start_kuboard.sh` 会自动重挂原有卷；不过升级前仍建议停容器 2 秒用 `alpine:3.20 tar` 做一次冷备（且备份压缩包含敏感 Token，严禁提交进 Git）。

### Q2. 为什么老教程用 `10080` 端口访问 Kuboard，而本项目必须改成 `10088`？
**标准答法**：Chrome、Edge 等现代浏览器内核将 TCP **`10080`** 列入了不安全端口黑名单（历史 Amanda 备份协议及 NAT Slipstreaming 攻击防护），直接访问会触发 **`net::ERR_UNSAFE_PORT`** 拦截导致白屏打不开。本项目统一改为安全端口 `127.0.0.1:10088`，SSH 隧道同步 `-L 10088:127.0.0.1:10088`，零浏览器参数开箱即用。

> **面试官连环追问**：除了端口黑名单，把 `10088` 绑定成 `-p 127.0.0.1:10088:80` 而不是 `-p 10088:80` 有什么安全意义？
> 回答要点：Docker 默认 `-p 10088:80` 会监听 `0.0.0.0:10088` 并自动改写宿主机 iptables 规则绕过 UFW 等本机防火墙，一旦云防火墙误放行就把 K8s 控制台裸露到全网；绑死 `127.0.0.1` 后强制只有 SSH `-L` 加密隧道才能连入。

### Q3. 接入 GKE 时为什么不能直接粘贴 `~/.kube/config`？你踩了哪两个 Kuboard v3 导入真坑？
**标准答法**：GKE 默认 `kubeconfig` 里不含静态证书，而是通过 `exec` 调用 `gke-gcloud-auth-plugin` 动态换取短期 OAuth Token，但 Kuboard 容器内未装 Cloud SDK 无法运行该插件。我们改用 K8s 1.24+ 手动声明的 SA Token Secret 接入，期间连踩两坑：① `KubeConfig` 选项卡硬编码要求 X509 双向 TLS 证书，报 **`X509KeyPair` 失败**，必须切到 **`Token` 选项卡**；② GKE 地址省略了 HTTPS 默认端口报 **`必须包含端口号`**，必须显式补全 **`:443`**。

> **面试官连环追问**：为什么 K8s 1.24+ 要手动编写 `type: kubernetes.io/service-account-token` 的 Secret 清单？
> 回答要点：从 K8s 1.24 起，出于安全加固不再自动为新建 `ServiceAccount` 生成永久静态 Token Secret（推荐短期 TokenRequest API）。需要对接 Kuboard 这类静态长效客户端时，须显式声明带 `kubernetes.io/service-account.name` 注解的 Secret，控制面才会自动签发 JWT。

### Q4. Kuboard 里 `kuboard-admin` 和 `kuboard-viewer` 双身份分别用什么内置角色？只读能看 `Secret` 吗？
**标准答法**：`kuboard-admin` 绑定 `cluster-admin` 全权用于教学与排障；`kuboard-viewer` 绑定内置只读角色 **`view`**。`view` 可以查看 Pod、Deployment、Service、Events 并实时追踪容器日志，但**严禁修改/删除资源，且默认禁止读取 `Secret` 明文**（返回 HTTP `403 Forbidden`），有效防止新人误删线上服务或泄露数据库密码。

> **面试官连环追问**：不登录网页，怎么用一行 `kubectl` 命令证明 `kuboard-viewer` 没有读取 Secret 和删除 Deployment 的权限？
> 回答要点：使用 `--as` 模拟身份：`kubectl auth can-i get secrets -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer`（预期 `no`）与 `kubectl auth can-i delete deploy/kubeforge-go -n kubeforge --as=system:serviceaccount:kuboard:kuboard-viewer`（预期 `no`）。

### Q5. 什么时候该选 Kuboard `Token` 直连模式，什么时候该选 `Kuboard Agent` 反向模式？
**标准答法**：管理机能直连目标集群 API Server（如本册同 VPC 区域的 GKE、`k8s-mgr` 直连仅 ~6ms）时优先选 **`Token` 直连模式**，**零额外内存开销**；当目标集群位于公司内网防火墙后或家用 NAT 后（如本地 `kind`/树莓派，无公网 IP 暴露）时，改选 **`Kuboard Agent` 模式**，由集群内 Agent 主动反向连回 `k8s-mgr:10081`，缺点是额外占用约 `100–200Mi` 内存。

> **面试官连环追问**：在开启了 Argo CD `selfHeal: true` 的环境里，你在 Kuboard 界面点“伸缩”把 `kubeforge-frontend` 改成 4 副本会怎样？
> 回答要点：几秒内就会被 Argo CD 自动覆盖缩回 Git 声明的 2 副本！因此正确协作纪律是：**Kuboard 只负责可视化巡检、看 `Events`、追日志和进容器诊断，一切配置变更永远走 Git PR → Argo CD**。

### Q6. 在 Kuboard 里点击红色 `bash` Web 终端进入精简 Go/Alpine 容器报 `executable file not found`，怎么处理？
**标准答法**：这是安全精简镜像的正常特征（多阶段构建 + `alpine:3.20` 镜像为了缩小体积与减少攻击面，没有安装 `bash`）。只需点击按钮右侧的下拉箭头 `▼` 改选 **`sh`**（`/bin/sh`）即可丝滑进入容器终端。

> **面试官连环追问**：为什么你在 Kuboard 的 Pod 列表里一眼就能判断 2 个 `kubeforge-go` 副本有没有打散在不同节点上？
> 回答要点：Kuboard 为每个 Pod 卡片直接标出两个蓝色小牌：**`C 10.20.x.x`**（Pod/Container IP，来自 `gke-pods` 网段）和 **`H 10.10.0.x`**（宿主机 Host 节点 IP，来自主子网），看到两个不同的 `H` IP 就证明已经跨节点分布高可用！

---

## 十、本册自检清单与面试怎么讲出彩？

学完本册后，打勾确认你已经掌握这 6 件事：
- [ ] 能说清为什么把 Kuboard 放在集群外 `k8s-mgr` 且绑定 `127.0.0.1:10088`（避开 `10080` + 故障隔离 + 零公网暴露）
- [ ] 能解释为什么 GKE 的 `~/.kube/config` 不能直接粘贴进 Kuboard，以及 `Token` 选项卡 + `:443` 的两个真坑
- [ ] 能在 `kuboard-lab` 里纯鼠标完成 `ConfigMap` + `Deployment` + `Service` 创建，并读懂自动生成的 YAML
- [ ] 亲眼验证过 `kuboard-viewer` 读日志 OK、读 `Secret`/删 `Deployment` 报 `403 Forbidden`
- [ ] 会用 Kuboard 查 `Pod IP`（`C`）与 `Node IP`（`H`）、实时追踪日志、切换 `sh` 进精简容器终端
- [ ] 能不看提示写出 20 行对照表里至少 15 条等价的 `kubectl` 命令

面试官问「**你在日常 K8s 运维中用什么管理工具？怎么控制权限？**」时，可以这样用 STAR 法则回答：
> 「平时排障和演示我会用集群外 `k8s-mgr` 上部署的 **Kuboard v3**（仅绑 `127.0.0.1:10088` 经 SSH 隧道访问，零公网暴露，且规避了 Chrome 对 `10080` 的安全拦截），**同时与 `kubectl` CLI 配合**。接入 GKE 时我没有直接挂载宿主机依赖 `gke-gcloud-auth-plugin` 的 `kubeconfig`，而是基于 K8s 1.24+ RBAC 规范显式声明了 `kuboard-admin` 和只读 `kuboard-viewer` 两个 `ServiceAccount` 与静态 Token Secret，通过 **Token 模式 + 显式 `:443` 端口** 接入，既实现了集群故障时的带外管理，也做到了新人排查日志只读防误删；而任何生产变更则始终走 GitOps（Argo CD），Kuboard 只承担可视化巡检、日志追踪和紧急诊断。」

- 回到 [总目录：GCP 云原生 Kubernetes 与 SRE 完整实战课程](../GCP云原生K8s完整实战图文教程.md)
- 回顾第 03 册权限基石：[第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md)
- 实战故障排障对照：[第 10 册：混沌故障演练、SRE 标准排障 Runbook 与复盘手册](./10-混沌故障演练_SRE标准排障Runbook与复盘手册.md)

---

> **下课省钱操作：隔夜 0 节点休眠 vs 跨周彻底销毁**
> - **隔夜 1–3 天内继续学**：`bash scripts/pause_lab.sh --detach-lb`（GKE 节点缩 `0` + 停 `k8s-mgr`，**`kuboard_data` Docker 卷完好保留不丢配置！**；次日 2 分钟唤醒直接打开 `http://127.0.0.1:10088`）。
> - **跨周超过 3 天不用**：执行 `bash scripts/down_gke.sh` 销毁集群再停 `k8s-mgr`；下次重建 GKE 后记得重跑 `bash scripts/gen_kuboard_kubeconfig.sh` 刷新 Kuboard 里的 `:443` 地址与 Token。

---

> **导航**：← 上一册：[第 11 册：云资源生命周期、日常启停 SOP、零残留销毁与面试通关指南](./11-云资源生命周期_日常启停SOP_零残留销毁与面试通关指南.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 13 册：容器网络 CNI 深度剖析：Flannel 与 Calico 原理对比及 GKE 网络实战](./13-容器网络CNI深度剖析_Flannel与Calico原理对比及GKE网络实战.md) →
