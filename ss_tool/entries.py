"""日常单条维护。只接受预览中核过的目标，不提供批量更新或版本迁移。"""

import json
import os
import secrets
from datetime import UTC, datetime
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urlencode

from para_tranz.config import (
    CONTEXT_HEADER,
    MAX_STRING_KEY_LENGTH,
    PROJECTS,
    require_sort_key,
)
from para_tranz.values import VALID_STAGES
from ss_tool import review_groups
from ss_tool.files import collect_files, unique_members
from ss_tool.migration import is_retired
from ss_tool.paths import RepoPaths

_AGENT = 87444
_FIELDS = ('key', 'original', 'translation', 'context', 'stage')


def _request(method, path, body=None):
    token = os.environ.get('PARATRANZ_AGENT_API_KEY', '')
    if not token or not token.isascii() or not token.isprintable() or ' ' in token:
        raise ValueError('请单独设置 PARATRANZ_AGENT_API_KEY')
    # 固定 HTTPS 主机，不跟随重定向，不重试写请求，不回显响应正文及身份凭据。
    conn = HTTPSConnection('paratranz.cn', timeout=30)
    try:
        conn.request(
            method,
            '/api' + path,
            body=json.dumps(body, ensure_ascii=False).encode('utf-8')
            if body is not None
            else None,
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json',
            },
        )
        response = conn.getresponse()
        if response.status != (201 if method == 'POST' else 200):
            raise RuntimeError(f'ParaTranz {method} 返回 HTTP {response.status}')
        data = response.read()
        return json.loads(data, object_pairs_hook=unique_members) if data else None
    except OSError, HTTPException, ValueError:
        raise RuntimeError(f'ParaTranz {method} 请求失败或响应无效') from None
    finally:
        conn.close()


def _authorize(project):
    account = _request('GET', '/account')
    if (
        account.get('id') != _AGENT
        or account.get('username') != 'jnxyp-agent'
        or account['permissions'].get(str(project)) not in (3, 10)
    ):
        raise ValueError('请使用项目管理员 jnxyp-agent 的专用凭据')
    members = _request('GET', f'/projects/{project}/members')
    if isinstance(members, dict):
        members = members['results']
    roles = [
        m['permission']
        for m in members
        if m['uid'] == _AGENT and m['project'] == project
    ]
    if roles != [account['permissions'][str(project)]]:
        raise ValueError('成员身份或权限不一致')


def _file_id(project, name):
    files = _request('GET', f'/projects/{project}/files')
    matches = [f for f in files if f['name'] == name]
    if len(matches) != 1 or matches[0]['project'] != project:
        raise ValueError('目标文件不存在、不唯一、项目不符')
    return _positive_id(matches[0]['id'])


def _positive_id(value):
    if type(value) is not int or value < 1:
        raise ValueError('必须提供有效的数字 ID')
    return value


def _check_row(row, project, fid):
    _positive_id(row['id'])
    if (
        row['project'] != project
        or row['fileId'] != fid
        or type(row['stage']) is not int
        or not all(isinstance(row[k], str) for k in _FIELDS[:-1])
        or not row['key']
    ):
        raise ValueError('词条归属或字段无效')


def _snapshot(project, fid):
    """按文件分页，mode=4 包含隐藏项。任何漏页、跨文件或重复项都停止。"""
    rows = {}
    ids = set()
    page = 1
    total = None
    while True:
        query = urlencode(dict(file=fid, mode=4, orderBy='id', pageSize=100, page=page))
        path = f'/projects/{project}/strings?{query}'
        try:
            data = _request('GET', path)
        except RuntimeError as exc:
            raise RuntimeError(f'读取平台文件第 {page} 页失败：{exc}') from exc
        if total is None:
            total = data['rowCount']
        if page == 1 or page % 10 == 0 or page == data['pageCount']:
            print(
                f'正在核对平台文件（含隐藏项）：第 {page}/{data["pageCount"]} 页，'
                f'共 {total} 条',
                flush=True,
            )
        if (
            data['page'] != page
            or total != data['rowCount']
            or type(total) is not int
            or total < 0
        ):
            raise ValueError('平台分页或词条数发生变化')
        for row in data['results']:
            _check_row(row, project, fid)
            if row['key'] in rows or row['id'] in ids:
                raise ValueError('文件内键或 ID 重复')
            ids.add(row['id'])
            rows[row['key']] = row
        if page >= data['pageCount']:
            if len(rows) != total:
                raise ValueError('平台文件备份不完整')
            return rows
        if not data['results'] or len(rows) >= total:
            raise ValueError('平台分页异常')
        page += 1


def _detail(project, fid, entry_id):
    row = _request('GET', f'/projects/{project}/strings/{entry_id}')
    _check_row(row, project, fid)
    if row['id'] != entry_id:
        raise ValueError('词条详情 ID 不符')
    return row


def _save(folder, name, value):
    with (folder / f'{name}.json').open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())


def _check_delete(row, detail, original):
    if (
        any(row[k] != detail[k] for k in (*_FIELDS, 'id', 'updatedAt'))
        or detail['original'] != original
        or detail['translation']
        or detail['stage'] != 0
        or is_retired(detail)
        or detail['context'].partition('\n')[0].rstrip('\r') != CONTEXT_HEADER
        or any(detail.get(k) != [] for k in ('history', 'importHistory', 'comments'))
    ):
        raise ValueError(
            '仅可删除原文及身份一致、无译文、无历史、无评论的当前版本误建空项'
        )


def _local_target(repo, operation, file, key, original, project):
    # 平台文件名只作为清单键，不能拼成本机路径。只上传已审过的快照行。
    path = collect_files(RepoPaths(repo).snapshot, '有效快照').get(file)
    if not path or path.suffix != '.json':
        raise ValueError('本地有效快照中没有对应文件')
    rows = json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=unique_members
    )
    if not isinstance(rows, list) or not rows:
        raise ValueError('快照必须是非空数组')
    keys = set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or not all(isinstance(row.get(k), str) for k in _FIELDS[:-1])
            or not row['key']
            or row['key'] in keys
            or type(row.get('stage')) is not int
            or row['stage'] not in VALID_STAGES
            or is_retired(row)
            or row['context'].partition('\n')[0].rstrip('\r') != CONTEXT_HEADER
        ):
            raise ValueError('请先核对本地文件的版本、有效词条和唯一键')
        keys.add(row['key'])
    matches = [row for row in rows if row['key'] == key]
    if operation == 'delete':
        if matches:
            raise ValueError('不能删除当前快照仍在使用的键')
        return None
    if len(matches) != 1:
        raise ValueError('请先在有效快照中确认唯一的新增键')
    target = {k: matches[0][k] for k in _FIELDS}
    if (
        not target['original'].strip()
        or (original is not None and target['original'] != original)
        or target['stage'] != 0
        or target['translation'] != ''
    ):
        raise ValueError('只允许补充原文一致且包含当前版本头的状态 0 空译词条')
    require_sort_key(target['context'])
    groups = review_groups.file_index(repo, file, keys)
    target['context'] = review_groups.render(
        target['context'], groups.get(key), project
    )
    return target


def maintain(
    repo: Path,
    game: Path,
    *,
    operation,
    project,
    file,
    key,
    original=None,
    journal,
    entry_id=None,
    confirm=None,
    verify_only=False,
):
    if project not in PROJECTS or operation not in ('add', 'delete'):
        raise ValueError('未知项目或操作')
    if (
        not file.strip()
        or not key.strip()
        or len(key) > MAX_STRING_KEY_LENGTH
        or (original is not None and not original.strip())
    ):
        raise ValueError('请提供完整文件名、合法键和非空原文')
    if operation == 'delete':
        if original is None:
            raise ValueError('删除必须提供 --original 精确原文和 --id 词条 ID')
        _positive_id(entry_id)
    elif entry_id is not None:
        raise ValueError('新增不能指定已有 ID')
    folder = Path(journal).resolve()
    if any(folder.is_relative_to(root.resolve()) for root in (repo, game)):
        raise ValueError('操作目录必须位于仓库与原版之外')
    if verify_only:
        if confirm is not None:
            raise ValueError('只读复核不能带确认码')
        _audit(folder, project, file, operation, key, original, entry_id)
        return
    target = _local_target(repo, operation, file, key, original, project)
    if confirm is None:
        if folder.exists():
            raise ValueError('预览请使用全新目录')
    elif {p.name for p in folder.iterdir()} != {'plan.json'}:
        raise ValueError('操作目录无效或已执行过，请先人工回读')

    _authorize(project)
    fid = _file_id(project, file)
    label = '测试' if project == 21794 else '正式'
    print(f'已核实 jnxyp-agent · {label}项目 {project} · {file}（{fid}）', flush=True)
    before = _snapshot(project, fid)
    for row in before.values():
        if not is_retired(row) and (
            row['context'].partition('\n')[0].rstrip('\r') != CONTEXT_HEADER
        ):
            raise ValueError('平台文件存在其他版本的有效词条，不能用于日常维护')
    if operation == 'add':
        if key in before:
            raise ValueError('已有同键词条，禁止覆盖或复用')
    else:
        if key not in before or before[key]['id'] != entry_id:
            raise ValueError('文件、词条 ID 和键不匹配')
        target = _detail(project, fid, entry_id)
        _check_delete(before[key], target, original)
    if target is None:
        raise ValueError('未找到操作目标')
    plan = dict(
        agent=_AGENT,
        project=project,
        file=file,
        fileId=fid,
        operation=operation,
        target=target,
        before=before,
    )
    if confirm is None:
        code = f'{operation}:{project}:{fid}:{entry_id or "new"}:{secrets.token_hex(4)}'
        folder.mkdir(mode=0o700)
        _save(
            folder,
            'plan',
            dict(plan=plan, confirm=code, time=datetime.now(UTC).isoformat()),
        )
        action = '新增空译' if operation == 'add' else f'永久删除 ID {entry_id}'
        print(f'仅预览，未写入。{action}：{key}（状态 0）')
        print(f'原文（含空白）：{json.dumps(target["original"], ensure_ascii=False)}')
        print(f'请核对目标和文件备份：{folder / "plan.json"}')
        print(f'确认后在原命令末尾追加：--confirm {code}')
        return
    saved = json.loads(
        (folder / 'plan.json').read_text(encoding='utf-8'),
        object_pairs_hook=unique_members,
    )
    if not confirm or confirm != saved['confirm'] or plan != saved['plan']:
        raise ValueError('确认码、目标或备份前值不一致，请重新核对')
    # 独占创建，网络超时或回读失败也不能再次执行同一计划。
    _save(
        folder,
        'intent',
        dict(time=datetime.now(UTC).isoformat(), agent=_AGENT, operation=operation),
    )
    path = f'/projects/{project}/strings'
    try:
        if operation == 'add':
            reply = _request('POST', path, dict(target, fileId=fid))
        else:
            reply = _request('DELETE', f'{path}/{entry_id}')
        _save(folder, 'reply', reply)
        entry_id = _verify_result(plan, reply, folder)
    except (Exception, KeyboardInterrupt) as exc:
        reason = (
            str(exc)
            if isinstance(exc, (ValueError, RuntimeError))
            else type(exc).__name__
        )
        raise RuntimeError(
            f'写入结果未确认（{reason}），禁止重试写入。'
            f'请将 --confirm 及确认码换成 --verify-only 只读复核：{folder}'
        ) from exc
    print(f'已回读核对：项目 {project}，文件 {fid}，词条 {entry_id}，日志 {folder}')


def _verify_result(plan, reply, folder=None):
    project, fid, target = plan['project'], plan['fileId'], plan['target']
    expected = plan['before'].copy()
    key = target['key']
    adding = plan['operation'] == 'add'
    if adding:
        entry_id = _positive_id(reply['id'])
        if any(row['id'] == entry_id for row in expected.values()):
            raise ValueError('新增请求返回了已有词条 ID')
        row = _detail(project, fid, entry_id)
    else:
        entry_id = _positive_id(target['id'])
        if expected.pop(key)['id'] != entry_id:
            raise ValueError('删除目标与备份 ID 不符')
    after = _snapshot(project, fid)
    if folder is not None:
        _save(folder, 'after', after)
    added = after.pop(key, None) if adding else None
    if expected != after:
        raise ValueError('词条列表存在非预期变化，请核对文件备份')
    if adding:
        if (
            not added
            or added['id'] != entry_id
            or any(added[k] != row[k] for k in _FIELDS)
        ):
            raise ValueError('新增词条详情与文件回读不一致')
        if any(row[k] != target[k] for k in _FIELDS):
            raise ValueError(
                f'其余词条一致，但新增 ID {entry_id} 的当前值与预览不一致'
                f'（状态 {row["stage"]}），请核对编辑历史'
            )
    if folder is not None:
        _save(folder, 'verified', dict(time=datetime.now(UTC).isoformat(), id=entry_id))
    return entry_id


def _audit(folder, project, file, operation, key, original, entry_id):
    """只读核对，既不重发写请求，也不覆盖当时的核验记录。"""

    def load(name):
        return json.loads(
            (folder / name).read_text(encoding='utf-8'),
            object_pairs_hook=unique_members,
        )

    if not (folder / 'intent.json').is_file() or not (folder / 'reply.json').is_file():
        raise ValueError(
            '没有完整的写入意图和平台回执，无法确认结果。请按键人工查证，禁止重试写入'
        )
    plan = load('plan.json')['plan']
    target = plan['target']
    if (
        (plan['agent'], plan['project'], plan['file'], plan['operation'], target['key'])
        != (_AGENT, project, file, operation, key)
        or (original is not None and target['original'] != original)
        or target.get('id') != entry_id
    ):
        raise ValueError('复核参数与操作日志不一致')
    _authorize(project)
    if _file_id(project, file) != plan['fileId']:
        raise ValueError('复核文件 ID 与操作日志不一致')
    print(f'只读复核：项目 {project} · {file} · {key}，不会重发写请求。', flush=True)
    number = _verify_result(plan, load('reply.json'))
    print(f'只读复核通过：词条 {number} 当前结果符合预览，其他词条不变。')
