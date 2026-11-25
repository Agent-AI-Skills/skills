---
name: exec-service-lifecycle-windows
description: "管理由 exec 启动的长驻服务（重启/终止/判定死活）时读。触发：会话标 running 但进程疑似已死、找不到服务宿主、重复启动前、kill 前确认。"
---

# exec 会话与长驻服务（Windows）：簿记滞后，OS 实测是唯一事实源

exec 会话簿记（running 标记、PID 记录）与 OS 真实状态会互相滞后：会话标 running 而 PID 已死、或进程存活但找不到宿主会话，都实测出现过。任何 kill/restart/重启判定前先做第 1 步的 OS 实测——曾差点按滞后簿记杀掉正在承载服务的实例。

## 1. OS 实测三件套（kill/restart 前必做）

```powershell
Get-Process -Id <pid>                                        # 进程是否存在
Get-NetTCPConnection -LocalPort <port> -State Listen         # 端口被谁监听（OwningProcess）
Get-CimInstance Win32_Process -Filter "ProcessId=<pid>"      # 命令行（区分哪个实例/项目）
```

实测与簿记冲突时以 OS 为准：簿记 running 而 PID 已死 → 忽略簿记；端口被占但找不到对应会话 → 有孤儿服务在跑。

## 2. 进程回收的两条实测规律

- CLI 会话里启动的 daemon 线程随 CLI 退出而死；`DETACHED_PROCESS` 子进程也可能被会话回收（实测：后台任务在 CLI 退出后死亡，任务永远停在中间阶段）。长驻服务不要依赖 exec 会话存活。
- 退出码 **143 = SIGTERM**：不是崩溃，是平台空闲回收会话时主动终止。看到 143 不要排查服务本身，直接换启动方式。
- 开发期 dev server 起法：`Start-Process -FilePath "cmd.exe" -ArgumentList "/c","npm run dev" -WorkingDirectory <项目根> -WindowStyle Hidden`；仍要用端口监听 + HTTP 200 双确认，别信会话的 running 标记。必须跨会话存活的常驻服务（pythonw 托盘、uvicorn 等）用 WMI 启动：`Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = '"<exe>" -m <module>'; CurrentDirectory = '<工作目录>' }`，再端口轮询等就绪——直接 Start-Process 与 cmd start 包装的进程都会随 exec 会话被回收。
- 被回收宿主的孤儿子进程可能继续存活并监听端口：宿主会话死了不等于服务死了，新会话可直接接管管理；要重启就杀监听 PID，不要猜会话。
- 端到端冒烟/验收必须在**同一个 exec 调用内**完成「启动 → sleep → 探测」三步：exec 会话结束时平台回收整个进程树（含 Start-Process 拉起的 pythonw、PG、uvicorn），分两次调用会在第二次时发现服务消失，误判成服务自身崩溃。判定依据：服务日志（如 pg.log/app.log）没有任何 shutdown 记录而进程消失 = 被外部回收，不是服务 bug，别急着改服务代码，先换测试方式。
- 前端 vite dev server 掉线恢复的三步串联（实测：长命令间隔间被回收 6+ 次后才稳定）：① `Get-CimInstance Win32_Process -Filter "Name='node.exe'"` 按 CommandLine 匹配 vite/端口清残留——npm 包装进程可能存活而 vite 子进程已死（会话标 running 但端口拒连），别只看包装进程；② 用 Start-Process 可靠起法重启，不要再用 background exec 重蹈覆辙；③ 就绪等待循环与验收/冒烟脚本放进同一条 exec（消除间隔回收窗口）。三步缺一：只做②会再次掉线，只做①③会撞端口。
- 跨会话拉起：把「确保服务 → 端口轮询就绪 → 录制/验收」放进同一条 exec（消除间隔回收窗口），服务不在就用 WMI 启动（见上）。`cmd start` 包装的进程同样会被回收；且 start 的第一个参数是窗口标题、必须带引号（`start "title" /MIN app.exe`），不带引号时标题串会被当成要执行的命令，进程根本不启动。

## 3. 重启服务的标准序

1. `Get-NetTCPConnection` 找监听 PID → `Stop-Process` 精确杀（不按簿记猜 PID）。
2. 再查一次确认端口释放。
3. 新实例后台启动（background exec）。
4. `curl` 健康端点 + 端口归属复核，双 200 才算重启完成。

## 4. 多次重启后的进程对账

同一服务被反复重启后，用 `Get-Process python,node` 按 StartTime 对账找出真正的监听者（对照 Get-NetTCPConnection 的 OwningProcess）；CPU 长期 0 且无监听端口的 powershell 空壳是挂起外壳，可终止；监听者保留。`process kill` 报「No active session found」而 OS 里进程仍在时，用 `Stop-Process` 收尾。
