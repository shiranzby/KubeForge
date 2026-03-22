# 第 02 册：VPC 网络规划、子网 CIDR 与防火墙实战

> **导航**：← 上一册：[第 01 册：GCP 账号赠金、CLI 初始化与防扣费体系](./01-GCP账号赠金_CLI初始化与防扣费体系.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) →
>
> **KubeForge 全链路位置**：**第 2 站（网络隔离底座）** · 上一站：[01 赠金与项目](./01-GCP账号赠金_CLI初始化与防扣费体系.md) → 本站产出：自定义 VPC `k8s-learn-vpc`、三段无重叠 CIDR 与 **8 默认 + 12 可选端口 SSH 隧道** → 下一站：[03 双层权限体系](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md)
>
> **本册对应里程碑**：`G0`–`G1`（L1 云上底层网络与安全边界） · **预计学习时长**：60–90 分钟 · **包含标注图**：**23 张**（含真实中文控制台实拍标注截图、控制台分区导览与原理/排障图解）
> **本册学完你能独立做到**：用大白话和园区类比讲清 VPC / 子网 / 次要网段 / 防火墙 / 网络标签 / 路由的关系、零基础口算 CIDR 容量与 GCP 保留地址、用网页与 CLI 核对和创建自定义 VPC `k8s-learn-vpc` 及 GKE VPC-Native 三段无重叠地址池、配置最小暴露防火墙与无公网 IP 的 IAP 隧道、画懂并敲通 **含 Kuboard `10088` 端口的 SSH `-L` 加密隧道**，并精准排查 `timeout` 与 `Connection refused`。

> **最小成本学习卡片（本册属于 `Minimal` 档，GKE `$0/h`！）**：
> 本册所有 VPC、子网、防火墙与 IAP 实验完全不需要启动 GKE Worker 节点。推荐在终端一键进入本册低成本模式：
> ```bash
> bash scripts/resume_lab.sh --chapter 02   # 自动匹配 minimal 档：GKE 保持关闭 ($0/h)
> ```
> 学完本册若要暂歇，停掉 `k8s-mgr` 即可（VPC、子网与防火墙配置本身 **免费持久保留**，下次秒续第 03 册）。

---

## 零、本册配套 YAML 清单、Helm Chart 与镜像下载速查

> 全套仓库总索引见 [docs/artifacts-and-manifests.md](../docs/artifacts-and-manifests.md)。本册创建底层 VPC、防火墙与 SSH 隧道规则，后续分册均复用此网络底座。

| 类别 | 仓库路径 / 组件 | 版本 / 作用 | 官方上游 / 仓库直达链接 |
| --- | --- | --- | --- |
| **SSH 隧道一键脚本** | `scripts/tunnel_helper.ps1` | 8 默认 + 12 可选端口 | [tunnel_helper.ps1](../scripts/tunnel_helper.ps1) |
| **Kuboard 启动脚本** | `scripts/start_kuboard.sh` | 绑定 `127.0.0.1:10088` | [start_kuboard.sh](../scripts/start_kuboard.sh) |
| **Terraform VPC 等价模板** | `infra/terraform/main.tf` | 自定义 VPC + 3 CIDR | [infra/terraform/main.tf](../infra/terraform/main.tf) |
| **GKE 建群脚本（引用 CIDR）** | `scripts/up_gke.sh` | `--enable-ip-alias` | [up_gke.sh](../scripts/up_gke.sh) |
| **VPC-Native 官方文档** | Google Cloud Docs | 别名 IP 与子网规划 | [GCP VPC-Native 指南](https://cloud.google.com/kubernetes-engine/docs/concepts/alias-ips) |
| **IAP TCP 转发官方文档** | Google Cloud Docs | `35.235.240.0/20:22` | [GCP IAP SSH 文档](https://cloud.google.com/iap/docs/using-tcp-forwarding) |

---

## 一、零基础大白话导读：什么是 VPC 网络？

### 1.1 生活类比：把你的云上世界想成一座「封闭式写字楼园区」

初学者听到 VPC、CIDR、网关、防火墙、网络标签这些词容易头皮发麻。其实把 GCP 云网络翻译成**写字楼园区**，每个概念一秒对号入座：

- **VPC（`k8s-learn-vpc`）**：整座园区的**围墙与地皮**，不同公司的园区互相看不见。
- **子网（`k8s-learn-subnet`）**：园区里划分的**门牌号段**。因为我们用的是 GKE，光有一套门牌不够，得给三拨人分开编号：**办公楼/宿主机（Node）、员工工位（Pod）、前台总机（Service）**。
- **默认网关（`10.10.0.1`）**：每栋楼的**收发室大门**，数据包想出这栋楼都要先敲它的门。
- **Private Google Access（专用 Google 访问通道）**：园区的**内部快递专线**——机器就算没公网 IP，也能走内网直达 Google 的镜像仓库（Artifact Registry）和日志中心。
- **防火墙规则（Firewall Rules）+ 网络标签（Network Tags）**：园区门岗的**安检放行表 + 员工胸牌**。只有胸牌上写着 `k8s-mgr` 的那一台机器，门岗才允许外面的人走 `22` 号门（SSH）找它！

### 1.2 为什么生产与 SRE 绝不能直接用 `default` 自动模式 VPC？

GCP 新建项目时自带一张名叫 `default` 的自动模式网络（Auto Mode）。面试里把 GKE 直接建在 `default` 里，会被一眼看穿是“照着 5 分钟 demo 抄的”，有 4 大致命硬伤：

| 对比维度 | `default` 自动模式 VPC（反面教材） | `k8s-learn-vpc` 自定义模式 VPC（本项目） |
| --- | --- | --- |
| **子网数量** | Google 在全球 **40+ 个区域**自动各撒一个 `/20` 子网 | **只在需要的 `us-central1` 建 1 个 `10.10.0.0/20`** |
| **网段冲突风险** | 以后做 VPC 对等连接（Peering）或接公司 VPN 极易撞网段 | 提前锁定 `10.10 / 10.20 / 10.30` 三块无重叠私网地址 |
| **默认防火墙** | 预置宽泛规则（放行全部来源 `22/3389/ICMP`） | **零默认放行规则**，每条都按需最小化创建 |
| **GKE 地址规划** | 没有提前规划好的 Pod / Service 次要网段 | 节点、Pod、Service 地址池彻底分离，路由直达 |

![默认 default VPC vs 自定义 k8s-learn-vpc 三段隔离对比矩阵](../docs/images/02n_default_vs_custom_vpc_matrix.png)

**看图导览与操作要点**

- 先看左列 `default` 自动模式红线：全球 40+ 个区域自动铺开 `/20` 子网，且预置全放开 `22/3389/ICMP` 防火墙，易撞网段、攻击面大。
- 再看中列 `k8s-learn-vpc` 本项目方案：只在 `us-central1` 建 `10.10.0.0/20` 主段，并预留 `10.20.0.0/16` 与 `10.30.0.0/20` 两段无重叠次要范围。
- 若未来涉及多环境对接或 VPC Peering，对照右列提前做统一 IPAM 地址规划，并预留 `10.11.0.0/23` 区域代理专用子网。

### 1.3 手把手导航：在 GCP 控制台认识 `k8s-learn-vpc`

**执行环境**：`[GCP 网页控制台点击路径]`
`左上角 ≡ 导航菜单 → VPC 网络 → VPC 网络 → 点击 k8s-learn-vpc`
（直达：`https://console.cloud.google.com/networking/networks/details/k8s-learn-vpc?project=k8s-learn-shy&hl=zh-cn&pageTab=OVERVIEW`）

![VPC 网络标注图](../docs/images/03_vpc_network_annotated.png)

请按截图上的 **红框 ① → ② → ③** 逐项查看：

1. **红框 ①（顶部标签页 `子网`）**：
   - 点击进去会列出挂在 `k8s-learn-vpc` 下面的所有子网（本项目只有 `k8s-learn-subnet`）。点击子网名字即可看到主范围 + 两个次要范围（见下一张图！）。
2. **红框 ②（顶部标签页 `防火墙`）**：
   - 点击这里**只看 `k8s-learn-vpc` 自己的防火墙规则**，非常清爽，不会被项目里旧的 `default` VPC 规则干扰视线。旁边还有 `路由` 标签页，以后 GKE 启动后能亲眼看到集群自动加了哪些内网路由！
3. **红框 ③（`子网创建模式` = `自定义子网`）**：
   - **重点验收字段**：必须显示 **`自定义子网`**（而不是「自动」）。
   - 同时顺眼核对上下 3 个默认值：**`最大传输单元 (MTU)` = `1460`**（GCP 标准默认，控制台不可改）、**`VPC 网络 ULA 内部 IPv6 范围` = `停用`**、**`动态路由模式` = `区域级`**（单区域实验无需开启昂贵的全局跨洲传播）。

![【云端实拍标注】创建自定义 VPC 网络表单（必选「自定义」子网模式）](../docs/images/02h_real_vpc_create_form.png)

**实拍核验与点击要点**：
- **① 必选「自定义」子网模式**：放弃「自动」模式，避免 GCP 在全球 40+ 区域自动铺开子网造成网段重叠与排障噪音。
- **② 手填主子网与区域**：在下方「子网」表单中指定名称 `k8s-learn-subnet`、区域 `us-central1` 与 `IPv4（单栈）` 主范围。
- **③ 保持默认 MTU 1460**：上方「自动设置 MTU」保持勾选，确保后续节点通信与 GKE VPC-Native 正常协同。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解创建自定义 VPC 表单字段与默认防火墙取消项，与上方云端实拍相互对照。

![GCP Console 创建自定义 VPC k8s-learn-vpc 表单导览](../docs/images/02h_vpc_create_form_webui.png)

**看图导览与操作要点**

- 打开创建页先看顶部 URL 与项目 ID（标号 ①），确认是 `k8s-learn-shy`，避免把 VPC 误建到其他项目。
- 在「子网创建模式」（标号 ③）务必选择**自定义**而非自动，同时保持预置防火墙规则全部**不勾选**（标号 ④），实现零默认放行。
- 名称填 `k8s-learn-vpc`（创建后不可直接改名），MTU 保持默认 `1460`、动态路由选**区域级**（标号 ⑤）后点「创建」。

---

## 二、零基础 CIDR 数学与 GKE 三段地址池规划（面试必考！）


![VPC-Native 三段 CIDR 划分与 /20 子网 4,091 IP 计算](../docs/images/02g_cidr_overlap_and_4091_math.png)

> **图解导读**：`10.10.0.0/20`（节点/VM）、`10.20.0.0/16`（Pod 别名 IP）、`10.30.0.0/20`（ClusterIP）三段地址严禁与公司内网/Cloud SQL 对等网段重叠；GCP 固定保留每个子网的首 2 + 尾 2 共 4 个系统地址（因此 `/20` 的 4,096 个地址实际可用 4,092 个，文档中常口误写作 4,091）。

### 2.1 1 分钟学会 CIDR 算法（公式只有 1 个！）

```mermaid
flowchart TD
    IPV4["32-bit IPv4 地址：10.10.0.0 / 20"] --> FIX["前 20 位固定（网络前缀，不可变）"]
    IPV4 --> HOST["后 12 位可变（主机位：32 - 20 = 12）"]
    HOST --> TOTAL["总地址数 = 2 的 12 次方 = 4,096 个<br/>范围 10.10.0.0 ~ 10.10.15.255"]
    TOTAL --> RESV["GCP 固定保留 4 个系统地址<br/>.0 网络 · .1 网关 · .15.254 预留 · .15.255 广播"]
    TOTAL --> USABLE["实际可分给 VM / 节点：4,092 个 IP"]
```

很多人看到 `10.10.0.0/20` 中的 `/20` 就懵。记住：**IPv4 地址一共 `32` 个二进制位，斜杠后面的数字 `P` 表示“前面固定不能动的位数”，剩下的 `32 − P` 位能自由组合出多少种门牌号，就是总 IP 数！**

$$\text{总 IP 数} = 2^{(32 - P)}$$

| 常见掩码 `P` | 可变位数 `32 − P` | 总 IP 数 `2^(32-P)` | 生活直观规模 |
| --- | --- | --- | --- |
| `/32` | `0` | **`1`** | 精确指某 1 台机器（如 `你的公网IP/32`） |
| `/24` | `8` | **`256`** | GKE **每台节点默认独占的 Pod 号段** |
| `/23` | `9` | **`512`** | 区域级 Envoy 代理子网推荐最小尺寸 |
| `/22` | `10` | **`1,024`** | 小型部门网段（Google 健康检查段之一） |
| `/21` | `11` | **`2,048`** | 中型办公室网段 |
| `/20` | `12` | **`4,096`** | 本项目 `k8s-learn-subnet` 主网段 & `gke-services` |
| `/16` | `16` | **`65,536`** | 本项目 `gke-pods` 巨型地址池（够 256 台节点！） |

> **GCP 子网的「4 个保留地址」铁律**：
> 在**主 IPv4 范围**里，GCP 永远会征用 4 个地址不让你分给虚拟机：
> 1. **第 1 个（`.0`）**：网络地址（例如 `10.10.0.0`）
> 2. **第 2 个（`.1`）**：默认网关（例如 `10.10.0.1`）
> 3. **倒数第 2 个（`.15.254`）**：GCP 未来扩展保留地址
> 4. **最后一个（`.15.255`）**：广播地址
> 所以 **`10.10.0.0/20` 理论可用 IP = `4,096 − 4 = 4,092` 个**！

### 2.2 为什么 GKE VPC-Native（IP Alias）一定要 3 段不重叠的 CIDR？

老式 K8s（如 Flannel VXLAN）会在宿主机网卡外再套一层信封封包通信，性能损耗大；GKE 的 **VPC-Native（别名 IP）模式**直接让每个 Pod 都拥有**真实合法的 VPC 内网 IP**，跨节点不用二次封包，还能直接对接 Google 负载均衡 **NEG（网络端点组）**直连 Pod！

![自定义 VPC 三段无重叠 CIDR 与 VPC-Native 直连路由图](../docs/images/02d_vpc_three_cidr_routing.png)

> **图解速读**：`10.10.0.0/20`（主网段，`4,092` 可用）只放管理机与节点，`10.20.0.0/16`（`gke-pods`）每台节点切走一个 `/24`，`10.30.0.0/20`（`gke-services`）专供 `ClusterIP`；后续如果启用区域级 Envoy Gateway，可零重叠新增 `10.11.0.0/23`（`REGIONAL_MANAGED_PROXY`）。

```mermaid
flowchart LR
    subgraph VPC["自定义 VPC：k8s-learn-vpc（三段地址绝不重叠！）"]
        direction TB
        N["① 主网段 k8s-learn-subnet<br/>10.10.0.0/20（4,096 总 IP）<br/>网关：10.10.0.1<br/>放：k8s-mgr (10.10.0.2) + GKE 节点 (10.10.0.4/.5)"]
        P["② 次要网段 gke-pods<br/>10.20.0.0/16（65,536 个 Pod 别名 IP）<br/>每节点切 1 个 /24（256 IP，上限 110 Pod）<br/>实测 Pod：10.20.0.13 / 10.20.1.9"]
        S["③ 次要网段 gke-services<br/>10.30.0.0/20（4,096 个 ClusterIP）<br/>实测 Service：10.30.13.169 / 10.30.7.54"]
    end
    N ---|"VPC 内直接路由，无 VXLAN 封包损耗"| P
    P ---|"kube-proxy / Dataplane 映射"| S
```

| 地址池角色 | 名称 | CIDR | 总 IP 数 | 实际用途与容量算账 |
| --- | --- | --- | --- | --- |
| **主网段** | `k8s-learn-subnet` | `10.10.0.0/20` | `4,096`（理论可用 `4,092`） | `k8s-mgr` 管理机 + GKE Worker 节点（实测 `10.10.0.4`, `10.10.0.5`）+ 内部 LB |
| **次要网段 1** | `gke-pods` | `10.20.0.0/16` | `65,536` | 全集群 Pod IP。每节点默认切 `/24`（`256` IP）→ **最多支撑 `65,536 ÷ 256 = 256` 台节点！** |
| **次要网段 2** | `gke-services` | `10.30.0.0/20` | `4,096` | 供 `kube-apiserver` 分配 Service `ClusterIP`（够建 4,000+ 个微服务！） |

> **新手致命误区预警**：很多人随手把 `gke-pods` 设成 `/24`（256 个 IP）。GKE 为了快速给节点预分配地址，默认按「≥ 2 × `max-pods-per-node(110)` 的最小 2 的幂次」切段，**第 1 台节点直接吃掉一整个 `/24`，第 2 台节点直接因为没 IP 创建失败！** 所以 `gke-pods` 起步至少给 `/18` 或本项目用的 `/16`！

#### 3 分钟随堂小练习（零基础动手算懂不重叠网段！）

1. **算出 `10.10.0.0/20` 的起始地址与结束地址**：
   - `/20` 表示第 3 段有 `24 − 20 = 4` 位可变，即块大小 = `2^4 = 16`。
   - 所以范围是 **`10.10.0.0` ～ `10.10.15.255`**（共 `16 × 256 = 4,096` 个 IP）。
2. **判断 `10.10.8.0/21` 和 `10.11.0.0/23` 哪个能加进 `k8s-learn-vpc`？**
   - `10.10.8.0/21` 落在 `10.10.8.0 ~ 10.10.15.255`，**和主网段 `10.10.0.0/20` 正面撞车！** [禁止] 创建会报 `overlapping`。
   - `10.11.0.0/23` 落在 `10.11.0.0 ~ 10.11.1.255`，**完美避开 `10.10.0.0/20`、`10.20.0.0/16`、`10.30.0.0/20`**！[通过] 这就是第七章区域代理专用子网选它的原因。
3. **如果某集群预计最多扩容到 `50` 台节点，每台跑 `110` 个 Pod，`gke-pods` 至少要开多大掩码？**
   - 每节点需要 1 个 `/24`（`256` IP），`50 × 256 = 12,800` 个 IP。
   - 查表 `/19 = 8,192`（不够），`/18 = 16,384`（够用，最多 64 台节点！）。本项目直接给了 **`/16`（256 台节点）**，留足余量。

### 2.3 手把手导航：核对 `k8s-learn-subnet` 子网详情与次要范围

**执行环境**：`[GCP 网页控制台点击路径]`
`VPC 网络 → VPC 网络 → k8s-learn-vpc → 子网 → 点击 k8s-learn-subnet`
（直达：`https://console.cloud.google.com/networking/subnetworks/details/us-central1/k8s-learn-subnet?project=k8s-learn-shy&hl=zh-cn`）

![子网详情与三段 CIDR 标注图](../docs/images/02b_vpc_subnet_details_annotated.png)

请按截图上的 **红框 ① → ② → ③ → ④** 逐列仔细看懂（**有一个超级容易困惑的数字，下面给你揭秘！**）：

1. **红框 ①（`主要 IPv4 范围`：`10.10.0.0/20`）**：
   - **逐列判读**：`主要 IPv4 范围 = 10.10.0.0/20` | `权限类型 = Internal` | `预留的内部范围 = 无` | `利用率 = 0.12%` | **`已使用的 IP 地址数量 = 5`** | **`可用 IP 地址数量 = 4091`**。
   - **揭秘：为什么截图写 `4091` 而不是教科书说的 `4092`？** 算一下：`4091 + 5 = 4096`！截图拍摄时 **`k8s-mgr` 管理机（`10.10.0.2`）正在运行**，所以 `4 个 GCP 保留地址 + 1 台正在运行的 VM = 5 个已用`，剩下空闲可分配的正好是 **`4091`** 个！
2. **红框 ②（`次要 IPv4 范围` 第 1 行：`gke-pods`）**：
   - **逐列判读**：`子网范围名称 = gke-pods` | `次要 IPv4 范围 = 10.20.0.0/16` | `利用率 = 0%` | `已使用 = 0` | `可用 = 65536`（因为当时 GKE 尚未启动或已销毁，所以 100% 空闲！）。
3. **红框 ③（`次要 IPv4 范围` 第 2 行：`gke-services`）**：
   - **逐列判读**：`子网范围名称 = gke-services` | `次要 IPv4 范围 = 10.30.0.0/20` | `利用率 = 0%` | `已使用 = 0` | `可用 = 4096`。
   - **记住这两个名字**：`gke-pods` 和 `gke-services` 必须一字不差，第 05 册创建 GKE 时会直接引用它们！
4. **红框 ④（`网关`：`10.10.0.1`）**：
   - 这就是前面讲的「整栋楼收发室大门」，所有实例路由出本子网都会经过它。
   - 注意红框 ④ 正下方刚露出 **`专用 Google 访问通道`**（Private Google Access）栏目，确保它是**「已开启」**状态！

![【云端实拍标注】k8s-learn-subnet 三段 CIDR 地址池实拍](../docs/images/02i_real_subnet_secondary_cidrs.png)

**实拍核验与点击要点**：
- **① 主网段 `10.10.0.0/20`（节点/VM）**：实拍显示已使用 IP `5`、可用 IP `4091`（利用率 `0.12%`），网关为 `10.10.0.1`。
- **② 次要网段零重叠**：`gke-pods` 绑定 **`10.20.0.0/16`**（可用 `65536`）、`gke-services` 绑定 **`10.30.0.0/20`**（可用 `4096`），支撑 GKE VPC-Native 别名路由。
- **③ 专用 Google 访问通道已开启**：确认页脚「专用 Google 访问通道 = 开启」，让无公网流量需求的内网节点仍可拉取 Artifact Registry 与访问 Google API。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解主子网与次要 IPv4 范围表单配置结构，与上方云端实拍相互对照。

![添加主子网与 Pods / Services 次要 IPv4 地址范围页面导览](../docs/images/02i_subnet_secondary_cidr_webui.png)

**看图导览与操作要点**

- 先核对顶部三张地址池卡片（标号 ①）：`10.10.0.0/20`（节点/VM）、`10.20.0.0/16`（Pod）、`10.30.0.0/20`（Service）三段边界绝无重叠。
- 在主子网表单把区域选为 `us-central1`、主范围填 `10.10.0.0/20`（标号 ②），并把**专用 Google 访问通道**切到「开启」（标号 ③）。
- 点「+ 添加次要范围」依次录入 `gke-pods` = `10.20.0.0/16`（标号 ④）与 `gke-services` = `10.30.0.0/20`（标号 ⑤），名称拼写必须一字不差。

---

> [!TIP] **本地 `kubeadm` ↔ 公有云 `GKE` 迁移速查（网络与防火墙）**
> - 本地 `kubeadm init --pod-network-cidr=10.244.0.0/16` 手工装 Flannel/Calico，节点端口靠 `iptables` / `firewalld`；
> - GKE VPC-Native 用 **IP Alias 三段地址池**（`10.10.0.0/20` 节点 / `10.20.0.0/16` Pod / `10.30.0.0/20` Service）直通云 VPC 路由表，防火墙改用云级 Network Tag 规则，切记放行 Google 健康检查段 `130.211.0.0/22` 与 `35.191.0.0/16`。

## 三、手把手创建自定义 VPC 与三段地址池子网（CLI 实操）

### 3.1 纯命令执行（从零复现参考；已存在则直接跳去 `describe` 核验）

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 创建自定义模式 VPC（关闭自动在全球 40+ 区域乱撒子网）
gcloud compute networks create k8s-learn-vpc `
  --project=k8s-learn-shy `
  --subnet-mode=custom `
  --bgp-routing-mode=regional `
  --description="Custom VPC for KubeForge GKE learning lab"

# 2. 在 us-central1 创建主子网 + 绑定 Pod/Service 两个次要范围 + 开启 Private Google Access
gcloud compute networks subnets create k8s-learn-subnet `
  --project=k8s-learn-shy `
  --network=k8s-learn-vpc `
  --region=us-central1 `
  --range=10.10.0.0/20 `
  --secondary-range=gke-pods=10.20.0.0/16,gke-services=10.30.0.0/20 `
  --enable-private-ip-google-access

# 3. 核验 VPC 与子网配置（已建好环境直接敲这两条即可！）
gcloud compute networks list --project=k8s-learn-shy `
  --format="table(name,x_gcloud_subnet_mode,routingConfig.routingMode,mtu)"
gcloud compute networks subnets describe k8s-learn-subnet `
  --project=k8s-learn-shy `
  --region=us-central1
```

### 3.2 参数逐行掰开讲

| 参数 | 大白话作用 | 不写或写错的后果 |
| --- | --- | --- |
| `--subnet-mode=custom` | 开启自定义子网模式 | 若漏写，GCP **默认会帮你建成 `auto` 模式**，全球铺满子网！ |
| `--bgp-routing-mode=regional` | 区域级动态路由（仅在 `us-central1` 内传播） | 单区域实验不需要 `global`，更收敛省心 |
| `--range=10.10.0.0/20` | 主网段（Node 与 VM 网卡用） | 不可与 `gke-pods`、`gke-services` 或未来 Peering 网络重叠 |
| `--secondary-range=gke-pods=...,gke-services=...` | 一次声明两段别名 IP 地址池 | 名字拼错会导致第 05 册 `gcloud container clusters create` 报找不到 secondary range |
| `--enable-private-ip-google-access` | **开启私有 Google 访问** | 如果节点未来没有公网 IP，不加这一项将**无法拉取同区 Artifact Registry 镜像**、也无法上报日志和监控！ |

### 3.3 预期标准输出逐列判读

`gcloud compute networks subnets list --project=k8s-learn-shy --filter="network~k8s-learn-vpc"` 输出：

```text
NAME              REGION       NETWORK        RANGE         STACK_TYPE  IPV6_ACCESS_TYPE  PRIVATE_IP_GOOGLE_ACCESS
k8s-learn-subnet  us-central1  k8s-learn-vpc  10.10.0.0/20  IPV4_ONLY                     True
```

- 必须确认 `PRIVATE_IP_GOOGLE_ACCESS` 列为 **`True`**！

`gcloud compute networks subnets describe` 关键 YAML 输出：

```yaml
gatewayAddress: 10.10.0.1
ipCidrRange: 10.10.0.0/20
name: k8s-learn-subnet
privateIpGoogleAccess: true
secondaryIpRanges:
- ipCidrRange: 10.20.0.0/16
  rangeName: gke-pods
- ipCidrRange: 10.30.0.0/20
  rangeName: gke-services
```

> **如果已建好子网，后来发现忘了开 Private Google Access 怎么办？不用删重建！一条 `update` 热开**：
> ```powershell
> gcloud compute networks subnets update k8s-learn-subnet --region=us-central1 --project=k8s-learn-shy --enable-private-ip-google-access
> ```

---

## 四、最小暴露防火墙规则设计与网络标签实战

### 4.1 记住 GCP 防火墙的 3 条铁律（附优先级匹配图！）

1. **有状态（Stateful）**：一旦放行了入站 `TCP:22`，机器发回来的响应包**自动放行**，不用再配出站规则。
2. **默认白名单制**：没有明确写 `ALLOW` 的入站流量，会被优先级 **`65535`** 的隐式规则全部丢弃；而出站流量默认全部放行。
3. **规则挂在 VPC 上，靠「网络标签（`--target-tags`）」精准点名**：它不像传统路由器那样绑在某台机器身上，而是像园区统一规定「只允许贴了 `k8s-mgr` 胸牌的机器接外线电话」。

```mermaid
flowchart TD
    PKT["公网数据包敲门（入站 INGRESS）"] --> R900{"优先级 900：k8s-learn-allow-iap-ssh<br/>源在 35.235.240.0/20 + TCP:22 + 目标含 k8s-mgr？"}
    R900 -- "命中 ✓" --> OK1["ALLOW（放行 · 零公网 IP IAP 隧道）"]
    R900 -- "未命中" --> R1000A{"优先级 1000：k8s-learn-allow-internal<br/>源在 10.10/20 · 10.20/16 · 10.30/20？"}
    R1000A -- "命中 ✓" --> OK2["ALLOW（放行 · VPC 内网互访）"]
    R1000A -- "未命中" --> R1000B{"优先级 1000：k8s-learn-allow-mgr-ssh<br/>TCP:22 + 目标标签含 k8s-mgr？"}
    R1000B -- "命中 ✓" --> OK3["ALLOW（放行 · 实验期 SSH 管理）"]
    R1000B -- "未命中（例如访问 8080 / 10088 或打向 GKE 节点 22）" --> R65535["优先级 65535：隐式拒绝全部入站<br/>直接静默丢包 → 客户端看到 Connection timed out!"]
```

### 4.2 手把手导航：核对防火墙策略列表（解释一个初学者必问的疑惑！）

**执行环境**：`[GCP 网页控制台点击路径]`
`导航菜单 → 网络安全 → 防火墙政策`（或在 `k8s-learn-vpc` 详情页点 **`防火墙`** 标签页；直达：`https://console.cloud.google.com/net-security/firewall-manager/firewall-policies/list?project=k8s-learn-shy&hl=zh-cn`）

![防火墙规则标注图](../docs/images/02c_vpc_firewall_rules_annotated.png)

请按截图上的 **红框 ① → ② → ③ → ④** 逐项查看：

1. **红框 ①（顶部 `+ 创建防火墙规则` 按钮）**：
   - **注意区分**：左边是 `+ 创建防火墙政策`（集团级高级策略），我们平时建单条规则点右侧的 **`+ 创建防火墙规则`**。
   - **初学者必问疑惑**：*「咦？上面为什么还列着 4 条 `default-allow-icmp`、`default-allow-internal`、`default-allow-rdp`、`default-allow-ssh`？」*
     **别慌！** 这个全局页面会把整个项目里**所有 VPC** 的规则都列出来，那 4 条属于项目自带但我们不使用的 `default` VPC，**完全不影响 `k8s-learn-vpc`！**（想眼不见为净，可以在 `过滤条件` 里输入 `网络:k8s-learn-vpc`，或从 `k8s-learn-vpc → 防火墙` 标签页看）。
2. **红框 ②（`k8s-learn-allow-internal`）**：
   - **逐列判读**：`方向 = 入站` | `目标 = 应用到所有`（仅限 `k8s-learn-vpc` 内部）| `过滤条件 = IP 地址范围`（即 `10.10.0.0/20, 10.20.0.0/16, 10.30.0.0/20`）| `协议/端口 = tcp, udp, icmp`。
   - **作用**：保证节点间 kubelet、CoreDNS（UDP 53）、Prometheus 指标抓取（9090/9100/8080）、Redis（6379）内部畅通无阻。
3. **红框 ③（`k8s-learn-allow-mgr-ssh`）**：
   - **逐列判读**：`方向 = 入站` | `协议/端口 = tcp:22` | 仅限 SSH 远程登录。
4. **红框 ④（`目标` 列灰色胶囊：`k8s-mgr`）**：
   - **这是安全灵魂！** 它说明 `tcp:22` 只对打了 **`k8s-mgr`** 网络标签的管理机生效；**以后建出来的 2 台 GKE Worker 节点没有这个标签，哪怕有公网 IP 也不会把 22 端口暴露给互联网！**

![【云端实拍标注】VPC 防火墙政策与规则列表入口（Cloud NGFW）](../docs/images/02j_real_vpc_firewall_tab.png)

**实拍核验与点击要点**：
- **① 顶部规则创建入口**：页面顶部提供 `+ 创建防火墙政策` 与 `+ 创建防火墙规则` 两个入口，可统一按项目或 VPC 管理入站/出站策略。
- **② 按优先级与网络核验**：表格底部可见 `default` 网络自带的 `default-allow-icmp`、`default-allow-internal`（优先级 `65534`），提醒务必按「网络」列过滤出 `k8s-learn-vpc` 核对最小放行规则。
- **③ 留意安全红线**：页面明确提示「此项目中禁止 SMTP 端口 25」，并在确认自定义规则前逐行核对「目标」与「协议/端口」列。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 VPC 防火墙列表字段与 `0.0.0.0/0:22` 风险预警结构，与上方云端实拍相互对照。

![VPC 防火墙规则列表导览：白名单放行与全放开 0.0.0.0/0:22 预警](../docs/images/02j_firewall_rules_list_webui.png)

**看图导览与操作要点**

- 左侧栏直接从 `k8s-learn-vpc` 的「防火墙」标签进入（标号 ①），自动隔离掉 `default` VPC 的旧规则干扰。
- 按优先级升序判读：优先级 `900` 的 IAP SSH 规则（标号 ②）最先命中；优先级 `1000` 放行内网三段互通（标号 ③）与 Google 健康检查探测段（标号 ④）。
- 重点避开红底反面行（标号 ⑤）：严禁创建「来源 `0.0.0.0/0` + 未限网络标签 + `tcp:22`」的规则；未匹配流量最终被优先级 `65535` 隐式全拒。

### 4.3 CLI 创建 3 条规则（含生产进阶 IAP 无公网 SSH）

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 规则 1：允许 VPC 内三段地址（节点、Pod、Service）互相通信
gcloud compute firewall-rules create k8s-learn-allow-internal `
  --project=k8s-learn-shy `
  --network=k8s-learn-vpc `
  --direction=INGRESS `
  --priority=1000 `
  --action=ALLOW `
  --rules=tcp,udp,icmp `
  --source-ranges=10.10.0.0/20,10.20.0.0/16,10.30.0.0/20

# 规则 2（实验期便捷版）：仅对带 k8s-mgr 标签的管理机放行 TCP 22
# （生产进阶：可把 0.0.0.0/0 收紧为你当前出口公网 IP/32，或直接改用规则 3！）
gcloud compute firewall-rules create k8s-learn-allow-mgr-ssh `
  --project=k8s-learn-shy `
  --network=k8s-learn-vpc `
  --direction=INGRESS `
  --priority=1000 `
  --action=ALLOW `
  --rules=tcp:22 `
  --source-ranges=0.0.0.0/0 `
  --target-tags=k8s-mgr

# 规则 3（生产推荐进阶 · 零公网 IP 方案）：仅允许 Google IAP 官方代理网段访问 22 端口
# 优先级设为 900（数字越小越优先！），配合删除管理机公网 IPv4 可再省 $0.005/小时
gcloud compute firewall-rules create k8s-learn-allow-iap-ssh `
  --project=k8s-learn-shy `
  --network=k8s-learn-vpc `
  --direction=INGRESS `
  --priority=900 `
  --action=ALLOW `
  --rules=tcp:22 `
  --source-ranges=35.235.240.0/20 `
  --target-tags=k8s-mgr
```

#### 参数逐项精讲

| 参数 | 含义 | 安全红线 |
| --- | --- | --- |
| `--direction=INGRESS` | 控制**入站**流量 | 默认出站全放行，无需手动加 EGRESS |
| `--priority=900` / `1000` | 优先级（`0–65535`，**数值越小优先级越高**） | 隐式拒绝所有入站的优先级是 `65535` |
| `--target-tags=k8s-mgr` | 只命中带此网络标签的虚拟机 | **严禁不加 `--target-tags` 把 22 端口开给全网！** |
| `--source-ranges=35.235.240.0/20` | Google 官方 **IAP TCP 转发** 固定来源网段（共 `4,096` 个 IP） | 开启后即可删掉 `k8s-learn-allow-mgr-ssh` 与管理机公网 IP，暴力扫描归零 |

### 4.4 进阶实战：零公网 IP 的 IAP 隧道 SSH 登录

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 前提：1) 已启用 iap.googleapis.com；2) 规则 3 已建；3) 当前账号拥有 roles/iap.tunnelResourceAccessor
gcloud services enable iap.googleapis.com --project=k8s-learn-shy

# 即使 k8s-mgr 完全没有公网 IPv4，依然能经过 Google IAP 身份校验安全登进去！
gcloud compute ssh k8s-mgr `
  --project=k8s-learn-shy `
  --zone=us-central1-a `
  --tunnel-through-iap
```

> **面试 20 秒加分回答**：「你们跳板机怎么防公网 SSH 暴破？」
> 答：「我们把公网 `0.0.0.0/0:22` 全关，跳板机**不绑公网 IPv4**（顺带省 `$0.005/h`），防火墙只放行 Google IAP 官方段 `35.235.240.0/20` 给指定网络标签，再配合 IAM `roles/iap.tunnelResourceAccessor` 做身份认证和审计留痕。」

![【云端实拍标注】创建最小暴露防火墙规则表单（IAP SSH 模板）](../docs/images/02k_real_firewall_iap_ssh.png)

**实拍核验与点击要点**：
- **① 限定目标网络标记**：在「目标」下拉选「指定的目标标记」并填入 `k8s-mgr`，确保规则只命中管理机而不波及 GKE Worker 节点。
- **② 来源收窄至 IAP 官方网段**：在「来源过滤条件」选 `IPv4 范围` 并填入 **`35.235.240.0/20`**，配合优先级 `900` 实现零公网 IP 加密 SSH 登录。
- **③ 按需切换日志与网络**：记得把「网络」从默认的 `default` 切到 `k8s-learn-vpc`，学习期日志保持关闭以省去 Logging 费用。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解 IAP TCP 转发规则的优先级、协议端口与来源网段结构，与上方云端实拍相互对照。

![IAP TCP 转发防火墙规则配置页导览（35.235.240.0/20 -> TCP 22）](../docs/images/02k_iap_ssh_tunnel_rule_webui.png)

**看图导览与操作要点**

- 创建 `k8s-learn-allow-iap-ssh` 时把优先级设为 `900`（标号 ①），确保高于实验期的 `1000` 优先级规则。
- 「目标」必须选「指定的目标标签」并填入 `k8s-mgr`（标号 ②），避免 Worker 节点意外暴露 22 端口。
- 来源 IPv4 范围精确填入 Google 官方 IAP 段 `35.235.240.0/20`（标号 ③），协议端口仅勾 `TCP:22`（标号 ④），切勿顺手打开 `10088/13000/18443`。
- 保存后检查底部前置清单（标号 ⑤）：确认已启用 `iap.googleapis.com` 并授予 `roles/iap.tunnelResourceAccessor`，再用 `--tunnel-through-iap` 登录。

---

> [!IMPORTANT]
> **实操时机说明**：第 5–6 节中涉及连接 `k8s-mgr`、`nc` 探测 GKE 节点内网 IP（`10.10.0.4`）以及访问 Kuboard `:10088` 的命令，**请先完整通读理解原理，实际动手敲命令放到完成第 04 册（建好 `k8s-mgr`）、第 05 册（建好 `k8s-learn-gke`）及第 12 册（部署 Kuboard）之后执行！**

## 五、全课程最核心网络技巧：SSH `-L` 加密端口转发隧道（含 Kuboard `10088`！）

### 5.1 为什么不直接在云防火墙上放行 `8080 / 10088 / 13000 / 19090`？

**大白话比喻**：假设你在园区地下室放了 6 台极其贵重的中控面板（Kuboard、Jenkins、Grafana、Argo CD、Prometheus、Alertmanager）。你**绝对不会**给这 6 台面板各自往大街上开一扇玻璃门（开放公网防火墙端口），因为黑客扫描器 10 分钟就能扫到并暴力猜密码！

**正确做法**：这 6 个服务全部只绑在管理机的回环地址 `127.0.0.1` 上，**云端防火墙只开一个 `TCP:22` 加密大门**。你回家后铺一条 **SSH `-L` 加密地下通道**，把自己笔记本浏览器访问的 `127.0.0.1:<端口>` 悄悄送到管理机的 `127.0.0.1:<端口>`！

![7 端口 SSH -L 加密管理隧道拓扑](../docs/images/02e_ssh_7port_tunnel_topology.png)

> **统一端口表（对齐 [`scripts/tunnel_helper.ps1`](../scripts/tunnel_helper.ps1)）**：脚本已内置 `ServerAliveInterval=30` 保活，**默认映射 8 个核心端口**，加上 `-WithOptionalPorts` 开关再额外映射 **12 个企业扩展端口**（合计 20 个，零公网暴露）：
> - **默认 8 端口**：`8080`（Jenkins LTS）、`10088`（Kuboard v3，避开 Chrome `10080`）、`13000`（Grafana）、`18080`（`kubeforge-go` API）、`18086`（`kubeforge-frontend`）、`18443`（Argo CD HTTPS）、`19090`（Prometheus）、`19093`（Alertmanager）
> - **可选 `-WithOptionalPorts` 12 端口**：`17000`（Ceph Dashboard）、`15672`（RabbitMQ UI）、`18082`（Kafka UI）、`18085`（Harbor）、`18444`（Rancher）、`19097`（Tekton UI）、`20001`（Kiali Mesh）、`15601`（Kibana）、`18088`（SkyWalking UI）、`18089`（Pinpoint Web）、`18090`（Open WebUI）、`11434`（Ollama API）

```mermaid
flowchart LR
    subgraph LAPTOP["你的本机 Windows（Chrome 浏览器 + PowerShell）"]
        B1["Chrome: http://127.0.0.1:10088<br/>Kuboard v3 中文面板（[注意] 避开 10080!）"]
        B2["Chrome: http://127.0.0.1:8080<br/>Jenkins CI"]
        B3["Chrome: http://127.0.0.1:13000<br/>Grafana 监控大盘"]
        B4["Chrome: http://127.0.0.1:18080 / 18086<br/>kubeforge-go API / frontend"]
        B4B["Chrome: https://127.0.0.1:18443<br/>Argo CD GitOps (HTTPS)"]
        B5["Chrome: http://127.0.0.1:19090 / 19093<br/>Prometheus / Alertmanager"]
        TUN["PowerShell 终端 A<br/>ssh -N -L ...（保持开启不关！）"]
        B1 & B2 & B3 & B4 & B4B & B5 --> TUN
    end

    FW["GCP VPC 防火墙<br/>仅放行 TCP:22 → 标签 k8s-mgr<br/>(8080/10088/13000/19090 全关！)"]

    subgraph MGR["管理机 k8s-mgr（10.10.0.2）"]
        SSHD["sshd (TCP:22)<br/>解包转发到本机回环"]
        KUB["Kuboard v3 容器<br/>127.0.0.1:10088 → :80"]
        JEN["Jenkins 容器<br/>127.0.0.1:8080 → :8080"]
        PF["kubectl port-forward<br/>13000 / 18080 / 18086 / 18443 / 19090 / 19093<br/>(+可选 12 扩展端口)"]
        SSHD --> KUB & JEN & PF
    end

    TUN == "SSH 加密隧道（TCP:22）" ==> FW ==> SSHD
```

> **[注意] 真实踩坑提醒：为什么 Kuboard 用 `10088`，绝对不能用老教程里的 `10080`？**
> Chrome / Edge / Firefox 浏览器内核出于历史安全防护（Amanda 备份服务与 NAT Slipstreaming 攻击），**默认把 TCP `10080` 拉进了高危端口黑名单**！你如果访问 `http://127.0.0.1:10080`，浏览器会直接拦下并报错：
> **`net::ERR_UNSAFE_PORT`**！
> 本课程全线统一改用安全端口 **`10088`**（见 [`scripts/start_kuboard.sh`](../scripts/start_kuboard.sh) 与 [第 12 册：Kuboard 可视化面板实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md)），开箱即通！

![本机浏览器 <-> 7 端口 SSH -L 隧道 <-> k8s-mgr <-> 集群 Service 安全拓扑](../docs/images/02m_7port_ssh_tunnel_topology.png)

**看图导览与操作要点**

- 左列为代表性本地加密入口示意（完整口径统一以 `tunnel_helper.ps1` 为准：**默认 8 端口** `8080/10088/13000/18080/18086/18443/19090/19093` + **`-WithOptionalPorts` 可选 12 端口** `17000/15672/18082/18085/18444/19097/20001/15601/18088/18089/18090/11434`）。
- 中列展示唯一跳板机 `k8s-mgr`（`10.10.0.2`）：云防火墙仅放行 `TCP:22`（推荐限定 IAP `35.235.240.0/20`），由 `sshd` 把加密流量解包转发给本机 Docker 或 `kubectl port-forward`。
- 右列对应集群内网 Service（`10.30.0.0/20`）与 Pod（`10.20.0.0/16`）；日常直接运行 `scripts/tunnel_helper.ps1` 默认映射 **8 个核心端口**，加 `-WithOptionalPorts` 一键并入全部 **12 个可选扩展端口**（`17000, 15672, 18082, 18085, 18444, 19097, 20001, 15601, 18088, 18089, 18090, 11434`）。

### 5.2 一条命令同时打通 8 个默认管理入口（可选扩展 +12 端口）

**执行环境**：`[本机 Windows PowerShell（终端 A：专用隧道窗口，打开后最小化别关！）]`

```powershell
# 第一步：获取 k8s-mgr 最新临时公网 IP（每次 stop/start 后 IP 会变！）
$MGR_IP = gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="get(networkInterfaces[0].accessConfigs[0].natIP)"
echo "当前 k8s-mgr 公网 IP = $MGR_IP"

# 第二步：建立 SSH -L 加密端口转发（-L 本地端口:目标机视角地址:目标端口）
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

- **新手防呆提示**：加上 `-N` 参数后，光标停在空白行**一动不动不是卡死**，而是 SSH 正在安静搬运加密流量！想敲命令请**再新开一个 PowerShell 窗口（终端 B）**。
- **读懂 `-L 10088:127.0.0.1:10088`**：
  - 左边 `10088` = 你 Windows 本机 Chrome 访问的端口；
  - 中间 `127.0.0.1` = **站在 `k8s-mgr` 视角看过去的目标地址**（即它自己本机回环）；
  - 右边 `10088` = `k8s-mgr` 上 Kuboard 监听的端口。

---

## 六、路由表查看与网络连通性排查三件套（`ss` / `nc` / `curl`）

### 6.1 查看 VPC 路由表与防火墙列表

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 只列出挂在 k8s-learn-vpc 上的全部防火墙规则（清爽过滤掉 default VPC！）
gcloud compute firewall-rules list `
  --project=k8s-learn-shy `
  --filter="network~k8s-learn-vpc" `
  --format="table(name,direction,priority,sourceRanges.list():label=SRC,allowed[].map().firewall_rule().list():label=ALLOW,targetTags.list():label=TAGS,disabled)"

# 2. 查看 VPC 路由表（等第 05 册拉起 GKE 后再跑一次，观察多出的节点/Pod 路由！）
gcloud compute routes list `
  --project=k8s-learn-shy `
  --filter="network~k8s-learn-vpc" `
  --format="table(name,destRange,nextHopGateway.basename(),nextHopInstance.basename(),priority)"

# 3. 核查 k8s-mgr 到底有没有打上 k8s-mgr 网络标签（漏打标签防火墙根本不命中！）
gcloud compute instances describe k8s-mgr `
  --zone=us-central1-a `
  --project=k8s-learn-shy `
  --format="value(tags.items)"
```

#### 预期标准输出逐列判读

第 1 条预期输出：

```text
NAME                     DIRECTION  PRIORITY  SRC                                       ALLOW         TAGS     DISABLED
k8s-learn-allow-internal INGRESS    1000      10.10.0.0/20,10.20.0.0/16,10.30.0.0/20    tcp,udp,icmp           False
k8s-learn-allow-mgr-ssh  INGRESS    1000      0.0.0.0/0                                 tcp:22        k8s-mgr  False
```

- 检查 **`DISABLED` 列必须是 `False`**，`TAGS` 列对 SSH 规则必须是 **`k8s-mgr`**！
- 第 3 条预期输出必须是 **`k8s-mgr`**。如果为空，立刻补打标签：`gcloud compute instances add-tags k8s-mgr --tags=k8s-mgr --zone=us-central1-a --project=k8s-learn-shy`！

第 2 条 `gcloud compute routes list` 典型输出判读（让你亲眼看懂数据包怎么走！）：

```text
NAME                            DEST_RANGE    NEXT_HOP_GATEWAY        NEXT_HOP_INSTANCE  PRIORITY
default-route-xxxx-internet     0.0.0.0/0     default-internet-gateway                   1000
default-route-xxxx-subnet       10.10.0.0/20                                             0
```

| 字段 | 含义 | 新手判读要点 |
| --- | --- | --- |
| `DEST_RANGE = 0.0.0.0/0` | 默认路由（去公网的所有流量） | `NEXT_HOP_GATEWAY` 指向 `default-internet-gateway`；若建私有集群，常需关注它与 Cloud NAT 的配合 |
| `DEST_RANGE = 10.10.0.0/20` | 本子网直连路由（`PRIORITY = 0` 最高！） | 同子网机器互访直接走二层/软件交换，不绕网关 |
| 第 05 册启动 GKE 后新增行 | `10.20.0.0/16` 与 `10.30.0.0/20` 别名路由 | **这就是 VPC-Native 的铁证**——VPC 路由表直接认识每一个 Pod IP 段，跨节点直达不封包！ |

![【云端实拍标注】VPC 有效路由查询视图](../docs/images/02l_real_vpc_routes_tab.png)

**实拍核验与点击要点**：
- **① 先选定网络与区域再查询**：新版 VPC「路由」页需在「有效路由」页签先选中 `k8s-learn-vpc` 和 `us-central1` 后点击蓝底「查看」按钮。
- **② 核对下一跳与别名路由**：拉起表格后检查 `10.10.0.0/20` 本子网直连路由，以及 GKE 启动后自动生成的 `10.20.0.0/16` 与 `10.30.0.0/20` 别名路由。
- **③ 管理自定义静态路由**：切换至「路由管理」页签即可审阅或删改用户创建的静态路由，避免误删系统默认出网网关路由。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解路由表条目字段与默认网关/Alias 路由结构，与上方云端实拍相互对照。

![VPC 路由表页面导览：默认出网网关与 VPC-Native Alias 路由](../docs/images/02l_cloud_routes_table_webui.png)

**看图导览与操作要点**

- 优先级 `0` 的本子网直连路由（标号 ①）负责 `10.10.0.0/20` 内的管理机与节点直接互通，无需绕行外网网关。
- 第 05 册启动 GKE 后重点复查 `10.20.0.0/16`（标号 ②）与 `10.30.0.0/20`（标号 ③）条目，它们是 VPC-Native Alias IP 零 VXLAN 直连的直接证明。
- 默认出网路由 `0.0.0.0/0` 指向 `default-internet-gateway`（优先级 `1000`，标号 ④）；若后续切换到私有节点架构，需结合 Cloud NAT 出站。

### 6.2 连不通时别瞎猜！管理机内 `ss` / `nc` / `curl` 三斧头排查

**执行环境**：`[管理机 k8s-mgr 终端 B]`（SSH 登录进去排查本机与 VPC 内网）

```bash
# 1. ss -tlnp：看服务到底有没有监听在对应网卡和端口（是 127.0.0.1 还是 0.0.0.0？）
ss -tlnp | grep -E ':(22|8080|10081|10088|13000)\b'

# 2. nc -vz：测某台内网 IP 的某个端口通不通（超时 3 秒不傻等）
nc -vz -w 3 10.10.0.4 10250

# 3. curl -sv：带详细握手信息检查本机 Kuboard（返回 HTTP/1.1 303 See Other 即正常！）
curl -s -o /dev/null -w 'HTTP_CODE=%{http_code}\n' http://127.0.0.1:10088/

# 4. 如果 ssh -L 隧道里报错，在管理机查 Docker 容器映射是不是绑成了 127.0.0.1:10088->80/tcp
sudo docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

#### 实测标准输出逐列判读（怎么一眼看出正常还是异常？）

| 检查命令 | 正常预期输出示例 | 一眼判读要点 |
| --- | --- | --- |
| `ss -tlnp` | `LISTEN 0 4096 127.0.0.1:10088 0.0.0.0:*` | 状态必须是 `LISTEN`；本地端口前的地址是 **`127.0.0.1`**（说明安全，没对公网 `0.0.0.0` 裸奔！） |
| `nc -vz -w 3 10.10.0.4 10250` | `Connection to 10.10.0.4 10250 port [tcp/*] succeeded!` | 看到 **`succeeded!`** 证明 `k8s-learn-allow-internal` 内网放行正常 |
| `curl ... http://127.0.0.1:10088/` | `HTTP_CODE=303` | Kuboard 首页正常会返回 **`303`** 重定向跳转到登录页（不是报错！） |
| `sudo docker ps` | `kuboard   Up ...   127.0.0.1:10088->80/tcp` | 若显示 `Exited` 则容器挂了（查 `sudo docker logs kuboard --tail 50`） |

> **秒级分诊口诀（面试排障必背！）**：
> - **`Connection timed out`（卡很久没反应）** → **99% 是 GCP 防火墙没放行、漏打 `target-tags`、或目标 IP 写错！**
> - **`Connection refused`（瞬间秒拒）** → **网络和防火墙已经完全打通！** 问题是目标机上的 `sshd` / Kuboard / 业务进程没启动，或只监听了错误网卡。
> - **`net::ERR_UNSAFE_PORT`（Chrome 红字拦截）** → 用了被浏览器禁用的 `10080` 端口，换成 **`10088`**！

![建完 VPC / 子网 / 防火墙后的 gcloud 验证与连通性测试 4 步 SOP](../docs/images/02o_vpc_verify_step_guide.png)

**看图导览与操作要点**

- 按卡片顺序 ① → ④ 逐项验收：先在本机核对子网模式、三段 CIDR 与 `privateIpGoogleAccess: true`，再核对防火墙 `DISABLED=False` 与 `k8s-mgr` 标签。
- 卡片 ③ 用 `gcloud compute routes list` 确认默认出网与本子网直连路由齐备。
- 卡片 ④ 切到 `k8s-mgr` 终端 B 跑 `ss` / `nc` / `curl`，看到 `LISTEN 127.0.0.1:10088` 与 `303` 状态码才算真正健康。

### 6.3 顺便记住：Google 健康检查固定网段（第 07 册会用到！）

第 07 册部署 GCE Ingress 或 Gateway API 后，执行 `gcloud compute firewall-rules list`，你会看到 GKE 自动帮你插入了来源为 **`130.211.0.0/22` 和 `35.191.0.0/16`** 的放行规则——这是 **Google 全球健康检查探测器（Health Check Probers）** 的固定 IP 段！**千万别当作陌生规则手删掉**，否则所有负载均衡后端瞬间变 `UNHEALTHY`，公网全部 `502 Bad Gateway`！

![公网 HTTP/HTTPS 请求穿过 Cloud LB -> 防火墙 -> VPC 路由 -> Node -> Pod 全路径](../docs/images/02q_packet_path_internet_to_pod.png)

**看图导览与操作要点**

- 顺着编号 ① → ⑥ 跟走一个数据包：公网 `HTTPS :443` 到达 Cloud L7 LB 后，经 NEG（容器原生负载均衡）直指目标 Pod `IP:端口`。
- 在第 2 跳入站防火墙处，红色旁路提醒 `130.211.0.0/22` 与 `35.191.0.0/16` 健康检查段必须持续放行，否则探测失败会触发全站 `502`。
- 在第 3、4 跳 VPC 路由表直接查出 `10.20.0.0/16` 所属节点（`10.10.0.4/.5`）免封包投递到 Pod `10.20.0.13:8080`，响应包依赖有状态追踪自动原路返回。

### 6.4 一图验收：VPC 防火墙优先级、路由表与 IAP 无公网 SSH

![VPC 防火墙优先级、路由表与零公网 IP IAP SSH 验真](../docs/images/02f_firewall_iap_annotated.png)

> **图中 4 大核验锚点**：**①** `k8s-learn-allow-iap-ssh` 优先级 `900`（数字越小越先命中），只放行 `35.235.240.0/20`；**②** `130.211.0.0/22` 和 `35.191.0.0/16` 是 Google 全球健康检查网段，切勿手删；**③** 本子网直连路由优先级为 `0`；**④** `nc succeeded` + Kuboard 返回 `303` 代表隧道后端彻底健康！

---

## 七、进阶对比：Regional 代理子网与 Cloud NAT 架构取舍

1. **Regional Envoy Gateway 代理专用子网**：第 07 册如果选用 `gke-l7-regional-external-managed`（区域级网关），必须额外建一段 `REGIONAL_MANAGED_PROXY` 子网（**注意不能与 `10.10 / 10.20 / 10.30` 重叠，且里面不能放任何普通 VM/节点！**）：

**执行环境**：`[本机 Windows PowerShell]`（仅了解/进阶选做，做完立即删除）

```powershell
# 创建最小推荐尺寸 /23（512 个 IP）的区域代理专用子网
gcloud compute networks subnets create k8s-learn-proxy-subnet `
  --project=k8s-learn-shy `
  --network=k8s-learn-vpc `
  --region=us-central1 `
  --range=10.11.0.0/23 `
  --purpose=REGIONAL_MANAGED_PROXY `
  --role=ACTIVE

# 核验 purpose 字段为 REGIONAL_MANAGED_PROXY
gcloud compute networks subnets list --project=k8s-learn-shy `
  --filter="network~k8s-learn-vpc" `
  --format="table(name,ipCidrRange,purpose,role)"
```

参数逐项拆解与预期输出：

| 参数 / 输出字段 | 含义 | 注意事项 |
| --- | --- | --- |
| `--purpose=REGIONAL_MANAGED_PROXY` | 声明专供区域级托管 Envoy 代理（Regional External/Internal L7 LB）使用 | **不能**往此子网里放任何普通 VM 或 GKE Worker 节点 |
| `--role=ACTIVE` | 当前活跃使用 | 以后需要迁移代理网段时，先新建 `BACKUP` 子网再平滑切换 |
| `--range=10.11.0.0/23` | 官方推荐最低 `/23`（`512` 个 IP） | 已验证与 `10.10.0.0/20`、`10.20.0.0/16`、`10.30.0.0/20` 零重叠 |

> **配套防火墙提醒**：若真的启用了区域级 Envoy Gateway，还必须放行来源 `10.11.0.0/23` 访问后端 Pod 端口（如 `tcp:8080`），否则 Envoy 代理进不去业务容器。第 07 册本项目默认采用全球级 `gke-l7-global-external-managed`，因此无需常驻该代理子网！

2. **「公有节点 + 严格防火墙」vs「私有节点 + Cloud NAT」成本与安全取舍**：

| 对比维度 | 公有节点 + 标签防火墙（本项目） | 私有节点（Private GKE）+ Cloud Router + Cloud NAT |
| --- | --- | --- |
| **节点公网 IP** | 每台 Spot 节点带临时公网 IPv4（实测 `35.222.54.239` / `34.55.242.185`） | **完全无公网 IPv4**，外部扫描面为零 |
| **拉 Docker Hub 公网镜像** | 节点直接出公网 | 必须经过 **Cloud NAT** 做 SNAT 出站 |
| **拉 Artifact Registry 镜像** | 走 `Private Google Access` 内网 | 同样走 `Private Google Access` 内网 |
| **额外固定费用** | **无额外网关费** | Cloud NAT 按网关小时 + 每 GiB 处理费 + 静态 IP 计费 |
| **适用场景** | 个人学习、开发沙箱、预算敏感项目 | 金融/政务合规生产核心集群 |

> **VPC 防火墙 vs Kubernetes `NetworkPolicy` 的区别**：VPC 防火墙管**云虚拟网卡（VM / Node / 外部负载均衡）层面**的南北向与节点级 L3/L4 过滤；`NetworkPolicy`（第 06 册实战）管**集群内 Pod 到 Pod 之间**的东西向微服务微隔离。生产环境两层叠加 = 纵深防御！

![【云端实拍标注】全栈运行期完整 IP 地址列表（外部 IPv4 触及配额上限）](../docs/images/02p_real_ext_ip_active_4of4.png)

**实拍核验与点击要点**：
- **① 管理机与双 Worker 内网 IP**：顶部清晰列出 `k8s-mgr`（`10.10.0.2`）与两台 GKE Spot 节点 `...tvmt`（`10.10.0.13`）、`...v98h`（`10.10.0.14`），全部落在 `k8s-learn-subnet` 内。
- **② 外部 IPv4 逼近/触及 `4/4` 上限**：可见两条外部转发规则（`34.67.193.3`、`34.135.226.74`，高级网络层）、`k8s-mgr`（`35.208.182.245`，标准网络层）及 GKE 节点公网 IP（`136.80.89.176` 等），说明再申请静态 IP 或多余 LB 会立即触发配额告警。
- **③ 全部使用临时 IP 防闲置扣费**：列表「类型」列均为「临时」，关停实例后自动释放；切勿留存未绑定的「静态」外部 IP。

> **字段与结构拆解图（配套上方实拍对照）**：下图拆解静态 vs 临时外部 IP 状态与闲置收费预警结构，与上方云端实拍相互对照。

![外部 IP 地址列表页导览：静态 vs 临时 IP、闲置收费预警与配额检查](../docs/images/02p_external_ip_quota_webui.png)

**看图导览与操作要点**

- 重点盯紧标红行与顶部告警卡片（标号 ①、④）：手动预留的**静态 IP** 一旦「绑定资源 = 无」，即使 VM 停机或删除也会继续扣费，务必及时释放。
- 实验默认使用**临时（Ephemeral）IP**（标号 ②），停机即自动回收；每次重启地址会变化，用 `scripts/tunnel_helper.ps1` 自动获取即可。
- 若多节点扩容或创建 LB 提示 IP 配额不足（标号 ③），先检查区域配额，并清理无用的 LoadBalancer 与闲置静态地址；进一步移除 `k8s-mgr` 公网 IPv4 改用 IAP 还可再省约 `$0.005/h`。

---

## 八、GUI ↔ CLI 双视角对照表

| 操作目的 | `[GCP 网页控制台点击路径]` | `[本机 Windows PowerShell]` 等价命令 |
| --- | --- | --- |
| 看自定义 VPC 概览 | `VPC 网络 → k8s-learn-vpc → 概览` | `gcloud compute networks describe k8s-learn-vpc --project=k8s-learn-shy` |
| 核对三段 CIDR 与网关 | `k8s-learn-vpc → 子网 → k8s-learn-subnet` | `gcloud compute networks subnets describe k8s-learn-subnet --region=us-central1` |
| 只看本 VPC 防火墙 | `k8s-learn-vpc → 防火墙` 标签页 | `gcloud compute firewall-rules list --filter="network~k8s-learn-vpc"` |
| 给规则改来源 IP / 禁用 | 点击规则名 → `修改` → 改 `IPv4 范围` 或 `禁用` | `gcloud compute firewall-rules update <名> --source-ranges="IP/32"` |
| 查 VPC 路由表 | `k8s-learn-vpc → 路由` 标签页 | `gcloud compute routes list --filter="network~k8s-learn-vpc"` |

---

## 九、新手急救箱 & 一键撤销回滚命令

### 9.1 常见故障速查

| 报错 / 异常现象 | 根因 | 快速修复 |
| --- | --- | --- |
| `gcloud compute networks subnets create` 报 `Invalid IPCidrRange: overlapping` | 新增网段和现有主/次要网段撞车（如误填 `10.10.1.0/24`） | 核对三段边界：`10.10.0.0/20`（到 `10.10.15.255`）、`10.20.0.0/16`、`10.30.0.0/20`，新代理子网选 `10.11.0.0/23` |
| `ssh` 登录 `k8s-mgr` 一直卡住最后报 `Connection timed out` | 防火墙规则被禁用、或 VM 漏打 `k8s-mgr` 标签、或查错旧 IP | 重新查最新 `$MGR_IP`；检查 `gcloud compute instances describe k8s-mgr --format="value(tags.items)"` |
| 浏览器打开 `http://127.0.0.1:10088` 报 `ERR_CONNECTION_REFUSED` | 终端 A 的 SSH 隧道窗口关了，或 `k8s-mgr` 还没起 Kuboard | 重开终端 A 跑 `ssh -N -L 10088:127.0.0.1:10088 ...`；并在管理机确认 `docker ps` 有 `kuboard` |
| 浏览器打开 `http://127.0.0.1:10080` 报 `ERR_UNSAFE_PORT` | 用了被 Chrome 拉黑的 `10080` 端口 | 改用 **`10088`**（见第 12 册） |
| `gcloud compute ssh --tunnel-through-iap` 报 `Permission denied` | 没开 `iap.googleapis.com` 或缺 `roles/iap.tunnelResourceAccessor` | 启用 API 并为自己授予 `roles/iap.tunnelResourceAccessor` |

### 9.2 一键撤销 / 回滚命令（仅清理进阶练习创建的临时规则或子网）

**执行环境**：`[本机 Windows PowerShell]`

```powershell
# 1. 临时禁用某条防火墙规则（排障二分法神器，不删规则方便秒恢复！）
gcloud compute firewall-rules update k8s-learn-allow-mgr-ssh --project=k8s-learn-shy --disabled
#    恢复启用只需改成 --no-disabled：
gcloud compute firewall-rules update k8s-learn-allow-mgr-ssh --project=k8s-learn-shy --no-disabled

# 2. 删除进阶练习时建的临时规则或代理专用子网（保持环境干净）
gcloud compute firewall-rules delete k8s-learn-allow-iap-ssh --project=k8s-learn-shy --quiet
gcloud compute networks subnets delete k8s-learn-proxy-subnet --region=us-central1 --project=k8s-learn-shy --quiet

# 3. 记住：不要删除 k8s-learn-subnet 和 k8s-learn-vpc 本身（若要销毁也需先删完里面所有 VM/GKE）
```

---

## 本章高频面试真题与深挖追问

### Q1. 为什么 GKE 推荐 VPC-Native（Alias IP）而不是传统 Routes-based 集群？

VPC-Native 直接从子网次要网段（`gke-pods` `10.20.0.0/16`）给 Pod 分配真实 VPC 可路由 IP：第一不消耗紧张的 VPC 静态路由配额（Routes-based 每台节点占 1 条，大规模易触上限）；第二没有额外 VXLAN 隧道封包损耗；第三支持 Google Cloud L7 负载均衡 **容器原生负载平衡（NEG）直连 Pod**，少一跳 NodePort/kube-proxy 转发延迟。

> **面试官连环追问**：如果把 `gke-pods` 次要网段规划成 `/24`（256 个 IP），在 2 节点集群上会发生什么？
> 答：GKE 为了保障节点创建速度和 `max-pods-per-node`（默认 110），会给每台节点按「≥ 2 × 110 的最小 2 的幂次」预留一个完整的 `/24`（256 IP）。因此第 1 台节点直接吃光全部 `/24`，第 2 台节点会因无可用 Pod 地址池直接创建失败。生产起步至少规划 `/18` 或 `/16`（本项目 `/16` 最多支撑 256 台节点）。

### Q2. 为什么生产环境严禁使用 GCP 默认的 `default` 自动模式 VPC？

`default` 自动模式 VPC 会在全球 40+ 个区域自动撒 `/20` 子网，并预置宽泛默认防火墙（放行全来源 `22/3389/ICMP`）。在企业对接办公网 VPN、VPC Peering 或 Cloud SQL 私网时极易发生网段冲突；且缺乏提前划分好的 Pod/Service 次要网段。自定义模式只在需要的 `us-central1` 建 `10.10.0.0/20` + `10.20.0.0/16` + `10.30.0.0/20`，默认零入站放行。

> **面试官连环追问**：如果 `k8s-learn-vpc` 未来要和另一个 GCP 项目的 VPC 做对等连接（VPC Peering），提前规划 CIDR 需要注意什么？
> 答：两边的所有主网段、次要网段（Pod/Service）、以及区域代理子网（`REGIONAL_MANAGED_PROXY`）均不能有任何交集，否则 Peering 会直接报错拒绝建立。大中型公司会由网络团队维护统一 IPAM 地址分配表（例如按业务域/区域切 `10.x.0.0/16`）。

### Q3. 遇到 `Connection timed out`、`Connection refused` 和 `ERR_UNSAFE_PORT` 分别先查哪？

`Connection timed out` 说明数据包被中途丢掉，优先查 **GCP 防火墙规则、优先级、`--target-tags` 是否打在实例上、或重启后临时公网 IP 是否变化**；`Connection refused` 说明包已经穿透防火墙到达目标网卡但没人接听，直接上机器敲 `ss -tlnp` 查进程是否启动、监听地址是不是 `127.0.0.1` 以及 SSH `-L` 隧道窗口是否还活着；`ERR_UNSAFE_PORT` 则是 Chrome/Edge 拉黑了 `10080` 端口，改成 `10088` 即可。

> **面试官连环追问**：为什么 `k8s-learn-subnet` 的主网段 `10.10.0.0/20` 在控制台里显示的「可用 IP」是 `4091`，而不是教材里常说的 `4092`？
> 答：`/20` 总共有 `2^(32-20) = 4,096` 个 IP。GCP 主范围永远固定保留 4 个地址（`.0` 网络、`.1` 网关、`.15.254` 扩展保留、`.15.255` 广播），理论可用 `4,092` 个；截图当时 `k8s-mgr`（`10.10.0.2`）正在运行又占了 1 个，所以是 `4,096 - 4 - 1 = 4,091` 个可用。

### Q4. 跳板机怎么在公网零暴露 `22` 端口的前提下还能安全 SSH 登录？

关闭 `0.0.0.0/0:22` 并移除跳板机公网 IPv4（顺便省下 `$0.005/h` 公网 IP 费），然后启用 `iap.googleapis.com`，创建优先级 `900` 的入站规则仅放行 Google 官方 IAP 代理段 **`35.235.240.0/20`** 的 `TCP:22` 给 `--target-tags=k8s-mgr`，再配合 IAM `roles/iap.tunnelResourceAccessor` 做身份认证和审计留痕，登录时使用 `gcloud compute ssh --tunnel-through-iap`。

> **面试官连环追问**：如果这台没有公网 IP 的管理机还要拉取同区域 Artifact Registry 镜像和上报日志，是不是必须花钱买 Cloud NAT？
> 答：不需要！只要子网开启了 **`Private Google Access`（专用 Google 访问通道）**，没有公网 IP 的机器就能走 Google 内网直达 Artifact Registry、Cloud Logging 与 Monitoring。只有当机器需要访问外部公网（如 Docker Hub 或 GitHub）时，才需要 Cloud Router + Cloud NAT。

### Q5. 什么是 GCP 防火墙的有状态（Stateful）特性？为什么删除了 `130.211.0.0/22` 会导致全站 `502`？

GCP 防火墙是有状态的：允许入站 `TCP:22` 后，响应包会自动放行，无需手写对应出站放行规则；同时所有入站流量遵循白名单制，优先级 `0–65535`（数字越小越优先），末尾隐式 `65535` 拒绝一切未匹配入站。`130.211.0.0/22` 和 `35.191.0.0/16` 是 **Google 全球健康检查探测器固定来源网段**，手误删除后负载均衡收不到探测响应，会把所有后端 NEG 标成 `UNHEALTHY`，公网瞬间全部 `502 Bad Gateway`。

> **面试官连环追问**：VPC 防火墙和 Kubernetes `NetworkPolicy` 都是做网络过滤，它们能互相替代吗？
> 答：不能！VPC 防火墙工作在**云虚拟网卡（VM / Node / 外部 LB）层面**，管南北向和节点级出入；`NetworkPolicy` 工作在**集群内 Pod 到 Pod 层面**（靠 Calico/Cilium/Dataplane V2 实现东西向微隔离，如仅允许 Go API 访问 Redis `6379`）。生产环境必须两层叠加实现纵深防御。

### Q6. 为什么所有控制台面板（Kuboard/Jenkins/Grafana/Argo CD）都只绑 `127.0.0.1` 并走 `ssh -L` 隧道？

运维面板掌握着集群增删改和流水线发布权限，直接暴露 `0.0.0.0` 到公网防火墙，10 分钟内就会遭全球扫描器爆破。绑定 `127.0.0.1` 后配合 `ssh -N -L`（如 `scripts/tunnel_helper.ps1`），云端仅暴露受控的 `TCP:22`（或更严的 IAP 隧道），所有 Web 流量全部在加密 SSH 通道内透传，攻击面收敛到极致。

> **面试官连环追问**：如果多人协作的研发团队不能让每人拿一台 `k8s-mgr` 的 SSH 私钥，企业生产会怎么替代 `ssh -L`？
> 答：企业生产通常使用 **零信任代理（如 IAP Web App / Cloudflare Access / Teleport / Tailscale）** 或内网 VPN + 统一 OIDC/SSO 登录（对接 LDAP/GitHub/Okta），结合 K8s RBAC 做审计留痕，并把变更入口彻底收口到 GitOps PR 流程。

---

## 十一、本册自检清单

- [ ] 能不查资料口算出 `/24 = 256`、`/23 = 512`、`/20 = 4096`、`/16 = 65536`，并解释截图主范围为什么显示 **`4091` 可用**（`4 保留 + 1 VM = 5 已用`）。
- [ ] 能说出 `10.10.0.0/20`、`10.20.0.0/16`、`10.30.0.0/20` 分别给谁用，以及为什么每台 GKE 节点会切走 `gke-pods` 里的一个 `/24`。
- [ ] 能画/讲出 **SSH `-L 10088:127.0.0.1:10088` 隧道**，并说出为什么 Kuboard 避开了 `10080` 端口。
- [ ] 能记住 **Google 健康检查网段（`130.211.0.0/22`, `35.191.0.0/16`）** 与 **IAP SSH 网段（`35.235.240.0/20`）**。
- [ ] 遇到连接故障，能 10 秒区分 `Connection timed out`（防火墙拦）、`Connection refused`（服务未监听）和 `ERR_UNSAFE_PORT`（浏览器禁 `10080`）。

> **收尾省钱提醒**：本册创建的 VPC `k8s-learn-vpc`、子网 `k8s-learn-subnet` 与防火墙规则本身**不收取闲置月租**，请保留给第 03–22 册复用；若今天学习到此结束，记得执行 `gcloud compute instances stop k8s-mgr --zone=us-central1-a`（或 `bash scripts/pause_lab.sh`）让算力费用彻底归零！

---

> **导航**：← 上一册：[第 01 册：GCP 账号赠金、CLI 初始化与防扣费体系](./01-GCP账号赠金_CLI初始化与防扣费体系.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 03 册：双层权限体系 GCP IAM 与 K8s RBAC 深度实战](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md) →
>
> **KubeForge 全链路位置**：**第 2 站（网络隔离底座）** · 上一站：[01 赠金与项目](./01-GCP账号赠金_CLI初始化与防扣费体系.md) → 本站产出：自定义 VPC `k8s-learn-vpc`、三段无重叠 CIDR 与 **8 默认 + 12 可选端口 SSH 隧道** → 下一站：[03 双层权限体系](./03-双层权限体系_GCP-IAM与K8s-RBAC深度实战.md)
