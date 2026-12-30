"""仓库内的输入、交付与工作目录。仅拼接路径，不检查或创建文件。"""

from dataclasses import dataclass
from pathlib import Path

from para_tranz.version import GAME_VERSION

PLATFORM = 'windows'
REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True, slots=True)
class RepoPaths:
    root: Path

    @property
    def env(self) -> Path:
        return self.root / '.env'

    @property
    def snapshot(self) -> Path:
        return self.root / 'para_tranz/output'

    @property
    def text_mapping(self) -> Path:
        return self.root / 'para_tranz/para_tranz_map.json'

    @property
    def exclusions(self) -> Path:
        return self.root / 'para_tranz/excluded.json'

    @property
    def review_groups(self) -> Path:
        return self.root / 'para_tranz/review_groups.tsv'

    @property
    def jar_data(self) -> Path:
        return self.root / 'para_tranz/jar_v3'

    def jar_stable(self, jar: str) -> Path:
        return self.jar_data / 'stable' / f'{jar}.tsv'

    def jar_bindings(self, jar: str) -> Path:
        return (
            self.jar_data
            / 'bindings'
            / GAME_VERSION
            / PLATFORM
            / 'post-display'
            / f'{jar}.tsv'
        )

    def jar_numbering(self, jar: str) -> Path:
        return self.jar_data / 'numbering' / f'{jar}.json'

    def jar_review_groups(self, jar: str) -> Path:
        return self.jar_data / 'review_groups' / f'{jar}.tsv'

    @property
    def java_project(self) -> Path:
        return self.root / 'jar_pre_processing'

    @property
    def mappings(self) -> Path:
        return self.java_project / 'mappings'

    @property
    def platform_mappings(self) -> Path:
        return self.mappings / GAME_VERSION / PLATFORM

    @property
    def localization(self) -> Path:
        return self.root / 'localization'

    @property
    def fonts(self) -> Path:
        return self.root / 'fonts'

    @property
    def packaging(self) -> Path:
        return self.root / 'packaging'

    @property
    def stock_manifest(self) -> Path:
        return self.packaging / 'stock' / f'{GAME_VERSION}.{PLATFORM}.json'

    @property
    def build(self) -> Path:
        return self.root / 'build'

    @property
    def dist(self) -> Path:
        return self.root / 'dist'
