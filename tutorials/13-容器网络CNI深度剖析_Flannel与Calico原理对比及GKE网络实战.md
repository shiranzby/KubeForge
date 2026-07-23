# 第 13 册：容器网络 CNI 深度剖析：Flannel 与 Calico 原理对比及 GKE 网络实战

> **导航**：← 上一册：[第 12 册：Kuboard v3 可视化面板部署、GKE 接入与图形化运维实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 14 册：云原生分布式存储 Rook 架构深度解析与对接 Ceph 全栈持久化实战](./14-云原生分布式存储_Rook架构深度解析与对接Ceph全栈持久化实战.md) →
>
> **KubeForge 全链路位置**：前置依赖（第 02 册自定义 VPC 三段 CIDR + 第 05 册 GKE 集群底座 + 第 06 册 Redis `NetworkPolicy`） → **本册位于七层架构 `L2`（容器网络 CNI 平面，V4-A 企业专题开篇）** → 承接第 14 册（Rook-Ceph `host` 网络与跨节点存储复制）、第 15 册（RabbitMQ / Kafka Headless DNS 组网）与第 19 册（Istio Envoy Sidecar iptables 透明劫持）
>
> **本册定位**：专为 **Kubernetes 零基础初学者与准备 DevOps/SRE 面试的同学** 编写的容器网络 CNI（Container Network Interface）深度实战手册。基于仓库真实实验清单（[`labs/01-cni/`](../labs/01-cni/)）与双环境真实采样证据（[`evidence/21-cni-calico-flannel.txt`](../evidence/21-cni-calico-flannel.txt)）——横向打通 **Flannel VXLAN / Host-GW**、**Calico IPIP / BGP** 与 **GKE VPC-Native Alias IP**。
> **预计学习时长**：90 分钟 · **本册包含**：**17 张高清实测与架构图**（6 张原实测标注与原理图 + 11 张界面导览/分层拓扑/四维对照/MTU 计算流/NetPol 放行流/实验与排障 SOP）+ 4 幅 Mermaid/ASCII 封包与拓扑图 + Kind 无 CNI 实验逐行精讲 + 真实节点路由表逐项拆解 + 5 大排障急救包 + 6 道高频面试真题与追问。
> **学完你能独立做到**：用大白话讲清“没有 CNI 时 Pod 为什么连同节点和跨节点都通信不了”；亲手用 `kind` 搭一个故意不装 CNI 的 `NotReady` 集群再换装 Flannel / Calico；逐字段读懂 `flannel.1`（`vxlan id 1`、`dstport 8472`、`mtu 1450`）与 `ip route` 路由项；精准回答面试必考的 **VXLAN vs Host-GW vs IPIP vs BGP vs VPC-Native Alias IP** 差异与 `NetworkPolicy` 选型！
>
> ### 本章最低配置与断档恢复卡
>
> | 项目 | 本章推荐 | 说明 |
> | --- | --- | --- |
> | **最低集群档位** | **`minimal`（仅 `k8s-mgr` + 本地 `kind`）** | 跑 Flannel / Calico 对比实验 **GKE 费用 `$0/h`**；仅在检视 GKE VPC-Native + Calico 组件时按需唤醒 **`standard`（`2×e2-standard-2 Spot`，4C/16G，`UBUNTU_CONTAINERD`）**（注：早期历史全量实测曾用 `fullstack` `2 × n2-standard-4` 8C/32G 环境，日常学习无需 8C/32G）。 |
> | **断档一键恢复** | `bash scripts/resume_lab.sh --chapter 13` | 自动启动管理机 `k8s-mgr`；若需同步检视 GKE 网络 Pod，改跑 `bash scripts/resume_lab.sh --mode=standard`。 |
> | **组件巡检命令** | `bash scripts/lab_profile.sh up cni` | 零侵入只读列出全命名空间 CNI Pod 与节点 `PodCIDR`。 |

### 本册资产、镜像与版本速查表

| 类别 | 名称 / 仓库路径 | 版本 / 关键说明 | 官方上游 / 说明 |
| --- | --- | --- | --- |
| **CNI 实验目录** | [`labs/01-cni/`](../labs/01-cni/) · [`labs/01-cni/kind-no-cni.yaml`](../labs/01-cni/kind-no-cni.yaml) · [`labs/01-cni/install-flannel-vs-calico.sh`](../labs/01-cni/install-flannel-vs-calico.sh) | `disableDefaultCNI: true` 裸集群与一键安装对比脚本 | 仓库清单 |
| **集群与管理脚本** | [`scripts/up_gke.sh`](../scripts/up_gke.sh) · [`scripts/lab_profile.sh`](../scripts/lab_profile.sh) · [`scripts/bootstrap_mgr.sh`](../scripts/bootstrap_mgr.sh) | GKE VPC-Native Alias IP + `--enable-network-policy` | 仓库脚本 |
| **实测证据文件** | [`evidence/21-cni-calico-flannel.txt`](../evidence/21-cni-calico-flannel.txt) | GKE Calico/Typha + Kind Flannel `flannel.1` 真实回显 | 仓库证据 |
| **Kind 工具** | `kind` `v0.25.0`（`kindest/node:v1.31.2`） | Docker 内建 3 节点本地对照集群（零云费） | [kubernetes-sigs/kind Releases](https://github.com/kubernetes-sigs/kind/releases) |
| **Flannel 清单** | `kube-flannel.yml` (`latest`) | 默认 VXLAN `UDP 8472`、`MTU 1450` | [flannel-io/flannel Releases](https://github.com/flannel-io/flannel/releases) |
| **Calico 清单** | `calico.yaml` `v3.29.1` | 锁定版本，IPIP 协议号 `4` + `NetworkPolicy` | [projectcalico/calico Releases](https://github.com/projectcalico/calico/releases) |
| **连通测试镜像** | `busybox:1.36` | 跨节点 `ping -M do -s` 与 `nc -zv` 验证 | [Docker Hub: busybox](https://hub.docker.com/_/busybox) |

---

## 一、零基础大白话导读：K8s 为什么自己不做网络？CNI 到底在干什么？

### 1.1 先记一个反直觉的事实：K8s 只定“规矩”，不管“修路”

很多初学者刚学 K8s 时会以为：“我创建了两个 Pod，K8s 自己就能让它们互相对话。”
其实并不是！Kubernetes 在网络层面非常克制——它只制定了 **3 条硬性规矩**（官方叫 K8s Network Model）：

1. **Pod-to-Pod 直接互通（无 NAT）**：任意两个 Pod（不管是不是同一台宿主机）都可以直接用对方的 Pod IP 互访，发送方看到的源 IP 就是对方真正的 Pod IP，不能被偷偷改写成宿主机 IP（SNAT）；
2. **Node-to-Pod 直接互通**：每台宿主机上的代理进程（如 `kubelet` 做健康检查探针）都能直接连到本机 Pod 的 IP；
3. **每个 Pod 拥有独立 IP**：容器共享同一个 Pod 内的 `net` 命名空间（`pause` 根容器），彼此用 `localhost` 互通，对外表现为一张独立虚拟网卡 `eth0`。

但是——**“怎么给 Pod 分配不冲突的 IP、怎么把 `Node A` 的数据包送到 `Node B` 的 Pod 里、怎么按规则拦住非法东西向流量？”**，K8s 核心源码一律不管，而是甩出一套极简标准接口规范，叫做 **CNI（Container Network Interface，容器网络接口）**！

每次 `kubelet` 要创建或销毁一个 Pod，就会去调用节点 `/opt/cni/bin/` 目录下的可执行插件，并读取 `/etc/cni/net.d/*.conf` 配置文件完成两件事：
- **建卡配 IP**（通常委托 `veth pair` + 网桥 + IPAM 插件）；
- **打通跨机路由 / 隧道**（这就是 Flannel、Calico、Cilium 和云厂商 CNI 各自施展魔法的地方）。

### 1.2 生活类比：小区快递驿站（VXLAN）vs 同城直通车（Host-GW / BGP）vs 跨城专线（IPIP）vs 市政门牌直编（VPC-Native）

假设你住在 **A 小区（节点 1，`10.10.0.10`）的 302 室（Pod A，`10.20.0.10`）**，你想寄一箱书给 **B 小区（节点 2，`10.10.0.11`）的 501 室（Pod B，`10.20.1.5`）**。城市主干道只认识“小区大门地址”（`10.10.0.10` / `10.10.0.11`），或者经过升级后直接认识每户门牌：

| 网络方案 | 快递生活类比 | 核心机制 | 是否有额外包裹箱（封包开销）？ | 能不能设门禁拦住坏邻居（`NetworkPolicy`）？ |
| --- | --- | --- | --- | --- |
| **Flannel VXLAN（默认）** | **套一层纸箱寄快递驿站** | 把整个内层以太网帧塞进外层 UDP 包（端口 `8472`）过 `flannel.1` 转发 | **有（+50 字节）**，`MTU` 降为 `1450` | **不能！** Flannel 原生不管访问控制 |
| **Flannel Host-GW** | **同城电瓶车点对点直达** | 节点之间必须是二层直连，直接把路由下一跳写死成对方宿主机 IP | **无（0 字节）**，`MTU` 保持 `1500` | **不能**（需叠加其他策略组件） |
| **Calico IPIP** | **轻装信封套一层跨城专线信封** | 省掉内层 MAC 头，只在内层 IP 包外面再套一层外层 IP 头（协议号 `4`），走 `tunl0` | **轻微（+20 字节）**，`MTU` 降为 `1480` | **能！**（业界标杆 L3/L4 零信任隔离） |
| **Calico BGP** | **小区物业互通花名册直派** | 所有节点用 BGP 协议互相通告 Pod 网段路由，纯三层直连转发，可跨二层路由器 | **无（0 字节）**，`MTU` 保持 `1500` | **能！**（支持 `NetworkPolicy` + `GlobalNetworkPolicy`） |
| **GKE VPC-Native Alias IP** | **市政直接给每户发真实门牌号** | GCP VPC 控制面给每个节点挂一个 Alias 子网段（如 `10.20.0.0/24`），交换机原生就认识 Pod IP | **无（0 字节）**，零隧道损耗 | **原生支持叠加 Calico 或 Dataplane V2（Cilium eBPF）** |

> **一句话秒懂**：**Flannel 只管“通”，Calico 既管“通”又管“拦（防横向渗透）”，GKE VPC-Native 干脆让底层云网络直接认识 Pod IP，省掉了所有套娃拆箱的 CPU 开销！**

---

## 二、核心原理全景拆解：5 种主流网络方案深度对比

### 2.1 从单机到跨机：一个 Pod 发包到另一个 Pod 到底经过哪几步？

先把视野拉近到节点内部。假设 `cni-lab-worker`（`172.18.0.2`）上有个 Pod A，要发包给 `cni-lab-worker2`（`172.18.0.3`）上的 Pod B：

```mermaid
flowchart LR
    classDef pod fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef node fill:#132544,stroke:#3b82f6,stroke-width:2px,color:#dbeafe
    classDef net fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5

    subgraph N1["宿主机 Node 1 (172.18.0.2 / PodCIDR 10.244.1.0/24)"]
        P1["Pod A<br/>eth0: 10.244.1.5"]:::pod
        V1["veth pair + cni0 网桥<br/>10.244.1.1"]:::node
        F1["flannel.1 (VXLAN vni=1)<br/>MTU 1450 / UDP 8472"]:::net
        E1["物理/宿主机网卡 eth0<br/>172.18.0.2"]:::node
        P1 --> V1 --> F1 --> E1
    end

    subgraph N2["宿主机 Node 2 (172.18.0.3 / PodCIDR 10.244.2.0/24)"]
        E2["宿主机网卡 eth0<br/>172.18.0.3"]:::node
        F2["flannel.1 (解封装 VXLAN)<br/>UDP 8472"]:::net
        V2["cni0 网桥 + veth pair<br/>10.244.2.1"]:::node
        P2["Pod B<br/>eth0: 10.244.2.8"]:::pod
        E2 --> F2 --> V2 --> P2
    end

    E1 == "Underlay 网络 (外层源 172.18.0.2 → 目的 172.18.0.3:8472)" ==> E2
```

### 2.2 ASCII 封包透视：为什么 Flannel VXLAN 是 `MTU 1450` 而 Calico IPIP 是 `MTU 1480`？

面试官最爱追问的“真细节题”之一就是：**“你在生产里有没有遇到过 `curl` 小页面正常、传大文件或 HTTPS 握手卡死？”**——根因往往就是 **MTU（最大传输单元）** 算错了！直接看下面这张逐字节封包解剖图：

```text
标准以太网帧最大载荷 (Underlay eth0 MTU) = 1500 字节
┌─────────────────────────────────────────────────────────────────────────┐
│ ① Flannel VXLAN (UDP 8472, L2-over-L3 隧道, flannel.1)                  │
├──────────┬──────────┬──────────┬───────────┬────────────┬───────────────┤
│ 外层 IP  │ 外层 UDP │  VXLAN   │ 内层 Eth  │ 内层 IP    │  业务数据     │
│  20 B    │   8 B    │   8 B    │   14 B    │  <= 1450 B (含 TCP/Payload)│
└──────────┴──────────┴──────────┴───────────┴────────────────────────────┘
  合计额外封装头 = 20 + 8 + 8 + 14 = 50 字节  ==>  1500 - 50 = 1450 (实测 MTU!)
  (注：外层 14B 物理以太网头不计入 IP 层 1500B MTU 口径)

┌─────────────────────────────────────────────────────────────────────────┐
│ ② Calico IPIP (IP 协议号 4, L3-over-L3 隧道, tunl0)                     │
├──────────┬──────────────────────────────────────────────────────────────┤
│ 外层 IP  │           内层 IP 包 (含 TCP / HTTP 业务数据)                │
│  20 B    │                  <= 1480 B                                   │
└──────────┴──────────────────────────────────────────────────────────────┘
  合计额外封装头 = 20 字节 (省掉内层 Eth/UDP/VXLAN!) ==> 1500 - 20 = 1480

┌─────────────────────────────────────────────────────────────────────────┐
│ ③ Calico BGP / Flannel Host-GW / GKE VPC-Native Alias IP (纯三层直连)   │
├─────────────────────────────────────────────────────────────────────────┤
│          内层 IP 包直接进出节点网卡 (零外层隧道封装) <= 1500 B           │
└─────────────────────────────────────────────────────────────────────────┘
  合计额外封装头 = 0 字节 ==> 1500 (GCP VPC 默认支持 1460 / 最大 8896 Jumbo!)
```

> **实战冷知识**：GCP VPC 默认网卡 MTU 是 **`1460` 字节**（因为 Google 底层虚拟化本身有 Andromeda 封装）。如果在 GKE 节点上**再手工叠装一层 VXLAN** 而没调整 MTU，如果仍写成 `1450`，就会出现 `1450 + 50 = 1500 > 1460`，**引发大包静默丢弃黑洞（PMTUD 故障）**！这也是为什么云上集群首选 **VPC-Native Alias IP** 而不是自己套 VXLAN。

![Flannel VXLAN vs Host-GW 封包机制对比](../docs/images/13b_vxlan_vs_hostgw_packet.png)

> **红框 ①②③ 导读**：① **上行 VXLAN 发包**：Pod A 的包经 `cni0` 进入 `flannel.1`（`MTU 1450`）；② **外层封装 +50B**：补上内层以太网头 `14B` + VXLAN `8B` + UDP `8B` + 外层 IP `20B`，按静态 FDB 表走 **`UDP 8472`** 跨二层直发对端宿主机；③ **对比下行 Host-GW**：不建隧道网卡、零封包开销（`MTU 1500`），但要求所有节点处于同一二层 VLAN。

![GCP VPC MTU 1460 封装头计算与避坑流](../docs/images/13n_mtu_1460_1410_calc_flow.png)

**看图导览与操作要点**：
- 对比第一行与第二行：标准物理网 `1500 B` 减去 VXLAN `50 B` 后是 `1450 B`，但 GCP VPC 默认 MTU 已是 `1460 B`，若照抄 `1450` 就会出现 `1450+50=1500>1460` 的大包黑洞。
- 记住红框 ①→②→③ 避坑公式：GCP 上叠装 VXLAN 必须把隧道口降到 **`1410 B`**（`-s 1382`），叠装 IPIP 须降到 **`1440 B`**（`-s 1412`），或直接启用 VPC-Native Alias 享 `0 B` 封装损耗。
- 实测时用 `ping -M do -s <MTU-28>` 二分探界：小包通但 HTTPS 握手卡死，先验证这一条就能迅速锁定瓶颈网卡。

### 2.3 五大方案全维度对比总表（选型与面试直接照背）

| 对比维度 | Flannel VXLAN | Flannel Host-GW | Calico IPIP | Calico BGP | GKE VPC-Native Alias IP（+ Calico / Dataplane V2） |
| --- | --- | --- | --- | --- | --- |
| **模型分类** | Overlay（L2 over L3） | Underlay（纯路由） | Overlay（L3 over L3） | Underlay（BGP 纯路由） | 云原生 Underlay（VPC 别名 IP） |
| **虚拟网卡 / 接口** | `flannel.1` + `cni0` | 仅 `cni0` | `tunl0` + `cali*` | 仅 `cali*`（无 `tunl0`） | `gke0` / `veth` + `cali*`（若开 NetPol） |
| **协议 / 端口** | **UDP `8472`**（VNI=1） | 无隧道（直接 ARP/IP） | IP 协议号 **`4`**（IPIP） | **TCP `179`**（仅控制面交换路由） | 无隧道（云端控制面下发 Alias 路由） |
| **封装字节开销** | **50 B**（`MTU 1450`） | **0 B**（`MTU 1500`） | **20 B**（`MTU 1480`） | **0 B**（`MTU 1500`） | **0 B**（继承 VPC MTU） |
| **跨二层网段/跨机房** | **支持**（只要 IP 可达、放行 UDP 8472） | **不支持**（要求所有节点同二层 VLAN） | **支持**（`CrossSubnet` 模式可同子网直连、跨子网才封包） | **支持**（需上游交换机做 Route Reflector / BGP 对等） | **原生支持**（GCP 全球 VPC 路由表） |
| **`NetworkPolicy` 支持** | **不支持**（致命短板） | **不支持** | **原生强力支持**（含 Calico CRD） | **原生强力支持** | **支持**（GKE 需显式加 `--enable-network-policy` 或切 Dataplane V2） |
| **数据面性能** | 中等（有用户态/内核态封解包，VXLAN 较重） | 高 | 较高（IPIP 封包比 VXLAN 轻 30B） | 极高（无封包） | **极高**（可叠加 eBPF/Cilium 跳过长 `iptables` 链） |
| **运维复杂度** | **最低**（装完即用） | 低 | 中 | 中高（需规划 RR 节点 / 交换机） | 最低（托管云全自动） |
| **典型适用场景** | 极小测试集群、教学拆包原理 | 同机柜小型物理机集群 | 跨子网 `kubeadm` 企业集群（**默认最稳**） | 大规模自建 IDC 高性能集群 | 公有云生产环境（如本项目 `k8s-learn-gke`） |

> **延伸视野：Dataplane V2 / Cilium（eBPF）为什么这么火？**
> 当集群里有 5000 个 Service 时，传统 `kube-proxy` 的 `iptables` 规则数可能飙升到几万条，每进一个包都要线性遍历规则，延迟暴增。而 **Cilium**（以及 GKE 托管的 **Dataplane V2**）直接把数据包转发、负载均衡和 `NetworkPolicy` 逻辑编译进 Linux 内核的 **eBPF 哈希表**里，查找复杂度从 **`O(n)` 降到 `O(1)`**！

![Calico IPIP vs BGP vs GKE VPC-Native 选型矩阵](../docs/images/13c_calico_bgp_ipip_vs_vpc_native.png)

> **红框 ①②③ 导读**：① **左列 Calico IPIP**：仅加 `20B` 外层 IP 头（`MTU 1480`），云防火墙务必放行 **IP 协议号 `4`**（不是 TCP/UDP）；② **中列 Calico BGP**：零隧道开销（`MTU 1500`），节点超 100 台需配 Route Reflector 并放行 `TCP 179`；③ **右列 GKE VPC-Native**：底层别名 IP 原生直达（继承 VPC `MTU 1460`），`calico-node` + `typha` 仅负责 `NetworkPolicy` 策略控制面。

![Flannel VXLAN vs Calico IPIP/BGP vs GKE VPC-Native 四维对照](../docs/images/13l_vxlan_vs_ipip_vs_alias_matrix.png)

**看图导览与操作要点**：
- 横向先看「接口与协议端口」和「封装开销 / MTU」：记住三个高频数字 `UDP 8472 (+50B)`、`IP proto 4 (+20B)`、`TCP 179 (0B)`，面试防火墙题直接满分。
- 再看「`NetworkPolicy` 支持」这一行：Flannel 原生不支持东西向隔离是最大短板，仅适合教学与实验验证，企业生产必须选 Calico 或云原生 + 策略引擎。
- 结合最右列绿框结论：公有云优先用云厂商 Alias IP（GKE VPC-Native / ACK Terway / EKS VPC CNI），自建跨网段选 Calico IPIP `CrossSubnet`。

### 2.4 CNI 插件加载全链路（`kubelet` 怎么给新 Pod 变出一张 `eth0`？）

很多初学者一直好奇：“我只写了一个 `nginx` YAML，节点上既没装虚拟网卡驱动，也没写 IP，Pod 里的 `eth0` 到底是哪一瞬冒出来的？”——按下面 6 步看穿本质：

```text
kubectl apply -f pod.yaml
   │
   ▼
[1] API Server 写入 etcd → Scheduler 选定节点 (如 cni-lab-worker)
   │
   ▼
[2] kubelet 通知容器运行时 containerd 创建 Pod 沙箱 (pause 根容器)
    └─ 为该 Pod 创建一个独立的 Linux Network Namespace (/proc/<pid>/ns/net)
   │
   ▼
[3] containerd 读取宿主机 /etc/cni/net.d/10-flannel.conflist (或 calico.conflist)
    └─ 按字典序挑第一个合法配置，调用 /opt/cni/bin/ 下对应二进制插件 (ADD 指令)
   │
   ▼
[4] CNI 插件执行 3 件魔法动作：
    ├─ 生成一对 veth pair 虚拟网线 (一头塞进 Pod 改名 eth0，一头留在宿主机挂上 cni0 或挂 cali*)
    ├─ 调用 IPAM 插件从节点 podCIDR (如 10.244.1.0/24) 划一个唯一 IP 配给 Pod eth0
    └─ 在 Pod 内写默认路由 (default via cni0/169.254.1.1)，在宿主机更新路由/ARP/FDB 表
   │
   ▼
[5] 业务容器 (nginx/go) 启动并加入同一个 pause 网络命名空间 → 共享 eth0 与 IP!
   │
   ▼
[6] Pod 删除时：kubelet/containerd 调用 CNI DEL 指令，回收 IP 并拔掉 veth pair
```

> **秒懂排障秘诀**：这就是为什么第 05 册遇到 **`NetworkPluginNotReady: cni plugin not initialized`** 时，直奔宿主机看 **`ls /etc/cni/net.d/`** 和 **`ls /opt/cni/bin/`** 就能一秒定位问题！

![Flannel 与 Calico DaemonSet 及双 Worker 分层拓扑](../docs/images/13k_cni_daemonset_node_topology.png)

**看图导览与操作要点**：
- 顺着顶部横条把一次跨节点发包串成直线：`Pod A eth0` → `veth pair` → `cni0 / cali*` → `flannel.1 | tunl0 | VPC Alias` → 对端宿主机解封装 → `Pod B eth0`，全程无 NAT。
- 对比中间两列与底部 DaemonSet 条带：控制面存 `spec.podCIDR` 与 `NetworkPolicy`（`calico-typha` 负责减压），每个 Worker 上各跑 1 份 `calico-node` / `ip-masq-agent` / `kube-proxy` / `netd`。
- 牢记底部紫框边界：同节点 Pod 通信只经过 `veth pair` 与本机网桥/路由（不进隧道网卡），跨节点才会穿过 `flannel.1` 或 `tunl0`。

### 2.5 CNI 与 `kube-proxy` 的清晰边界图（别再把 Pod IP 和 Service IP 混为一谈！）

```mermaid
flowchart LR
    classDef client fill:#1e293b,stroke:#64748b,stroke-width:2px,color:#e2e8ff
    classDef kp fill:#38270c,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef cni fill:#0b2e23,stroke:#10b981,stroke-width:2px,color:#d1fae5
    classDef pod fill:#24193f,stroke:#8b5cf6,stroke-width:2px,color:#f3e8ff

    C["Pod A (10.20.0.5)<br/>请求 http://kubeforge-go:8080"]:::client
    DNS["CoreDNS (kube-dns)<br/>域名 → ClusterIP 10.30.8.12"]:::client
    KP["kube-proxy (iptables / IPVS / eBPF)<br/>DNAT: 10.30.8.12:8080 → 10.20.1.9:8080"]:::kp
    CNI["CNI 网络平面 (Flannel / Calico / VPC-Native)<br/>把目的 IP 10.20.1.9 的包跨机送到 Node 2<br/>+ 校验 NetworkPolicy 门禁"]:::cni
    B["Pod B (10.20.1.9:8080)<br/>Node 2 上的 kubeforge-go"]:::pod

    C --> DNS --> KP --> CNI --> B
```

### 2.6 生产防火墙与安全组放行速查表（面试必背端口！）

自建 `kubeadm` 或跨子网部署时，如果忘了在云安全组 / `iptables` / 物理防火墙里放行下表中的协议端口，最常见的惨案就是 **“同节点正常、跨节点全断”**：

| CNI / 组件模式 | 必须放行的宿主机间协议与端口 | 方向 | 忘了放行的典型症状 |
| --- | --- | --- | --- |
| **Flannel VXLAN（默认）** | **`UDP 8472`**（注意不是 IANA `4789`！） | 节点 ↔ 节点 | 跨节点 Pod 完全 ping 不通，`flannel.1` 只发不收 |
| **Flannel Host-GW** | 仅需节点间 IP 二层直连 + 关闭源目的地址校验 | 节点 ↔ 节点 | 跨二层网段直接路由黑洞 |
| **Calico IPIP** | **IP 协议号 `4`**（`ipip` 封装，无 TCP/UDP 端口！） | 节点 ↔ 节点 | 跨节点 `tunl0` 丢包（许多云安全组默认只放 TCP/UDP/ICMP！） |
| **Calico BGP** | **`TCP 179`**（仅 BGP 控制面路由交换） | 节点 ↔ 节点 / RR | Pod 有 IP 但节点路由表缺少对方 PodCIDR |
| **Calico Typha** | **`TCP 5473`**（可选，控制面代理端口） | `calico-node` → `typha` | `calico-node` 卡 `0/1` 报错连不上 Typha |
| **Cilium VXLAN** | **`UDP 8472`**（默认与 Flannel 相同） | 节点 ↔ 节点 | 跨节点服务超时 |
| **GKE VPC-Native** | 无需隧道端口！仅放行 GCP 内部 `10.10/10.20/10.30` 规则 | VPC 内部子网 | 查第 02 册防火墙规则 `allow-internal` |

```mermaid
flowchart LR
    subgraph FL["Flannel VXLAN (+50B / MTU 1450)"]
        FL1["外层 IP 20B + UDP 8B (dst 8472) + VXLAN 8B + 内层 Eth 14B"] --> FL2["内层 IP 包 (&lt;=1450B)"]
    end
    subgraph IP["Calico IPIP (+20B / MTU 1480)"]
        IP1["外层 IP 20B (IP 协议号 4, 无 TCP/UDP 端口)"] --> IP2["内层 IP 包 (&lt;=1480B)"]
    end
    subgraph BGP["Calico BGP / Host-GW / GKE VPC-Native (0B 开销)"]
        B1["控制面交换: BGP TCP 179 · Typha TCP 5473"] --> B2["数据面直传内层 IP 包 (无隧道封装头)"]
    end
```

---

## 三、真实双环境实测对照图解（红框 ①→②→③）

下面这张对比图直接采集自本项目真实运行的 **GCP GKE 1.36 集群 `k8s-learn-gke`**（左栏）和 **`k8s-mgr` 上 Docker Kind 3 节点隔离实验集群 `cni-lab`**（右栏）：

![CNI实测对照](../docs/images/13a_cni_calico_flannel_routes_annotated.png)

**红框图解导读（按图中 ①→②→③ 顺序看）**：

- **红框 ①（左侧顶部）**：真实 GKE `UBUNTU_CONTAINERD` 节点清单——你可以清楚看到两台节点 `gke-k8s-learn-gke-default-pool-d7d05450-hppv` 和 `...-s4hn` 分别拿到了 **`10.20.0.0/24`** 与 **`10.20.1.0/24`** 两个原生 **Alias PodCIDR**（来自第 02 册我们亲手划的 `gke-pods: 10.20.0.0/16` 次网段！），而它们自己的节点内网 IP（`INTERNAL-IP`）则是 `10.10.0.10` 与 `10.10.0.11`（来自 `k8s-learn-subnet: 10.10.0.0/20`），操作系统都是 **`Ubuntu 24.04.5 LTS`（内核 `6.8.0-1066-gke`）**。
- **红框 ②（左侧中部）**：GKE `kube-system` 命名空间里的真实网络组件全家桶——除了 `kube-proxy` 和 `netd`（Google 原生网络守护进程），因为我们在 `scripts/up_gke.sh` 里显式打开了 `--enable-network-policy`，集群自动拉起了 **`calico-node`**（每节点 1 个 DaemonSet，监听宿主网络 `10.10.0.10/11`）和 **`calico-typha`**（2 副本，负责帮上百上千个节点缓存聚合 `kube-apiserver` 的 Watch 连接，防止 API Server 被压垮！）。
- **红框 ③（右侧中部）**：在同一台管理机 `k8s-mgr` 上用 **Kind `v0.25.0`** 创建的独立 `cni-lab` 实验集群里安装 **Flannel** 后的内核接口与路由表——一眼看到铁证：**`3: flannel.1`**、`mtu 1450`、**`vxlan id 1 local 172.18.0.2 dev eth0 ... dstport 8472`**，以及去往其他两个节点网段的静态隧道路由 **`10.244.0.0/24 via 10.244.0.0 dev flannel.1 proto 77 onlink`** 和 **`10.244.2.0/24 via 10.244.2.0 dev flannel.1 proto 77 onlink`**！

---

## 四、手把手实操实验 1：剖析 GKE 生产集群的 VPC-Native + Calico 底座

### 4.1 为什么我们的 GKE 一出生就带 VPC-Native 和 Calico？

回顾 [`scripts/up_gke.sh`](../scripts/up_gke.sh) 创建 `k8s-learn-gke` 时的关键网络参数：

```bash
# [管理机 k8s-mgr 终端]（仅阅读对照，已在 scripts/up_gke.sh 中固化）
gcloud container clusters create "${CLUSTER}" \
  --network="k8s-learn-vpc" \                    # 接入第 02 册手建的自定义 VPC
  --subnetwork="k8s-learn-subnet" \              # 节点主网段 10.10.0.0/20
  --enable-ip-alias \                            # 开启 VPC-Native 别名 IP（彻底告别路由表模式！）
  --cluster-secondary-range-name="gke-pods" \    # Pod 次网段：10.20.0.0/16（最多容纳 65536 IP）
  --services-secondary-range-name="gke-services" \# Service 次网段：10.30.0.0/20
  --enable-network-policy                        # 启用 Calico 策略引擎（让第 06 册 NetPol 真正生效！）
```

> **新手致命误区警示**：在标准 GKE 上如果你**忘了加 `--enable-network-policy`**，即使你兴冲冲 `kubectl apply -f networkpolicy.yaml`，API Server 也会笑着收下对象（不会报错！），但**底层根本没有任何组件执行拦截规则**——所有 Pod 依然想连谁就连谁！

![【云端实拍标注】GCP 控制台 GKE k8s-learn-gke 集群详情与 Zonal 单可用区配置](../docs/images/13g_real_gke_vpc_native_cidr.png)

**实拍核验要点**：
- 红框 ① 核验 `k8s-learn-gke` 基础配置：模式为 **`Standard`**（`Autopilot 计算类兼容性: 已停用`）、位置类型为 **`可用区 (Zonal)`**、控制平面与默认节点可用区均为 **`us-central1-a`**、节点总数 `2`。
- 发布渠道为「常规版」，控制平面版本为 **`1.36.6-gke.1146000`**；顶部同时提供「详情 / 节点数 / 存储空间 / 可观测性 / 应用错误」等一键巡检页签。
- 下方 `13g_gke_vpc_native_net_webui.png` 为**字段与结构拆解图**，与上方实拍互补，展开拆解 VPC-Native 别名 IP 次网段与 `NetworkPolicy` 开关位置。

![GKE 集群网络详情页 VPC-Native 与 DataPlane 状态字段与结构拆解图](../docs/images/13g_gke_vpc_native_net_webui.png)

**看图导览与操作要点**：
- 红框 ① 先确认 `gke-pods` 次网段 `10.20.0.0/16` 已绑定（`k8s-learn-subnet` 为 `10.10.0.0/20`，`gke-services` 为 `10.30.0.0/20`），每台节点默认分走 `/24`。
- 红框 ② 核对路由模式为 **VPC-Native 别名 IP** 且 `VPC MTU` 为 `1460`，说明底层已原生认识 Pod IP，没有额外隧道封装开销。
- 红框 ③④ 同时确认 `NetworkPolicy` 开关为已开启（Calico 策略面），并了解超大规模集群可平滑切换至 GKE Dataplane V2（Cilium eBPF）。

### 4.2 一键检视当前 GKE 的 CNI 组件与节点网段

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 直接调用仓库内置巡检脚本（等价于 scripts/lab_profile.sh up cni）
bash ~/k8s-learn-gcp/labs/01-cni/install-flannel-vs-calico.sh inspect
```

或者直接用自定义列查询节点 OS 与内核（第 14 册部署 Rook-Ceph 之前也全靠它验明正身！）：

```bash
# [管理机 k8s-mgr 终端]
kubectl get nodes -o custom-columns=\
NAME:.metadata.name,\
PODCIDR:.spec.podCIDR,\
INTERNAL-IP:.status.addresses[0].address,\
OS:.status.nodeInfo.osImage,\
KERNEL:.status.nodeInfo.kernelVersion
```

![节点路由表与 PodCIDR 分配检查页导览](../docs/images/13j_node_podcidr_routes_webui.png)

**看图导览与操作要点**：
- 红框 ①② 核对 GKE 两台节点的 `PodCIDR`（`10.20.0.0/24`、`10.20.1.0/24`）与 `Ubuntu 24.04.5 LTS`（内核 `6.8.0-1066-gke`），默认每台上限 `110` 个 Pod。
- 红框 ③ 对照 `cni-lab-worker` 的 `10.244.1.0/24`，确认 Kind 集群的 `podSubnet` 与 Flannel 默认 `10.244.0.0/16` 严格对齐无冲突。
- 红框 ④ 对比下方 `jsonpath` 与 `ip route show` 的 4 行实测路由：去往 `.0.x/.2.x` 的包均走 `flannel.1 proto 77 onlink`，宿主机网段走 `eth0` 直连。

### 4.3 逐行解读真实证据 [`evidence/21-cni-calico-flannel.txt`](../evidence/21-cni-calico-flannel.txt)（GKE 部分）

```text
--- GKE Nodes & PodCIDRs ---
NAME                                           PODCIDR        INTERNAL-IP   OS                   KERNEL
gke-k8s-learn-gke-default-pool-d7d05450-hppv   10.20.0.0/24   10.10.0.10    Ubuntu 24.04.5 LTS   6.8.0-1066-gke
gke-k8s-learn-gke-default-pool-d7d05450-s4hn   10.20.1.0/24   10.10.0.11    Ubuntu 24.04.5 LTS   6.8.0-1066-gke
--- GKE kube-system network pods ---
NAME                                                      READY   STATUS    RESTARTS   AGE     IP           NODE
calico-node-ctgh9                                         1/1     Running   0          8m54s   10.10.0.10   ...-hppv
calico-node-llxkb                                         1/1     Running   0          8m53s   10.10.0.11   ...-s4hn
calico-node-vertical-autoscaler-5db7cbc4fd-ztd7t          1/1     Running   0          11m     10.20.0.10   ...-hppv
calico-typha-6cd57958cd-v477r                             1/1     Running   0          9m2s    10.10.0.11   ...-s4hn
calico-typha-6cd57958cd-vj2j9                             1/1     Running   0          8m50s   10.10.0.10   ...-hppv
calico-typha-horizontal-autoscaler-5b95698dbd-n2wsj       1/1     Running   0          11m     10.20.0.7    ...-hppv
calico-typha-vertical-autoscaler-5b6d948965-tqzvl         1/1     Running   0          11m     10.20.0.2    ...-hppv
ip-masq-agent-89hjz                                       1/1     Running   0          10m     10.10.0.11   ...-s4hn
ip-masq-agent-lxp47                                       1/1     Running   0          10m     10.10.0.10   ...-hppv
konnectivity-agent-66f47b94bd-6hkwp                       2/2     Running   0          11m     10.20.0.8    ...-hppv
konnectivity-agent-66f47b94bd-8bfps                       2/2     Running   0          8m46s   10.20.1.2    ...-s4hn
konnectivity-agent-autoscaler-84bff6fdbc-28v9b            1/1     Running   0          11m     10.20.0.11   ...-hppv
kube-proxy-gke-k8s-learn-gke-default-pool-d7d05450-hppv   1/1     Running   0          10m     10.10.0.10   ...-hppv
kube-proxy-gke-k8s-learn-gke-default-pool-d7d05450-s4hn   1/1     Running   0          10m     10.10.0.11   ...-s4hn
netd-slhvt                                                3/3     Running   0          10m     10.10.0.11   ...-s4hn
netd-sqv24                                                3/3     Running   0          10m     10.10.0.10   ...-hppv
```

**逐组件大白话点名表（面试说出这 5 个 Pod，面试官直接眼前一亮）**：

| 组件名称 | IP 模式 | 核心职责 |
| --- | --- | --- |
| **`calico-node`** | `hostNetwork`（直接用 `10.10.0.10/11`） | GKE 里它主要负责 **Felix 策略代理**：监听 `NetworkPolicy` 并把规则翻译成宿主机 `iptables/ipset` |
| **`calico-typha`** | `hostNetwork`（2 副本 HA） | **减压缓冲代理**！当集群有 1000 个节点时，不是 1000 个 `calico-node` 全直连 API Server，而是全连 Typha，再由 Typha 统一 Watch |
| **`ip-masq-agent`** | `hostNetwork` | 决定哪些出向流量做 **SNAT/伪装**（访内网 `10.10/10.20/10.30` 保持真实 Pod IP，出公网才伪装成节点 IP！） |
| **`kube-proxy`** | `hostNetwork` | 把 `Service ClusterIP (10.30.x.x)` 翻译成后端真实 `Pod IP` 的 `iptables` 负载均衡规则 |
| **`netd`** (`3/3`) | `hostNetwork` | GKE 专属网络守护进程（管理节点路由、VPC Alias IP 对齐与元数据/指标监控） |
| **`konnectivity-agent`** | Pod IP (`10.20.x.x`) | **控制面反向隧道**：GKE 托管 Master 在谷歌云另一侧，靠它反向打洞才能执行 `kubectl logs` / `exec`！ |

> **细节点睛**：为什么 `10.20.0.0/24` 只有 256 个 IP，一台节点默认最多能跑多少个 Pod？GKE 规定每台节点的 Pod 上限约等于 `/24` 的一半 **`110` 个**（留出余量防 IP 滚动更新瞬时耗尽）。如果一台 `standard` 节点（如 `e2-standard-2`；早期历史验证曾用 `2 × n2-standard-4` 8C/32G）需要跑超过 110 个小 Pod，建池时记得传 `--max-pods-per-node` 并把掩码扩到 `/23`！

![GKE VPC-Native 与 Calico Typha 实测终端标注](../docs/images/13e_gke_calico_typha_evidence_annotated.png)

> **红框 ①②③ 导读**：① **节点与 Alias PodCIDR**：两台 `Ubuntu 24.04.5 LTS`（内核 `6.8.0-1066-gke`）节点各自拿到 `10.20.0.0/24` 与 `10.20.1.0/24` 副网段；② **Calico 策略层**：`calico-node` 落规则，`calico-typha` 双副本聚合并缓存 Watch 连接，防止上千节点压垮 API Server；③ **GKE 网络四件套**：`ip-masq-agent` 管出网 SNAT，`konnectivity-agent` 建控制面反向隧道，`kube-proxy` 与 `netd` 管转发和路由。

![calico-node 与 calico-typha 及 NetworkPolicy 启用核验页导览](../docs/images/13h_gke_netpol_calico_status_webui.png)

**看图导览与操作要点**：
- 红框 ① 先看 `NetworkPolicy` 状态牌确认 `enabled=True` 且 `provider=CALICO`；若此处缺失说明建池漏传开关。
- 红框 ②③ 逐行核对 `calico-node`（`hostNetwork` 落 `iptables/ipset`）与 `calico-typha`（`TCP 5473` 缓存 Watch）均为 `2/2 Running`，避免控制面连接打爆。
- 红框 ④ 配合底部 CLI 复核 `gcloud describe` 与 `kubectl get netpol -n kubeforge`，确保 `allow-go-to-redis` 已真实挂载并选中目标标签。

---

## 五、手把手实操实验 2：用 Kind 搭“无 CNI 裸集群”再亲手换装 Flannel 与 Calico

> **为什么不在 GKE 上直接换装 Flannel？** 因为 GKE 控制面托管了底层 VPC-Native CNI，强行 `apply kube-flannel.yml` 会与现有路由冲突导致整个集群失联！最安全、零云费用、可随时删掉重来的实验场，就是在 `k8s-mgr` 上用 **Kind（Kubernetes in Docker）** 开一个 3 节点迷你集群。

### 5.1 逐行精讲 [`labs/01-cni/kind-no-cni.yaml`](../labs/01-cni/kind-no-cni.yaml)

```yaml
kind: Cluster                        # ① 声明创建一个 Kind 集群配置对象
apiVersion: kind.x-k8s.io/v1alpha4   # ② Kind 配置 API 版本（v1alpha4 为当前稳定版）
name: cni-lab                        # ③ 集群名（对应 docker 容器名前缀 cni-lab-*，context 为 kind-cni-lab）
networking:
  disableDefaultCNI: true            # ④ ★ 灵魂参数！禁用 Kind 自带的 kindnet，故意造出“无网络裸集群”
  podSubnet: "10.244.0.0/16"         # ⑤ 指定 Pod 大网段（故意与 Flannel 默认 CIDR 10.244.0.0/16 严格对齐！）
  serviceSubnet: "10.96.0.0/12"      # ⑥ 指定 ClusterIP 网段（K8s 默认段）
nodes:
  - role: control-plane              # ⑦ 1 个控制面容器（最终容器名 cni-lab-control-plane）
  - role: worker                     # ⑧ 工作节点 1（最终容器名 cni-lab-worker）
  - role: worker                     # ⑨ 工作节点 2（最终容器名 cni-lab-worker2）
```

> **[注意] 极其重要的踩坑预警（第 ⑤ 行）**：`podSubnet` 写成 **`10.244.0.0/16`** 不是随手写的！因为 Flannel 官方清单 `kube-flannel.yml` 的 ConfigMap 里写死了 `"Network": "10.244.0.0/16"`。如果你改成 `10.88.0.0/16` 却直接 `apply` Flannel 原生清单，所有节点 `kube-flannel-ds` 会立刻报错退出！而 **Calico** 默认网段是 **`192.168.0.0/16`**（如果不一致，Calico 会自动读取 `node.spec.podCIDR` 或要求改 `CALICO_IPV4POOL_CIDR`）。

### 5.2 逐行精讲 [`labs/01-cni/install-flannel-vs-calico.sh`](../labs/01-cni/install-flannel-vs-calico.sh)

```bash
#!/usr/bin/env bash
set -euo pipefail                    # ① 遇错即停(-e)、未定义变量报错(-u)、管道错传播(-o pipefail)

MODE="${1:-inspect}"                 # ② 读取第一个参数，未传时默认执行 inspect（安全只读！）
case "${MODE}" in
  flannel)
    echo "=== Installing Flannel (VXLAN default, subnet 10.244.0.0/16) ==="
    # ③ 从官方 release 拉取 Flannel 清单（创建 kube-flannel NS、SA、RBAC、ConfigMap、DaemonSet）
    kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml
    # ④ 等待 kube-flannel-ds 全部 3 个节点 Pod Ready（超时 120s）
    kubectl -n kube-flannel rollout status ds/kube-flannel-ds --timeout=120s
    echo "Inspect VXLAN interface on each node with: docker exec cni-lab-worker ip -d link show flannel.1"
    ;;
  calico)
    echo "=== Installing Calico (Tigera Operator / manifest IPIP + NetworkPolicy) ==="
    # ⑤ 安装锁定版本的 Calico v3.29.1 manifest（包含 calico-node DaemonSet + kube-controllers）
    kubectl apply -f https://raw.githubusercontent.com/projectcalico/calico/v3.29.1/manifests/calico.yaml
    # ⑥ 等待 calico-node 在全部节点就绪（比 Flannel 重，故超时放宽到 180s）
    kubectl -n kube-system rollout status ds/calico-node --timeout=180s
    echo "Inspect routes & tunl0 on each node with: docker exec cni-lab-worker ip route show"
    ;;
  inspect)
    echo "=== Active CNI Pods ==="
    # ⑦ 一键筛选全命名空间里的核心网络组件（兼容 calico/flannel/cilium/netd/kube-proxy）
    kubectl get pods -A -o wide | grep -E "NAMESPACE|calico|flannel|cilium|netd|kube-proxy" || true
    echo "=== Node PodCIDRs ==="
    kubectl get nodes -o custom-columns="NAME:.metadata.name,PODCIDR:.spec.podCIDR,INTERNAL-IP:.status.addresses[0].address,OS:.status.nodeInfo.osImage"
    ;;
  *)
    echo "Usage: $0 {flannel|calico|inspect}"
    exit 1
    ;;
esac
```

### 5.3 动手跑通 Kind + Flannel 完整实验并看懂现象

**执行环境**：`[管理机 k8s-mgr 终端（宿主机）]`（注：仓库 [`scripts/bootstrap_mgr.sh`](../scripts/bootstrap_mgr.sh) 已内置安装 `kind` `v0.25.0`；如在精简环境首次运行提示 `kind: command not found`，也可执行下方 2 行官方命令补充安装。实验完切回 GKE 请用 `kubectl config use-context gke_k8s-learn-shy_us-central1-a_k8s-learn-gke`！）

```bash
# [可选前置] 若 k8s-mgr 尚未安装 kind，先安装 v0.25.0：
if ! command -v kind >/dev/null 2>&1; then
  curl -fsSL -o /tmp/kind "https://github.com/kubernetes-sigs/kind/releases/download/v0.25.0/kind-linux-amd64"
  sudo install -m 0755 /tmp/kind /usr/local/bin/kind
fi

# 1. 创建故意没有 CNI 的 3 节点 Kind 集群（--wait 2m 故意演示超时现象）
kind create cluster --config ~/k8s-learn-gcp/labs/01-cni/kind-no-cni.yaml --wait 2m || true

# 2. 亲眼验证：没装 CNI 时所有节点都是 NotReady，CoreDNS 卡在 Pending！
#    (确认 context 为 kind-cni-lab)
kubectl get nodes
kubectl -n kube-system get pods
# 此时查看原因会看到：
# container runtime network not ready: NetworkReady=false reason:NetworkPluginNotReady message:Network plugin returns error: cni plugin not initialized

# 3. 装上 Flannel（自动切换在 kind-cni-lab context 下执行！）
bash ~/k8s-learn-gcp/labs/01-cni/install-flannel-vs-calico.sh flannel

# 4. 验证节点转绿 Ready、3 个 flannel Pod 均 Running
kubectl get nodes -o wide
kubectl -n kube-flannel get pods -o wide

# 5. [Kind 节点容器内视图] 钻进 cni-lab-worker 容器查看 VXLAN 虚拟网卡详情与内核路由表
docker exec cni-lab-worker ip -d link show flannel.1
docker exec cni-lab-worker ip route show
```

### 5.4 逐行精讲真实实测输出 `evidence/21-cni-calico-flannel.txt`（Kind Flannel 部分）

下面每一行都来自 `k8s-mgr` 上真实执行的 Kind `v0.25.0`（`kindest/node:v1.31.2`）实验输出：

```text
--- Check kind / install if missing ---
kind v0.25.0 go1.22.9 linux/amd64
Creating cluster "cni-lab" ...
 • Waiting ≤ 2m0s for control-plane = Ready ⏳  ...
 ✗ Waiting ≤ 2m0s for control-plane = Ready ⏳
 • WARNING: Timed out waiting for Ready [注意]
Set kubectl context to "kind-cni-lab"
```

**解读 ①**：为什么刚建好集群必然出现 **`WARNING: Timed out waiting for Ready`**？这不是翻车了，而是我们设的 `disableDefaultCNI: true` **成功生效了**！没有 CNI 就没有网络，没有网络 `kubelet` 就不敢把节点标记为 `Ready`（`CoreDNS` 也会一直 `Pending`）。

```text
NAME                    READY   STATUS    RESTARTS   AGE   IP           NODE                    NOMINATED NODE   READINESS GATES
kube-flannel-ds-hcg49   1/1     Running   0          39s   172.18.0.4   cni-lab-control-plane   <none>           <none>
kube-flannel-ds-p4vh4   1/1     Running   0          39s   172.18.0.2   cni-lab-worker          <none>           <none>
kube-flannel-ds-rjk2g   1/1     Running   0          39s   172.18.0.3   cni-lab-worker2         <none>           <none>
```

**解读 ②**：`kube-flannel-ds` 仅用 **39 秒**就全部拉起 `1/1 Running`，并且 3 个 Pod 的 IP 正好是宿主机 Docker 网桥上的 **`172.18.0.4 / .2 / .3`**（因为它是 `hostNetwork: true`，必须直接操作宿主机网卡和路由表！）。

```text
--- Flannel worker VXLAN interface (flannel.1) ---
3: flannel.1: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1450 qdisc noqueue state UNKNOWN mode DEFAULT group default 
    link/ether ee:cf:57:95:63:0b brd ff:ff:ff:ff:ff:ff promiscuity 0  allmulti 0 minmtu 68 maxmtu 65535 
    vxlan id 1 local 172.18.0.2 dev eth0 srcport 0 0 dstport 8472 nolearning ttl auto ageing 300 udpcsum noudp6zerocsumtx noudp6zerocsumrx ...
```

**逐词精讲 `flannel.1` 关键字段**：
- **`mtu 1450`**：铁证！`1500 - 50B(VXLAN 封包头) = 1450`，防止内层大包分片或黑洞丢弃。
- **`vxlan id 1`**：VNI（VXLAN Network Identifier）编号为 `1`，所以网卡名才叫 `flannel.1`！
- **`local 172.18.0.2 dev eth0`**：外层封包的源地址就是本机 `eth0` IP，经由 `eth0` 发向对端宿主机。
- **`dstport 8472`**：**IANA 规定 VXLAN 端口本来是 `4789`，但 Flannel 出于历史原因默认用 `UDP 8472`！**（面试防火墙放行题超爱考这个数字！如果安全组只放 `4789` 忘了 `8472`，跨节点 Pod 会直接全断！）
- **`nolearning`**：关闭传统二层泛洪学习，避免大规模集群广播风暴——对端 MAC 和宿主机 IP 映射表由 `flanneld` 通过 Watch K8s API（节点 `flannel.alpha.coreos.com/backend-data` 注解）**提前写入静态 FDB 表**！

```text
--- Flannel worker routes ---
default via 172.18.0.1 dev eth0 
10.244.0.0/24 via 10.244.0.0 dev flannel.1 proto 77 onlink 
10.244.2.0/24 via 10.244.2.0 dev flannel.1 proto 77 onlink 
172.18.0.0/16 dev eth0 proto kernel scope link src 172.18.0.2 
```

**逐行解读路由表（看懂这 4 行，CNI 就算入门毕业了！）**：
1. `default via 172.18.0.1 dev eth0`：访问公网或集群外流量，走 Docker 网桥默认网关 `172.18.0.1` 出去；
2. **`10.244.0.0/24 via 10.244.0.0 dev flannel.1 onlink`**：凡是去往 `control-plane`（`10.244.0.x`）的包，扔进 `flannel.1` 隧道口打包，通过 `bridge fdb show dev flannel.1` 查出对端宿主机 `172.18.0.4`；
3. **`10.244.2.0/24 via 10.244.2.0 dev flannel.1 onlink`**：去往 `worker2`（`10.244.2.x`）的包同理，发往宿主机 `172.18.0.3`；
4. `172.18.0.0/16 dev eth0 ... src 172.18.0.2`：宿主机之间本身（Underlay）直连互通。
5. （注意：本机自己分配的 Pod 网段是 `10.244.1.0/24`，等本节点跑起第一个业务 Pod 后才会自动创建 `cni0` 网桥并出现 `10.244.1.0/24 dev cni0` 路由！）

![Kind Flannel VXLAN 实测终端标注](../docs/images/13d_kind_flannel_vxlan_evidence_annotated.png)

> **红框 ①②③ 导读**：① **`kube-flannel-ds` 3 节点就绪**：使用 `hostNetwork` 复用宿主机 Docker IP `172.18.0.2/3/4`，39 秒全部 `1/1 Running`；② **`flannel.1` 铁证参数**：`mtu 1450`、`vxlan id 1`、`dstport 8472`、`nolearning`（靠静态 FDB 而非泛洪学习）；③ **跨节点静态路由**：发往 `10.244.0.0/24` 与 `10.244.2.0/24` 的流量均经 `flannel.1 ... proto 77 onlink` 送入隧道。

### 5.5 延伸实验：重建 Kind 并换装 Calico（亲眼对比 `tunl0` 与 `NetworkPolicy`！）

> **说明**：仓库 `evidence/21` 已完成 GKE Calico 实测 + Kind Flannel 实测采样；下面命令让你随时在本地或 `k8s-mgr` 上重建干净 `cni-lab` 换装 **Calico `v3.29.1`** 做对照验证（**不要在已装 Flannel 的同一个集群上直接叠装 Calico，先删再建！**）：

**执行环境**：`[管理机 k8s-mgr 终端（宿主机，切换 context 为 kind-cni-lab；docker exec 进入 Kind 节点容器内）]`

```bash
# 1. 清理刚才的 Flannel 实验集群
kind delete cluster --name cni-lab

# 2. 重新建一个无 CNI 裸集群，并改用脚本装 Calico v3.29.1
kind create cluster --config ~/k8s-learn-gcp/labs/01-cni/kind-no-cni.yaml --wait 2m || true
bash ~/k8s-learn-gcp/labs/01-cni/install-flannel-vs-calico.sh calico

# 3. [Kind 节点容器内视图] 对比观察：多出了 tunl0 (IPIP) 网卡，路由变成 `bird` (proto 80/bird) 而不是 flannel.1！
docker exec cni-lab-worker ip -d link show tunl0
docker exec cni-lab-worker ip route show
# 预期看到类似：
# 10.244.0.0/24 via 172.18.0.4 dev tunl0 proto bird onlink
# 10.244.2.0/24 via 172.18.0.3 dev tunl0 proto bird onlink

# 4. 实验完毕立即销毁 cni-lab 并把 kubectl 上下文切回 GKE 生产学习集群！
kind delete cluster --name cni-lab
kubectl config use-context gke_k8s-learn-shy_us-central1-a_k8s-learn-gke
```

> **如何把 Flannel 从 VXLAN 切到 Host-GW 模式？（面试加分操作）**
> 只需要修改 `kube-flannel-cfg` ConfigMap 里的 `net-conf.json`：把 `"Backend": { "Type": "vxlan" }` 改成 `"Backend": { "Type": "host-gw" }`，然后 `kubectl -n kube-flannel rollout restart ds/kube-flannel-ds`！前提是所有宿主机必须在**同一个二层局域网**内。

![kind-no-cni.yaml 零成本换装 Flannel 到 Calico 四步实验 SOP](../docs/images/13m_kind_flannel_to_calico_step.png)

**看图导览与操作要点**：
- 按 1→2 步先体验“无 CNI 超时 `NotReady`”，再装 Flannel 核验 `mtu 1450`、`vxlan id 1`、`dstport 8472` 与 `flannel.1` 静态路由。
- 第 3 步严格遵循「先 `kind delete cluster` 再新建裸集群」的红线，切勿在已装 Flannel 的同一集群上直接叠装 Calico `v3.29.1`。
- 第 4 步实验完毕立刻销毁 `cni-lab` 并显式执行 `kubectl config use-context` 切回 GKE，防止后续章节资源误装进本地实验场。

### 5.6 进阶实操 3：亲眼抓包看 VXLAN `UDP 8472` 与二分法测 MTU 黑洞！

纸上谈兵十遍不如亲手测一次！在还保留着 `cni-lab`（Flannel 版）的情况下，可以跑这两个零风险验证命令：

**执行环境**：`[管理机 k8s-mgr 终端（宿主机，docker exec 命令进入 Kind worker 节点容器命名空间）]`

```bash
# 1. [Kind 节点容器内] 在 cni-lab-worker 上查看 Flannel 自动维护的静态 FDB 表（MAC ↔ 对端宿主机 IP 映射！）
docker exec cni-lab-worker bridge fdb show dev flannel.1
# 预期输出形如：
# 42:9f:1a:xx:xx:xx dst 172.18.0.4 self permanent   ← control-plane 的 flannel.1 MAC 与外层 IP
# 7e:b2:0c:xx:xx:xx dst 172.18.0.3 self permanent   ← worker2 的 flannel.1 MAC 与外层 IP

# 2. 部署两个分别钉死在 worker 与 worker2 上的临时 busybox，验证跨节点直通 Pod IP
kubectl run cni-ping-src --image=busybox:1.36 --overrides='{"spec":{"nodeName":"cni-lab-worker"}}' -- sleep 300
kubectl run cni-ping-dst --image=busybox:1.36 --overrides='{"spec":{"nodeName":"cni-lab-worker2"}}' -- sleep 300
kubectl wait --for=condition=Ready pod/cni-ping-src pod/cni-ping-dst --timeout=60s

# 3. 查询目标 Pod 真实 IP，用 -M do (禁止分片) 精准实测 MTU 边界！
DST_IP=$(kubectl get pod cni-ping-dst -o jsonpath='{.status.podIP}')
# 数学公式：ICMP 载荷 1422 + ICMP头 8 + IP头 20 = 1450 (恰好等于 flannel.1 MTU!)
kubectl exec cni-ping-src -- ping -c 2 -s 1422 -W 2 "${DST_IP}"
# 如果改成 -s 1423 (总长 1451) 再加禁止分片，就会触发拆包或返回 Message too long！

# 4. (可选抓包验证) 宿主机 eth0 上亲眼捕获 UDP 8472 外层封装帧（需要镜像含 tcpdump）
# docker exec cni-lab-worker tcpdump -ni eth0 udp port 8472 -c 4
# 你会清晰看到：172.18.0.2.xxxxx > 172.18.0.3.8472: VXLAN, flags [I], vni 1

# 5. 测完顺手清理临时 Pod
kubectl delete pod cni-ping-src cni-ping-dst --ignore-not-found
```

> **排查 MTU 黑洞的黄金心算公式**：`ping -M do -s <payload>` 测出的最大可通数字，永远比真实接口 MTU 小 **`28` 字节**（`20B IP 头 + 8B ICMP 头`）：
> - `1500` 标准网 → 最大可通 `-s 1472`
> - `1480` Calico IPIP → 最大可通 `-s 1452`
> - `1460` GCP VPC 原生 → 最大可通 `-s 1432`
> - `1450` Flannel VXLAN → 最大可通 **`-s 1422`**
> - `1410` GCP VPC(`1460`) 上误叠 VXLAN(`-50`) → 最大可通 **`-s 1382`**（最容易出隐蔽事故的边界！）

![flannel.1 VXLAN UDP 8472 tcpdump 抓包与报头字段与结构拆解图](../docs/images/13i_wireshark_vxlan_8472_webui.png)

**抓包看板核验要点**（本图已升级为深色 `tcpdump` VXLAN UDP `8472` 报头拆解板）：
- 红框 ① 先盯住外层目的端口 **`UDP 8472`**（Flannel 历史默认，非 IANA `4789`），防火墙若只放 `4789` 会导致隧道只发不收。
- 红框 ② 选中抓包帧 `#2`，区分外层宿主机地址（`172.18.0.2 → .3`）与内层真实 Pod 地址（`10.244.1.5 → .2.8`），底层交换机只看外层转发。
- 红框 ③④ 对照下方逐字节拆解确认 `20+8+8+14 = 50 B` 额外头，配合 `ping -M do -s 1422` 亲手验证 `1450 B` 接口 MTU 边界。

### 5.7 自建集群 `kubeadm` ↔ 谷歌云 `GKE` ↔ 阿里云 `ACK` 网络方案迁移对照

面试国内云原生岗位时，常被问“这套 CNI 经验怎么迁移到我们阿里云或私有云机房？”——直接照表作答：

| 平台场景 | 主力推荐 CNI / 数据面 | 典型 Pod 地址模式 | `NetworkPolicy` 引擎 | 运维注意项 |
| --- | --- | --- | --- | --- |
| **自建 `kubeadm` / 私有云** | **Calico**（`CrossSubnet` IPIP 或 BGP） | `10.244.0.0/16` 或 `192.168.0.0/16` | 内置 Felix | 规划好宿主机间 `IP 协议 4` / `TCP 179` 放行与节点 MTU |
| **GCP GKE（本项目）** | **VPC-Native Alias IP**（或 Dataplane V2） | `gke-pods` 次网段 `10.20.0.0/16` | `--enable-network-policy`（Calico）或 eBPF | 注意 GCP VPC 默认 MTU `1460`，禁止再随意套默认 `1450` VXLAN |
| **阿里云 ACK** | **Terway**（ENI 弹性网卡直通）或 Flannel | VPC vSwitch 地址池 | Terway 内置（支持 Cilium eBPF） | 选 Terway 时提前算好 ECS 规格的最大 ENI/辅助 IP 数！ |
| **AWS EKS** | **Amazon VPC CNI** | VPC 子网 IP | 叠加 Calico 或 EKS Native NetworkPolicy | 同样受限于 EC2 实例类型 ENI IP 上限，可开 Prefix Delegation |

![企业级 CNI 插件选型决策树](../docs/images/13f_cni_selection_decision_tree.png)

> **红框 ①②③ 导读**：① **Step 1 看平台**：公有云托管集群优先用云厂商 VPC 原生方案（GKE Alias IP / ACK Terway / EKS VPC CNI）；② **Step 2 看合规**：自建集群若无需 `NetworkPolicy` 才考虑 Flannel（仅实验教学）；③ **Step 3 看拓扑与规模**：跨网段选 Calico IPIP `CrossSubnet`（放行 IP 协议号 `4`），IDC 可配交换机选 Calico BGP（`TCP 179`），内核 ≥ 5.10 的超大规模集群优选 Cilium eBPF。

---

## 六、实战验证：`NetworkPolicy` 到底怎么拦住东西向非法访问？

光知道 Calico 支持 `NetworkPolicy` 还不够，我们来在脑海和集群里串联第 06 册的真实零信任规则——**只允许带有 `app=kubeforge-go` 标签的 Pod 访问 Redis 的 `6379` 端口，其他任何陌生 Pod（哪怕在同一命名空间）一律丢包拦截！**

```yaml
# 参考示例（完整清单见 deploy/helm/kube-forge/templates/redis.yaml）
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-go-to-redis
  namespace: kubeforge
spec:
  podSelector:
    matchLabels:
      app: kubeforge-redis        # ① 这条门禁只保护贴了 app=kubeforge-redis 标签的 Pod
  policyTypes:
    - Ingress                     # ② 仅管控“进门”入向流量（不写 Egress 则默认出向全放行）
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: kubeforge-go   # ③ 白名单：只认带着“后端 Go 员工工牌”的 Pod
      ports:
        - protocol: TCP
          port: 6379              # ④ 且只放行 Redis 的 6379 端口，SSH/其他端口统统拒绝！
```

```bash
# [管理机 k8s-mgr 终端] 快速验证 NetworkPolicy 拦截效果（测完自动删临时 Pod）
# ① 用一个“没工牌”的临时 busybox 去连 Redis 6379：在 GKE Calico / Kind Calico 下必超时失败！
kubectl run netpol-probe --rm -it --restart=Never -n kubeforge \
  --image=busybox:1.36 -- nc -zv -w 3 kubeforge-redis 6379
# 预期结果：nc: kubeforge-redis (10.30.x.x:6379): Operation timed out

# ② 若你在 Flannel 集群里跑同一条命令：哪怕 apply 了 NetworkPolicy，依然会显示 open（完全不拦截！）
```

> **核心避坑记忆**：一旦某个 Pod 被任何一条 `NetworkPolicy` 的 `podSelector` 选中，它立刻进入 **“默认拒绝未列入白名单的一切该方向流量”** 模式！**千万别忘同时给 CoreDNS（UDP/TCP `53`）放行 Egress**，否则当你加上 `Egress` 策略后，Pod 连域名解析都会彻底失灵！

![NetworkPolicy 默认全通到白名单锁死 Ingress 与 Egress 放行流程](../docs/images/13o_netpol_ingress_egress_flow.png)

**看图导览与操作要点**：
- 对比第一行与第二行：未配策略时任意陌生 Pod 都能直连 `kubeforge-redis:6379`；启用 `allow-go-to-redis` 后，仅带 `app=kubeforge-go` 的流量放行，`netpol-probe` 被丢包超时。
- 看清红框 ② 的边界：只写 `policyTypes: [Ingress]` 时，出向流量与 DNS 解析仍默认全通，不会误伤业务。
- 警惕第三行红框 ④：一旦再加 `Egress` 策略就进入默认全拒模式，**必须先放行 `kube-system` 的 `UDP/TCP 53` 端口**，再按需放行目标业务端口。

---

## 七、GUI ↔ CLI 常用对照表（看界面也能敲命令行）

| 运维动作 | GUI 图形入口（GCP 控制台 / Kuboard v3） | 等价命令行（`[管理机 k8s-mgr 终端]`） |
| --- | --- | --- |
| 查看节点 PodCIDR 与网络模式 | GCP 控制台 → Kubernetes Engine → 集群详情 → **网络**（VPC 原生流量路由 / Alias IP 范围） | `kubectl get nodes -o custom-columns="NAME:.metadata.name,PODCIDR:.spec.podCIDR,IP:.status.addresses[0].address"` |
| 检查是否开启 `NetworkPolicy` | GCP 控制台 → GKE 集群 → **安全/网络** → “网络策略”已启用 | `gcloud container clusters describe k8s-learn-gke --zone=us-central1-a --format="value(networkPolicy)"` |
| 查看全集群 CNI / 网络 Pod | Kuboard v3 → 命名空间 `kube-system` → DaemonSet（`calico-node` / `netd` / `kube-proxy`） | `bash ~/k8s-learn-gcp/labs/01-cni/install-flannel-vs-calico.sh inspect` |
| 查看与编辑 `NetworkPolicy` | Kuboard v3 → `kubeforge` 命名空间 → **网络策略** | `kubectl get netpol -A -o wide` / `kubectl describe netpol -n kubeforge` |
| 查看跨机 VXLAN / IPIP 网卡 | （GUI 不可见，需 SSH / `docker exec` 下钻宿主机内核） | `ip -d link show flannel.1`（或 `tunl0`） |
| 查看节点跨 Pod 网段路由表 | （GUI 不可见，需下钻宿主机内核） | `ip route show` / `bridge fdb show dev flannel.1` |

---

## 八、踩坑急救包（5 大高频网络故障速查）

| 编号 | 报错 / 诡异现象 | 真正根因 | 一步到位的急救动作 |
| :---: | --- | --- | --- |
| **1** | 新建集群所有节点长期 `NotReady`，`CoreDNS` 永远 `Pending` | 没装 CNI，或 CNI 镜像拉取失败导致 `/etc/cni/net.d/` 为空 | 查 `kubectl describe node \| grep -A3 Ready` 和 `kubectl -n kube-system get pods`；重装对应 CNI 并确保 PodCIDR 对齐 |
| **2** | 同节点 Pod 互通正常，**跨节点 Pod 完全 ping 不通** | 云防火墙 / 安全组忘了放行隧道端口（**Flannel VXLAN UDP `8472`** 或 **Calico IPIP 协议号 `4` / BGP TCP `179`**） | 核对防火墙放行规则；用 `bridge fdb show dev flannel.1` 或 `tcpdump -ni eth0 udp port 8472` 抓包确认哪一侧丢包 |
| **3** | `ping` 小包正常、**HTTPS 握手卡死或大文件 `curl` 超时** | **MTU 黑洞！**（如 GCP VPC `1460` 上再套 VXLAN 未把 `flannel.1` 降到 `1410`；或物理网卡丢弃分片且屏蔽了 ICMP） | 用 `ip link show` 对比宿主机与 `flannel.1`/`tunl0` 的 MTU；确保 `Pod MTU <= 节点 MTU - 封装头开销`（VXLAN `-50`，IPIP `-20`） |
| **4** | `apply` 了 `NetworkPolicy` 但**陌生 Pod 依然能连数据库** | 底层 CNI 是 Flannel，或 GKE 建集群时漏加 `--enable-network-policy` | 跑 `inspect` 看有没有 `calico-node` / `cilium`；改用 Calico 或重建 GKE 开启 `--enable-network-policy` |
| **5** | 业务 Pod 报 `Temporary failure in name resolution`（DNS 解析全挂） | 配了 `Egress` 方向的 `NetworkPolicy`，却忘了放行到 `kube-dns` 的 **UDP/TCP `53`** 端口！ | 在 Egress 白名单补上 `to: namespaceSelector: kube-system` + `ports: 53/UDP, 53/TCP` |

### 8.2 网络排障三板斧：从 Pod 到宿主机内核的 60 秒定位流程

当你遇到“两个服务连不通”时，按下面自顶向下的顺序逐层敲命令，**绝不瞎猜**：

```text
[第 1 层: 域名解析]  kubectl exec <src> -- nslookup <target-svc>
   ├─ 失败 → 查 kube-system coredns / Egress NetworkPolicy 是否放行 53 端口
   ▼ 成功 (拿到 ClusterIP 10.30.x.x)
[第 2 层: 直连 Pod IP]  kubectl exec <src> -- nc -zv -w 3 <dst-pod-ip> <port>
   ├─ Pod IP 通、Service IP 不通 → 查 kube-proxy / Endpoints / selector 标签是否拼错！
   ├─ 同节点 Pod IP 通、跨节点不通 → 查 Flannel UDP 8472 / Calico IP 协议 4 / MTU 黑洞！
   ▼ 全部不通
[第 3 层: 策略与宿主机]  kubectl get netpol -A  +  ip route show  +  bridge fdb show dev flannel.1
   └─ 核对是否被默认拒绝 NetworkPolicy 拦截，或节点 PodCIDR / 隧道接口 MTU 不一致
```

**执行环境**：`[管理机 k8s-mgr 终端（含 docker exec 进入 Kind 节点容器与 gcloud 查 GKE 集群）]`

```bash
# 1. 查看 Service 后端 Endpoints 是否为空（空 = selector 标签没对上，或 Pod readinessProbe 没过！）
kubectl get endpoints -n kubeforge

# 2. [Kind 节点容器内] 在 Kind worker 内查 Flannel 静态 FDB 映射与 veth 对
docker exec cni-lab-worker bridge fdb show dev flannel.1
docker exec cni-lab-worker ip -br addr

# 3. [GKE 集群控制面查询] 核验 GKE 集群 IP 别名范围（Secondary Ranges）
gcloud container clusters describe k8s-learn-gke \
  --zone=us-central1-a --project=k8s-learn-shy \
  --format="value(ipAllocationPolicy.clusterSecondaryRangeName,ipAllocationPolicy.servicesSecondaryRangeName)"
```

![跨节点 Pod 不通 4 步排查 SOP](../docs/images/13p_cni_ping_drop_triage_step.png)

**看图导览与操作要点**：
- 先走第 1 步直连 `Pod IP` 并核验 `Endpoints`：若 Pod IP 通但域名/ClusterIP 不通，问题在 CoreDNS 或 `kube-proxy` 标签匹配，别去折腾 CNI。
- 第 2-3 步再查 `ip route` / `bridge fdb` 与云防火墙隧道口（`UDP 8472`、`IP proto 4`、`TCP 179`）及 `NetworkPolicy`，抓包看源出目入一锤定音。
- 若小包正常但大文件或 HTTPS 握手卡死，直奔第 4 步用 `ping -M do -s <MTU-28>` 锁定 MTU 黑洞，60 秒内完成闭环定位。

---

## 九、实验清理与上下文复位（严禁污染 GKE！）

**执行环境**：`[管理机 k8s-mgr 终端]`

```bash
# 1. 删除本册的 Kind 实验集群（释放全部本地 Docker 容器与网桥，GKE 完全不受影响）
kind delete cluster --name cni-lab

# 2. 强制核验并切回 GKE 集群上下文，防止下一册 Rook-Ceph 错装到别处！
kubectl config use-context gke_k8s-learn-shy_us-central1-a_k8s-learn-gke
kubectl config current-context

# 3. 如果你跑了临时的 netpol-probe，顺手确认已自动清理
kubectl -n kubeforge get pods
```

---

## 本章高频面试真题与深挖追问

### Q1. Flannel 和 Calico 最核心的区别是什么？你在项目里怎么选型？
> **满分答法**：「Flannel 定位极简连通性，默认用 `VXLAN`（`flannel.1`，`UDP 8472`，封装 `50B`，`MTU 1450`）实现跨节点扁平互通，也可切 `Host-GW` 走纯路由，但最大短板是**原生不支持 `NetworkPolicy`**。Calico 既支持 **IPIP**（`tunl0`，`20B` 开销）与 **BGP** 纯三层路由，又自带成熟的 **`NetworkPolicy` 引擎**（配合 `calico-typha` 缓存减压）。自建 `kubeadm` 生产集群首选 **Calico**；GCP GKE 直接开启 **VPC-Native Alias IP** + `--enable-network-policy`（或 Dataplane V2）。」
>
> **面试官连环追问**：如果你们自建集群有 800 台节点，Calico 默认 BGP Full-Mesh 会发生什么？怎么优化？
> - **追问要点**：Full-Mesh 下任意两节点间都建立 BGP TCP 连接，连接数是 `N*(N-1)/2`（800 节点约 32 万条连接），控制面 CPU 与内存直接爆炸。解法是关闭 `nodeToNodeMeshEnabled`，部署 2–3 台高可用 **BGP Route Reflector（RR）** 或直接和机柜 ToR 交换机做 BGP Peering，把复杂度降到 `O(N)`。

### Q2. 为什么跨节点 `curl` 小响应没问题，一旦传输大文件或 TLS 握手就卡死？
> **满分答法**：「典型原因是 **MTU 配置不匹配引发的黑洞丢包**。标准以太网 MTU 为 `1500`，Flannel VXLAN 多出 `IP(20)+UDP(8)+VXLAN(8)+内层Eth(14)=50` 字节，所以 `flannel.1` 必须是 `1450`；Calico IPIP 多出 `20` 字节，所以 `tunl0` 必须是 `1480`。如果在 GCP 这类本身 MTU 为 `1460` 的云网络上又叠加隧道未减够，或中间防火墙拦了 ICMP `Fragmentation Needed`，大包会静默丢弃。排查用 `ping -M do -s <size>` 二分测最大载荷（最大可通载荷 = 接口 MTU - 28）。」
>
> **面试官连环追问**：为什么小包 `ping` 和短 `curl` 完全正常，HTTPS 握手却偏偏卡死？
> - **追问要点**：TCP 三次握手和 ICMP 默认包只有几十字节，远小于任何 MTU；而 HTTPS TLS 握手阶段服务端下发的 `ServerHello + 证书链` 往往超过 `1400–1500` 字节且带 `DF (Don't Fragment)` 标志，刚好撞上 MTU 黑洞被丢弃重传直至超时。

### Q3. 为什么很多教程说 GKE 节点装了 Calico，但我在节点上没看到 `tunl0` 隧道和 BGP 路由？
> **满分答法**：「因为我们开启了 `--enable-ip-alias`（**VPC-Native**）！此时 Pod 网段（如实测的 `10.20.0.0/24`、`10.20.1.0/24`）由 GCP VPC 控制面直接作为节点副网段路由分发，根本不需要 Calico 再用 IPIP 或 BGP 打通跨节点转发。GKE 里的 `calico-node` 和 `calico-typha` 只负责 **NetworkPolicy 策略控制面**（翻译成 `iptables/ipset`），数据面走原生 VPC 零封装损耗。」
>
> **面试官连环追问**：那为什么 `kube-system` 里还要起一个 `ip-masq-agent` 和 `konnectivity-agent`？
> - **追问要点**：`ip-masq-agent` 决定出向 SNAT 边界（访问内网 `10.10/10.20/10.30` 保留真实 Pod IP，访问公网才伪装成节点 IP）；`konnectivity-agent` 是托管 Master 与 Worker 之间的**反向代理隧道**，否则 `kubectl logs` / `exec` 无法从谷歌控制面反向连入内网 Pod。

### Q4. `kube-proxy` 和 CNI 分别负责什么？Service 流量到底经历了什么？
> **满分答法**：「**CNI** 解决 **Pod ↔ Pod / 节点** 的 IP 分配、跨机连通与 `NetworkPolicy` 隔离（真实 `Pod IP`，如 `10.20.x.x`）；**`kube-proxy`** 解决 **Service `ClusterIP`（如 `10.30.x.x`）到后端健康 `EndpointSlice` 的四层负载均衡**（`iptables`/`IPVS`）。没 CNI 连 `Pod IP` 都 ping 不通；没 `kube-proxy` 是 `Pod IP` 通、但 `Service` 域名和虚 IP 不通！」
>
> **面试官连环追问**：5000 个 Service 时 `iptables` 模式有什么瓶颈？怎么彻底优化？
> - **追问要点**：`iptables` 是链式线性匹配 `O(n)`，几万条规则会让每包延迟与增量更新耗时（全量 `iptables-restore` 锁表）飙升。第一步可切 `IPVS`（哈希表 `O(1)`，仅需维护少量 ipset）；终极方案是上 **Cilium / GKE Dataplane V2（eBPF）**，直接绕过 `kube-proxy` 与冗长 Netfilter 链。

### Q5. 为什么云安全组放行了 `UDP 4789` 还是跨节点 ping 不通？Calico IPIP 放行什么协议？
> **满分答法**：「Flannel 出于历史原因默认使用 **`UDP 8472`**（而非 IANA 标准的 `4789`），只放 `4789` 会导致 `flannel.1` 只发不收；而 Calico **IPIP 没有 TCP/UDP 端口**，使用的是 **IP 协议号 `4`**（许多云厂商安全组默认只放 TCP/UDP/ICMP，必须单独加一条协议 `ipip`/4 的放行规则！）；Calico **BGP** 仅需在控制面放行 **`TCP 179`**。」
>
> **面试官连环追问**：如果在 `flannel.1` 上抓不到回包，你 60 秒内怎么定位是本端没发出去还是对端防火墙丢了？
> - **追问要点**：先在源节点查 `bridge fdb show dev flannel.1` 确认存在对端 MAC↔宿主机 IP 映射；再在源/目节点宿主机 `eth0` 同时 `tcpdump -ni eth0 udp port 8472`——源端有出包而目端无入包，100% 是中间云防火墙/安全组拦截了 `UDP 8472`。

### Q6. 配了 `NetworkPolicy` 之后为什么业务 Pod 连域名解析（DNS）都彻底挂了？
> **满分答法**：「一旦某个 Pod 被 `NetworkPolicy` 的 `podSelector` 选中并声明了 `policyTypes: [Egress]`，它立刻进入 **默认拒绝未列入白名单的一切出向流量** 模式。很多人只放行了数据库端口却忘了放行到 `kube-system` CoreDNS 的 **UDP/TCP `53` 端口**，结果导致 `Temporary failure in name resolution`。」
>
> **面试官连环追问**：如果我只写了 `Ingress` 规则没写 `policyTypes: [Egress]`，出向流量会被拦吗？怎么在发布前自测不会误断网？
> - **追问要点**：不会，`policyTypes` 只影响显式列出的方向（未写 `Egress` 则出向默认全放行）。生产落地建议先用 Cilium Hubble 观察真实依赖矩阵，或在 `allow-egress-dns` 全局白名单就位后逐个命名空间灰度下发 `NetworkPolicy`，再用临时 `busybox nc -zv` 做正反向双验证。

---

## 下课省钱操作：0 节点休眠 vs 跨周销毁

| 场景 | 执行命令 | 费用与进度影响 |
| --- | --- | --- |
| **本册仅用 `minimal`（`k8s-mgr` + `kind`）** | `kind delete cluster --name cni-lab` → `gcloud compute instances stop k8s-mgr --zone=us-central1-a` | GKE 本就未开；停掉管理机后算力 **`$0/h`**，磁盘数据全保留。 |
| **今天开了 GKE `standard`，明天继续学第 14 册** | `bash scripts/pause_lab.sh --detach-lb` | 节点池缩 **0** + 停 `k8s-mgr`；保留 etcd 状态与工具，次日 `bash scripts/resume_lab.sh --chapter 14` **约 2 分钟恢复**！ |
| **跨周（≥3 天）暂停学习** | `bash scripts/down_gke.sh` + `python scripts/cleanup_gcp_api.py` | 彻底删除 GKE 与残留云资源，避免微额 IP / 磁盘积少成多（记得先删 `rook-osd-*`）。 |

---

## 本册自检清单

- [ ] 能用快递驿站/直通车/市政门牌类比讲清 VXLAN、Host-GW、IPIP、BGP 与 VPC-Native
- [ ] 能背出 Flannel VXLAN **`UDP 8472` / `50B` / `MTU 1450`** 与 Calico IPIP **`协议 4` / `20B` / `MTU 1480`**
- [ ] 在 `cni-lab` 里亲眼见过 `disableDefaultCNI: true` 导致 `NotReady`，并解读了 `flannel.1` 与 4 行路由表
- [ ] 知道为什么 GKE `kube-system` 同时存在 `calico-node`、`calico-typha`、`ip-masq-agent`、`netd` 与 `konnectivity-agent`
- [ ] 已清理 `kind delete cluster --name cni-lab` 并切回 GKE 上下文

---

> **导航**：← 上一册：[第 12 册：Kuboard v3 可视化面板部署、GKE 接入与图形化运维实战](./12-Kuboard可视化面板部署_GKE接入与图形化运维实战.md) | [返回总目录](../GCP云原生K8s完整实战图文教程.md) | 下一册：[第 14 册：云原生分布式存储 Rook 架构深度解析与对接 Ceph 全栈持久化实战](./14-云原生分布式存储_Rook架构深度解析与对接Ceph全栈持久化实战.md) →
