# Query 二元判定手册（Harness 可调用）

本手册用于把问题质量检查转成 **pass/fail**，重点覆盖三类高频错误：

1. 命题作文式引导表达
2. 错误前提（把待检验命题当既成事实）
3. 一跳推导缺失（现象直接跳到结论，未说明假设作用）

术语定义与维度边界，继承 `ResearchFish/prompts/bioinformatics_sys.yaml` 的约束，尤其是：

- assumption：未验证前提，需在推理中显式说明其作用
- evidence：观测事实/数据，不等于结论
- mechanism：解释“如何发生”，不等于“是否成立”

---

## A. 命题作文痕迹（二元）

### A1 `no_exam_essay_style`

- **pass**：问题不含引导性模板措辞
- **fail**：出现下列任意表达（中英任一）
  - `direct evidence`
  - `the cited study`
  - `supports the claim that`
  - `How fully is the claim that ...`
  - `to what extent is the claim that ...`
  - `直接证据`
  - `所引用的研究`
  - `支持了以下主张`

判定目标：避免“命题作文”口吻，改为自然科研提问。

---

## B. 错误前提（二元）

### B1 `no_assertive_premise_without_testable_form`

- **pass**：即使出现强断言词，也使用可检验问法（whether / 是否 / to what extent / 在何条件下）
- **fail**：出现强断言前提且没有可检验表达

强断言示例（触发词）：

- `proved`, `direct proof`, `establish causal`
- `已证明`, `已证实`, `已确认`

判定目标：问题应“要求验证”，而不是“默认成立后再追问细节”。

---

## C. 一跳推导关系（二元）

### C1 `one_hop_inference_is_explicit`

- **适用条件**：题干出现推导连接词（因此/由此/therefore/thus/hence）
- **pass**：同时满足
  1) 显式给出假设/条件角色（assumption/premise/if/given that/前提/条件）
  2) 显式给出证据落点（数据、实验、观测、结果等）
- **fail**：出现推导连接词，但未交代上述任一项

判定目标：阻止“现象 -> 结论”跳步，强制可审计的推理链条。

---

## D. Harness 推荐执行顺序

1. `A1` 命题作文痕迹
2. `B1` 错误前提
3. `C1` 一跳推导显式性

若任一 fail：

- 标记为可改写问题
- 将 fail reason 直接传给 rewrite 阶段，要求定向修复

---

## E. Rewrite 指令最小模板（可嵌入）

1. 去除命题作文措辞  
2. 不得预设命题为真，改成可检验问法  
3. 若出现推导词，补全“假设角色 + 证据落点”  
4. 输出一个自然问题句，不加解释  
