# 本地自建 `kubeadm` 迁移公有云托管集群（GKE / EKS / ACK）八步实操 SOP

> 面向已有本地 VMware / VirtualBox `kubeadm` 经验的工程师，提供一套 **可直接复制执行的 8 步迁云标准作业程序（SOP）**。每一步均给出 **迁移前（`kubeadm`）vs 迁移后（云上托管集群）** 的命令与 YAML 对照，并结合 KubeForge 实测配额与账单经验给出防坑校验。

---

## 迁移前总览：核心架构差异速查

| 维度 | 本地 `kubeadm` | GCP GKE（本项目） | 阿里云 ACK | 腾讯云 TKE |
| --- | --- | --- | --- | --- |
| 控制面 | 3 台自建 Master + `etcd` + VIP | 托管 Control Plane（Zonal 免费） | 托管 ACK Pro | 托管 TKE Standard |
| 持久化存储 | `hostPath` / NFS / Longhorn | `pd.csi.storage.gke.io` (`standard-rwo`) / Filestore | `diskplugin.csi.alibabacloud.com` (ESSD) / NAS | `com.tencent.cloud.csi.cbs` (CBS) / CFS |
| 入口流量 | MetalLB + NodePort + NGINX | Gateway API (`gke-l7-global-external-managed`) + NEG | ALB Ingress / MSE Gateway | CLB / TKE Gateway（`service.kubernetes.io/tke-existed-lbid`） |
| 容器网络 | Flannel VXLAN / Calico IPIP | VPC-Native Alias IP + NetworkPolicy | Terway (ENI / Trunking) | VPC-CNI (ENI) / GlobalRouter |
| 身份凭据 | 静态 `admin.conf` + 长期 AK/SK | Workload Identity (`iam.gke.io/gcp-service-account`) | RRSA (`alibabacloud.com/role-name`) | OIDC CAM 联邦角色（`tke.cloud.tencent.com/role-arn`） |
| 镜像仓库 | Harbor / 私有 Registry | Artifact Registry (`*.pkg.dev`) | ACR 企业版 / 个人版 | TCR 企业版 / 个人版 |
| 灾备备份 | `etcdctl snapshot save` | GitOps（Argo CD）+ Velero | GitOps + Velero / 备份中心 | GitOps + Velero / CBS 快照 |
| 计费与回收 | 固定宿主机成本 | 0 节点缩容仅剩盘费；需 `--no-enable-managed-prometheus` | 节点池缩 0 仍计 ESSD 盘费；按量 ALB/NAT 单独计费 | 节点池缩 0 仍计 CBS 盘费；注意未释放 CLB |

> **跨云不可直接照搬的三类字段**（迁移前必须替换为目标云值）：
> 1. `storageClassName`：`standard-rwo`（GKE）≠ `alicloud-disk-essd`（ACK）≠ `cbs`（TKE）；
> 2. `gatewayClassName` 与健康检查策略 CRD：`gke-l7-global-external-managed` 与 `networking.gke.io/v1 HealthCheckPolicy` 为 GKE 专属，迁往 ACK/TKE 需改用各自 Gateway/ALB 注解；
> 3. ServiceAccount 联邦身份注解：`iam.gke.io/gcp-service-account`、`alibabacloud.com/role-name`、`tke.cloud.tencent.com/role-arn` 各自绑定对应云厂商 OIDC 签发方。

---

## 步骤 1：导出工作负载并用 `kubectl-neat` 清洗运行时噪音

不要直接把 `kubectl get -o yaml` 的输出提交到云上集群，其中包含 `uid`、`resourceVersion`、`clusterIP`、`managedFields`、`status` 等集群绑定字段，直接 `apply` 会报错。

**Before（本地原始导出 — 含脏字段）**
```bash
kubectl -n kubeforge get deploy,svc,cm,ingress -o yaml > raw-export.yaml
# raw-export.yaml 混有 clusterIP: 10.96.14.22、uid、resourceVersion、status 等不可移植字段
```

**After（清洗后可入 GitOps 仓库的干净清单）**
```bash
# 安装 kubectl-neat（或用 yq 删除只读字段）
kubectl krew install neat

for res in deploy svc cm hpa pdb networkpolicy; do
  kubectl -n kubeforge get "${res}" -o yaml \
    | kubectl neat \
    | yq 'del(.items[].status, .items[].spec.clusterIP, .items[].spec.clusterIPs, .items[].metadata.annotations."kubectl.kubernetes.io/last-applied-configuration")' \
    > "clean-${res}.yaml"
done

# 若使用 Helm 管理（推荐），直接导出 values 差异即可：
helm -n kubeforge get values kubeforge-go --all > kubeforge-go-values.yaml
```

> **校验**：执行 `kubectl apply --dry-run=server -f clean-deploy.yaml` 确认零字段冲突。

---

## 步骤 2：剥离节点强绑定配置（`hostPath` / `NodePort` / `nodeName` / `hostNetwork`）

公有云 Spot / AutoScaler 节点随时会重建和漂移，凡是写死节点名、宿主目录或宿主端口的 Pod 都会在扩容或节点替换时卡在 `Pending` 或端口冲突。

**Before（本地 `kubeadm` 典型反模式）**
```yaml
spec:
  nodeName: k8s-worker-01          # 反模式 1：写死节点名
  hostNetwork: true                # 反模式 2：独占宿主机网络命名空间
  containers:
    - name: api
      ports:
        - containerPort: 8080
          hostPort: 8080           # 反模式 3：阻塞同节点多副本调度
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      hostPath:                    # 反模式 4：节点漂移即丢数据
        path: /opt/kubeforge/data
        type: DirectoryOrCreate
```

**After（云上可弹性调度标准写法）**
```yaml
spec:
  affinity:
    podAntiAffinity:               # 跨节点/可用区软打散，容忍 Spot 回收
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            topologyKey: kubernetes.io/hostname
            labelSelector:
              matchLabels: { app: kubeforge-go }
  containers:
    - name: api
      ports:
        - containerPort: 8080      # 去除 hostPort/hostNetwork，改用 Service/Gateway 暴露
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:       # 改用 CSI 动态盘（无状态数据用 emptyDir）
        claimName: kubeforge-data
```

---

## 步骤 3：存储迁移（`NFS / Longhorn` → `CSI StorageClass` + 数据同步）

| 源端 (`kubeadm`) | 目标端 (GKE / EKS / ACK) | 推荐 `volumeBindingMode` |
| --- | --- | --- |
| Longhorn RWO / 本地块盘 | `standard-rwo` (`pd.csi.storage.gke.io`) / `gp3` / ESSD | `WaitForFirstConsumer`（防跨可用区挂盘失败） |
| NFS Server RWX | `standard-rwx` (Filestore) / EFS / NAS | `WaitForFirstConsumer` 或动态挂载 |
| 自建分布式块/文件 | Rook-Ceph（如本项目第 `14` 册，要求 Ubuntu 内核） | `Immediate`（需 3 节点以上保证故障域） |

**Before（静态 NFS `PersistentVolume`）**
```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata: { name: app-data }
spec:
  accessModes: [ReadWriteMany]
  storageClassName: nfs-client
  resources: { requests: { storage: 10Gi } }
```

**After（云原生 CSI PVC + 在线数据迁移）**
```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata: { name: app-data }
spec:
  accessModes: [ReadWriteOnce]
  storageClassName: standard-rwo   # EKS 改 gp3；ACK 改 alicloud-disk-essd
  resources: { requests: { storage: 10Gi } }
```

```bash
# 方案 A：使用 pv-migrate 直接通过 SSH/rsync 在源与目标 PVC 间同步
kubectl pv-migrate migrate \
  --source-kubeconfig ~/.kube/kubeadm.conf \
  --source-context kubeadm-admin \
  --source-namespace kubeforge --source app-data \
  --dest-kubeconfig ~/.kube/gke.conf \
  --dest-context gke-context \
  --dest-namespace kubeforge --dest app-data

# 方案 B：大文件/跨网场景经对象存储（GCS/S3/OSS）+ rclone 中转
rclone sync /mnt/nfs-export gcs-bucket:kubeforge-migrate-tmp --progress
rclone sync gcs-bucket:kubeforge-migrate-tmp /mnt/target-csi-pvc --progress
```

---

## 步骤 4：入口流量改造（`MetalLB` → `Gateway API + GCE NEG` + 健康检查防火墙）

社区 `kubernetes/ingress-nginx` 已于 2026-03 宣布退役，新迁云项目推荐直接采用 **Gateway API（`Gateway` + `HTTPRoute`）**，在 GKE 上默认启用容器原生负载均衡（**NEG**，直连 Pod IP 跳过 kube-proxy 额外一跳）。

**Before（`kubeadm` + MetalLB LoadBalancer IP 池）**
```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-lb
  annotations:
    metallb.universe.tf/address-pool: lan-pool
spec:
  type: LoadBalancer
  ports: [{ port: 80, targetPort: 8080 }]
```

**After（GKE Gateway API + HealthCheckPolicy，参见 `deploy/gateway/`）**
```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: kubeforge-gateway
  namespace: kubeforge
spec:
  gatewayClassName: gke-l7-global-external-managed
  listeners:
    - { name: http, protocol: HTTP, port: 80 }
---
apiVersion: networking.gke.io/v1
kind: HealthCheckPolicy
metadata:
  name: kubeforge-go-hc
  namespace: kubeforge
spec:
  targetRef: { group: "", kind: Service, name: kubeforge-go }
  default:
    config:
      type: HTTP
      httpHealthCheck: { requestPath: /readyz, port: 8080 }
```

> **必查防火墙（高频 502 根因）**：Google Cloud 健康检查与 L7 代理必须允许来自 **`130.211.0.0/22`** 和 **`35.191.0.0/16`** 的 TCP 入站流量到 Pod 端口（`8080`）：
> ```bash
> gcloud compute firewall-rules create allow-gcp-hc-to-pods \
>   --network=k8s-learn-vpc \
>   --allow=tcp:8080 \
>   --source-ranges=130.211.0.0/22,35.191.0.0/16
> ```
> 若同时开启 Ingress 与 Gateway 会生成 **两套** L7 负载均衡器（每套约 `$18/月`），迁移完成后务必设置 `ingress.enabled=false`。

---

## 步骤 5：网络模型与安全策略（`Flannel / Calico` → `VPC-Native Alias IP + NetworkPolicy`）

**Before（`kubeadm` Overlay 隧道）**
- Pod 网段由 `flannel.1` (VXLAN) 或 `tunl0` (IPIP) 封装，每次跨节点多一层 UDP/IPIP 封包开销；
- 节点若开启默认全通，缺少零信任隔离。

**After（GKE VPC-Native Alias IP + 显式 `--enable-network-policy`）**
```bash
# 建集群时绑定子网辅助网段（gke-pods / gke-services），Pod IP 直接在 VPC 内可路由
gcloud container clusters create k8s-learn-gke \
  --enable-ip-alias \
  --cluster-secondary-range-name=gke-pods \
  --services-secondary-range-name=gke-services \
  --enable-network-policy \
  --zone=us-central1-a
```
- **迁移校验**：验证 `NetworkPolicy` 是否在 `kubeforge` 生效（如限制仅 `kubeforge-go` 可访问 Redis `:6379`，同时放行 Prometheus `:9090` 抓取和 DNS `UDP/TCP 53`），避免因缺少 Egress DNS 放行规则导致服务发现中断。
- **跨云映射**：AWS EKS 使用 `VPC CNI`，阿里云 ACK 使用 `Terway`，均提供原生 ENI/Pod IP 路由。

---

## 步骤 6：凭据现代化（静态 `admin.conf` & JSON AK/SK → `OIDC + Workload Identity / IRSA / RRSA`）

**Before（高危静态密钥反模式）**
```bash
# 1. 把永久管理员 admin.conf 分发给所有成员或 CI
# 2. 在 Pod 中挂载 GCP ServiceAccount JSON 私钥文件（一旦泄露永久有效）
kubectl create secret generic gcp-key --from-file=key.json=./sa-key.json
```

**After（零静态私钥：短周期 OIDC 联邦身份）**
```bash
# GCP GKE Workload Identity（参见 deploy/rbac/03-workload-identity.yaml）
gcloud iam service-accounts add-iam-policy-binding \
  "kubeforge-app-gsa@${PROJECT}.iam.gserviceaccount.com" \
  --role="roles/iam.workloadIdentityUser" \
  --member="serviceAccount:${PROJECT}.svc.id.goog[kubeforge/kubeforge-wi-sa]"

# KSA 注解绑定（Pod 启动自动换取短期 Token，零密钥落盘）
kubectl -n kubeforge annotate serviceaccount kubeforge-wi-sa \
  "iam.gke.io/gcp-service-account=kubeforge-app-gsa@${PROJECT}.iam.gserviceaccount.com"
```
- **AWS EKS 等价方案**：启用 OIDC Provider → 建 IAM Role Trust Policy → 在 KSA 上标注 `eks.amazonaws.com/role-arn`。
- **阿里云 ACK 等价方案**：开启 RRSA → 建 RAM 角色信任集群 OIDC → 在 KSA 上标注 `alibabacloud.com/role-name`。
- **集群访问**：运维端通过 `gcloud container clusters get-credentials` + `gke-gcloud-auth-plugin` 动态签发短期 Bearer Token，不再传播静态 `admin.conf`。

---

## 步骤 7：状态备份与声明式交付（`etcdctl snapshot` → `Argo CD GitOps + Velero`）

公有云托管控制面屏蔽了 `etcd` 磁盘与 SSH，迁云后必须改变备份范式：**配置态进 Git（Argo CD），有状态卷用 Velero**。

**Before（`kubeadm` 控制面本地快照）**
```bash
ETCDCTL_API=3 etcdctl snapshot save /backup/etcd-$(date +%F).db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key
```

**After（双保险：Argo CD 声明式同步 + Velero 卷级快照）**
```bash
# 1. 所有无状态资源、RBAC、CRD、Helm values 由 Argo CD 声明式追踪（参考 argocd/application.yaml）
kubectl apply -f argocd/application.yaml
argocd app sync kubeforge-go

# 2. 有状态资源与 CSI 磁盘交由 Velero 定期备份到对象存储（GCS/S3/OSS）
velero backup create kubeforge-daily \
  --include-namespaces kubeforge,monitoring,logging \
  --snapshot-volumes=true \
  --ttl 720h
```

> 演练要求：在新集群上执行 `velero restore create --from-backup kubeforge-daily` + Argo CD 同步，实测 RTO 与数据一致性。

---

## 步骤 8：云端配额核查与 FinOps 成本护栏（上线前必签清单）

在免费试用或小配额项目迁云时，配额上限与闲置负载均衡器是两大头号事故源：

| 检查项 | 实测阈值 / 坑位 | 检查命令 | 处理策略 |
| --- | --- | --- | --- |
| **`E2_CPUS` 区域配额** | 试用账号常见上限 `E2_CPUS=8`；若 `k8s-mgr` 已占 `2 vCPU`，再开 `2 × e2-standard-4` 会报配额不足 | `gcloud compute regions describe us-central1 --format="table(quotas.metric,quotas.usage,quotas.limit)"` | `fullstack` 档改用 **`2 × n2-standard-4`**（走独立 `N2_CPUS=32` 配额） |
| **`IN_USE_ADDRESSES` 公网 IPv4** | 试用账号常见上限 **`4/4`**；同时开 `k8s-mgr` + GCE LB + NGINX LB + Istio GW 会耗尽 | `gcloud compute addresses list` / `kubectl get svc -A --field-selector spec.type=LoadBalancer` | Istio Gateway 改 `ClusterIP`；实验完立刻 `down traffic` |
| **重复 L7 LB（约 `$18/月`/个）** | 同时开启旧 `Ingress` 与新 `Gateway` 会重复计费 | `gcloud compute forwarding-rules list` | `helm` 中保持 `ingress.enabled=false`，只留单一出口 |
| **隔夜休眠 vs 彻底销毁** | 仅缩节点到 `0` 会保留 `pd-standard` PVC（约 `$0.04/GiB-月`）与 LB | `bash scripts/pause_lab.sh` / `python scripts/cleanup_gcp_api.py --project=<ID>`（默认只读） | 连续学习用 `pause_lab.sh`（有 Ceph 时先卸载）；跨周停用跑 `down_gke.sh` 并显式加 `--apply --project <ID> --yes` |
| **预算告警护栏** | 防止赠金烧穿或扣信用卡（**仅邮件提醒，不会自动停机**） | GCP Billing Budgets 设置 50% / 80% / 100% 邮件告警 | 建议设 `200 HKD` 或对应月度预算上限 |

---

## 组件生命周期与实测边界说明（T14）

| 组件 / 专题 | 支持状态 | 本项目验证类型 | 明确边界与迁移动向 |
| --- | --- | --- | --- |
| **社区 `kubernetes/ingress-nginx`** | 历史过渡/退役路线（2026-03 公告） | GKE `1.36` 历史实测（第 19 册） | 仅保留作既有存量项目迁移对照；**新项目主线统一采用 Gateway API**（第 07 册） |
| **Istio（`1.24` 历史说明）** | 注意小版本 EOL 生命周期 | GKE `1.36` `kubeforge-mesh` 选修实测 | 生产部署前须核对当前受支持 Istio 小版本，不直接照搬 EOL 补丁版本 |
| **Rook-Ceph（2 台 Spot 节点）** | 单机架教学验证配置 | GKE `1.36` `UBUNTU_CONTAINERD` 实测 | 2 台 Spot + 3×20GB 裸盘可验证 `RBD/CephFS/RGW` 功能与 `HEALTH_OK`，**不等价于生产 3 故障域高可用** |
| **Ollama CPU vs vLLM GPU** | Ollama CPU 已实测；vLLM 为参考蓝图 | 实测 `qwen2.5:0.5b` CPU；vLLM 仅离线清单 | GPU 显存、首 Token 延迟与并发吞吐须在独立 GPU 配额环境实测，不虚构指标 |

---

## 迁移完成验收脚本（一行自检）

```bash
# 1. 一键命名空间体检（节点、Pod 重启、探针、EndpointSlice、PVC、ResourceQuota）
bash scripts/ops-doctor.sh kubeforge

# 2. 确认无节点强绑定残留（应全部为空输出）
kubectl get deploy,sts,ds -n kubeforge -o yaml | grep -E "nodeName:|hostPath:|hostNetwork:|hostPort:" || echo "PASS: clean portable workloads"

# 3. 确认无高危静态 SA JSON Secret（应为空）
kubectl get secrets -n kubeforge -o name | grep -iE "gcp-key|sa-key|admin\.conf" || echo "PASS: zero static key secrets"
```
