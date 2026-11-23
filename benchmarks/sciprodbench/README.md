# SciProdBench 数据与审查

- [修订版题集](tasks/manifest.json)：`tasks/<学科>/<RR|RRE>/<题号>/`，184题、3581条Rubric；RRE为Harbor任务包，已应用2026-11-17的修订（部分条目待确认）。
- [原始题目包](original/README.md)：184题、3595条Rubric，保持冻结内容与原始哈希。
- [原始题目清单](original/manifest.json)：按题号定位文件与RR/RRE模式。
- [最新修订：2026-11-17](reviews/2026-11-17/README.md)：题集按RR/RRE重整；上一轮意见应用126组、不应用29组、化学26组未处理；生物45题已审查。
- [上一轮审查：2026-10-29](reviews/2026-10-29/README.md)：139题已审查，生物45题跳过；所有修改建议待确认。
- [优先确认清单](reviews/2026-10-29/CONFIRMATION.md)与[逐条确认表](reviews/2026-10-29/rubric_decisions.csv)。
- [历次审查](reviews/README.md)。

以后在本分支继续审查时，以`original/manifest.json`为题集基线，并在`reviews/`下增加日期目录；保留题号、Rubric ID、原始引用和用户决定。原始快照与审查建议分开保存，确认修改后另存修订版本，不覆盖原始内容。
