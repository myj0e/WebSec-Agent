# WebSec-Agent

WebSec-Agent 是一个结合 AI 与 Web 安全工具的智能代理系统，旨在提升 Web 安全检测与响应的自动化能力。

## 功能特点

- 集成多种 Web 安全检测工具（如 sqlmap、nmap、fscan 等）
- 基于 AI 模型进行智能分析和决策
- 支持自动化安全扫描和漏洞识别
- 可配置的安全检测流程与响应策略

## 技术架构

- 核心框架：[LangGraph](https://github.com/langchain-ai/langgraph) 和 [LangChain](https://github.com/langchain-ai/langchain)
- AI 模型：支持 OpenAI API 兼容的各类大语言模型
- 工具集成：通过命令行工具集成主流安全检测工具

## 环境要求

- Python 3.10+
- 支持 OpenAI API 的大语言模型服务
- 相关安全工具（如 sqlmap、nmap、fscan 等）

## 安装配置

1. 克隆项目代码：
   ```bash
   git clone <repository-url>
   cd WebSec-Agent
   ```

2. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```

3. 配置环境变量：
   复制 [.env.example](file:///home/yzy/projects/WebSec-Agent/.env.example) 文件并重命名为 `.env`，然后根据实际情况填写以下配置：
   ```env
   BASE_URL=你的模型API地址
   MODEL_NAME=模型名称
   API_KEY=你的API密钥
   TOOL_DIR=安全工具所在目录
   ```

4. 确保需要使用的安全工具已安装并在指定目录中

## 使用方法

运行代理程序：
```bash
python agent.py
```

在交互界面中，你可以询问与网络安全相关的问题，AI代理会根据需要自动调用相应的安全工具进行检测。

## 支持的工具

- **sqlmap**: SQL注入漏洞检测工具
- **nmap**: 网络端口扫描工具
- **fscan**: 内网综合扫描工具
- **curl**: 网络请求工具
- **ifconfig**: 网络配置查看工具
- **echo**: 环境变量查看工具

## 安全说明

- 本项目仅限授权环境下使用，禁止用于非法目的
- 所有工具调用都经过白名单验证，确保执行安全
- 敏感信息通过环境变量管理，避免泄露

## 许可证

MIT License
