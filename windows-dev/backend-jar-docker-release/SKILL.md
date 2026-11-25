---
name: backend-jar-docker-release
description: jar 构建部署 docker 并核验产物与版本。触发：构建 Vx.y.z 部署、部署后新代码没生效、容器还在跑旧 jar。
---

# 后端 jar 发版部署到 Docker（构建 → 部署 → 产物核验）

按顺序执行；每步给出判定命令，判定不过不进下一步。

## 1. 版本锚定

```bash
git rev-parse --short HEAD
git rev-parse --short '<tag>^{commit}'   # PS 会吃 ^，必须单引号
```

两值相等再开始构建。不等说明有未打 tag 的提交：先确认这次部署对应哪个版本（该打 tag 还是只部署 HEAD），不要带着不确定构建。

## 2. 构建 jar

```bash
mvn -o package -DskipTests -q
```

**jar 时间戳不变 ≠ 构建失败**：源码无变更时 Maven 判定输入未变、跳过重打包（maven-jar-plugin up-to-date），jar 保留旧时间戳；此时产物内容与当前源码一致。判定产物与版本对应看「最后一次代码提交的时间 vs jar 时间戳」——最后一次代码提交在 jar 时间戳之前 = 产物已含全部代码；之后只有文档提交不影响。若最后一次代码提交晚于 jar 时间戳，产物过期，重跑构建并确认时间戳更新。

## 3. 产物落位

把 target jar 拷到 compose 的 Dockerfile 引用路径（预打包镜像模式下 `docker/jar/<name>.jar` 之类），核对大小与时间戳与 target 一致。拷完再 build，避免 compose 复用旧 jar 层。

## 4. 镜像构建

```powershell
$env:APP_SERVER_DOCKERFILE='Dockerfile.jar'   # Dockerfile 由 env 选择时必设，否则 compose 用默认 Dockerfile 重新编译
docker compose build <service>
```

判定：输出 `Image ... Built` 且退出码 0。

## 5. 部署：必须 --force-recreate

```bash
docker compose up -d --force-recreate <service>
```

`compose up -d` 不带该参数时：镜像已重建但容器配置无变化 → **不重建容器，继续跑旧 jar**。现象是 `docker ps` 显示 `Up N minutes`（时间没归零）——这是「部署了但新代码没生效」最常见原因。看到 Up 时间没变就是没部署，补 --force-recreate。

## 6. 产物核验三件

```bash
docker ps --filter name=<service> --format '{{.Status}} (created: {{.CreatedAt}})'
docker images <image>:latest --format '{{.CreatedSince}}'
```

- healthy 且 CreatedAt/CreatedSince 都是刚才的时间；任一为旧时间 = 没真正部署。
- 启动后等 20~25s 再判定 healthy，Spring 类服务冷启动需要时间。
- 有沙箱/自检日志的服务，额外 grep 启动日志里的自检成功行，确认容器内能力开放（容器模式与本地直跑行为不同，别只信 healthy）。

## 7. 冒烟

healthy 只证明进程活着，不证明新代码生效。跑一条登录态 API 或版本相关端点（新能力所在接口），200 且返回预期字段才算部署完成。改动了启动期装配（新增 Bean/Controller）时，必须真启动验证：单测不覆盖 Spring 装配期缺陷。

## 8. 前端形态注记

前端为 nginx 托管 dist 时不进容器：`npm run build` 后把 dist 拷到托管目录，容器重建只覆盖后端。用户说「仅部署后端」时不要顺手重建前端。

## 9. Docker CLI 不在 PATH

Docker Desktop 用户级安装时 CLI 在 `%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`，会话内前置：`$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"`。定位法与 WSL 辨析见 docker-python-productize-windows。
