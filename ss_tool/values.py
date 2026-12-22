"""当前词条的译文取值规则。"""


def is_intentional_empty(translation: str, stage: int) -> bool:
    return translation == '' and stage in (1, 5)


def has_translation(translation: str, stage: int) -> bool:
    """非空译文始终生效；仅已翻译和已审核的空字符串表示有意写空。"""
    return translation != '' or is_intentional_empty(translation, stage)
