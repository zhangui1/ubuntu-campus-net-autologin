# campus-net

`campus-net` 是一个面向 Ubuntu 有线校园网的 SRun/深澜风格认证 CLI 工具，目标是让你在 SSH 环境下完成状态检查、自动登录、主动注销，以及通过 `systemd timer` 每 60 秒自动检测掉线并重连。

项目优先使用门户接口判断在线状态，而不是仅靠外网连通性探测；默认认证网卡为 `eno2`，每次动态获取该网卡当前 IPv4，不硬编码 DHCP 地址。

## 功能

- `campus-net status`: 通过 `/cgi-bin/rad_user_info` 检查在线状态
- `campus-net up`: 若离线则执行 challenge + 摘要登录
- `campus-net down`: 通过 `/cgi-bin/rad_user_dm` 主动注销
- `campus-net check`: 供 `systemd timer` 调用，离线则自动登录
- YAML 配置文件
- 文件 + 终端双日志
- Ubuntu 用户级 `systemd service` + `timer`
- 内置 JS helper，按门户当前前端算法生成登录摘要

## 目录结构

```text
.
├── AGENTS.md
├── README.md
├── pyproject.toml
├── campus_net/
│   ├── __init__.py
│   ├── cli.py
│   ├── client.py
│   ├── config.py
│   ├── crypto.py
│   ├── exceptions.py
│   ├── logging_utils.py
│   ├── netinfo.py
│   └── parsers.py
├── config/
│   ├── config.example.yaml
│   └── config.yaml
├── scripts/
│   ├── enable_systemd.sh
│   └── install.sh
├── systemd/
│   ├── campus-net.service
│   └── campus-net.timer
└── tests/
    ├── test_config.py
    ├── test_crypto.py
    └── test_parsers.py
```

## 安装

### 方式一：仓库内创建虚拟环境并安装

```bash
cd /path/to/repo
bash scripts/install.sh
```

该脚本会：

- 创建 `.venv`
- 安装依赖和 CLI 入口
- 创建 `logs/`
- 若本地配置不存在，则生成一份本地默认 `config/config.yaml`

安装完成后可直接执行：

```bash
.venv/bin/campus-net status
```

### 方式二：手动安装

```bash
cd /path/to/repo
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -e .
```

## 配置文件

- 真实配置文件路径：`config/config.yaml`
- 示例配置文件路径：`config/config.example.yaml`

默认本地配置文件会使用仓库本地路径，真实密码只允许存在于 `config/config.yaml`。该文件已加入 `.gitignore`，不应提交到 Git。

示例配置文件使用占位符，不包含真实凭据。

关键配置项：

- `portal_base`: 门户地址，默认 `http://10.1.1.131`
- `ac_id`: 默认 `"1"`
- `username`: 学号
- `password`: 密码
- `interface`: 认证网卡，默认 `eno2`
- `timeout`: 单次请求超时秒数
- `retries`: 请求失败重试次数
- `log_file`: 日志文件路径

## 命令使用

### 查看状态

```bash
.venv/bin/campus-net status
```

行为：

- 动态读取 `eno2` 当前 IPv4
- 请求 `/cgi-bin/rad_user_info`
- 在线时返回在线摘要
- 离线时返回非 0
- 门户不可达或网卡无 IPv4 时返回错误

### 登录

```bash
.venv/bin/campus-net up
```

行为：

1. 读取配置
2. 获取 `eno2` 当前 IPv4
3. 先调用 `/cgi-bin/rad_user_info`
4. 已在线则直接成功退出
5. 若离线则调用 `/cgi-bin/get_challenge`
6. 按 SRun 规则计算 `hmd5`、`info`、`chksum`
7. 调用 `/cgi-bin/srun_portal`
8. 再次调用 `/cgi-bin/rad_user_info` 校验

说明：

- 当前站点的 `info/chksum` 摘要通过仓库内置的 JS helper 生成，而不是只依赖纯 Python 近似实现。
- 这样做的原因是学校当前门户前端的 `xEncode/info` 位运算语义必须与浏览器端完全一致，否则会返回 `auth_info_error`。
- 项目在登录时默认优先调用 [campus_net/srun_js_helper.js](/media/super/DATA/zhengyu/projects/校园网自动重连/campus_net/srun_js_helper.js)，以获得与门户前端一致的 `hmd5`、`info`、`chksum`。
- 若本机没有 `node`，程序会退回到 Python 实现，但在当前学校站点上不保证该退回路径一定兼容。

### 注销

```bash
.venv/bin/campus-net down
```

行为：

1. 先调用 `/cgi-bin/rad_user_info`
2. 若已离线则直接返回成功
3. 若在线则调用 `/cgi-bin/rad_user_dm`
4. 使用 `unbind=1`
5. `sign = sha1(time + username + ip + unbind + time)`
6. 再次调用 `/cgi-bin/rad_user_info` 校验

### 定时检查

```bash
.venv/bin/campus-net check
```

行为：

- 在线则直接退出 0
- 离线则自动调用登录
- 登录成功退出 0
- 登录失败退出非 0，并写日志

### 打印脱敏配置

```bash
.venv/bin/campus-net print-config
```

## 退出码

- `0`: 成功 / 已在线 / 已离线
- `1`: 通用失败
- `2`: 配置错误
- `3`: 网卡/IP 错误
- `4`: 门户不可达
- `5`: challenge 获取失败
- `6`: 登录失败
- `7`: 注销失败

## systemd 自动重连

先安装项目：

```bash
bash scripts/install.sh
```

再启用用户级 timer：

```bash
bash scripts/enable_systemd.sh
```

脚本会把 `systemd/` 下的模板文件安装到：

```text
~/.config/systemd/user/
```

然后执行：

- `systemctl --user daemon-reload`
- `systemctl --user enable --now campus-net.timer`

查看状态：

```bash
systemctl --user status campus-net.timer
systemctl --user list-timers | grep campus-net
```

如果你希望在退出 SSH 或注销图形会话后，用户级 `systemd` 仍继续执行自动重连，建议开启 linger：

```bash
sudo loginctl enable-linger "$USER"
loginctl show-user "$USER" | grep Linger
```

期望输出：

```text
Linger=yes
```

## 日志

默认日志文件：

```text
logs/campus-net.log
```

查看方式：

```bash
tail -f logs/campus-net.log
journalctl --user -u campus-net.service -f
```

日志包含：

- 时间
- 网卡
- 当前 IP
- 访问的门户接口
- 在线状态判断
- 登录/注销/check 结果
- 错误信息
- 连续失败计数

## 协议实现说明

以下逻辑按前端 JS 逆向规则实现：

- `/cgi-bin/get_challenge` 获取 `challenge`
- `hmd5 = HMAC-MD5(password, token)`，登录参数中使用 `"{MD5}" + hmd5`
- `info` 原始对象包含 `username/password/ip/acid/enc_ver`
- `info` 使用 XXTEA 风格算法编码
- `info` 再使用自定义 Base64 alphabet 编码
- `chksum = sha1(token + username + token + hmd5 + token + ac_id + token + ip + token + n + token + type + token + info)`
- 注销走 `/cgi-bin/rad_user_dm`
- `sign = sha1(time + username + ip + unbind + time)`

当前实现说明：

- 登录摘要兼容逻辑不是简单照搬公开样例，而是按当前站点真实前端 JS 对齐。
- 项目内置 [campus_net/srun_js_helper.js](/media/super/DATA/zhengyu/projects/校园网自动重连/campus_net/srun_js_helper.js) 来生成 `hmd5`、`info`、`chksum`。
- 这样可以规避纯 Python 位运算语义与浏览器 JS 不完全一致时导致的 `auth_info_error`。
- 注销逻辑也已按当前站点 `MacAuth=true` 的行为验证通过。

自定义 Base64 alphabet 已按要求固定为：

```text
LVoJPiCN2R8G90yg+hmFHuacZ1OWMnrsSTXkYpUq/3dlbfKwv6xztjI7DeBE45QA
```

## 常见故障排查

### 配置文件不存在

报错通常类似：

```text
配置文件不存在: config/config.yaml
```

处理方式：

- 运行 `bash scripts/install.sh`
- 或手动创建 `config/config.yaml`

### 网卡没有 IPv4

如果 `eno2` 没有拿到 DHCP 地址，CLI 会返回网卡/IP 错误。

先检查：

```bash
ip -j addr show dev eno2
```

### 门户不可达

如果 `10.1.1.131` 无法访问，工具会返回退出码 `4`。

先检查：

```bash
ip route
curl -I http://10.1.1.131
```

### challenge 获取失败

这通常意味着：

- 门户接口变更
- 用户名/IP 参数不匹配
- 门户临时异常

建议查看日志中的 `/cgi-bin/get_challenge` 响应与错误信息。

### 账号密码错误

如果登录接口返回失败，`campus-net up` 会返回退出码 `6`。请检查 `config/config.yaml` 中的账号密码是否正确。

## 安全说明

- 真实密码仅允许存在于本地 `config/config.yaml`
- `config/config.example.yaml`、README、测试、示例代码中不得出现真实凭据
- `config/config.yaml` 已被 `.gitignore` 忽略
- 不要把本地配置提交到 Git

## 最小手动测试

```bash
.venv/bin/campus-net print-config
.venv/bin/campus-net status
.venv/bin/campus-net up
.venv/bin/campus-net down
.venv/bin/campus-net check
pytest
```

其中 `status/up/down/check` 需要在真实校园网环境里验证门户交互结果；`pytest` 只覆盖本地解析和摘要构造等最小单元测试。

## 已验证结果

以下内容已在目标 Ubuntu 主机上完成实测：

- `campus-net status` 可正常返回在线/离线状态
- `campus-net down` 可正常注销
- `campus-net up` 可正常重新登录
- `campus-net check` 在线时返回 `already-online`
- `campus-net check` 离线时可自动执行登录并返回 `reconnected`
- `systemd` 用户级 `campus-net.timer` 已成功每 60 秒执行一次检查
- 在真实掉线场景中，`timer -> service -> check -> up` 自动恢复链路已验证通过
- `loginctl enable-linger "$USER"` 已开启后，退出 SSH 后用户级 timer 仍可继续运行

一条典型的自动恢复日志会包含：

```text
status result ... online=False
endpoint=/cgi-bin/get_challenge
endpoint=/cgi-bin/srun_portal
login response ... error=ok ... suc_msg=login_ok
login success ...
result=reconnected
```

## SSH 场景常用命令

下面这些命令适合通过 SSH 远程控制校园网认证状态。

查看当前状态：

```bash
cd /media/super/DATA/zhengyu/projects/校园网自动重连
./.venv/bin/campus-net status
```

若离线则自动登录：

```bash
./.venv/bin/campus-net up
```

主动注销：

```bash
./.venv/bin/campus-net down
```

供定时器调用的自动检查：

```bash
./.venv/bin/campus-net check
```

查看脱敏配置：

```bash
./.venv/bin/campus-net print-config
```

查看自动重连 timer 状态：

```bash
systemctl --user status campus-net.timer --no-pager
```

查看自动重连 service 最近日志：

```bash
journalctl --user -u campus-net.service -n 50 --no-pager
```

实时观察自动重连日志：

```bash
journalctl --user -u campus-net.service -f
```

查看应用日志：

```bash
tail -n 100 logs/campus-net.log
```

实时查看应用日志：

```bash
tail -f logs/campus-net.log
```

手工触发一次 systemd 检查：

```bash
systemctl --user start campus-net.service
```

启用自动重连：

```bash
systemctl --user enable --now campus-net.timer
```

停止自动重连：

```bash
systemctl --user stop campus-net.timer
```

禁用自动重连：

```bash
systemctl --user disable campus-net.timer
```

查看网卡 `eno2` 是否有 IP：

```bash
ip -j addr show dev eno2
```

查看网卡链路状态：

```bash
ip -j link show dev eno2
```

查看当前路由：

```bash
ip route
```

测试门户是否可达：

```bash
curl -I http://10.1.1.131
```

常见组合命令：

快速查看是否在线：

```bash
./.venv/bin/campus-net status && echo online || echo offline
```

离线时一键拉起：

```bash
./.venv/bin/campus-net check
```

下线并等待自动恢复：

```bash
./.venv/bin/campus-net down
sleep 75
./.venv/bin/campus-net status
```
