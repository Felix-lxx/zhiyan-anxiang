"""Width profiles are relative and shared by the printed and editable reports."""
COLUMNS = {
    '候选方案': (29, 11, 10, 10, 11, 15, 14),
    '评分项': (21, 14, 65),
    '任务': (17, 22, 14, 12, 22, 13),
    '目标': (17, 40, 23, 20),
    '序号': (10, 14, 17, 59),
}


def widths(labels):
    if len(labels) == 7 and labels[0] == '居民':
        return (16, 14, 13, 14, 14, 15, 14)
    if len(labels) == 5 and labels[0] == '居民':
        return (15, 38, 15, 16, 16)
    if labels[0] == '事件':
        return (12, 16, 72) if len(labels) == 3 else (11, 15, 11, 10, 17, 20, 16)
    return COLUMNS.get(labels[0], [100 / len(labels)] * len(labels))
