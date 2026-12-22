# RC9 Kanta 两个继续选项

在仓库根目录运行：

```powershell
.\para_tranz\temporary_scripts\rc9_kanta_options\replay.ps1 -Output "$env:TEMP\全新目录名"
```

该流程读取当前 data、audit 和正式 Jar 指针，在新的 TEMP 目录生成候选、回执、对账及原生验证日志；不会更新指针。它核对 canonical 账和目标占用、保留首遍 2,039 项写入与其他处置，比较三端各 26 个原生场景、10,627 条规则及完整文件集合，并调用正式对账。任何守卫或指针漂移都会使流程失败，失败目录不得当作正式结果。

需要本机 JDK、Python、当前 RC9 stock 与四个 reviewed Jar。场景使用受控夹具，不能代替完整游戏交互和旧存档测试。
