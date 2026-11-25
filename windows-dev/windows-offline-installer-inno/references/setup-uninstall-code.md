# Inno Setup [Code] 卸载数据保护片段

三段确认 + 静默卸载兜底 + 运行时残留清理。按需改 `{app}`、数据目录、目录名。

## 全局变量与数据目录解析

```pascal
[Code]
var
  gDeleteDB: Boolean;
  gDeleteAssets: Boolean;  // skill/md/videos 等沉淀成果
  gDataDir: String;

// 数据目录从安装时 .env 的 APP_DATA 解析，不要写死 %%APPDATA%%
function ResolveDataDir(): String;
var
  envFile: String; raw: AnsiString; s, val: String; p: Integer;
begin
  Result := ExpandConstant('{userappdata}\<app>');
  envFile := ExpandConstant('{app}\runtime\python\Lib\.env');
  if FileExists(envFile) and LoadStringFromFile(envFile, raw) then
  begin
    s := String(raw);
    p := Pos('APP_DATA=', s);
    if p > 0 then
    begin
      val := Copy(s, p + Length('APP_DATA='), Length(s));
      StringChange(val, #13, ''); StringChange(val, #10, '');
      if Trim(val) <> '' then Result := Trim(val);
    end;
  end;
end;
```

坑：`LoadStringFromFile` 的 var 参数是 **AnsiString**，声明成 `String` 会 `Type mismatch`；
`Trim()` 在 Inno Pascal Script 不保证内置，用 `StringChange(x,#13,'')` / `StringChange(x,#10,'')` 去掉 `\r\n`。

## 目录是否有内容（判断「是否用过知识库/沉淀」）

```pascal
function HasFilesIn(const Dir: String): Boolean;
var FindRec: TFindRec; Found: Boolean;
begin
  Found := False;
  if DirExists(Dir) and FindFirst(AddBackslash(Dir) + '*', FindRec) then
  begin
    repeat
      if (FindRec.Name <> '.') and (FindRec.Name <> '..') then Found := True;
    until (Found) or (not FindNext(FindRec));
    FindClose(FindRec);
  end;
  Result := Found;
end;
```

## 停服务（杀端口 + pg_ctl stop，不解析 pg.port 拼 findstr）

```pascal
procedure StopRunningService();
var rc: Integer; pgctl, pgdata: String;
begin
  Exec(ExpandConstant('{cmd}'), '/C for /f "tokens=5" %p in (''netstat -ano ^| findstr ":8600" ^| findstr "LISTENING"'') do taskkill /PID %p /F >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, rc);
  pgctl := ExpandConstant('{app}\runtime\pg\bin\pg_ctl.exe');
  pgdata := gDataDir + '\pg';
  if FileExists(pgctl) and DirExists(pgdata) then
    Exec('"' + pgctl + '"', '-D "' + pgdata + '" stop -m fast', '', SW_HIDE, ewWaitUntilTerminated, rc);
end;

function ServiceRunning(): Boolean;
var rc: Integer;
begin
  Exec(ExpandConstant('{cmd}'), '/C netstat -ano | findstr ":8600" | findstr "LISTENING" >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, rc);
  Result := (rc = 0);
end;
```

坑：`findstr ":8600 .*LISTENING"` 的空格是多搜索词「或」语义，会匹配任意 LISTENING 行；
必须两步串联 `findstr ":8600" | findstr "LISTENING"`。

## 卸载前：三段确认（静默一律保留）

```pascal
function InitializeUninstall(): Boolean;
begin
  Result := True;
  gDeleteDB := False; gDeleteAssets := False;
  gDataDir := ResolveDataDir();
  if UninstallSilent() then
  begin
    if ServiceRunning() then begin StopRunningService(); Sleep(2000); end;
    exit;  // 静默：停服务 + 全部保留，不卡弹窗
  end;
  if ServiceRunning() then
    if MsgBox('服务正在运行，是否停止后继续卸载？', mbConfirmation, MB_YESNO) = IDYES then
    begin StopRunningService(); Sleep(2000); end
    else Result := False;
  if Result and DirExists(gDataDir + '\pg') then
    if MsgBox('是否同时删除知识库数据库及其数据？' #13#10 '否 = 保留', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      gDeleteDB := True;
  if Result and HasFilesIn(gDataDir + '\videos') then
    if MsgBox('检测到沉淀的 skill 包与 md 文档，默认保留。是否彻底删除？', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      gDeleteAssets := True;
  if Result and (not gDeleteDB) and (not gDeleteAssets) and DirExists(gDataDir) then
    MsgBox('数据保留在：' #13#10 + gDataDir, mbInformation, MB_OK);
end;
```

`MB_DEFBUTTON2` 让「否 / 保留」成为默认按钮——误删用户沉淀成果的代价远高于多占磁盘。

## 卸载后：按选择删 + 清运行时残留

```pascal
procedure RemovePycacheDirs(const Dir: String);  // 递归删 __pycache__（略，见下）
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var app: String;
begin
  if CurUninstallStep <> usPostUninstall then exit;
  if gDeleteDB then begin
    DelTree(gDataDir + '\pg', True, True, True);
    DeleteFile(gDataDir + '\pg.port'); DeleteFile(gDataDir + '\pg.createdb'); DeleteFile(gDataDir + '\pg.log');
  end;
  if gDeleteAssets then DelTree(gDataDir + '\videos', True, True, True);
  if DirExists(gDataDir) and (not HasFilesIn(gDataDir)) then RemoveDir(gDataDir);
  app := ExpandConstant('{app}');
  RemovePycacheDirs(app);        // 运行时生成，不在安装清单，Inno 不追踪
  RemoveEmptySubDirs(app);       // 自底向上删空目录，否则留下空 runtime 树
  if DirExists(app) and (not HasFilesIn(app)) then RemoveDir(app);
end;
```

`RemovePycacheDirs` / `RemoveEmptySubDirs` 用 `FindFirst/FindNext` 递归，
子目录判断必须写 `((FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0)` 加括号，
否则 Pascal 运算符优先级会算错。

安装侧还要在 `[UninstallDelete]` 里登记安装器自己写入、不在 `[Files]` 清单的文件，
如 `Type: files; Name: "{app}\runtime\python\Lib\.env"`。
