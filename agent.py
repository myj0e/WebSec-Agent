"""
基于LangGraph的Agent和Function Calling演示

这个文件展示了如何使用LangGraph创建一个可以调用自定义函数的Agent。
"""

from typing import Annotated, Literal, TypedDict
from typing_extensions import NotRequired
import operator
from pydantic import BaseModel, Field
import requests
import math
from datetime import datetime, timezone
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage, AIMessage
from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from config import SYSTEM_PROMPT
import subprocess
import shlex
from dotenv import load_dotenv
import os

# 加载.env文件中的配置
load_dotenv()  # 默认加载当前目录下的.env文件

BASE_URL = os.getenv("BASE_URL") if os.getenv("BASE_URL") else "https://api.openai.com/v1"
MODEL_NAME = os.getenv("MODEL_NAME") if os.getenv("MODEL_NAME") else "gpt-3.5-turbo"
API_KEY = os.getenv("API_KEY")
TOOL_DIR = os.getenv("TOOL_DIR")
SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT")

def setup_tool_paths():
    """从环境变量获取工具路径并添加到系统PATH"""
    # 获取.env中定义的工具目录
    tool_dir = TOOL_DIR
    
    if tool_dir and os.path.isdir(tool_dir):
        # 将工具目录添加到PATH（兼容Windows和类Unix系统）
        path_sep = ";" if os.name == "nt" else ":"
        os.environ["PATH"] = f"{tool_dir}{path_sep}{os.environ['PATH']}"
        return True
    return False

def commandLog(command):
    if(type(command)==str):
        print(f"执行命令: {command}")
    elif(type(command)==list):
        command = [i.replace("\"","") for i in command]
        print("执行命令: "+ " ".join(command)+"\n")
        print(command)
    return 

def returnLog(result):
    #print(f"返回结果: {result}")
    return result

# 定义允许执行的命令及其功能描述（核心配置：限制Agent只能使用这些命令）
ALLOWED_COMMANDS: dict[str, str] = {
    "sqlmap": "sql漏洞扫描工具，专门用于检测数据库的SQL注入漏洞。",
    "ifconfig": "网络配置工具，用于查看和设置网络接口的配置信息。",
    "fscan": "内网综合扫描工具，支持一键自动化和全方位的漏洞扫描（示例：fscan -h 127.0.0.1）。",
    "nmap": "网络扫描工具，用于扫描网络中的主机和端口。",
    "curl": "网络工具，用于从指定的URL下载数据（注意：特殊符号需URL编码）。",
    "echo": "系统工具，用于打印环境变量或文本（示例：echo $PATH）。"
}

@tool
def execute_command(command: str) -> str:
    """
    执行指定的系统命令（仅支持预定义的安全命令）。
    
    支持的命令及功能：
    {% for cmd, desc in ALLOWED_COMMANDS.items() %}
    - {{ cmd }}: {{ desc }}
    {% endfor %}
    
    Args:
        command (str): 要执行的完整命令（例如"nmap -p 80 127.0.0.1"）
    
    Returns:
        str: 命令执行结果或错误信息
    """
    try:
        # 提取命令名称（第一个空格前的部分）
        cmd_name = command.split()[0].lower()
        
        # 验证命令是否在允许的列表中
        if cmd_name not in ALLOWED_COMMANDS:
            return f"错误：不支持的命令 '{cmd_name}'。支持的命令：{list(ALLOWED_COMMANDS.keys())}"
        
        # 记录命令日志
        commandLog(command)
        
        # 统一执行命令（根据命令特性调整参数，这里统一使用shell=True以便解析完整命令）
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            check=True  # 命令执行失败时抛出CalledProcessError
        )
        
        # 返回处理后的结果
        return returnLog(result.stdout.strip())
    
    except IndexError:
        return "错误：无效的命令格式（命令不能为空）"
    except subprocess.CalledProcessError as e:
        return f"命令执行失败：{e.stderr.strip() or '未知错误'}"
    except Exception as e:
        return f"执行出错：{str(e)}"
    

# 定义图的节点状态
class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


# 创建工具列表
tools = [
    execute_command,
    ]
tools_by_name = {tool.name: tool for tool in tools}


# 自定义工具节点实现，替代 ToolNode
class BasicToolNode:
    """一个执行工具请求的节点"""
    
    def __init__(self, tools: list) -> None:
        self.tools_by_name = {tool.name: tool for tool in tools}
    
    def __call__(self, inputs: dict):
        if messages := inputs.get("messages", []):
            message = messages[-1]
        else:
            raise ValueError("No messages found in input")
            
        outputs = []
        for tool_call in message.tool_calls:
            tool_result = self.tools_by_name[tool_call["name"]].invoke(tool_call["args"])
            outputs.append(
                ToolMessage(
                    content=tool_result,
                    name=tool_call["name"],
                    tool_call_id=tool_call["id"],
                )
            )
        return {"messages": outputs}


# 创建工具节点实例
tool_node = BasicToolNode(tools)

# 初始化大语言模型
llm = ChatOpenAI(
    model_name=MODEL_NAME,
    temperature=0,
    openai_api_base=BASE_URL,
    openai_api_key=API_KEY
)

# 绑定工具到模型
llm_with_tools = llm.bind_tools(tools)


# 定义聊天逻辑
def chatbot(state: State):
    """
    聊天机器人节点函数
    """
    # 创建提示模板
    prompt = ChatPromptTemplate.from_messages([
        ("system", f"{SYSTEM_PROMPT}{[f"{k}:{ALLOWED_COMMANDS[k]}\n" for k in ALLOWED_COMMANDS]}"),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    # 创建聊天链
    chain = prompt | llm_with_tools
    response = chain.invoke(state)
    return {"messages": [response]}


# 定义路由逻辑
def route_message(state: State) -> Literal["tools", "__end__"]:
    """
    根据最后一条消息决定是否调用工具
    """
    last_message = state["messages"][-1]
    if last_message.tool_calls:
        return "tools"
    return "__end__"


# 创建图
graph = StateGraph(State)

# 添加节点
graph.add_node("chatbot", chatbot)
graph.add_node("tools", tool_node)

# 添加边
graph.add_conditional_edges(
    "chatbot",
    route_message,
    {
        "tools": "tools",
        "__end__": END,
    },
)
graph.add_edge("tools", "chatbot")
graph.set_entry_point("chatbot")

# 编译图
app = graph.compile()


# 运行Agent
def run_agent():
    """
    运行Agent进行交互
    """
    print("基于LangGraph的Function Calling Agent演示")
    print("=" * 50)
    print("输入 '退出' 或 'quit' 结束对话")
    print("=" * 50)
    
    # 初始化消息历史
    messages = []
    
    while True:
        user_input = input("\n你: ").strip()
        if user_input.lower() in ['退出', 'quit', 'exit']:
            print("Agent: 再见！")
            break
            
        if not user_input:
            continue
            
        try:
            # 添加用户消息到历史
            messages.append(HumanMessage(content=user_input))
            
            # 流式处理消息
            print("Agent: ", end="", flush=True)
            assistant_message_content = ""
            
            # 使用stream方法进行真正的流式输出，使用messages模式直接获取LLM的token流
            for chunk in app.stream({"messages": messages}, stream_mode="messages"):
                # chunk is a tuple of (message, metadata)
                message, metadata = chunk
                if message.content and metadata.get("langgraph_node") == "chatbot":
                    print(message.content, end="", flush=True)
                    assistant_message_content += message.content
            
            # 添加完整消息到历史记录
            messages.append(AIMessage(content=assistant_message_content))
            print()  # 换行
            
        except Exception as e:
            print(f"\n发生错误: {str(e)}")


if __name__ == "__main__":
    if setup_tool_paths():
        run_agent()
    else:
        print("请先设置工具路径")