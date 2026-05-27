# CLAUDE.md — 德州扑克分析系统工作指引

## 项目概述
本目录是一个德州扑克分析系统，使用 Python + tkinter 构建。项目遵循分模块交付原则，每个模块独立开发、测试、验证后再进入下一模块。

## 标准文档路径

| 文档 | 路径 | 用途 |
|------|------|------|
| 开发需求 | [docs/requirements.md](docs/requirements.md) | 完整功能需求定义 |
| 技术规范 | [docs/technical_spec.md](docs/technical_spec.md) | 卡片编码、牌型算法、API约定 |
| 设计规范 | [docs/design_spec.md](docs/design_spec.md) | GUI主题、配色、布局标准 |
| 开发路线图 | [docs/dev_roadmap.md](docs/dev_roadmap.md) | 分阶段里程碑和依赖关系 |

## 开发日志
- 每日开发结束后更新 [devlog/](devlog/) 目录
- 文件命名：`YYYY-MM-DD.md`
- 记录内容：今日完成、待办事项、遇到的问题、备注

## 开发原则

### 分模块交付
1. 阶段一 → poker_engine.py：核心引擎，终端可测
2. 阶段二 → history.py + analyze.py：对局记录与数据分析
3. 阶段三 → ai_agents.py：AI 陪练
4. 阶段四 → gui_app.py + main.py：图形界面整合

每个模块完成后必须经过用户测试确认，再继续下一模块。

### 模块依赖
- 模块一为独立核心，无前置依赖
- 模块二、三依赖模块一
- 模块四依赖所有前置模块
- 模块二与模块三互不依赖，可并行开发

### 代码风格
- 注释使用中文
- 变量和函数命名使用 snake_case
- 类名使用 PascalCase
- 优先使用 numpy 数组操作，避免纯 Python 多层循环
- 避免过早抽象，三行重复不急于提取函数
- 不引入重型框架

### 安全与质量
- 所有用户输入需做基本校验
- CSV 写入使用 UTF-8 编码
- tkinter 界面主线程不执行耗时计算（用 after/threading）
- Monte Carlo 模拟次数默认 5000，可配置

## 常用命令
```bash
# 测试模块一
python poker_engine.py

# 运行数据分析
python analyze.py

# AI 对战
python ai_agents.py

# 启动 GUI
python main.py
```
