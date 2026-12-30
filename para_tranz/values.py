"""当前词条的译文取值规则。"""

VALID_STAGES: frozenset[int] = frozenset({-1, 0, 1, 2, 3, 5, 9})


def is_intentional_empty(translation: str, stage: int) -> bool:
    return translation == '' and stage in (1, 5)


def has_translation(translation: str, stage: int) -> bool:
    """状态 0 只保存草稿；仅已翻译和已审核的空字符串表示有意写空。"""
    return (stage != 0 and translation != '') or is_intentional_empty(
        translation, stage
    )
