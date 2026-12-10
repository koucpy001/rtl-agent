# 模板目录

根目录是**新任务的默认模板**：设计产物用简体中文，YAML 键、ID、信号/寄存器名保持英文。

`en/` 是英文版模板，供需要英文交付的项目使用。使用哪一套由 `task.yaml` 的
`doc_language.design` 决定：

```yaml
doc_language:
  design: zh-CN      # zh-CN -> 根目录模板；en -> en/ 模板
  code: en
  review: en
  user_facing: zh-CN
```

旧任务（`task.yaml` 没有 `doc_language`）继续使用已有英文产物，不重写证据。

模板只提供结构和检查项，不替代 spec/微架构的实际内容；阶段 owner 必须填写具体信息。
