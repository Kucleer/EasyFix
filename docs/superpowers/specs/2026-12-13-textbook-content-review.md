# 六上英语候选词表核验

2026-12-13 · 暂缓上架。来源仅为仓库的 [六年级上学期候选文件](../../../backend/scripts/grade6_sem1_words.json)。文件没有出版社正式名称、教材版次、页码、原始获取日期或可共享授权。附件设计记录的英文比对只用于定位候选条目。各单元完整性、标题、释义和音标均需对照有权使用的原书复核。

| 候选单元 | 条目数 | 音标为空 | 英文含空白的条目 | 对照页码与缺漏 |
|---|---:|---:|---:|---|
| Unit 1 | 38 | 5 | 2 | 待补原书 |
| Unit 2 | 39 | 2 | 2 | 待补原书 |
| Unit 3 | 55 | 4 | 6 | 待补原书 |
| Unit 4 | 63 | 8 | 9 | 待补原书 |
| Unit 5 | 15 | 2 | 2 | 优先核对是否有缺页或只收录部分 |
| Unit 6 | 67 | 3 | 3 | 待补原书 |

共 277 条，有一个英文精确重复组。待逐条核对重复组义项、大小写、词组类型、中文释义和音标。音标为空允许保留。核对人和可共享依据均待补。公开目录可为空，家庭仍能自行导入词表。

## 管理员清单

清单由管理员预检，形状见下方。册次编码与词条编码在修正拼写时保持原值，同形词拆分义项时为新词条分配新编码。学段或版次变更使用新的册次编码。未审单元可以只有标题和空条目。已审单元的 `evidence` 记录页码、复核人及缺漏情况。

```json
{
  "code": "stable-book-code",
  "subject_id": 2,
  "grade": 6,
  "semester": 1,
  "revision": 0,
  "status": "draft",
  "metadata": {
    "title": "",
    "publisher": "",
    "series": "",
    "system": "",
    "starting_grade": "",
    "edition": "",
    "volume": "",
    "source": "",
    "license": "",
    "acquired_on": "",
    "reviewer": "",
    "sharing_allowed": false
  },
  "units": [{
    "code": "unit-1",
    "title": "Unit 1",
    "verified": false,
    "evidence": "",
    "entries": []
  }]
}
```

`subject_id` 通过学科目录查当前英语编号。条目字段为 `code`、`english`、`chinese`，以及可选的 `phonetic`、`entry_type`、`focus_spec`。使用 `POST /api/admin/textbooks/preview` 获取当前修订号和条目数量，填写返回的 `revision` 后用 `PUT /api/admin/textbooks` 提交完整清单。只有通过来源、共享和单元审核的册次才能使用 `published`，原册次下架时提交状态 `withdrawn`。已加入学生单词本的词继续可用。
