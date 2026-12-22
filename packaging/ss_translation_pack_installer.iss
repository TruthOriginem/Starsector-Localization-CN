; 以下变量由 make_exe.py 通过 /D 参数传入
; 如需手动编译，可直接在此修改对应值

; BRANCH_VARIANT_<分支名> -> TranslationPackVarient，例：(黑体版)
#ifndef TranslationPackVarient
  #define TranslationPackVarient ""
#endif
; APP_VERSION -> MyAppVersion，例：1.0.0
#ifndef MyAppVersion
  #define MyAppVersion ""
#endif
; GAME_VERSION -> GameVersion，例：0.98a-RC8
#ifndef GameVersion
  #define GameVersion ""
#endif
#ifndef ApiSha256
  #error "缺少游戏版本校验信息，请用打包脚本编译。"
#endif
; INCLUDE_DATE=true -> OutputSuffix，例： 2026.04.05（含前导空格）
#ifndef OutputSuffix
  #define OutputSuffix ""
#endif

#define GameBaseName "Starsector(远行星号)"
#define TranslationPackName " " + GameVersion + " 独立汉化包"
#define MyAppName GameBaseName + TranslationPackName + TranslationPackVarient
#define MyAppPublisher "远星汉化组"
#define MyAppURL "https://www.fossic.org/"
#define TranslationProjectFolder ".."
#define TargetInstallFolder "starsector-core"
#define RegistryDir "Software\Fractal Softworks\Starsector"

[Setup]
AppId={{D7DF7DD8-1A31-4435-8BAD-CB53E191C59F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AllowCancelDuringInstall=no
DefaultDirName={reg:HKCU\{#RegistryDir},|{reg:HKLM\{#RegistryDir},|{autopf}\Starsector}}
DirExistsWarning=no
AppendDefaultDirName=false
SetupIconFile=translation_pack.ico
WizardSizePercent=100
WizardResizable=no
DisableProgramGroupPage=yes
DisableWelcomePage=no
OutputBaseFilename={#MyAppName} v{#MyAppVersion}{#OutputSuffix} [{#MyAppPublisher}]
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
WizardSmallImageFile=Wizard_SmallImage/55x58.bmp
WizardImageFile=Wizard_Image_Pack.bmp
LicenseFile=PACK_LICENSE.txt
CreateUninstallRegKey=no
Uninstallable=no

[Languages]
Name: "chinesesimplified"; MessagesFile: ".\ChineseSimplified.isl"

[Messages]
chinesesimplified.SelectDirDesc= [name] 必须安装在 {#GameBaseName} 根目录下。
chinesesimplified.BrowseDialogLabel = 在下列列表中选择 {#GameBaseName} 安装文件夹，然后点击"确定"。

[Files]
; settings.json 不整体覆盖——玩家可能改过分辨率、音量、mod 相关等设置，直接覆盖会丢失。
; 改为安装后由 PatchSettingsJson 就地打补丁（见 [Code]），只动汉化必需的三处。
Source: "{#TranslationProjectFolder}\localization\*"; Excludes:"rules分段,data\config\settings.json"; DestDir: "{app}\{#TargetInstallFolder}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 中文设计类型颜色片段，仅补入玩家尚未配置的颜色键。
Source: "settings_patch\designTypeColors_zh.txt"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Code]
{ 只接受原版的逐行设置格式。所有修改先在内存完成，无法确定作用域时整份跳过。 }
function SameBytes(const A, B: AnsiString): Boolean;
var
  I: Integer;
begin
  Result := False;
  if Length(A) <> Length(B) then Exit;
  for I := 1 to Length(A) do
    if Ord(A[I]) <> Ord(B[I]) then Exit;
  Result := True;
end;

function MatchesFile(const Path: String; const Expected: AnsiString): Boolean;
var
  Raw: AnsiString;
begin
  Result := LoadStringFromFile(Path, Raw) and SameBytes(Raw, Expected);
end;

function ReadLines(const Raw: AnsiString; var Lines: TArrayOfString;
                   var Eol: String): Boolean;
var
  Text: String;
  I: Integer;
begin
  Result := False;
  Text := UTF8Decode(Raw);
  if (Text = '') or (Text[1] = #$FEFF) or not SameBytes(UTF8Encode(Text), Raw) then Exit;
  Eol := #10;
  if Pos(#13#10, Text) > 0 then Eol := #13#10;
  Lines := StringSplit(Text, [Eol], stAll);
  for I := 0 to GetArrayLength(Lines) - 1 do
    if (Pos(#13, Lines[I]) > 0) or (Pos(#10, Lines[I]) > 0) or
       (Pos(#0, Lines[I]) > 0) then Exit;
  Result := StringJoin(Eol, Lines) = Text;
end;

{ 跳过字符串和 # 注释；拒绝一行多个根字段，包括从内层返回根层后追加的字段。 }
function ScanLine(const Line: String; var Stack, Code: String): Boolean;
var
  I, Colons: Integer;
  Quoted, Escaped: Boolean;
  C: Char;
begin
  Result := False;
  Quoted := False;
  Escaped := False;
  Colons := 0;
  if Stack = '{' then Colons := 1;
  Code := Line;
  for I := 1 to Length(Line) do begin
    C := Line[I];
    if Quoted then begin
      if Escaped then Escaped := False
      else if C = '\' then Escaped := True
      else if C = '"' then Quoted := False;
    end else if C = '#' then begin
      Code := Copy(Line, 1, I - 1);
      Break;
    end else if C = '"' then Quoted := True
    else if (C = ':') and (Stack = '{') then begin
      if Colons = 0 then Exit;
      Dec(Colons);
    end else if (C = '{') or (C = '[') then Stack := Stack + C
    else if (C = '}') or (C = ']') then begin
      if (Stack = '') or ((C = '}') <> (Stack[Length(Stack)] = '{')) then Exit;
      Delete(Stack, Length(Stack), 1);
      if (C = '}') and (Stack = '') and (Trim(Copy(Line, 1, I)) <> '}') then Exit;
    end else if (C = '/') or (C = '''') then Exit;
  end;
  Result := not Quoted;
end;

function ReadField(const Code: String; var Key, Value: String; var P: Integer): Boolean;
var
  Start: Integer;
begin
  Result := False;
  P := 1;
  while (P <= Length(Code)) and (Code[P] <= ' ') do Inc(P);
  if (P > Length(Code)) or (Code[P] <> '"') then Exit;
  Inc(P);
  Start := P;
  while (P <= Length(Code)) and (Code[P] <> '"') do begin
    if Code[P] = '\' then Exit;
    Inc(P);
  end;
  if (P > Length(Code)) or (P = Start) then Exit;
  Key := Copy(Code, Start, P - Start);
  Inc(P);
  while (P <= Length(Code)) and (Code[P] <= ' ') do Inc(P);
  if (P > Length(Code)) or (Code[P] <> ':') then Exit;
  Inc(P);
  while (P <= Length(Code)) and (Code[P] <= ' ') do Inc(P);
  Value := Trim(Copy(Code, P, Length(Code)));
  Result := True;
end;

function ValidColor(Value: String): Boolean;
var
  Components: TArrayOfString;
  I, J, N: Integer;
  Part: String;
begin
  Result := False;
  if (Length(Value) < 3) or (Value[1] <> '[') or (Value[Length(Value)] <> ',') then Exit;
  Value := Trim(Copy(Value, 1, Length(Value) - 1));
  if Value[Length(Value)] <> ']' then Exit;
  Components := StringSplit(Copy(Value, 2, Length(Value) - 2), [','], stAll);
  N := GetArrayLength(Components);
  if N <> 4 then Exit;
  for I := 0 to N - 1 do begin
    Part := Trim(Components[I]);
    if (Length(Part) = 0) or (Length(Part) > 3) then Exit;
    for J := 1 to Length(Part) do
      if (Part[J] < '0') or (Part[J] > '9') then Exit;
    if StrToInt(Part) > 255 then Exit;
  end;
  Result := True;
end;

function EnableSwitch(var Line: String; const Value: String; P: Integer;
                      var Seen: Boolean): Boolean;
var
  Token: String;
begin
  Result := False;
  if Seen or (Length(Value) < 1) or (Value[Length(Value)] <> ',') then Exit;
  Token := Trim(Copy(Value, 1, Length(Value) - 1));
  if Token = 'false' then begin
    Delete(Line, P, 5);
    Insert('true', Line, P);
  end else if Token <> 'true' then Exit;
  Seen := True;
  Result := True;
end;

function BuildSettings(var Lines: TArrayOfString; const Fragment: TArrayOfString;
                       const Eol: String; var Expected: AnsiString): Boolean;
var
  Stack, Before, Code, Key, Value, Extra: String;
  I, P, Palette: Integer;
  RootSeen, CjkSeen, CreditsSeen, InPalette: Boolean;
  Colors, SourceKeys: TStringList;
begin
  Result := False;
  if GetArrayLength(Lines) < 100 then Exit;
  Stack := '';
  RootSeen := False;
  CjkSeen := False;
  CreditsSeen := False;
  InPalette := False;
  Palette := -1;
  Colors := TStringList.Create;
  SourceKeys := TStringList.Create;
  try
    Colors.CaseSensitive := True;
    SourceKeys.CaseSensitive := True;
    for I := 0 to GetArrayLength(Lines) - 1 do begin
      Before := Stack;
      if not ScanLine(Lines[I], Stack, Code) then Exit;
      if Trim(Code) = '' then Continue;
      if Before = '' then begin
        if RootSeen or (Trim(Code) <> '{') then Exit;
        RootSeen := True;
      end else if Before = '{' then begin
        if Trim(Code) = '}' then Continue;
        if not ReadField(Code, Key, Value, P) then Exit;
        if Key = 'cjkMode' then begin
          if not EnableSwitch(Lines[I], Value, P, CjkSeen) then Exit;
        end else if Key = 'showCNTranslationCredits' then begin
          if not EnableSwitch(Lines[I], Value, P, CreditsSeen) then Exit;
        end else if Key = 'designTypeColors' then begin
          if (Palette >= 0) or (Value <> '{') then Exit;
          Palette := I;
          InPalette := True;
        end;
      end else if InPalette then begin
        if Trim(Code) = '},' then InPalette := False
        else begin
          if not ReadField(Code, Key, Value, P) or not ValidColor(Value) then Exit;
          if Colors.IndexOf(Key) >= 0 then Exit;
          Colors.Add(Key);
        end;
      end;
    end;
    if (Stack <> '') or not CjkSeen or not CreditsSeen or InPalette or
       (Palette < 0) or (Colors.Count = 0) then Exit;
    Extra := '';
    for I := 0 to GetArrayLength(Fragment) - 1 do begin
      if not ScanLine(Fragment[I], Stack, Code) or (Stack <> '') then Exit;
      if Trim(Code) = '' then Continue;
      if not ReadField(Code, Key, Value, P) or not ValidColor(Value) then Exit;
      if SourceKeys.IndexOf(Key) >= 0 then Exit;
      SourceKeys.Add(Key);
      if Colors.IndexOf(Key) < 0 then Extra := Extra + Eol + Fragment[I];
    end;
    if SourceKeys.Count = 0 then Exit;
    Lines[Palette] := Lines[Palette] + Extra;
    Expected := UTF8Encode(StringJoin(Eol, Lines));
    Result := True;
  finally
    SourceKeys.Free;
    Colors.Free;
  end;
end;

{ 在同一卷的独占目录准备候选。由 Windows 在替换时保存当时的原件，
  不截断玩家文件，也不复用或删除玩家已有的 .bak。 }
function NewWorkDir(Path: String; Security: Integer): Boolean;
  external 'CreateDirectoryW@kernel32.dll stdcall';
function ReplaceWithBackup(Path, Stage, Backup: String; Flags: Cardinal;
                           Exclude, Reserved: Integer): Boolean;
  external 'ReplaceFileW@kernel32.dll stdcall';

procedure WarnPatchFailed(const Reason: String);
begin
  Log('[settings.json] ' + Reason);
  MsgBox('汉化文件已安装，但无法确认游戏配置。' + #13#10 + Reason + #13#10#13#10
    + '请先核对 {#TargetInstallFolder}\data\config\settings.json，确保文件完整且 '
    + '"cjkMode":true，再启动游戏。', mbError, MB_OK);
end;

procedure ApplySettings(const Path: String; const Original, Expected: AnsiString);
var
  Work, Stage, Backup: String;
begin
  Work := Path + '.cn-patch';
  Stage := Work + '\new.json';
  Backup := Work + '\original.json';
  if not NewWorkDir(Work, 0) then begin
    WarnPatchFailed('无法新建 settings.json.cn-patch，请检查权限或上次安装留下的恢复文件。');
    Exit;
  end;
  if FileExists(Stage) or not SaveStringToFile(Stage, Expected, False)
     or not MatchesFile(Stage, Expected)
     or FileExists(Backup) or not MatchesFile(Path, Original) then begin
    WarnPatchFailed('候选写入失败或原文件已变化，未替换配置。请检查 ' + Work);
    Exit;
  end;
  if ReplaceWithBackup(Path, Stage, Backup, 0, 0, 0) and
     MatchesFile(Backup, Original) and MatchesFile(Path, Expected) then begin
    if not DeleteFile(Backup) or not RemoveDir(Work) then
      Log('[settings.json] 请核对残留恢复目录：' + Work);
    Log('[settings.json] 配置已更新并通过逐字节回读');
    Exit;
  end;
  { 替换失败时原件可能已移入备份。只在目标缺失时排他复制，
    绝不覆盖可能被玩家再次编辑的文件，异常现场留给人工检查。 }
  if MatchesFile(Path, Original) then
    WarnPatchFailed('替换未完成，原文件内容未变。请检查 ' + Work)
  else if MatchesFile(Backup, Original) and CopyFile(Backup, Path, True)
          and MatchesFile(Path, Original) then
    WarnPatchFailed('替换中断，原文件已从备份恢复并核对。请检查 ' + Work)
  else
    WarnPatchFailed('配置或备份无法确认，未强制覆盖。请核对当前文件与以下目录中的原件 original.json（如有）：' + Work);
end;

procedure PatchSettingsJson();
var
  Path, Eol, FragmentEol: String;
  Original, FragmentRaw, Expected: AnsiString;
  Lines, Fragment: TArrayOfString;
begin
  Path := ExpandConstant('{app}\{#TargetInstallFolder}\data\config\settings.json');
  if not LoadStringFromFile(Path, Original) or not ReadLines(Original, Lines, Eol)
     or not LoadStringFromFile(ExpandConstant('{tmp}\designTypeColors_zh.txt'), FragmentRaw)
     or not ReadLines(FragmentRaw, Fragment, FragmentEol)
     or not BuildSettings(Lines, Fragment, Eol, Expected) then begin
    WarnPatchFailed('配置或颜色片段不可读、格式不支持或字段有歧义，已跳过修改。');
    Exit;
  end;
  if SameBytes(Original, Expected) then
    Log('[settings.json] 无需改动')
  else
    ApplySettings(Path, Original, Expected);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    PatchSettingsJson();
end;

{ 使用未被汉化包覆盖的游戏文件，允许同版更新和切换字体。 }
function CheckGameVersion(): String;
var
  Core, Marker: String;
begin
  Core := ExpandConstant('{app}\{#TargetInstallFolder}\');
  Marker := Core + 'starfarer.api.zip';
  Result := '请选择完整的 {#GameBaseName} {#GameVersion} 游戏目录。';
  if not FileExists(Core + 'starfarer.api.jar') or
     not FileExists(Core + 'starfarer_obf.jar') or
     not FileExists(Core + 'data\config\settings.json') or
     not FileExists(Marker) then Exit;
  Result := '无法核对游戏版本，请检查 starfarer.api.zip。';
  try
    if CompareText(GetSHA256OfFile(Marker), '{#ApiSha256}') = 0 then
      Result := ''
    else
      Result := '游戏版本不符或文件已修改。请使用 {#GameVersion} 原版安装目录。';
  except
    Log('读取游戏版本失败：' + GetExceptionMessage);
  end;
end;

{ 静默安装也要在复制文件前核对，不能只依赖目录选择页。 }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := CheckGameVersion();
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Problem: String;
begin
  Result := True;
  if CurPageID <> wpSelectDir then Exit;
  Problem := CheckGameVersion();
  Result := Problem = '';
  if not Result then
    SuppressibleMsgBox(Problem, mbError, MB_OK, IDOK);
end;
