# 课程总项目：NetPath 网络实验台

## 一句话目标

你要做一个小型网络实验台：既能诊断真实网站的一次访问路径，也能在 Ubuntu VM 里搭一个可控的“小互联网”，然后用抓包和实验报告解释每一层发生了什么。

项目名：`NetPath Lab`

最终你应该能演示两件事：

1. 对一个真实域名运行诊断，输出 DNS、TCP、TLS/HTTP、路由、抓包证据。
2. 在 VM 里搭一个多主机/路由器/交换机拓扑，制造延迟、丢包、端口错误、路由错误，并解释故障在哪一层。

这个项目的用意不是一开始就写完整 TCP/IP 协议栈。那是 Stanford CS144 后半段的强度。你现在更适合先做“可观察、可运行、可解释”的网络系统，再逐步把关键部件替换成自己写的代码。

## 为什么这像 Stanford/MIT 的学法

公开课程资料里，很多高质量网络课程确实不是只靠连续讲概念：

- Stanford CS144 有连续 lab/checkpoint，从 networking warmup、byte stream、TCP receiver/sender，到 network interface、IP router，最后做一个 Internet。
- MIT 6.829 的问题集会让学生在 Mininet 中建立拓扑、跑 iperf/ping、收集 TCP 拥塞窗口、RTT、队列大小等数据，再解释 bufferbloat 等现象。
- Kurose/Ross 的 Wireshark labs 强调在真实网络中运行应用、观察协议消息，让自己的电脑成为 live lab 的一部分。

我们要模仿的是它们的学习结构：

```text
目标任务 -> 卡住 -> 学概念 -> 做实验 -> 抓证据 -> 解释 -> 改坏 -> 修复 -> 复盘
```

## 最终交付物

完成项目时，`20_课程项目/01_NetPath访问诊断器/` 里应该有：

- 一个命令行工具：`NetPath诊断器.py`
- 一个真实网站诊断报告：`实验报告/真实网站访问.md`
- 一个 VM/Mininet 拓扑实验报告：`实验报告/小型互联网.md`
- 至少 3 个 `.pcap` 抓包文件
- 至少 5 个故障案例：DNS 错误、端口错误、HTTP 错误、路由错误、丢包/延迟
- 一页知识地图：`实验报告/知识地图.md`

## 项目路线

### Stage 0: 先跑起来

目标：

- 确认 Mac、VM、Wireshark、tshark、Docker、Mininet 都可用。
- 跑通已有 `Lab 01` 和 `Lab 02`。

命令：

```bash
cd /Users/liucg/Downloads/计算机网络/02_实践项目/网络实验台
./90_工具脚本/检查环境.sh
ssh vm 'cd ~/network-lab && ./90_工具脚本/检查环境.sh && ./90_工具脚本/运行第01实验.sh'
```

你会被迫理解：

- 什么是本机、VM、容器、namespace。
- 什么是接口、IP 地址、端口。
- 为什么抓包需要权限。

完成标准：

- 能说清楚 `127.0.0.1`、`192.168.64.2`、`docker0` 分别是什么。

### Stage 1: 真实网站访问诊断器

目标：

写一个低门槛 Python 工具：

```bash
python3 NetPath诊断器.py 诊断 https://example.com/
```

它输出：

- 域名解析结果；
- TCP 连接是否成功；
- 本机源 IP 和临时端口；
- HTTP 状态码和响应头；
- `curl -v` 对照输出；
- 建议的 `tcpdump/tshark` 抓包命令。

你会被迫理解：

- DNS 在 HTTP 之前发生；
- TCP 连接和 HTTP 请求不是同一件事；
- URL、域名、IP、端口、路径的区别；
- 为什么 HTTPS 抓不到明文 HTTP 内容。

完成标准：

- 能用自己的话解释一次 `GET /` 到底经过了哪些层。

### Stage 2: TCP/UDP 对照实验

目标：

基于已有 `10_分层实验/01_TCP_UDP回显`，扩展成：

- TCP echo server/client；
- UDP echo server/client；
- 故意连错端口；
- 服务端不启动时观察客户端行为；
- 用 `tshark` 保存 `.pcap`。

你会被迫理解：

- TCP 的连接、可靠字节流、三次握手；
- UDP 的数据报、无连接、不保证可靠；
- 临时端口；
- 应用层消息和传输层报文不是同一层。

完成标准：

- 能根据抓包区分 TCP 和 UDP。
- 能解释“UDP 无连接”不等于“没有 IP 和端口”。

### Stage 3: 小型家庭网络拓扑

目标：

用 Linux namespace 或 Mininet 搭：

```text
h1(client) --- s1/router --- h2(server)
```

然后加入：

- 慢链路；
- 丢包；
- 延迟；
- 路由错误；
- 防火墙阻断。

你会被迫理解：

- 路由表；
- 默认网关；
- ARP/邻居表；
- ICMP/ping；
- TCP 为什么在丢包时变慢。

完成标准：

- 能把“ping 不通”和“HTTP 不通”区分开。
- 能解释故障可能发生在链路层、网络层、传输层还是应用层。

### Stage 4: Bufferbloat 小实验

目标：

模仿 MIT 6.829 的方向，用 Mininet 观察：

- 一个长 TCP 流；
- 同时跑 ping；
- 队列变大后 RTT 变高；
- 改小队列或启用队列管理后延迟变化。

你会被迫理解：

- 带宽不等于时延；
- 吞吐量和 RTT 可以同时变化；
- TCP 拥塞控制不是玄学，是对网络反馈的响应；
- 大缓存不一定更好。

完成标准：

- 能画出或列出“吞吐量、RTT、丢包/队列”的关系。

### Stage 5: 可靠 UDP 文件传输

目标：

自己写一个简化版可靠传输：

```bash
python3 rudp_send.py file.txt 10.0.0.2 9000
python3 rudp_recv.py 9000 out.txt
```

先做最简单版本：

- 分块；
- 序号；
- ACK；
- 超时重传；
- 校验长度或 checksum。

进阶再做：

- 滑动窗口；
- 乱序缓存；
- 模拟丢包；
- 统计重传次数。

你会被迫理解：

- TCP 为什么需要序号、ACK、重传、窗口；
- “可靠”不是魔法，是协议机制；
- 丢包、乱序、重复包怎么处理。

完成标准：

- 在 5% 丢包环境下，文件仍能正确传输。
- 能解释你写的机制对应 TCP 的哪个部分。

### Stage 6: 最终演示

你最后要录一个 5-10 分钟的演示，或者写一份报告：

1. 真实访问 `example.com` 或一个你选的网站。
2. 展示 DNS、TCP、HTTP/HTTPS 证据。
3. 在 VM/Mininet 里搭一个拓扑。
4. 故意制造一个故障。
5. 用抓包和命令定位故障。
6. 修复故障。
7. 讲清楚每一步属于哪一层。

## 每周节奏

建议 6 周，不建议压缩成 1 周硬冲。

| 周 | 主题 | 主要成果 |
| --- | --- | --- |
| 1 | DNS/HTTP/TCP/UDP 观察 | `NetPath诊断器.py 诊断` 第一版 |
| 2 | 抓包和分层解释 | TCP/UDP `.pcap` + 复盘 |
| 3 | Linux 路由和 namespace | 两主机一路由器拓扑 |
| 4 | Mininet 和链路质量 | 延迟/丢包/带宽实验 |
| 5 | 可靠 UDP | 可传小文件 |
| 6 | 总演示和报告 | `real_web_visit.md` + `mini_internet.md` |

## 高反馈机制

每完成一个小实验，必须交给 ChatGPT/Codex 这 4 样东西：

1. 你运行的命令；
2. 输出；
3. 抓包片段或 `.pcap` 文件说明；
4. 你的解释。

然后让 AI 做三件事：

```text
请先指出我的解释中哪一句是错的或不严谨的。
然后问我 5 个判断题，先不要给答案。
最后给我一个只改一处参数的故障实验。
```

## 不做什么

第一轮不要做：

- 直接完整实现 TCP/IP 协议栈；
- 一上来读 RFC；
- 一上来买路由器/交换机；
- 一上来陷入 C++ 大项目；
- 把 Mininet、Docker、Wireshark 同时全开但不知道自己在观察什么。

第一轮要坚持：

- 每次只观察一个现象；
- 每个现象都保存证据；
- 每个证据都用分层模型解释；
- 每周至少做一次“改坏再修好”。

## 参考源

- Stanford CS144: https://cs144.github.io/
- MIT 6.829 problem set 1: https://web.mit.edu/6.829/www/currentsemester/psets/pset1/ps1.html
- MIT OCW 6.829: https://ocw.mit.edu/courses/6-829-computer-networks-fall-2002/
- Kurose/Ross Wireshark labs: https://gaia.cs.umass.edu/kurose_ross/wireshark.php
