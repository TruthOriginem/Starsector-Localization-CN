"""在预览演练的独占副本中保全差量，拒绝用回滚覆盖外部修改。"""

import hashlib
import os
import tempfile
from pathlib import Path

from preview_manifest import encode, isolated
from preview_zip import _check_ancestors, _check_path
from rc8_baseline import require
from rehearsal_audit import managed_parts

SETTINGS = 'data/config/settings.json'
PREFIX = 'starsector-core/'


class InjectedFailure(OSError):
    """只用于演练已落盘一部分文件的情形。"""


def _digest(path: Path) -> str | None:
    _check_ancestors(path.parent)
    if not os.path.lexists(path):
        return None
    _check_path(path)
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class ChangeSet:
    """受信任的前后两棵树决定可操作集合，磁盘日志不提供可执行路径。"""

    def __init__(
        self,
        sandbox: Path,
        profile_root: Path,
        before: dict[str, str],
        after: dict[str, str],
    ):
        sandbox = isolated(sandbox, new=False)
        self.core = sandbox / 'game/starsector-core'
        _check_ancestors(self.core)
        _check_ancestors(profile_root)
        self.source = profile_root.resolve(strict=True)
        require(
            not self.source.is_relative_to(self.core)
            and not self.core.is_relative_to(self.source),
            '演练输入与目标重叠',
        )
        self.entries: dict[str, dict] = {}
        for path in sorted(before.keys() | after.keys()):
            old, new = before.get(path), after.get(path)
            if old == new:
                continue
            # 固定 RC8 目标的所有父目录已存在，不接受删项或目录操作。
            require(
                path.startswith(PREFIX) and new not in (None, 'dir') and old != 'dir',
                '拒绝非汉化文件差量或目录变更',
            )
            name = path.removeprefix(PREFIX)
            managed_parts(name)
            self.entries[name] = {'before': old, 'after': new}
        require(
            len({key.casefold() for key in self.entries}) == len(self.entries),
            '差量路径大小写冲突',
        )
        self.backup = Path(tempfile.mkdtemp(dir=sandbox, prefix='backup-'))
        self._written: list[str] = []
        # 仅记本实例已成功替换/删除、尚待回读的一项，不从磁盘推断进度。
        self._pending_readback: str | None = None
        self._started = False
        self._sealed = False

    def _backup(self, settings: bytes) -> None:
        for name, item in self.entries.items():
            live = self.core / name
            require(_digest(live) == item['before'], f'原件漂移：{name}')
            payload = self.backup / 'payload' / name
            payload.parent.mkdir(parents=True, exist_ok=True)
            if name == SETTINGS:
                payload.write_bytes(settings)
            else:
                source = self.source / name
                _check_ancestors(source)
                payload.write_bytes(source.read_bytes())
            require(_digest(payload) == item['after'], f'待写副本与清单不符：{name}')
            if item['before'] is not None:
                previous = self.backup / 'files' / name
                previous.parent.mkdir(parents=True, exist_ok=True)
                previous.write_bytes(live.read_bytes())
                require(_digest(previous) == item['before'], f'备份不符：{name}')
        journal = self.backup / 'journal.json'
        with journal.open('xb') as stream:
            stream.write(encode(self.entries))
        self._verify_backup()
        self._sealed = True

    def _verify_backup(self) -> None:
        journal = self.backup / 'journal.json'
        _check_ancestors(journal)
        require(journal.read_bytes() == encode(self.entries), '备份清单已改变')
        for name, item in self.entries.items():
            if item['before'] is not None:
                require(
                    _digest(self.backup / 'files' / name) == item['before'],
                    f'备份损坏：{name}',
                )

    def apply(self, settings: bytes, *, fail_after: int | None = None) -> None:
        require(not self._started, '差量已经使用')
        require(
            fail_after is None or 0 < fail_after <= len(self.entries), '无效的故障位置'
        )
        self._started = True
        self._backup(settings)
        try:
            for name, item in self.entries.items():
                live = self.core / name
                staged = self.backup / 'payload' / name
                require(
                    _digest(staged) == item['after']
                    and _digest(live) == item['before'],
                    f'写入前内容漂移：{name}',
                )
                if item['before'] is None:
                    staged.rename(live)  # Windows 不覆盖并发创建的目标。
                else:
                    staged.replace(live)
                self._written.append(name)
                if fail_after == len(self._written):
                    raise InjectedFailure(f'在第 {fail_after} 项写入后模拟失败')
                require(_digest(live) == item['after'], f'写入回读失败：{name}')
        except BaseException:
            self.restore()
            raise

    def restore(self) -> None:
        require(self._sealed, '备份未完成')
        self._verify_backup()
        # 全量预检后才动第一项，避免遇到玩家后续编辑才发现只能恢复一半。
        for name in self._written:
            state = 'before' if name == self._pending_readback else 'after'
            require(
                _digest(self.core / name) == self.entries[name][state],
                f'拒绝覆盖后续改动：{name}',
            )
        while self._written:
            name = self._written[-1]
            item = self.entries[name]
            live = self.core / name
            if self._pending_readback is None:
                if item['before'] is None:
                    require(_digest(live) == item['after'], f'恢复前内容漂移：{name}')
                    live.unlink()
                    self._pending_readback = name
                else:
                    # 每次尝试只清理自己创建的副本，替换失败仍可从原备份重试。
                    with tempfile.TemporaryDirectory(
                        dir=self.backup, prefix='restore-'
                    ) as tmp:
                        staged = Path(tmp) / 'payload'
                        with staged.open('xb') as stream:
                            stream.write((self.backup / 'files' / name).read_bytes())
                        require(
                            _digest(staged) == item['before'], f'恢复副本不符：{name}'
                        )
                        require(
                            _digest(live) == item['after'], f'恢复前内容漂移：{name}'
                        )
                        staged.replace(live)
                        self._pending_readback = name
            require(_digest(live) == item['before'], f'恢复回读失败：{name}')
            self._written.pop()
            self._pending_readback = None
